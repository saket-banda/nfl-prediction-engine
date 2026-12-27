"""Exercise the registered XGBoost gates on synthetic outcomes only."""

import sqlite3
from contextlib import closing

import numpy as np
import pytest

from nfl_prediction_engine.baseline import write_record
from nfl_prediction_engine.p01 import A06, CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_selection import BASE, Groups
from nfl_prediction_engine.xgboost_comparison import GRID, PARAMETERS, choose, fit_grid, select
from nfl_prediction_engine.xgboost_controls import (
    Design,
    annual_inner,
    check_scope,
    design,
    read_json,
)
from nfl_prediction_engine.xgboost_evaluation import ARMS, block_draws, evaluate, verified_outer


def test_scope_refuses_reserved_or_unmatched_results():
    with (
        closing(sqlite3.connect(":memory:")) as inputs,
        closing(sqlite3.connect(":memory:")) as results,
    ):
        inputs.execute("CREATE TABLE games(game_id TEXT, season INT)")
        results.execute("CREATE TABLE results(game_id TEXT)")
        inputs.execute("INSERT INTO games VALUES ('approved', 2023)")
        results.execute("INSERT INTO results VALUES ('approved')")
        check_scope(inputs, results)
        results.execute("INSERT INTO results VALUES ('foreign')")
        with pytest.raises(CoverageError, match="matching A06"):
            check_scope(inputs, results)
        inputs.execute("INSERT INTO games VALUES ('foreign', 2024)")
        with pytest.raises(CoverageError, match="2010–2023 only"):
            check_scope(inputs, results)


def test_design_uses_training_scaling_and_rejects_missing_target_values():
    def row(game, value, neutral=0):
        key = FeatureKey(A06, "primary", game, "2023-10-02T22:00:00Z")
        return FeatureRow(
            key,
            dict.fromkeys(BASE, 4)
            | {
                "neutral_site": neutral,
                "home_point_margin": value,
            },
            (),
        )

    training = (row("a", 1), row("b", 3))
    target = row("c", 10, neutral=1)
    matrix, record = design(((target,), training, (0, 1)), Groups())
    np.testing.assert_array_equal(matrix.training[:, 0], [-1, 1])
    assert matrix.targets[0, 0] == 8
    assert matrix.targets[0, -1] == 1
    assert record["scaling"]["home_point_margin"] == [2, 1]
    del target.values["away_run_defense_yp"]
    with pytest.raises(CoverageError, match="Missing or invalid"):
        design(((target,), training, (0, 1)), Groups())


def test_selection_seals_validation_forecasts_and_rejects_ineligible_games(tmp_path):
    inner = [(2020, 1), (2021, 1), (2022, 1)]
    cutoffs = [f"{year}-09-01T00:00:00Z" for year, _ in inner]
    opener = "2023-09-01T00:00:00Z"
    keys = ("a", "b", "c")
    calendar = {
        slate: {game: cutoff} for slate, game, cutoff in zip(inner, keys, cutoffs, strict=True)
    }
    folds = {
        slate: {"cutoff_utc": cutoff} for slate, cutoff in zip(inner, cutoffs, strict=True)
    }
    folds[2023, 1] = {"cutoff_utc": opener, "training": list(zip(keys, cutoffs, strict=True))}
    assert annual_inner(calendar, folds, 2023) == inner
    folds[2023, 1]["training"].pop()
    with pytest.raises(CoverageError, match="eligible history"):
        annual_inner(calendar, folds, 2023)

    predictions = {
        slate: {setting: {game: 0.6} for setting in GRID}
        for slate, game in zip(inner, keys, strict=True)
    }

    def score(game):
        assert (tmp_path / "inner_predictions/2023.json").is_file()
        return (14, 7) if game == "a" else (14, 14)

    winner = select(tmp_path, 2023, opener, inner, calendar, predictions, score)
    assert (winner.max_depth, winner.rounds, winner.min_child_weight) == (1, 100, 15)
    assert (
        choose(
            [
                {"log_loss": 0.6, "max_depth": 1, "rounds": 100, "min_child_weight": 5},
                {"log_loss": 0.5, "max_depth": 2, "rounds": 200, "min_child_weight": 15},
            ]
        )["max_depth"]
        == 2
    )
    assert (tmp_path / "annual_selections/2023.json").is_file()


def test_outer_verifies_match_and_rejects_correction_without_scoring(tmp_path):
    game_cutoffs = {"a": "2022-09-01T00:00:00Z", "b": "2022-09-01T00:00:00Z"}
    calendar = {(2022, 1): game_cutoffs}
    policies = dict.fromkeys(("primary", "sensitivity"), calendar)
    for policy in policies:
        target = tmp_path / policy / "outer_predictions" / "2022-W01.json"
        write_record(
            target,
            {
                "snapshot": A06,
                "policy": policy,
                "season": 2022,
                "week": 1,
                "target_cutoffs": game_cutoffs,
                "generated_at_utc": "original",
                "arms": {arm: {"a": 0.7, "b": 0.4} for arm in ARMS},
            },
        )
        write_record(target, read_json(target) | {"generated_at_utc": "retry"})
        assert read_json(target)["generated_at_utc"] == "original"

    def score(game):
        assert (tmp_path / "outer_seal.json").is_file()
        return (17, 14) if game == "a" else (14, 14)

    report = evaluate(tmp_path, policies, score, draws=20)
    metrics = report["policies"]["primary"]["development"]["arms"]["B"]
    assert (metrics["winner_accuracy"], metrics["decided_games"], metrics["tied_games"]) == (
        1,
        1,
        1,
    )
    assert metrics["brier"] == pytest.approx((0.3**2 + 0.4**2) / 2)
    assert not report["advance"]
    assert np.array_equal(block_draws([(2022, 1), (2023, 1)], 3, 3), np.ones((3, 2)))

    target = tmp_path / "sensitivity/outer_predictions/2022-W01.json"
    original = target.read_text()
    target.write_text(original.replace('"a": 0.7', '"a": 0.8', 1))
    frozen = read_json(tmp_path / "outer_seal.json")["files"]
    with pytest.raises(CoverageError, match="sealed files"):
        verified_outer(tmp_path, policies, frozen)
    target.write_text(original.replace('"a": 0.7, ', "", 1))
    with pytest.raises(CoverageError, match="target keys"):
        evaluate(tmp_path, policies, lambda game: pytest.fail(f"Scoring opened for {game}"))


def test_xgboost_short_checkpoint_matches_standalone_fit():
    xgb = pytest.importorskip("xgboost")
    x = np.arange(240, dtype=float).reshape(-1, 1)
    labels = tuple(int(i % 7 < 3 and i > 80) for i in range(len(x)))
    matrix = Design(tuple(f"game-{i}" for i in range(len(x))), x, x, labels)
    examples = {}
    forecasts = fit_grid(xgb, matrix, GRID, examples)
    for setting in GRID:
        train = xgb.DMatrix(x, label=labels, nthread=1)
        model = xgb.train(
            PARAMETERS
            | {"max_depth": setting.max_depth, "min_child_weight": setting.min_child_weight},
            train,
            num_boost_round=setting.rounds,
        )
        np.testing.assert_array_equal(list(forecasts[setting].values()), model.predict(train))
    assert len(examples) == 4

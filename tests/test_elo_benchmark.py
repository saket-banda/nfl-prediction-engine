"""Synthetic checks for the approved Elo chronology and scoring boundary."""

import json
import sqlite3
from contextlib import closing

import pytest

from nfl_prediction_engine import retrospective, timing
from nfl_prediction_engine.baseline import write_record
from nfl_prediction_engine.elo import Fixture, rebuild_ratings
from nfl_prediction_engine.elo_benchmark import EloSlates, evaluate
from nfl_prediction_engine.fold_audit import key_hash
from nfl_prediction_engine.p01 import CoverageError


def test_elo_home_advantage_ties_and_offseason_carry():
    neutral = Fixture("neutral", 2010, 1, "2010-09-05T20:00:00Z", "A", "B", "Neutral")
    home = Fixture("home", 2010, 2, "2010-09-12T20:00:00Z", "A", "B", "Home")
    tie = Fixture("tie", 2011, 1, "2011-09-04T20:00:00Z", "A", "B", "Home")
    assert neutral.decisive_home_probability({}) == 0.5
    assert home.decisive_home_probability({}) == pytest.approx(1 / (1 + 10 ** (-50 / 400)))
    scores = {"neutral": (20, 10), "tie": (14, 14)}
    ratings = rebuild_ratings((tie, neutral), 2012, scores.__getitem__, 20)
    assert ratings == pytest.approx(
        {"A": 1500 + 10 * (2 / 3) ** 2, "B": 1500 - 10 * (2 / 3) ** 2}
    )


def _audit_row(slate, cutoff, targets, history, fitting):
    return {
        "policy": "primary",
        "season": slate[0],
        "week": slate[1],
        "cutoff_utc": cutoff.replace("Z", "+00:00"),
        "targets": len(targets),
        "target_keys_sha256": key_hash(frozenset(targets)),
        "history_games": len(history),
        "history_keys_sha256": key_hash(frozenset(history)),
        "fitting_candidates": len(fitting),
        "fitting_keys_sha256": key_hash(frozenset(fitting)),
    }


def test_rating_history_requires_prior_week_strict_cutoff_and_complete_results(tmp_path):
    with (
        closing(sqlite3.connect(":memory:")) as inputs,
        closing(sqlite3.connect(":memory:")) as results,
    ):
        retrospective._initialize(inputs, "inputs.sqlite3", "synthetic")
        retrospective._initialize(results, "results.sqlite3", "synthetic")
        games = [
            ("warm", 2010, 1, "2010-09-05T20:00:00Z"),
            ("tie", 2013, 1, "2013-09-08T20:00:00Z"),
            ("opener", 2014, 1, "2014-09-07T20:00:00Z"),
            ("equality", 2014, 1, "2014-09-13T20:00:00Z"),
            ("postponed", 2014, 1, "2014-09-15T20:00:00Z"),
            ("week2", 2014, 2, "2014-09-14T20:00:00Z"),
            ("week3", 2014, 3, "2014-09-21T20:00:00Z"),
        ]
        inputs.executemany(
            "INSERT INTO games VALUES(?,?,?,?,?,?,?,?,?)",
            [(*game, "A", "B", "A", "B", "Home") for game in games],
        )
        results.executemany(
            "INSERT INTO results VALUES(?,?,?)",
            [("warm", 20, 7), ("tie", 14, 14), ("opener", 10, 20)],
        )
        timing.install(inputs, "synthetic")
        audited = [
            _audit_row(
                (2014, 1),
                "2014-09-06T20:00:00Z",
                ["opener", "equality", "postponed"],
                ["warm", "tie"],
                ["tie"],
            ),
            _audit_row(
                (2014, 2),
                "2014-09-13T20:00:00Z",
                ["week2"],
                ["warm", "tie", "opener"],
                ["tie", "opener"],
            ),
            _audit_row(
                (2014, 3),
                "2014-09-20T20:00:00Z",
                ["week3"],
                ["warm", "tie", "opener", "equality", "postponed", "week2"],
                ["tie", "opener", "equality", "postponed", "week2"],
            ),
        ]
        slates = EloSlates(inputs, results, audited, tmp_path)
        assert slates.opening(2014) == (frozenset({"tie"}), 2 / 3)
        assert set(slates.forecast((2014, 1), 20)) == {"opener", "equality", "postponed"}
        forecast = slates.forecast((2014, 2), 20)
        assert set(forecast) == {"week2"}
        assert {game.game_id for game in slates.history((2014, 2))} == {"warm", "tie", "opener"}
        assert {"postponed", "equality"} <= {game.game_id for game in slates.history((2014, 3))}
        with pytest.raises(CoverageError, match="Missing"):
            slates.forecast((2014, 3), 20)
        # A fresh instance verifies and reuses the immutable history and opening records.
        assert EloSlates(inputs, results, audited, tmp_path).forecast((2014, 2), 20) == forecast


def test_outer_scoring_requires_complete_paired_forecasts(tmp_path):
    cutoff = "2017-09-06T20:00:00Z"
    calendar = {(2017, 1): {"decided": cutoff, "tie": cutoff}}
    calls = []

    def score(game):
        calls.append(game)
        return {"decided": (20, 10), "tie": (14, 14)}[game]

    with pytest.raises(FileNotFoundError):
        evaluate(tmp_path, calendar, score)
    assert calls == []
    path = tmp_path / "outer_predictions/2017-W01.json"
    write_record(
        path,
        {
            "season": 2017,
            "week": 1,
            "cutoff_utc": cutoff,
            "arms": {
                "Elo": {"decided": 0.8, "tie": 0.2},
                "B": {"decided": 0.6, "tie": 0.4},
                "reference": {"decided": 0.55, "tie": 0.55},
            },
        },
    )
    report = evaluate(tmp_path, calendar, score)["periods"]["development"]
    assert report["advance"] is True
    assert report["Elo_minus_B_interval_95"] == pytest.approx([report["Elo_minus_B"]] * 2)
    assert report["Elo_minus_B"] == pytest.approx(
        report["arms"]["Elo"]["log_loss"] - report["arms"]["B"]["log_loss"]
    )
    assert report["arms"]["Elo"]["winner_accuracy"] == 1
    assert report["arms"]["Elo"]["tied_games"] == 1
    assert sum(band["count"] for band in report["arms"]["Elo"]["calibration"]) == 2
    assert json.loads((tmp_path / "target_verification.json").read_text())["games"] == 2

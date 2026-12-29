"""Exercise schedule cutoffs, adjustments, matching and scoring on synthetic games."""

from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest

from nfl_prediction_engine.baseline import write_record
from nfl_prediction_engine.p01 import A06, CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_selection import BASE, Groups
from nfl_prediction_engine.schedule_comparison import ScheduleGroup, run
from nfl_prediction_engine.schedule_evaluation import ARMS, FEATURE_TESTS, advancement, evaluate
from nfl_prediction_engine.schedule_features import (
    GROUPS,
    Efficiency,
    Fixture,
    Ratings,
    adjusted_game,
    aggregate,
    fit_ratings,
    history_keys,
    rating_window,
    read_plays,
)
from nfl_prediction_engine.xgboost_controls import design, read_json


def fixture(season=2023, week=3, kickoff="2023-09-14T21:00:00Z", location="Home"):
    return Fixture(
        season,
        week,
        datetime.fromisoformat(kickoff),
        "2023-09-14T20:00:00Z",
        "A",
        "B",
        location,
    )


def test_rating_history_respects_moved_games_equal_cutoff_and_prior_season():
    fixtures = {
        "previous_season": fixture(2022, 18, "2023-01-08T21:00:00Z"),
        "previous_week": fixture(2023, 2, "2023-09-11T21:00:00Z"),
        "late_previous_week": fixture(2023, 2, "2023-09-14T21:00:00Z"),
        "exactly_at_cutoff": fixture(2023, 1, "2023-09-14T20:00:00Z"),
        "early_same_slate": fixture(2023, 3, "2023-09-13T21:00:00Z"),
        "still_future_week": fixture(2023, 4, "2023-09-13T21:00:00Z"),
    }
    cutoff = datetime(2023, 9, 14, 20, tzinfo=UTC)
    assert history_keys(fixtures, (2023, 3), cutoff, "primary") == [
        "previous_week",
        "previous_season",
    ]
    assert history_keys(fixtures, (2023, 3), cutoff, "sensitivity") == ["previous_season"]
    for policy in ("primary", "sensitivity"):
        assert history_keys(fixtures, (2023, 1), cutoff, policy) == ["previous_season"]


def test_365_day_window_includes_lower_bound_and_excludes_cutoff():
    cutoff = datetime(2023, 9, 14, 20, tzinfo=UTC)
    fixtures = {
        "lower": fixture(2022, 2, "2022-09-14T20:00:00Z"),
        "too_old": fixture(2022, 2, "2022-09-14T19:59:59Z"),
        "at_cutoff": fixture(2023, 2, "2023-09-14T20:00:00Z"),
        "recent": fixture(2023, 2, "2023-09-14T19:59:59Z"),
    }
    assert rating_window(list(fixtures), fixtures, cutoff) == ["lower", "recent"]


def test_schedule_ridge_applies_unpenalized_family_intercept_and_shrinks_sparse_teams():
    game = fixture()
    plays = {("A", "pass"): (3, 18), ("B", "pass"): (1, 6)}
    learned = fit_ratings([game], [(21, 10)], [plays])
    assert learned.strength == pytest.approx({"A": 1, "B": -1})
    assert learned.venue == pytest.approx(1)
    assert learned.efficiency["pass"].rows == 2
    assert learned.efficiency["pass"].venue == pytest.approx(0, abs=1e-12)
    assert learned.efficiency["pass"].offense == pytest.approx({"A": 0, "B": 0}, abs=1e-12)
    assert learned.efficiency["run"] == Efficiency({}, {}, 0, 0)
    assert fit_ratings([], [], []).strength == {}
    assert fit_ratings([fixture(location="Neutral")], [(21, 10)], [plays]).venue == 0


def test_adjusted_rates_use_opposing_role_and_signed_offensive_venue():
    plays = {
        ("A", "pass"): (10, 70),
        ("B", "pass"): (5, 30),
        ("A", "run"): (4, 12),
        ("B", "run"): (5, 20),
    }
    efficiency = Efficiency({"A": 3, "B": 2}, {"A": 4, "B": -1}, 0.5, 2)
    ratings = Ratings({"A": 4, "B": 7}, 2, dict.fromkeys(("pass", "run"), efficiency))
    home, rates = adjusted_game(fixture(), "A", (17, 20), plays, ratings)
    assert home == {
        "opponent_strength": 7,
        "adjusted_margin": 2,
        "margin_above_expectation": -2,
    }
    assert rates["pass", "offense"] == (10, 75)
    assert rates["pass", "defense"] == (5, 22.5)
    away, rates = adjusted_game(fixture(), "B", (17, 20), plays, ratings)
    assert away == {"opponent_strength": 4, "adjusted_margin": 9, "margin_above_expectation": 2}
    assert rates["pass", "offense"] == (5, 12.5)
    assert rates["pass", "defense"] == (10, 35)
    neutral, _ = adjusted_game(fixture(location="Neutral"), "A", (17, 20), plays, ratings)
    assert neutral["adjusted_margin"] == 4


def test_pooling_keeps_zero_play_weight_and_recovers_raw_rates_at_zero_adjustment():
    plays = read_plays(
        fixture(),
        [
            ("A", "B", "pass", 1, 2, 12),
            ("B", "A", "pass", 2, 8, 40),
            ("A", "B", "run", 1, 8, 32),
            ("B", "A", "run", 1, 1, 8),
        ],
    )
    ratings = fit_ratings([], [], [])
    normal = adjusted_game(fixture(), "A", (17, 20), plays, ratings)
    missing_pass = dict(plays)
    del missing_pass["A", "pass"]
    zero_pass = adjusted_game(fixture(), "A", (17, 20), missing_pass, ratings)
    assert aggregate([normal] * 7 + [zero_pass]) == {
        "opponent_strength": 0,
        "adjusted_margin": -3,
        "margin_above_expectation": -3,
        "adjusted_pass_offense": 6,
        "adjusted_pass_defense": 5,
        "adjusted_run_offense": 4,
        "adjusted_run_defense": 8,
    }
    with pytest.raises(CoverageError, match="Zero eight-game denominator"):
        aggregate([zero_pass] * 8)
    with pytest.raises(CoverageError, match="missing verified"):
        read_plays(fixture(), [])
    with pytest.raises(CoverageError, match="Invalid source"):
        read_plays(fixture(), [("C", "B", "pass", 1, 1, 2)])


def test_raw_feature_values_are_bitwise_equal_in_augmented_design():
    added = GROUPS["adjusted_passing"]

    def row(game, value):
        key = FeatureKey(A06, "primary", game, "2023-09-13T20:00:00Z")
        return FeatureRow(
            key,
            dict.fromkeys(BASE, 3)
            | dict.fromkeys(added, value + 1)
            | {"neutral_site": 0, "home_point_margin": value},
            (),
        )

    fold = ((row("test", 30),), (row("a", 1), row("b", 3)), (0, 1))
    baseline, _ = design(fold, Groups())
    augmented, _ = design(fold, ScheduleGroup(added=added))
    assert np.array_equal(baseline.training, augmented.training[:, : len(BASE)])
    assert np.array_equal(baseline.targets, augmented.targets[:, : len(BASE)])
    assert augmented.targets[0, -1] == 28


def test_joint_evaluation_requires_both_policies_and_adjusted_primary_bound(tmp_path):
    week = (2022, 1)
    cutoff = "2022-09-01T00:00:00Z"
    keys = {game: cutoff for game in ("home", "away", "tie")}
    policies = dict.fromkeys(("primary", "sensitivity"), {week: keys})
    for policy in policies:
        file = tmp_path / policy / "outer_predictions" / "2022-W01.json"
        write_record(
            file,
            {
                "snapshot": A06,
                "policy": policy,
                "season": 2022,
                "week": 1,
                "target_cutoffs": keys,
                "arms": {
                    arm: {"home": 0.75, "away": 0.25, "tie": 0.4}
                    if arm in FEATURE_TESTS
                    else {"home": 0.45, "away": 0.55, "tie": 0.4}
                    for arm in ARMS
                },
            },
        )

    def score(game):
        assert (tmp_path / "outer_seal.json").is_file()
        return {"home": (17, 14), "away": (10, 21), "tie": (14, 14)}[game]

    report = evaluate(tmp_path, policies, score, draws=20)
    primary = report["policies"]["primary"]["development"]
    assert primary["arms"]["logistic_B"]["decided_games"] == 2
    assert primary["arms"]["logistic_B"]["tied_games"] == 1
    assert primary["contrasts"]["interaction_schedule_strength"]["log_loss"]["mean"] == 0
    assert primary["contrasts"]["xgboost_schedule_strength"]["accuracy_pp"]["mean"] == 100
    assert all(row["advance"] for row in report["screens"].values())
    primary["contrasts"]["xgboost_schedule_strength"]["log_loss"]["blocks"]["3"][
        "primary_upper_99_5"
    ] = 0.001
    assert not advancement(report["policies"])["xgboost_schedule_strength"]["advance"]
    changed = tmp_path / "sensitivity/outer_predictions/2022-W01.json"
    altered = read_json(changed)
    altered["arms"]["logistic_B"].pop("away")
    changed.unlink()
    write_record(changed, altered)
    with pytest.raises(CoverageError, match="target keys"):
        evaluate(tmp_path, policies, lambda game: pytest.fail(f"Evaluation opened for {game}"))


def test_registered_run_stops_after_one_outer_result(tmp_path: Path):
    write_record(tmp_path / "prior" / "results.json", {"scored": True})
    with pytest.raises(ValueError, match="already has a result"):
        run("retry", "ignored", tmp_path / "retry")

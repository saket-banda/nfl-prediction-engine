"""Exercise the frozen QB attribution, shrinkage and cutoff rules on synthetic rows."""

from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine.p01 import CoverageError
from nfl_prediction_engine.qb_comparison import (
    match_attempts,
    passing_rates,
    team_passing_rates,
    validate_history,
)

PASSER = "00-0039999"
BACKUP = "00-0039998"


def test_pass_rates_pool_one_franchise_and_shrink_the_lead_passers_deviations():
    # The array represents the approved attempts at this franchise only.
    lead = [(PASSER, 1, 0)] * 30
    backup = [(BACKUP, 0, 1)] * 10
    rates, deltas, team_total, qb_total, fallback = passing_rates(
        lead[:15] + backup, lead + backup
    )
    assert rates == (0.75, 0.25)
    assert deltas == pytest.approx((0.09375, -0.09375))
    assert (team_total, qb_total, fallback) == (40, 30, None)
    assert passing_rates(lead[:10] + backup, lead + backup)[1:] == (
        (0.0, 0.0),
        40,
        0,
        "no_majority",
    )
    assert passing_rates(lead[:14] + backup, lead[:29] + backup)[1:] == (
        (0.0, 0.0),
        39,
        29,
        "insufficient_exposure",
    )


def test_previous_franchise_does_not_increase_passer_exposure():
    attempts = {
        ("recent", "SEA"): [(PASSER, 1, 0)] * 25,
        ("older", "SF"): [(PASSER, 1, 0)] * 40,
        ("older", "SEA"): [(BACKUP, 0, 0)] * 30,
    }
    assert team_passing_rates(attempts, ["recent", "older"], "SEA")[1:] == (
        (0.0, 0.0),
        55,
        25,
        "insufficient_exposure",
    )


def test_play_join_fails_on_duplicate_missing_or_corrected_invalid_event():
    approved = {("g1", 1): "SEA", ("g1", 2): "SF"}
    plays = [("g1", 1, PASSER, 1, 0), ("g1", 2, BACKUP, 0, 1)]
    assert list(match_attempts(approved, plays)) == [
        ("g1", "SEA", PASSER, 1, 0),
        ("g1", "SF", BACKUP, 0, 1),
    ]
    with pytest.raises(CoverageError, match="Duplicate or invalid"):
        list(match_attempts(approved, plays + [("g1", 1, PASSER, 0, 0)]))
    with pytest.raises(CoverageError, match="Duplicate or invalid"):
        list(match_attempts(approved, [plays[0], ("g1", 2, BACKUP, 1, 1)]))
    with pytest.raises(CoverageError, match="Incomplete"):
        list(match_attempts(approved, plays[:1]))


def test_prior_season_at_week_one_survives_both_policies_but_recent_and_late_games_fail():
    cutoff = datetime(2023, 9, 10, tzinfo=UTC)
    ids = [f"g{i}" for i in range(8)]
    fixtures = {
        game: (2022, 18 - i, cutoff - timedelta(days=250 + i)) for i, game in enumerate(ids)
    }
    for lag in (0, 1):
        validate_history(ids, ids, fixtures, (2023, 1), cutoff, lag)
    with pytest.raises(CoverageError, match="ordered"):
        validate_history(ids[::-1], ids, fixtures, (2023, 1), cutoff, 0)
    fixtures[ids[0]] = (2023, 1, cutoff - timedelta(days=4))
    validate_history(ids, ids, fixtures, (2023, 2), cutoff, 0)
    with pytest.raises(CoverageError, match="Ineligible"):
        validate_history(ids, ids, fixtures, (2023, 2), cutoff, 1)
    fixtures[ids[0]] = (2022, 18, cutoff)
    with pytest.raises(CoverageError, match="Ineligible"):
        validate_history(ids, ids, fixtures, (2023, 1), cutoff, 0)

"""Verify the registered EPA numerical rules using synthetic states and plays."""

from types import SimpleNamespace

import pytest

from nfl_prediction_engine.epa_features import (
    cell_ids,
    expected_points,
    play_pool,
    state_totals,
)
from nfl_prediction_engine.p01 import CoverageError


def test_ep_uses_clock_parent_and_global_fallback():
    first = (0, 0, 0, 0)
    same_parent = (0, 0, 0, 1)
    other = (1, 0, 0, 0)
    empty = (2, 0, 0, 0)
    ep = expected_points(state_totals([(first, 7)] * 50 + [(other, -3)] * 50))
    assert ep[cell_ids([first, same_parent, other, empty])] == pytest.approx(
        [5.75, 4.5, -1.75, 2.0]
    )


def test_play_rates_pool_counts_and_orient_next_state_and_terminal_score():
    start, end = (0, 0, 0, 0), (1, 0, 0, 0)
    ep = expected_points(state_totals([(start, 2)] * 100 + [(end, 2)] * 100))
    events = {
        "g1": SimpleNamespace(
            plays=[("A", "pass", start, end, 1), ("A", "run", start, end, -1)],
            series={"A": (2, 1), "B": (2, 0)},
        ),
        "g2": SimpleNamespace(
            plays=[("A", "run", start, None, 7), ("A", "pass", start, None, -2)],
            series={"A": (1, 1), "B": (1, 1)},
        ),
    }
    defense = play_pool(events, ["g1", "g2"], "B", "defense").features(ep)
    offense = play_pool(events, ["g1", "g2"], "A", "offense").features(ep)
    assert (
        defense
        == offense
        == pytest.approx(
            {
                "overall_epa": -0.75,
                "passing_epa": -2,
                "rushing_epa": 0.5,
                "positive_epa_success": 0.25,
                "series_success": 2 / 3,
            }
        )
    )
    with pytest.raises(CoverageError, match="Missing EPA plays"):
        play_pool(events, ["g1"], "A", "defense")

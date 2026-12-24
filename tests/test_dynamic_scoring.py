import numpy as np
import pytest

from nfl_prediction_engine.dynamic_scoring import expected_points, scoring_design
from nfl_prediction_engine.p01 import CoverageError


def test_game_rows_orient_offense_defense_and_neutral_site():
    rows = scoring_design([("A", "B", "Neutral"), ("B", "A", "Home")], ["A", "B"])
    np.testing.assert_array_equal(
        rows,
        [
            [1, 0, 1, 0, 0, 1],
            [1, 0, 0, 1, 1, 0],
            [1, 0.5, 0, 1, 1, 0],
            [1, -0.5, 1, 0, 0, 1],
        ],
    )


def test_ratings_reject_history_at_cutoff_and_default_unseen_teams_to_league_effect():
    history = [("A", "B", "Home"), ("B", "A", "Home")]
    scores = [(32, 12), (14, 30)]
    targets = [("A", "B", "Neutral"), ("C", "D", "Neutral")]
    with pytest.raises(CoverageError, match="strictly earlier"):
        expected_points(history, scores, [7, 0], targets, 120)
    known, unseen = expected_points(history, scores, [7, 14], targets, 120)
    assert known[0] > unseen[0] == unseen[1] > known[1]

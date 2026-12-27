"""Check signed overlap and undefined correlations with constant columns."""

import pytest

from nfl_prediction_engine.p01 import CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_redundancy import column_overlap


def test_column_overlap_preserves_sign_and_flags_constants():
    rows = [
        FeatureRow(
            FeatureKey("test", "primary", str(i), "2017-09-06T20:00:00Z"),
            {"x": i, "copy": i, "reverse": -2 * i, "constant": 0},
            (),
        )
        for i in range(4)
    ]
    distinct, pairs = column_overlap(rows)
    assert distinct == {"constant": 1, "copy": 4, "reverse": 4, "x": 4}
    assert pairs["copy", "x"] == pytest.approx(1)
    assert pairs["reverse", "x"] == pytest.approx(-1)
    assert all(r is None for pair, r in pairs.items() if "constant" in pair)


def test_column_overlap_rejects_incomplete_rows():
    key = FeatureKey("test", "primary", "g", "2017-09-06T20:00:00Z")
    with pytest.raises(CoverageError, match="columns disagree"):
        column_overlap([FeatureRow(key, {"x": 1}, ()), FeatureRow(key, {"y": 2}, ())])

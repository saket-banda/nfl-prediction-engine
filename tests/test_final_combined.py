"""Exercise the registered pair family and fail-closed series control."""

from types import SimpleNamespace

import pytest

from nfl_prediction_engine.final_combined import PANEL, nomination, series_rates
from nfl_prediction_engine.p01 import CoverageError


def test_qualifying_combination_must_clear_every_registered_contrast():
    report = {
        "screens": {name: {"advance": False} for name in PANEL.feature_tests},
        "policies": {
            "primary": {
                "development": {"arms": {arm: {"log_loss": 0.63} for arm in PANEL.arms}}
            }
        },
    }
    assert len(PANEL.feature_tests) == 18
    assert len(PANEL.arms) == 12
    assert nomination(report)["nominee"] == "logistic_B"
    for name, result in report["screens"].items():
        if name.startswith("logistic_D_S_M_vs_") and name != "logistic_D_S_M_vs_D_S":
            result["advance"] = True
    assert nomination(report)["nominee"] == "logistic_B"
    report["screens"]["logistic_D_S_M_vs_D_S"]["advance"] = True
    assert nomination(report)["nominee"] == "logistic_D_S_M"


def test_series_rates_pool_weighted_denominators_and_exclude_unverified_events():
    records = {
        "a": SimpleNamespace(series_issues={}, series={"A": (2, 1), "B": (1, 1)}),
        "b": SimpleNamespace(series_issues={}, series={"A": (3, 3), "C": (1, 0)}),
    }
    assert series_rates(records, ["a", "b"], "A") == pytest.approx((0.8, 0.5))
    records["b"].series_issues["unresolved"] = 1
    with pytest.raises(CoverageError, match="Unverified focal series"):
        series_rates(records, ["a", "b"], "A")

"""Verify the fitted probabilities against simple logistic cases."""

from math import log

import pytest

from nfl_prediction_engine.p01_logistic import fit_logistic


@pytest.mark.parametrize("c", (0.01, 0.1, 1.0))
def test_symmetric_l2_fits_satisfy_the_logistic_optimality_condition(c):
    predict = fit_logistic(((-1.0,), (1.0,)), (0, 1), c)
    positive = predict((1.0,))
    assert positive > 0.5
    assert predict((0.0,)) == pytest.approx(0.5)
    assert predict((-1.0,)) == pytest.approx(1 - positive)
    coefficient = log(positive / (1 - positive))
    assert coefficient / c == pytest.approx(2 * (1 - positive), abs=1e-7)


def test_intercept_only_fit_preserves_class_prevalence():
    predict = fit_logistic(((0.0,), (0.0,), (0.0,)), (0, 1, 1), 0.01)
    assert predict((0.0,)) == pytest.approx(2 / 3)

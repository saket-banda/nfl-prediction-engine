"""The approved P01 binary L2 logistic learner."""

from collections.abc import Callable
from warnings import catch_warnings, simplefilter

from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

from .p01_selection import PENALTIES, Vector

SETTINGS = {
    "solver": "lbfgs",
    "l1_ratio": 0.0,
    "fit_intercept": True,
    "max_iter": 1000,
    "tol": 1e-9,
}


def fit_estimator(
    rows: tuple[Vector, ...], labels: tuple[int, ...], c: float
) -> LogisticRegression:
    """Fit the approved learner on already transformed training rows."""
    if c not in PENALTIES:
        raise ValueError("L2 strength must be on the approved P01 grid.")
    if set(labels) != {0, 1}:
        raise ValueError("Logistic regression requires both P01 label classes.")
    model = LogisticRegression(C=c, **SETTINGS)
    with catch_warnings():
        simplefilter("error", ConvergenceWarning)
        try:
            model.fit(rows, labels)
        except ConvergenceWarning as error:
            raise RuntimeError(f"P01 logistic fit did not converge at C={c}.") from error
    return model


def fit_logistic(
    rows: tuple[Vector, ...], labels: tuple[int, ...], c: float
) -> Callable[[Vector], float]:
    """Return P(designated home win) for rows transformed by the current fit."""
    model = fit_estimator(rows, labels, c)
    home_win = list(model.classes_).index(1)

    def probability(row: Vector) -> float:
        return float(model.predict_proba([row])[0, home_win])

    return probability

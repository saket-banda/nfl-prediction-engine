"""P01 annual selection and weekly fitting on the audited Option C calendar."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from functools import cache, partial
from math import isfinite, log, log1p
from statistics import mean, pstdev
from typing import TYPE_CHECKING

from .audit_inputs import YEARS
from .p01 import (
    FAMILIES,
    OUTER_START,
    ROLES,
    CandidateInputs,
    CoverageError,
    FeatureKey,
    FeatureRow,
)
from .timing import POLICIES

if TYPE_CHECKING:
    from .p01_run import P01Run

# Inverse L2 strengths (C). The smallest value is the strongest regularization.
PENALTIES = (0.01, 0.1, 1.0)
SIDES = ("home", "away")
NEUTRAL = "neutral_site"
BASE = (
    *(f"{side}_point_margin" for side in SIDES),
    *(f"{side}_{family}_{role}_yp" for side in SIDES for family in FAMILIES for role in ROLES),
    NEUTRAL,
)
PRODUCTS = tuple(
    (f"{side}_{family}_offense_yp", f"{opponent}_{family}_defense_yp")
    for family in FAMILIES
    for side, opponent in (SIDES, SIDES[::-1])
)

Vector = tuple[float, ...]
Learner = Callable[[tuple[Vector, ...], tuple[int, ...], float], Callable[[Vector], float]]
Predictions = tuple[tuple[FeatureKey, float], ...]


@dataclass(frozen=True)
class Groups:
    family: str | None = None
    first_down: bool = False
    matchup: bool = False

    @property
    def columns(self) -> tuple[str, ...]:
        if self.family is None and not self.first_down:
            return BASE
        if self.family not in FAMILIES:
            raise ValueError("A first-down group needs an approved play family and its parent.")
        return BASE + tuple(
            f"{side}_{self.family}_{role}_{subgroup}_delta"
            for subgroup in (("early", "first") if self.first_down else ("early",))
            for side in SIDES
            for role in ROLES
        )


@dataclass(frozen=True)
class Trial:
    groups: Groups
    penalty: float
    pooled_loss: float
    season_losses: tuple[float, ...]


@dataclass(frozen=True)
class AnnualSelection:
    snapshot: str
    policy: str
    season: int
    cutoff_utc: str
    arms: tuple[tuple[str, Trial], ...]
    trials: tuple[Trial, ...]


def _value(row: FeatureRow, name: str) -> float:
    value = row.values.get(name)
    if value is None or not isfinite(value) or (name == NEUTRAL and value not in (0, 1)):
        raise CoverageError(f"Missing or invalid {name} for {row.key}.")
    return value


def fit_scaling(training: tuple[FeatureRow, ...], columns: tuple[str, ...]) -> dict:
    scaling = {}
    for name in columns:
        if name != NEUTRAL:
            values = [_value(row, name) for row in training]
            scaling[name] = mean(values), pstdev(values)

    return scaling


def transform(row: FeatureRow, groups: Groups, scaling: Mapping) -> Vector:
    values = {}
    for name in groups.columns:
        value = _value(row, name)
        if name != NEUTRAL:
            center, spread = scaling[name]
            value = (value - center) / spread if spread else 0.0
        values[name] = value
    products = (values[a] * values[b] for a, b in PRODUCTS) if groups.matchup else ()
    return (*values.values(), *products)


def _design(training: tuple[FeatureRow, ...], groups: Groups) -> Callable[[FeatureRow], Vector]:
    return partial(transform, groups=groups, scaling=fit_scaling(training, groups.columns))


def _log_loss(probability: float, label: int) -> float:
    clipped = min(max(probability, 1e-15), 1 - 1e-15)
    return -log(clipped) if label else -log1p(-clipped)


def _improves(challenger: Trial, parent: Trial) -> bool:
    return (
        challenger.pooled_loss < parent.pooled_loss
        and sum(
            a < b for a, b in zip(challenger.season_losses, parent.season_losses, strict=True)
        )
        >= 2
    )


class P01Study:
    """Use the audited Option C views and immutable own-week feature keys."""

    def __init__(
        self,
        candidate: CandidateInputs,
        features: Mapping[FeatureKey, FeatureRow],
        policy: str,
        fit: Learner,
        *,
        records: P01Run | None = None,
    ):
        if policy not in POLICIES:
            raise ValueError("Unknown P01 timing policy.")
        self.candidate = candidate
        self.features = features
        self.policy = policy
        self.fit = fit
        self.records = records

    def _slate(self, season: int, week: int) -> tuple[FeatureRow, ...]:
        if season not in YEARS or season < OUTER_START - 3:
            raise ValueError("Week outside the P01 inner and outer calendar.")
        rows = []
        for game, cutoff in self.candidate.inputs.execute(
            """SELECT game_id, cutoff_utc FROM timing_targets
               WHERE policy=? AND season=? AND week=? ORDER BY game_id""",
            (self.policy, season, week),
        ):
            key = FeatureKey(self.candidate.version, self.policy, game, cutoff)
            row = self.features.get(key)
            if row is None or row.key != key:
                raise CoverageError(f"Missing target features for {key}.")
            rows.append(row)
        if not rows or len({row.key.game_id for row in rows}) != len(rows):
            raise CoverageError(f"Empty or duplicate target slate for {season} W{week}.")
        if len({row.key.cutoff_utc for row in rows}) != 1:
            raise CoverageError(f"Require one cutoff for {season} W{week}.")
        return tuple(rows)

    def _training(self, season: int, week: int):
        joined = tuple(self.candidate.training_rows(self.policy, season, week, self.features))
        if not joined or {label for _, label in joined} != {0, 1}:
            raise CoverageError(f"Need both binary label classes for {season} W{week}.")
        return tuple(zip(*joined, strict=True))

    def fold(self, season: int, week: int):
        targets = self._slate(season, week)
        training, labels = self._training(season, week)
        if {row.key.game_id for row in targets}.intersection(
            row.key.game_id for row in training
        ):
            raise CoverageError(f"Target labels entered fitting for {season} W{week}.")
        if self.records is not None:
            self.records._fold(self.policy, season, week, targets, training)
        return targets, training, labels

    def predict_fold(self, targets, training, labels, groups, penalty) -> Predictions:
        transform = _design(training, groups)
        try:
            predict = self.fit(tuple(map(transform, training)), labels, penalty)
        except RuntimeError as error:
            raise CoverageError(f"Fit failed at {targets[0].key}: {error}") from error
        predictions = tuple((row.key, predict(transform(row))) for row in targets)
        if any(not 0 <= value <= 1 for _, value in predictions):
            raise CoverageError("Learner returned an invalid probability.")
        return predictions

    def select(self, season: int, *, baseline_only: bool = False) -> AnnualSelection:
        if season not in YEARS or season < OUTER_START:
            raise ValueError("Season outside the approved P01 outer calendar.")
        cutoff = self._slate(season, 1)[0].key.cutoff_utc
        inner = tuple(range(season - 3, season))
        weeks = {year: [] for year in inner}
        for year, week, inner_cutoff, latest_kickoff in self.candidate.inputs.execute(
            """SELECT season, week, cutoff_utc, MAX(kickoff_utc) FROM timing_targets
               WHERE policy=? AND season BETWEEN ? AND ?
               GROUP BY season, week, cutoff_utc ORDER BY season, week""",
            (self.policy, inner[0], inner[-1]),
        ):
            if max(inner_cutoff, latest_kickoff) >= cutoff:
                raise CoverageError("Inner targets must precede the annual selection cutoff.")
            weeks[year].append(week)
        if not all(weeks.values()):
            raise CoverageError("Need all three preceding inner seasons.")

        trials = []
        fold = cache(self.fold)

        def tune(groups: Groups) -> Trial:
            candidates = []
            for penalty in PENALTIES:
                predictions = {
                    year: tuple(
                        prediction
                        for week in weeks[year]
                        for prediction in self.predict_fold(
                            *fold(year, week),
                            groups,
                            penalty,
                        )
                    )
                    for year in inner
                }
                if self.records is not None:
                    self.records._inner_predictions(
                        self.policy, season, groups, penalty, predictions
                    )
                by_year = []
                for season_predictions in predictions.values():
                    losses = []
                    for key, probability in season_predictions:
                        home, away = self.candidate.score(key.game_id)
                        losses.append(_log_loss(probability, int(home > away)))
                    by_year.append(losses)
                trial = Trial(
                    groups,
                    penalty,
                    mean(value for losses in by_year for value in losses),
                    tuple(map(mean, by_year)),
                )
                candidates.append(trial)
            trials.extend(candidates)
            return min(candidates, key=lambda trial: (trial.pooled_loss, trial.penalty))

        baseline = tune(Groups())
        if baseline_only:
            return AnnualSelection(
                self.candidate.version,
                self.policy,
                season,
                cutoff,
                (("B", baseline),),
                tuple(trials),
            )
        parents = [tune(Groups(family)) for family in FAMILIES]
        eligible = sorted(
            (trial for trial in parents if _improves(trial, baseline)),
            key=lambda trial: trial.pooled_loss,
        )
        hierarchy = baseline
        if eligible and (
            len(eligible) == 1 or eligible[0].pooled_loss < eligible[1].pooled_loss
        ):
            hierarchy = eligible[0]
            child = tune(replace(hierarchy.groups, first_down=True))
            if _improves(child, hierarchy):
                hierarchy = child
        matchup = tune(Groups(matchup=True))
        combined = (
            matchup if hierarchy == baseline else tune(replace(hierarchy.groups, matchup=True))
        )
        return AnnualSelection(
            self.candidate.version,
            self.policy,
            season,
            cutoff,
            (("B", baseline), ("H", hierarchy), ("M", matchup), ("HM", combined)),
            tuple(trials),
        )

    def forecast(self, selection: AnnualSelection, week: int) -> dict[str, Predictions]:
        """Refit a frozen annual selection and predict the common weekly slate."""
        if (selection.snapshot, selection.policy) != (self.candidate.version, self.policy):
            raise ValueError(
                "Annual selection belongs to a different snapshot or timing policy."
            )
        if selection.season not in YEARS or selection.season < OUTER_START:
            raise ValueError("Annual selection is outside the approved outer calendar.")
        if self._slate(selection.season, 1)[0].key.cutoff_utc != selection.cutoff_utc:
            raise CoverageError("Annual selection must be frozen at the season opener cutoff.")
        targets, training, labels = self.fold(selection.season, week)
        forecasts = {
            arm: self.predict_fold(targets, training, labels, trial.groups, trial.penalty)
            for arm, trial in selection.arms
        }
        forecasts["reference"] = tuple((row.key, mean(labels)) for row in targets)
        return forecasts

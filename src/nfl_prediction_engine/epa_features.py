"""Fixed empirical-Bayes EP states and pooled EPA features for the approved study."""

from dataclasses import dataclass

import numpy as np

from .epa_events import FAMILY_INDEX
from .p01 import CoverageError

SHAPE = (4, 4, 10, 4)
CELLS = int(np.prod(SHAPE))
PRIOR_COUNT = 50
GROUPS = ("overall_epa", "passing_epa", "rushing_epa", "positive_epa_success", "series_success")
SIDES = ("home", "away")
ROLES = ("offense", "defense")
COLUMNS = {
    group: tuple(f"{side}_{role}_{group}" for side in SIDES for role in ROLES)
    for group in GROUPS
}


def cell_ids(cells):
    return np.ravel_multi_index(np.asarray(cells).T, SHAPE)


def state_totals(observations):
    cells, points = zip(*observations, strict=True)
    indices = cell_ids(cells)
    return (
        np.stack(
            (
                np.bincount(indices, minlength=CELLS),
                np.bincount(indices, weights=points, minlength=CELLS),
            )
        )
        .astype(np.int64)
        .reshape(2, *SHAPE)
    )


def expected_points(totals):
    counts, points = totals
    if counts.sum() == 0 or np.any(counts < 0):
        raise CoverageError("Missing or invalid EP fitting states.")
    overall = points.sum() / counts.sum()
    parent = (points.sum(axis=-1) + PRIOR_COUNT * overall) / (counts.sum(axis=-1) + PRIOR_COUNT)
    return ((points + PRIOR_COUNT * parent[..., None]) / (counts + PRIOR_COUNT)).ravel()


@dataclass(frozen=True)
class PlayPool:
    family: np.ndarray
    before: np.ndarray
    after: np.ndarray
    terminal: np.ndarray
    direction: np.ndarray
    series_count: int
    series_success: int

    def features(self, ep):
        after = np.where(self.terminal, self.direction, self.direction * ep[self.after])
        epa = after - ep[self.before]
        family_sums = np.bincount(self.family, weights=epa, minlength=2)
        family_counts = np.bincount(self.family, minlength=2)
        return dict(
            zip(
                GROUPS,
                (
                    epa.mean(),
                    *(family_sums / family_counts),
                    np.count_nonzero(epa > 0) / len(epa),
                    self.series_success / self.series_count,
                ),
                strict=True,
            )
        )


def play_pool(events, history, team, role):
    plays = [
        play
        for game in history
        for play in events[game].plays
        if (play[0] == team) == (role == "offense")
    ]
    if not plays:
        raise CoverageError(f"Missing EPA plays for {team} {role}.")
    _, family, before, after, change = zip(*plays, strict=True)
    family = np.array([FAMILY_INDEX[item] for item in family])
    if set(family) != {0, 1}:
        raise CoverageError(f"Missing pass or rush denominators for {team} {role}.")
    series = [
        (count, success)
        for game in history
        for offense, (count, success) in events[game].series.items()
        if (team == offense) == (role == "offense")
    ]
    count, success = map(sum, zip(*series, strict=True))
    if not count or not 0 <= success <= count:
        raise CoverageError(f"Invalid series denominator for {team} {role}.")
    return PlayPool(
        family,
        cell_ids(before),
        cell_ids([nxt if nxt is not None else (0, 0, 0, 0) for nxt in after]),
        np.array([nxt is None for nxt in after]),
        np.array(change),
        count,
        success,
    )

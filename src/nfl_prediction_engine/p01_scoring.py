"""Verify complete paired P01 predictions before opening outer evaluation labels."""

import json
import sqlite3
from collections.abc import Callable
from math import isfinite
from random import Random
from statistics import mean, quantiles

from .fold_audit import key_hash
from .p01 import RECENT_START, CoverageError
from .p01_selection import _log_loss
from .timing import POLICIES

ARMS = ("B", "H", "M", "HM", "reference")
CONTRASTS = (("HM", "B"), ("H", "B"), ("M", "B"), ("HM", "H"), ("HM", "M"))
BOOTSTRAP_SEED = 42
RESAMPLES = 10_000
BLOCK_LENGTHS = (3, 2, 4)
Week = tuple[int, int]
Calendar = dict[Week, dict[str, str]]
Forecasts = dict[str, dict[Week, dict[str, dict[str, float]]]]


def verified_predictions(db: sqlite3.Connection, run_id: str, calendar: Calendar) -> Forecasts:
    """Check persisted forecasts against the same independent calendar for every arm."""
    if not calendar:
        raise CoverageError("The P01 scoring calendar is empty.")
    forecasts: Forecasts = {policy: {} for policy in POLICIES}
    for policy, season, week, payload in db.execute(
        """SELECT policy,season,week,payload_json FROM p01_records
           WHERE run_id=? AND kind='outer_predictions' ORDER BY season,week""",
        (run_id,),
    ):
        slate = (season, week)
        if policy not in POLICIES or slate not in calendar or slate in forecasts[policy]:
            raise CoverageError(f"Unexpected or repeated prediction slate: {policy} {slate}.")
        arms = json.loads(payload)
        if set(arms) != set(ARMS):
            raise CoverageError(f"Incorrect prediction arms: {policy} {slate}.")
        forecasts[policy][slate] = {}
        for arm, rows in arms.items():
            keys = {row["game_id"]: row["cutoff_utc"] for row in rows}
            if len(rows) != len(keys) or keys != calendar[slate]:
                raise CoverageError(f"Target keys differ: {policy} {slate} {arm}.")
            probabilities = {row["game_id"]: row["home_win_probability"] for row in rows}
            if any(not isfinite(p) or not 0 <= p <= 1 for p in probabilities.values()):
                raise CoverageError(f"Invalid probability: {policy} {slate} {arm}.")
            forecasts[policy][slate][arm] = probabilities
    if any(weeks.keys() != calendar.keys() for weeks in forecasts.values()):
        raise CoverageError("A policy is missing one or more scored weeks.")
    return forecasts


def target_manifest(calendar: Calendar) -> dict:
    counts = {"development": 0, "recent": 0}
    weeks = []
    for (season, week), games in sorted(calendar.items()):
        counts["development"] += len(games)
        if season >= RECENT_START:
            counts["recent"] += len(games)
        weeks.append(
            dict(
                season=season,
                week=week,
                games=len(games),
                cutoff_utc=next(iter(games.values())),
                game_keys_sha256=key_hash(frozenset(games)),
            )
        )
    return {
        "policies": list(POLICIES),
        "arms": list(ARMS),
        "target_counts": counts,
        "weeks": weeks,
    }


def probability_summary(rows: list[tuple[float, int]]) -> dict:
    bands = [[] for _ in range(5)]
    for probability, label in rows:
        bands[min(int(probability * 5), 4)].append((probability, label))
    return {
        "games": len(rows),
        "log_loss": mean(_log_loss(probability, label) for probability, label in rows),
        "brier": mean((probability - label) ** 2 for probability, label in rows),
        "calibration": [
            {
                "lower": index / 5,
                "upper": (index + 1) / 5,
                "count": len(band),
                "mean_probability": mean(p for p, _ in band) if band else None,
                "observed_rate": mean(label for _, label in band) if band else None,
            }
            for index, band in enumerate(bands)
        ],
    }


def block_intervals(
    weekly: dict[int, list[tuple[int, float]]],
    draws: int,
    blocks: tuple[int, ...] = BLOCK_LENGTHS,
) -> dict:
    """Resample circular blocks within each season, retaining all games per week."""
    intervals = {}
    for block in blocks:
        rng = Random(BOOTSTRAP_SEED)
        estimates = []
        for _ in range(draws):
            games = 0
            total = 0.0
            for weeks in weekly.values():
                size = len(weeks)
                for offset in range(0, size, block):
                    start = rng.randrange(size)
                    for step in range(min(block, size - offset)):
                        count, subtotal = weeks[(start + step) % size]
                        games += count
                        total += subtotal
            estimates.append(total / games)
        cutoffs = quantiles(estimates, n=40, method="inclusive")
        intervals[str(block)] = [cutoffs[0], cutoffs[-1]]
    return intervals


def summarize(
    forecasts: Forecasts,
    calendar: Calendar,
    score: Callable[[str], tuple[int, int]],
    *,
    draws: int = RESAMPLES,
) -> dict:
    """Score previously verified forecasts with the revised A06 result file."""
    labels = {}
    for games in calendar.values():
        for game in games:
            home, away = score(game)
            labels[game] = int(home > away)
    slices = {
        str(year): [w for w in calendar if w[0] == year]
        for year in sorted({s for s, _ in calendar})
    }
    slices["development"] = sorted(calendar)
    slices["recent"] = sorted(w for w in calendar if w[0] >= RECENT_START)
    report = {}
    for policy, by_week in forecasts.items():
        summaries = {}
        for name, slates in slices.items():
            if not slates:
                continue
            rows = {
                arm: [
                    (by_week[w][arm][game], labels[game])
                    for w in slates
                    for game in calendar[w]
                ]
                for arm in ARMS
            }
            summaries[name] = {
                "arms": {arm: probability_summary(data) for arm, data in rows.items()},
                "contrasts": {},
            }
            for challenger, baseline in CONTRASTS:
                weekly: dict[int, list[tuple[int, float]]] = {}
                for w in slates:
                    subtotal = sum(
                        _log_loss(by_week[w][challenger][game], labels[game])
                        - _log_loss(by_week[w][baseline][game], labels[game])
                        for game in calendar[w]
                    )
                    weekly.setdefault(w[0], []).append((len(calendar[w]), subtotal))
                counts = [pair for weeks in weekly.values() for pair in weeks]
                contrast = {"mean": sum(loss for _, loss in counts) / sum(n for n, _ in counts)}
                if (challenger, baseline) == CONTRASTS[0] and name in ("development", "recent"):
                    contrast["interval_95_by_block_weeks"] = block_intervals(weekly, draws)
                summaries[name]["contrasts"][f"{challenger}_minus_{baseline}"] = contrast
        report[policy] = summaries
    return {
        "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": draws, "block_weeks": BLOCK_LENGTHS},
        "policies": report,
    }

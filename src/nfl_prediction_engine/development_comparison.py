"""Shared A06 checks and scoring for challengers against frozen Model B."""

import json
from collections import defaultdict
from contextlib import closing
from math import isfinite
from pathlib import Path

from .baseline import POLICY, write_record
from .p01 import A06, RECENT_START, CoverageError
from .p01_scoring import (
    BOOTSTRAP_SEED,
    RESAMPLES,
    Calendar,
    block_intervals,
    probability_summary,
    verified_predictions,
)
from .p01_selection import _log_loss
from .retrospective import fingerprint, readonly

MIN_GAIN = 0.005
BLOCK_WEEKS = 3
BASELINE = Path("artifacts/baseline/b-a06-rehearsal-01")
P01_RUN = "p01-a06-development-01"
P01 = Path("artifacts/p01") / P01_RUN


def _read(path: Path) -> dict:
    return json.loads(path.read_text())


def check_probabilities(rows: dict[str, float], targets: dict[str, str]) -> None:
    if rows.keys() != targets.keys() or any(
        not isfinite(p) or not 0 <= p <= 1 for p in rows.values()
    ):
        raise CoverageError(
            "Forecast probabilities or target keys differ from the pinned slate."
        )


def frozen_controls(
    calendar: Calendar, *, include_reference: bool = True, policy: str = POLICY
) -> tuple[dict, dict]:
    """Use the named completed runs and verify their matched revised A06 forecasts."""
    sources = [(P01, "provenance.json")]
    if policy == POLICY:
        sources.append((BASELINE, "results.json"))
    for folder, provenance in sources:
        if (
            _read(folder / "status.json")["status"] != "finished"
            or _read(folder / provenance)["snapshot"] != A06
        ):
            raise CoverageError(f"Expected a finished A06 comparator at {folder}.")
    ledger = P01 / "predictions.sqlite3"
    with closing(readonly(ledger)) as db:
        prior = verified_predictions(db, P01_RUN, calendar)[policy]
    controls = {}
    fingerprints = {"P01_ledger": fingerprint(ledger), "B_forecasts": {}}
    for (year, week), targets in calendar.items():
        if policy != POLICY:
            controls[year, week] = {
                arm: prior[year, week][arm]
                for arm in (("B", "reference") if include_reference else ("B",))
            }
            continue
        name = f"{year}-W{week:02}"
        path = BASELINE / name / "predictions.json"
        forecast = _read(path)
        rows = forecast["predictions"]
        probabilities = {row["game_id"]: row["home_win_probability"] for row in rows}
        if (
            (forecast["snapshot"], forecast["policy"], forecast["study"], forecast["evidence"])
            != (A06, POLICY, "retrospective", "revised_only")
            or (forecast["season"], forecast["week"]) != (year, week)
            or len(rows) != len(targets)
            or {game: forecast["cutoff_utc"] for game in probabilities} != targets
        ):
            raise CoverageError(f"Frozen B forecast identity differs for {name}.")
        check_probabilities(probabilities, targets)
        if any(
            abs(p - prior[year, week]["B"][game]) > 1e-12 for game, p in probabilities.items()
        ):
            raise CoverageError(f"Frozen B probabilities differ from P01 for {name}.")
        controls[year, week] = {"B": probabilities}
        if include_reference:
            controls[year, week]["reference"] = prior[year, week]["reference"]
        fingerprints["B_forecasts"][name] = fingerprint(path)
    return controls, fingerprints


def _metrics(probabilities, scores) -> dict:
    observations = [
        (p, int(home > away)) for p, (home, away) in zip(probabilities, scores, strict=True)
    ]
    decided = [
        (p >= 0.5, home > away)
        for p, (home, away) in zip(probabilities, scores, strict=True)
        if home != away
    ]
    correct = sum(pick == winner for pick, winner in decided)
    return probability_summary(observations) | {
        "correct_winner_picks": correct,
        "decided_games": len(decided),
        "tied_games": len(scores) - len(decided),
        "winner_accuracy": correct / len(decided) if decided else None,
    }


def evaluate_comparison(
    folder: Path,
    calendar: Calendar,
    score,
    *,
    challenger: str,
    include_reference: bool = False,
    policy: str = POLICY,
) -> dict:
    """Check persisted complete forecasts before any evaluation-result lookup."""
    arms = (challenger, "B", "reference") if include_reference else (challenger, "B")
    contrast = f"{challenger}_minus_B"
    forecasts = {}
    for (year, week), targets in calendar.items():
        row = _read(folder / "outer_predictions" / f"{year}-W{week:02}.json")
        if (
            (row["season"], row["week"]) != (year, week)
            or row["cutoff_utc"] != next(iter(targets.values()))
            or set(row["arms"]) != set(arms)
        ):
            raise CoverageError(f"Persisted outer slate differs for {year} W{week}.")
        for probabilities in row["arms"].values():
            check_probabilities(probabilities, targets)
        forecasts[year, week] = row["arms"]
    write_record(
        folder / "target_verification.json",
        {
            "weeks": len(calendar),
            "games": sum(map(len, calendar.values())),
            "arms": list(arms),
            "snapshot": A06,
            "policy": policy,
        },
    )
    scores = {game: score(game) for targets in calendar.values() for game in targets}
    slices = defaultdict(list)
    for slate in sorted(calendar):
        slices["development"].append(slate)
        slices[str(slate[0])].append(slate)
        if slate[0] >= RECENT_START:
            slices["recent"].append(slate)
    reports = {}
    for period, slates in slices.items():
        report = reports[period] = {
            "arms": {
                arm: _metrics(
                    [
                        forecasts[slate][arm][game]
                        for slate in slates
                        for game in calendar[slate]
                    ],
                    [scores[game] for slate in slates for game in calendar[slate]],
                )
                for arm in arms
            }
        }
        weekly = defaultdict(list)
        for slate in slates:
            outcomes = {
                game: int(scores[game][0] > scores[game][1]) for game in calendar[slate]
            }
            total = sum(
                _log_loss(forecasts[slate][challenger][game], label)
                - _log_loss(forecasts[slate]["B"][game], label)
                for game, label in outcomes.items()
            )
            weekly[slate[0]].append((len(outcomes), total))
        weeks = [week for season in weekly.values() for week in season]
        report[contrast] = sum(total for _, total in weeks) / sum(n for n, _ in weeks)
        if include_reference:
            report[f"{challenger}_minus_reference"] = (
                report["arms"][challenger]["log_loss"] - report["arms"]["reference"]["log_loss"]
            )
        if period == "development":
            interval = block_intervals(weekly, RESAMPLES, (BLOCK_WEEKS,))[str(BLOCK_WEEKS)]
            report[f"{contrast}_interval_95"] = interval
            report["advance"] = report[contrast] <= -MIN_GAIN and interval[1] < 0
    return {
        "study": f"{challenger} retrospective",
        "snapshot": A06,
        "policy": policy,
        "evidence": "revised_only",
        "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": RESAMPLES, "block_weeks": BLOCK_WEEKS},
        "minimum_gain": MIN_GAIN,
        "periods": reports,
    }

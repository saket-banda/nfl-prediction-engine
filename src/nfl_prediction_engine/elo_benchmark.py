"""Run the approved Elo comparison against frozen Model B and P01 reference forecasts."""

import argparse
import json
import re
import sqlite3
import subprocess
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from functools import cache, partial
from importlib.metadata import version
from math import isfinite
from pathlib import Path
from platform import python_version
from statistics import mean

from .baseline import POLICY, write_record
from .elo import (
    BASE_RATING,
    HOME_ADVANTAGE,
    K_GRID,
    OFFSEASON_RETENTION,
    Fixture,
    rebuild_ratings,
)
from .fold_audit import key_hash
from .p01 import A06, OUTER_START, RECENT_START, CoverageError, result_score, verified_a06
from .p01_development import tracking
from .p01_scoring import (
    BOOTSTRAP_SEED,
    RESAMPLES,
    Calendar,
    Week,
    block_intervals,
    probability_summary,
    verified_predictions,
)
from .p01_selection import _log_loss
from .retrospective import fingerprint, readonly
from .timing import paired_report

APPROVAL = "5f064be2d5498fca698763e7c1c13aefed01c721"
MIN_GAIN = 0.005
BLOCK_WEEKS = 3
BASELINE = Path("artifacts/baseline/b-a06-rehearsal-01")
P01_RUN = "p01-a06-development-01"
P01 = Path("artifacts/p01") / P01_RUN
OUTPUT = Path("artifacts/elo")
ARMS = ("Elo", "B", "reference")


def _read(path: Path) -> dict:
    return json.loads(path.read_text())


def _check_keys(keys: tuple[str, ...], count: int, digest: str) -> None:
    if len(keys) != count or len(set(keys)) != count or key_hash(frozenset(keys)) != digest:
        raise CoverageError("Result keys differ from the audited eligibility set.")


class EloSlates:
    def __init__(self, inputs, results, timing: list[dict], folder: Path):
        self.inputs = inputs
        self.folder = folder
        self.score = cache(partial(result_score, results))
        self.opening = cache(self._opening)
        self.history = cache(self._history)
        self.forecast = cache(self._forecast)
        self.timing = {
            (row["season"], row["week"]): row for row in timing if row["policy"] == POLICY
        }
        self.fixtures = {
            row[0]: Fixture(*row)
            for row in inputs.execute(
                """SELECT game_id,season,week,kickoff_utc,home_franchise,away_franchise,location
                   FROM games"""
            )
        }
        self.calendar: Calendar = defaultdict(dict)
        for year, week, game, cutoff in inputs.execute(
            """SELECT season,week,game_id,cutoff_utc FROM targets
               WHERE season>=? ORDER BY season,week,game_id""",
            (OUTER_START - 3,),
        ):
            self.calendar[year, week][game] = cutoff

    def _result_keys(self, view: str, slate: Week) -> tuple[str, ...]:
        # The view is internal and supplied only by the two callers below.
        return tuple(
            game
            for (game,) in self.inputs.execute(
                f"""SELECT game_id FROM {view}
                   WHERE policy=? AND forecast_season=? AND forecast_week=? ORDER BY game_id""",
                (POLICY, *slate),
            )
        )

    def _history(self, slate: Week) -> tuple[Fixture, ...]:
        timing = self.timing[slate]
        targets = self.calendar[slate]
        cutoff = next(iter(targets.values()), None)
        if (
            cutoff is None
            or set(targets.values()) != {cutoff}
            or datetime.fromisoformat(cutoff) != datetime.fromisoformat(timing["cutoff_utc"])
        ):
            raise CoverageError(f"Target cutoff differs from the audited slate {slate}.")
        _check_keys(tuple(targets), timing["targets"], timing["target_keys_sha256"])
        keys = self._result_keys("timing_history", slate)
        _check_keys(keys, timing["history_games"], timing["history_keys_sha256"])
        games = tuple(self.fixtures[key] for key in keys)
        if any(
            (game.season, game.week) >= slate
            or game.kickoff_utc >= cutoff
            or game.game_id in targets
            for game in games
        ):
            raise CoverageError(f"Elo history includes ineligible results for {slate}.")
        write_record(
            self.folder / "histories" / f"{slate[0]}-W{slate[1]:02}.json",
            {
                "cutoff_utc": cutoff,
                "rating_games": list(keys),
                "keys_sha256": timing["history_keys_sha256"],
            },
        )
        return games

    def _opening(self, season: int) -> tuple[frozenset[str], float]:
        slate = (season, 1)
        timing = self.timing[slate]
        keys = self._result_keys("timing_result_keys", slate)
        _check_keys(keys, timing["fitting_candidates"], timing["fitting_keys_sha256"])
        expected = {game.game_id for game in self.history(slate) if game.season > 2010}
        if set(keys) != expected:
            raise CoverageError(
                f"Tie-rate keys differ from eligible post-warm-up history in {season}."
            )
        ties = sum(home == away for home, away in map(self.score, keys))
        rate = (ties + 1) / (len(keys) + 2)
        write_record(
            self.folder / "openers" / f"{season}.json",
            {
                "cutoff_utc": next(iter(self.calendar[slate].values())),
                "result_keys": list(keys),
                "ties": ties,
                "tie_rate": rate,
            },
        )
        return frozenset(keys), rate

    def _forecast(self, slate: Week, k: int) -> dict[str, float]:
        if k not in K_GRID:
            raise ValueError("K outside the approved Elo grid.")
        ratings = rebuild_ratings(self.history(slate), slate[0], self.score, k)
        _, rate = self.opening(slate[0])
        return {
            game: (1 - rate) * self.fixtures[game].decisive_home_probability(ratings)
            for game in self.calendar[slate]
        }

    def select(self, season: int) -> int:
        eligible, rate = self.opening(season)
        window = set(range(season - 3, season))
        inner = {slate: keys for slate, keys in self.calendar.items() if slate[0] in window}
        all_keys = {game for targets in inner.values() for game in targets}
        if {year for year, _ in inner} != window or not all_keys <= eligible:
            raise CoverageError(f"Incomplete or ineligible inner calendar for {season}.")
        trials = [
            {
                "k": k,
                "slates": [
                    {
                        "season": year,
                        "week": week,
                        "cutoff_utc": next(iter(targets.values())),
                        "probabilities": self.forecast((year, week), k),
                    }
                    for (year, week), targets in inner.items()
                ],
            }
            for k in K_GRID
        ]
        write_record(self.folder / "inner_predictions" / f"{season}.json", {"trials": trials})
        losses = [
            {
                "k": trial["k"],
                "log_loss": mean(
                    _log_loss(p, int(home > away))
                    for slate in trial["slates"]
                    for game, p in slate["probabilities"].items()
                    for home, away in (self.score(game),)
                ),
            }
            for trial in trials
        ]
        selected = min(losses, key=lambda trial: (trial["log_loss"], trial["k"]))
        write_record(
            self.folder / "annual_selections" / f"{season}.json",
            {"trials": losses, "selected_k": selected["k"], "tie_rate": rate},
        )
        return selected["k"]


def _check_probabilities(rows: dict[str, float], targets: dict[str, str]) -> None:
    if rows.keys() != targets.keys() or any(
        not isfinite(p) or not 0 <= p <= 1 for p in rows.values()
    ):
        raise CoverageError(
            "Forecast probabilities or target keys differ from the pinned slate."
        )


def frozen_controls(calendar: Calendar) -> tuple[dict, dict]:
    """Use the named completed runs and verify their matched revised A06 forecasts."""
    for folder, provenance in ((BASELINE, "results.json"), (P01, "provenance.json")):
        if (
            _read(folder / "status.json")["status"] != "finished"
            or _read(folder / provenance)["snapshot"] != A06
        ):
            raise CoverageError(f"Expected a finished A06 comparator at {folder}.")
    ledger = P01 / "predictions.sqlite3"
    with closing(readonly(ledger)) as db:
        prior = verified_predictions(db, P01_RUN, calendar)[POLICY]
    controls = {}
    fingerprints = {"P01_ledger": fingerprint(ledger), "B_forecasts": {}}
    for (year, week), targets in calendar.items():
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
        _check_probabilities(probabilities, targets)
        if any(
            abs(p - prior[year, week]["B"][game]) > 1e-12 for game, p in probabilities.items()
        ):
            raise CoverageError(f"Frozen B probabilities differ from P01 for {name}.")
        controls[year, week] = {"B": probabilities, "reference": prior[year, week]["reference"]}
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


def evaluate(folder: Path, calendar: Calendar, score) -> dict:
    """Check persisted complete forecasts before any evaluation-result lookup."""
    forecasts = {}
    for (year, week), targets in calendar.items():
        row = _read(folder / "outer_predictions" / f"{year}-W{week:02}.json")
        if (
            (row["season"], row["week"]) != (year, week)
            or row["cutoff_utc"] != next(iter(targets.values()))
            or set(row["arms"]) != set(ARMS)
        ):
            raise CoverageError(f"Persisted outer slate differs for {year} W{week}.")
        for probabilities in row["arms"].values():
            _check_probabilities(probabilities, targets)
        forecasts[year, week] = row["arms"]
    write_record(
        folder / "target_verification.json",
        {
            "weeks": len(calendar),
            "games": sum(map(len, calendar.values())),
            "arms": list(ARMS),
            "snapshot": A06,
            "policy": POLICY,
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
                for arm in ARMS
            }
        }
        weekly = defaultdict(list)
        for slate in slates:
            outcomes = {
                game: int(scores[game][0] > scores[game][1]) for game in calendar[slate]
            }
            total = sum(
                _log_loss(forecasts[slate]["Elo"][game], label)
                - _log_loss(forecasts[slate]["B"][game], label)
                for game, label in outcomes.items()
            )
            weekly[slate[0]].append((len(outcomes), total))
        weeks = [week for season in weekly.values() for week in season]
        report["Elo_minus_B"] = sum(total for _, total in weeks) / sum(n for n, _ in weeks)
        report["Elo_minus_reference"] = (
            report["arms"]["Elo"]["log_loss"] - report["arms"]["reference"]["log_loss"]
        )
        if period == "development":
            interval = block_intervals(weekly, RESAMPLES, (BLOCK_WEEKS,))[str(BLOCK_WEEKS)]
            report["Elo_minus_B_interval_95"] = interval
            report["advance"] = report["Elo_minus_B"] <= -MIN_GAIN and interval[1] < 0
    return {
        "study": "Elo retrospective",
        "snapshot": A06,
        "policy": POLICY,
        "evidence": "revised_only",
        "bootstrap": {"seed": BOOTSTRAP_SEED, "draws": RESAMPLES, "block_weeks": BLOCK_WEEKS},
        "minimum_gain": MIN_GAIN,
        "periods": reports,
    }


def run_benchmark(run_id: str, revision: str, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    params = {
        "K_grid": ",".join(map(str, K_GRID)),
        "initial_rating": BASE_RATING,
        "home_advantage": HOME_ADVANTAGE,
        "offseason_retention": OFFSEASON_RETENTION,
        "minimum_gain": MIN_GAIN,
    }
    started = datetime.now(UTC).isoformat()
    try:
        snapshot = verified_a06()
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
            closing(readonly(snapshot / "results.sqlite3")) as results,
            tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=("Elo",),
                policies=(POLICY,),
                study="Elo",
                model_params=params,
            ) as (client, runs),
        ):
            slates = EloSlates(inputs, results, paired_report(inputs, results, A06), folder)
            calendar = {
                slate: targets
                for slate, targets in slates.calendar.items()
                if slate[0] >= OUTER_START
            }
            if (
                len(calendar),
                sum(map(len, calendar.values())),
                sum(len(keys) for (year, _), keys in calendar.items() if year >= RECENT_START),
            ) != (122, 1839, 543):
                raise CoverageError("Unexpected A06 outer calendar.")
            controls, fingerprints = frozen_controls(calendar)
            write_record(
                folder / "provenance.json",
                {
                    "run_id": run_id,
                    "started_at_utc": started,
                    "git_revision": revision,
                    "owner_approval": APPROVAL,
                    "snapshot": A06,
                    "source_manifest": fingerprint(snapshot / "manifest.json"),
                    "comparators": {"B": BASELINE.name, "reference": P01_RUN, **fingerprints},
                    "runtime": {
                        "python": python_version(),
                        "sqlite": sqlite3.sqlite_version,
                        "polars": version("polars"),
                        "mlflow": version("mlflow"),
                    },
                    "parameters": params,
                },
            )
            for season in sorted({year for year, _ in calendar}):
                k = slates.select(season)
                print(f"Elo {season}: selected K={k}; forecasting pinned slates", flush=True)
                for (year, week), targets in calendar.items():
                    if year != season:
                        continue
                    slate = (year, week)
                    probabilities = slates.forecast(slate, k)
                    _check_probabilities(probabilities, targets)
                    write_record(
                        folder / "outer_predictions" / f"{year}-W{week:02}.json",
                        {
                            "season": year,
                            "week": week,
                            "cutoff_utc": next(iter(targets.values())),
                            "selected_k": k,
                            "arms": {"Elo": probabilities, **controls[slate]},
                        },
                    )
            report = evaluate(folder, calendar, partial(result_score, results))
            write_record(folder / "results.json", report)
            mlflow_id = runs[POLICY]["Elo"]
            development = report["periods"]["development"]
            for metric in ("winner_accuracy", "log_loss", "brier"):
                client.log_metric(mlflow_id, metric, development["arms"]["Elo"][metric])
            client.log_metric(mlflow_id, "Elo_minus_B", development["Elo_minus_B"])
            client.log_metric(mlflow_id, "advance", int(development["advance"]))
            for name in ("results.json", "target_verification.json", "provenance.json"):
                client.log_artifact(mlflow_id, str(folder / name))
    except Exception as error:
        write_record(
            folder / "status.json",
            {
                "status": "failed",
                "error": str(error),
                "ended_at_utc": datetime.now(UTC).isoformat(),
            },
        )
        raise
    write_record(
        folder / "status.json",
        {"status": "finished", "ended_at_utc": datetime.now(UTC).isoformat()},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        parser.error("Use a run ID of up to 64 letters, digits, underscores or hyphens.")
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        parser.error("Commit the approved workflow before opening A06 outcomes.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    folder = OUTPUT / args.run_id
    run_benchmark(args.run_id, revision, folder)
    print(folder / "results.json")


if __name__ == "__main__":
    main()

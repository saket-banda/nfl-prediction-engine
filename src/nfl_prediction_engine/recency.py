"""Compare recency-weighted team form with the frozen Model B A06 forecasts."""

import argparse
import json
import re
import sqlite3
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from functools import cache, partial
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from platform import python_version
from statistics import mean

from threadpoolctl import threadpool_limits

from .baseline import POLICY, write_record
from .development_comparison import (
    BASELINE,
    MIN_GAIN,
    P01,
    P01_RUN,
    check_probabilities,
    evaluate_comparison,
    frozen_controls,
)
from .fold_audit import key_hash
from .p01 import (
    A06,
    LOOKBACK,
    OUTER_START,
    RECENT_START,
    CandidateInputs,
    CoverageError,
    checked_feature_week,
    result_score,
    verified_a06,
)
from .p01_development import tracking
from .p01_logistic import SETTINGS, fit_logistic
from .p01_scoring import Calendar, Week
from .p01_selection import PENALTIES, Groups, P01Study, _log_loss
from .retrospective import fingerprint, readonly
from .timing import paired_report

APPROVAL = "2910c74d48c2ff622933a062253917b9d08a041c"
OUTPUT = Path("artifacts/recency")
HALF_LIVES = (2, 4)
ARM = "Recency"


def game_weights(half_life: int) -> tuple[float, ...]:
    if half_life not in HALF_LIVES:
        raise ValueError("Half-life outside the approved recency grid.")
    return tuple(2 ** (-rank / half_life) for rank in range(LOOKBACK))


def _history_digest(histories: dict) -> str:
    return sha256(
        json.dumps(histories, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def prepare_studies(inputs, results, folder: Path) -> tuple[dict[int, P01Study], Calendar]:
    timing = paired_report(inputs, results, A06)
    candidate = CandidateInputs(inputs, results, A06)
    weights = {h: game_weights(h) for h in HALF_LIVES}
    features = {h: {} for h in HALF_LIVES}
    calendar: Calendar = {}
    for week in timing:
        year, number = week["season"], week["week"]
        if week["policy"] != POLICY or year <= 2010:
            continue
        original = {}
        baseline, errors = checked_feature_week(candidate, week, histories=original)
        if errors:
            raise CoverageError(f"Unweighted B coverage failed: {errors[:5]}")
        baseline_digest = _history_digest(original)
        digests = {}
        for half_life, values in weights.items():
            actual = {}
            rows, errors = checked_feature_week(
                candidate, week, weights=values, histories=actual
            )
            if errors or rows.keys() != baseline.keys():
                raise CoverageError(
                    f"Recency coverage differs for {year} W{number}: {errors[:5]}"
                )
            digest = _history_digest(actual)
            if digest != baseline_digest:
                raise CoverageError(f"Ordered team histories differ for {year} W{number}.")
            features[half_life].update(rows)
            digests[str(half_life)] = digest
        write_record(
            folder / "feature_histories" / f"{year}-W{number:02}.json",
            {"B": baseline_digest, "recency": digests, "cutoff_utc": week["cutoff_utc"]},
        )
        if year >= OUTER_START - 3:
            calendar[year, number] = {key.game_id: key.cutoff_utc for key in baseline}

    studies = {
        h: P01Study(candidate, rows, POLICY, fit_logistic) for h, rows in features.items()
    }
    return studies, calendar


def frozen_b_folds() -> dict:
    with closing(readonly(P01 / "predictions.sqlite3")) as db:
        folds = {
            (season, week): json.loads(payload)
            for season, week, payload in db.execute(
                """SELECT season,week,payload_json FROM p01_records
                   WHERE run_id=? AND policy=? AND kind='fold' ORDER BY season,week""",
                (P01_RUN, POLICY),
            )
        }
    return folds


def verify_fold(fold, saved: dict, targets: dict, slate: Week) -> str:
    target_rows, training, _ = fold
    actual_targets = {row.key.game_id: row.key.cutoff_utc for row in target_rows}
    training_keys = [[row.key.game_id, row.key.cutoff_utc] for row in training]
    training_ids = frozenset(game for game, _ in training_keys)
    digest = key_hash(training_ids)
    if (
        len(actual_targets) != len(target_rows)
        or actual_targets != targets
        or list(actual_targets) != saved["targets"]
        or set(actual_targets.values()) != {saved["cutoff_utc"]}
        or len(training_ids) != len(training_keys)
        or training_ids.intersection(actual_targets)
        or digest != key_hash(frozenset(game for game, _ in saved["training"]))
        or training_keys != saved["training"]
    ):
        raise CoverageError(f"Recency fitting membership differs from B for {slate}.")
    return digest


class RecencyRun:
    def __init__(
        self, studies: dict[int, P01Study], calendar: Calendar, folds: dict, folder: Path
    ):
        if calendar.keys() != folds.keys():
            raise CoverageError(
                "Inner and outer fold calendar differs from the frozen primary B ledger."
            )
        self.studies = studies
        self.calendar = calendar
        self.folds = folds
        self.folder = folder
        self.fold = cache(self._fold)
        self.predict = cache(self._predict)
        self.candidate = studies[HALF_LIVES[0]].candidate

    def _fold(self, half_life: int, slate: Week):
        fold = self.studies[half_life].fold(*slate)
        targets = self.calendar[slate]
        saved = self.folds[slate]
        digest = verify_fold(fold, saved, targets, slate)
        year, week = slate
        write_record(
            self.folder / "folds" / f"{year}-W{week:02}.json",
            {
                "cutoff_utc": saved["cutoff_utc"],
                "training_games": len(fold[1]),
                "training_keys_sha256": digest,
                "target_keys_sha256": key_hash(frozenset(targets)),
            },
        )
        return fold

    def _predict(self, half_life: int, penalty: float, slate: Week) -> dict[str, float]:
        study = self.studies[half_life]
        predictions = study.predict_fold(*self.fold(half_life, slate), Groups(), penalty)
        probabilities = {key.game_id: p for key, p in predictions}
        if len(probabilities) != len(predictions):
            raise CoverageError(f"Duplicate prediction in recency slate {slate}.")
        check_probabilities(probabilities, self.calendar[slate])
        return probabilities

    def select(self, season: int) -> tuple[int, float]:
        opener = self.folds[season, 1]["cutoff_utc"]
        eligible = {game for game, _ in self.folds[season, 1]["training"]}
        inner_seasons = set(range(season - 3, season))
        inner = [slate for slate in self.calendar if slate[0] in inner_seasons]
        if {year for year, _ in inner} != inner_seasons or any(
            self.folds[slate]["cutoff_utc"] >= opener
            or not self.calendar[slate].keys() <= eligible
            for slate in inner
        ):
            raise CoverageError(
                f"Inner targets differ from eligible opener results for {season}."
            )
        trials = [
            {
                "half_life": h,
                "C": c,
                "slates": [
                    {
                        "season": year,
                        "week": week,
                        "cutoff_utc": self.folds[year, week]["cutoff_utc"],
                        "probabilities": self.predict(h, c, (year, week)),
                    }
                    for year, week in inner
                ],
            }
            for h in HALF_LIVES
            for c in PENALTIES
        ]
        write_record(self.folder / "inner_predictions" / f"{season}.json", {"trials": trials})
        losses = [
            {
                "half_life": trial["half_life"],
                "C": trial["C"],
                "log_loss": mean(
                    _log_loss(probability, int(home > away))
                    for slate in trial["slates"]
                    for game, probability in slate["probabilities"].items()
                    for home, away in (self.candidate.score(game),)
                ),
            }
            for trial in trials
        ]
        selected = min(losses, key=lambda row: (row["log_loss"], -row["half_life"], row["C"]))
        write_record(
            self.folder / "annual_selections" / f"{season}.json",
            {"cutoff_utc": opener, "selected": selected, "trials": losses},
        )
        return selected["half_life"], selected["C"]


def run_recency(run_id: str, revision: str, folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    started = datetime.now(UTC).isoformat()
    params = SETTINGS | {
        "half_lives": ",".join(map(str, HALF_LIVES)),
        "C_grid": ",".join(map(str, PENALTIES)),
        "history_games": LOOKBACK,
        "minimum_gain": MIN_GAIN,
    }
    try:
        snapshot = verified_a06()
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
            closing(readonly(snapshot / "results.sqlite3")) as results,
            threadpool_limits(limits=1, user_api="blas"),
            tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=(ARM,),
                policies=(POLICY,),
                study=ARM,
                model_params=params,
            ) as (client, runs),
        ):
            studies, all_slates = prepare_studies(inputs, results, folder)
            calendar = {
                slate: targets
                for slate, targets in all_slates.items()
                if slate[0] >= OUTER_START
            }
            if (
                len(calendar),
                sum(map(len, calendar.values())),
                sum(len(keys) for (year, _), keys in calendar.items() if year >= RECENT_START),
            ) != (122, 1839, 543):
                raise CoverageError("Unexpected A06 recency outer calendar.")
            controls, fingerprints = frozen_controls(calendar, include_reference=False)
            run = RecencyRun(studies, all_slates, frozen_b_folds(), folder)
            write_record(
                folder / "provenance.json",
                {
                    "run_id": run_id,
                    "started_at_utc": started,
                    "git_revision": revision,
                    "owner_approval": APPROVAL,
                    "snapshot": A06,
                    "source_manifest": fingerprint(snapshot / "manifest.json"),
                    "comparator": {"B": BASELINE.name, "folds": P01_RUN, **fingerprints},
                    "runtime": {"python": python_version(), "sqlite": sqlite3.sqlite_version}
                    | {
                        name: version(name)
                        for name in (
                            "polars",
                            "mlflow",
                            "scikit-learn",
                            "numpy",
                            "scipy",
                            "threadpoolctl",
                        )
                    },
                    "blas_threads": 1,
                    "parameters": params,
                },
            )
            for season in sorted({year for year, _ in calendar}):
                h, c = run.select(season)
                print(f"Recency {season}: selected half-life={h}, C={c}", flush=True)
                for (year, week), targets in calendar.items():
                    if year != season:
                        continue
                    slate = (year, week)
                    write_record(
                        folder / "outer_predictions" / f"{year}-W{week:02}.json",
                        {
                            "season": year,
                            "week": week,
                            "cutoff_utc": next(iter(targets.values())),
                            "half_life": h,
                            "C": c,
                            "arms": {ARM: run.predict(h, c, slate), **controls[slate]},
                        },
                    )
            report = evaluate_comparison(
                folder, calendar, partial(result_score, results), challenger=ARM
            )
            write_record(folder / "results.json", report)
            mlflow_id = runs[POLICY][ARM]
            development = report["periods"]["development"]
            for metric in ("winner_accuracy", "log_loss", "brier"):
                client.log_metric(mlflow_id, metric, development["arms"][ARM][metric])
            client.log_metric(mlflow_id, "Recency_minus_B", development["Recency_minus_B"])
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
    run_recency(args.run_id, revision, folder)
    print(folder / "results.json")


if __name__ == "__main__":
    main()

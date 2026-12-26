"""Shared chronological L2 fitting for the approved team-form comparisons."""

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
    CoverageError,
    result_score,
    verified_a06,
)
from .p01_development import tracking
from .p01_logistic import SETTINGS
from .p01_scoring import Calendar, Week
from .p01_selection import PENALTIES, Groups, P01Study, _log_loss
from .retrospective import fingerprint, readonly
from .timing import POLICIES


def history_digest(histories: dict) -> str:
    return sha256(
        json.dumps(histories, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def frozen_b_folds(policy: str = POLICY) -> dict:
    with closing(readonly(P01 / "predictions.sqlite3")) as db:
        folds = {
            (season, week): json.loads(payload)
            for season, week, payload in db.execute(
                """SELECT season,week,payload_json FROM p01_records
                   WHERE run_id=? AND policy=? AND kind='fold' ORDER BY season,week""",
                (P01_RUN, policy),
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
        raise CoverageError(f"Challenger fitting membership differs from B for {slate}.")
    return digest


class TeamFormRun:
    def __init__(
        self,
        studies: dict[float, P01Study],
        calendar: Calendar,
        folds: dict,
        folder: Path,
        *,
        setting_name: str,
        prefer_larger: bool,
    ):
        if calendar.keys() != folds.keys():
            raise CoverageError(
                "Inner and outer fold calendar differs from the frozen B ledger."
            )
        self.studies = studies
        self.calendar = calendar
        self.folds = folds
        self.folder = folder
        self.fold = cache(self._fold)
        self.predict = cache(self._predict)
        self.setting_name = setting_name
        self.tie_direction = -1 if prefer_larger else 1
        self.candidate = next(iter(studies.values())).candidate

    def _fold(self, setting: float, slate: Week):
        fold = self.studies[setting].fold(*slate)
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

    def _predict(self, setting: float, penalty: float, slate: Week) -> dict[str, float]:
        study = self.studies[setting]
        predictions = study.predict_fold(*self.fold(setting, slate), Groups(), penalty)
        probabilities = {key.game_id: p for key, p in predictions}
        if len(probabilities) != len(predictions):
            raise CoverageError(f"Duplicate prediction in team form slate {slate}.")
        check_probabilities(probabilities, self.calendar[slate])
        return probabilities

    def select(self, season: int) -> tuple[float, float]:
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
                self.setting_name: setting,
                "C": c,
                "slates": [
                    {
                        "season": year,
                        "week": week,
                        "cutoff_utc": self.folds[year, week]["cutoff_utc"],
                        "probabilities": self.predict(setting, c, (year, week)),
                    }
                    for year, week in inner
                ],
            }
            for setting in self.studies
            for c in PENALTIES
        ]
        write_record(self.folder / "inner_predictions" / f"{season}.json", {"trials": trials})
        losses = [
            {
                self.setting_name: trial[self.setting_name],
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
        selected = min(
            losses,
            key=lambda row: (
                row["log_loss"],
                self.tie_direction * row[self.setting_name],
                row["C"],
            ),
        )
        write_record(
            self.folder / "annual_selections" / f"{season}.json",
            {"cutoff_utc": opener, "selected": selected, "trials": losses},
        )
        return selected[self.setting_name], selected["C"]


def run_team_form(
    run_id: str,
    revision: str,
    folder: Path,
    *,
    arm: str,
    approval: str,
    prepare,
    setting_name: str,
    setting_params: dict,
    prefer_larger: bool = False,
    policy: str = POLICY,
) -> None:
    folder.mkdir(parents=True, exist_ok=False)
    started = datetime.now(UTC).isoformat()
    params = (
        SETTINGS
        | setting_params
        | {
            "C_grid": ",".join(map(str, PENALTIES)),
            "history_games": LOOKBACK,
            "minimum_gain": MIN_GAIN,
        }
    )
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
                arms=(arm,),
                policies=(policy,),
                study=arm,
                model_params=params,
            ) as (client, runs),
        ):
            studies, all_slates = prepare(inputs, results, folder)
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
                raise CoverageError("Unexpected A06 team form outer calendar.")
            controls, fingerprints = frozen_controls(
                calendar, include_reference=False, policy=policy
            )
            run = TeamFormRun(
                studies,
                all_slates,
                frozen_b_folds(policy),
                folder,
                setting_name=setting_name,
                prefer_larger=prefer_larger,
            )
            write_record(
                folder / "provenance.json",
                {
                    "run_id": run_id,
                    "started_at_utc": started,
                    "git_revision": revision,
                    "owner_approval": approval,
                    "policy": policy,
                    "snapshot": A06,
                    "source_manifest": fingerprint(snapshot / "manifest.json"),
                    "comparator": {
                        "B": BASELINE.name if policy == POLICY else P01_RUN,
                        "folds": P01_RUN,
                        **fingerprints,
                    },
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
                setting, c = run.select(season)
                print(f"{arm} {season}: selected {setting_name}={setting}, C={c}", flush=True)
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
                            setting_name: setting,
                            "C": c,
                            "arms": {arm: run.predict(setting, c, slate), **controls[slate]},
                        },
                    )
            report = evaluate_comparison(
                folder, calendar, partial(result_score, results), challenger=arm, policy=policy
            )
            write_record(folder / "results.json", report)
            mlflow_id = runs[policy][arm]
            development = report["periods"]["development"]
            for metric in ("winner_accuracy", "log_loss", "brier"):
                client.log_metric(mlflow_id, metric, development["arms"][arm][metric])
            client.log_metric(mlflow_id, f"{arm}_minus_B", development[f"{arm}_minus_B"])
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


def run_cli(run, output: Path, description: str, *, allow_policy: bool = False) -> None:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("run_id")
    if allow_policy:
        parser.add_argument("--policy", choices=POLICIES, default=POLICY)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        parser.error("Use a run ID of up to 64 letters, digits, underscores or hyphens.")
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        parser.error("Commit the approved workflow before opening A06 outcomes.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    folder = output / args.run_id
    options = {"policy": args.policy} if allow_policy else {}
    run(args.run_id, revision, folder, **options)
    print(folder / "results.json")

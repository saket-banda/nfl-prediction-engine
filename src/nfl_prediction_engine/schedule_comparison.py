"""Run the owner-approved strength-of-schedule comparison on pinned local A06."""

import subprocess
from collections.abc import Callable
from contextlib import closing
from dataclasses import asdict, dataclass
from fcntl import LOCK_EX, LOCK_NB, flock
from functools import partial
from importlib.metadata import distributions
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .baseline import write_record
from .development_comparison import check_probabilities
from .fold_audit import key_hash
from .p01 import (
    A06,
    OUTER_START,
    RECENT_START,
    CandidateInputs,
    CoverageError,
    result_score,
    verified_a06,
)
from .p01_development import tracking
from .p01_logistic import SETTINGS, fit_estimator, fit_logistic
from .p01_scoring import Week
from .p01_selection import BASE, Groups, P01Study
from .retrospective import fingerprint, readonly
from .schedule_controls import XGB_RUN, controls, verify_runtime
from .schedule_evaluation import SCHEDULE, FeaturePanel, evaluate, plot_reliability
from .schedule_features import GROUPS, PENALTY, WINDOW, prepare_features
from .team_form_comparison import frozen_b_folds, run_cli, verify_fold
from .timing import POLICIES, paired_report
from .xgboost_comparison import PARAMETERS, fit_grid, now
from .xgboost_controls import check_scope, design, read_json, verify_logistic

PROTOCOL = "e4cc3cd72fc1142b2ddbef157ba88573cd23fb37"
PIPELINE = "0e7c20b"
OUTPUT = Path("artifacts/strength_of_schedule")


@dataclass(frozen=True)
class ScheduleGroup(Groups):
    added: tuple[str, ...] = ()

    @property
    def columns(self) -> tuple[str, ...]:
        return BASE + self.added


def fold_record(fold, frozen, keys, slate: Week) -> dict:
    return {
        "cutoff_utc": frozen["cutoff_utc"],
        "training_games": len(fold[1]),
        "training_keys_sha256": verify_fold(fold, frozen, keys, slate),
        "target_keys_sha256": key_hash(frozenset(keys)),
    }


def prepare_policy(
    xgb, inputs, results, folder: Path, policy: str, feature_builder=prepare_features
):
    check_scope(inputs, results)
    timing = paired_report(inputs, results, A06)
    candidate = CandidateInputs(inputs, results, A06)
    features = feature_builder(candidate, timing, folder, policy)
    study = P01Study(candidate, features, policy, fit_logistic)
    calendar = {}
    for season, week, game, cutoff in inputs.execute(
        """SELECT season,week,game_id,cutoff_utc FROM timing_targets
           WHERE policy=? AND season>=? ORDER BY season,week,game_id""",
        (policy, OUTER_START - 3),
    ):
        calendar.setdefault((season, week), {})[game] = cutoff
    folds = frozen_b_folds(policy)
    outer = {slate: keys for slate, keys in calendar.items() if slate[0] >= OUTER_START}
    recent = [keys for (year, _), keys in outer.items() if year >= RECENT_START]
    if (
        calendar.keys() != folds.keys()
        or (len(outer), sum(map(len, outer.values()))) != (122, 1839)
        or (len(recent), sum(map(len, recent))) != (36, 543)
    ):
        raise CoverageError(f"Unexpected A06 fold or target cohort for {policy}.")
    penal, trees, baseline, evidence = controls(policy, calendar, outer, folds, candidate.score)
    examples = {}
    for slate, targets in calendar.items():
        year, week = slate
        fold = study.fold(*slate)
        record = fold_record(fold, folds[slate], targets, slate)
        matrix, base = design(fold, Groups())
        prior = XGB_RUN / policy / "designs" / f"{year}-W{week:02}.json"
        saved = read_json(prior)
        if record | {"B": base} != {
            **{key: saved[key] for key in record},
            "B": saved["matrices"]["B"],
        }:
            raise CoverageError(f"Frozen raw-feature design differs for {policy} {slate}.")
        if slate in outer:
            verifies = baseline[slate]
            verify_logistic(matrix, penal[year], verifies["logistic_B"], slate)
            if (
                fit_grid(xgb, matrix, (trees[year],), examples)[trees[year]]
                != verifies["xgboost_B"]
            ):
                raise CoverageError(
                    f"Frozen raw-feature XGBoost prediction differs for {policy} {slate}."
                )
        write_record(
            folder / "verified_raw_designs" / prior.name,
            {
                "source": fingerprint(prior),
                **record,
                "B": base,
            },
        )
    write_record(
        folder / "controls.json",
        {
            "policy": policy,
            "files": evidence,
            "annual_settings": {
                str(year): {"logistic_C": penal[year], "xgboost": asdict(trees[year])}
                for year in penal
            },
        },
    )
    return study, outer, folds, penal, trees, baseline


def design_diagnostics(columns: tuple, training: np.ndarray) -> dict:
    centered = training - training.mean(axis=0)
    norms = np.linalg.norm(centered, axis=0)
    active = norms > 0
    normalized = np.divide(centered, norms, where=active, out=np.zeros_like(centered))
    correlations = normalized.T @ normalized
    pairs = [
        (abs(correlations[i, j]), i, j)
        for i in range(len(columns))
        for j in range(max(i + 1, len(BASE)), len(columns))
        if active[i] and active[j]
    ]
    strongest = [
        {"columns": [columns[i], columns[j]], "correlation": float(correlations[i, j])}
        for _, i, j in sorted(pairs, reverse=True)[:5]
    ]
    return {
        "training_columns": len(columns),
        "centered_rank": int(np.linalg.matrix_rank(centered)),
        "constant_columns": [
            name for name, varies in zip(columns, active, strict=True) if not varies
        ],
        "strongest_pairs_involving_additions": strongest,
    }


def schedule_designs(fold):
    return {
        group: design(fold, ScheduleGroup(added=columns)) for group, columns in GROUPS.items()
    }


def forecast_policy(xgb, folder: Path, policy: str, prepared, comparison) -> int:
    study, outer, folds, penalties, trees, baseline = prepared
    example_configs = {}
    fits = 0
    for (year, week), targets in outer.items():
        slate = year, week
        fold = study.fold(*slate)
        record = fold_record(fold, folds[slate], targets, slate)
        base, base_record = design(fold, Groups())
        forecasts = dict(baseline[slate])
        designs = {"B": base_record}
        distinct = dict(zip(BASE, base.training.T, strict=True))
        for group, (matrix, manifest) in comparison.designs(fold).items():
            designs[group] = manifest
            if (
                matrix.games != base.games
                or matrix.labels != base.labels
                or not np.array_equal(matrix.training[:, : len(BASE)], base.training)
                or not np.array_equal(matrix.targets[:, : len(BASE)], base.targets)
                or any(
                    designs[group]["scaling"][name] != pair
                    for name, pair in base_record["scaling"].items()
                )
            ):
                raise CoverageError(f"Raw B columns differ for {policy} {group} {slate}.")
            for name, values in zip(designs[group]["columns"], matrix.training.T, strict=True):
                if name in distinct and not np.array_equal(distinct[name], values):
                    raise CoverageError(
                        f"Shared feature {name} differs for {policy} {group} {slate}."
                    )
                distinct[name] = values
            logistic = fit_estimator(matrix.training, matrix.labels, penalties[year])
            forecasts[f"logistic_{group}"] = dict(
                zip(
                    matrix.games,
                    map(float, logistic.predict_proba(matrix.targets)[:, 1]),
                    strict=True,
                )
            )
            tree = trees[year]
            forecasts[f"xgboost_{group}"] = fit_grid(xgb, matrix, (tree,), example_configs)[
                tree
            ]
            fits += 2
        for values in forecasts.values():
            check_probabilities(values, targets)
        week_file = f"{year}-W{week:02}.json"
        write_record(
            folder / "designs" / week_file,
            record
            | {
                "designs": designs,
                "redundancy": design_diagnostics(
                    tuple(distinct), np.column_stack(tuple(distinct.values()))
                ),
            },
        )
        write_record(
            folder / "outer_predictions" / week_file,
            {
                "snapshot": A06,
                "policy": policy,
                "season": year,
                "week": week,
                "generated_at_utc": now(),
                "target_cutoffs": targets,
                "settings": {"logistic_C": penalties[year], "xgboost": asdict(trees[year])},
                "arms": forecasts,
            },
        )
        if (year, week + 1) not in outer:
            print(
                f"{policy} {year}: matched {comparison.panel.title} forecasts saved", flush=True
            )
    write_record(folder / "resolved_booster_examples.json", example_configs)
    return fits


def log_runs(client, ids, report, folder: Path) -> None:
    for policy, runs in ids.items():
        development = report["policies"][policy]["development"]
        for arm, run_id in runs.items():
            for metric in ("log_loss", "brier", "winner_accuracy"):
                client.log_metric(run_id, metric, development["arms"][arm][metric])
            client.log_metric(
                run_id,
                "paired_log_loss_change",
                development["contrasts"][arm]["log_loss"]["mean"],
            )
            client.log_metric(run_id, "advance", int(report["screens"][arm]["advance"]))
            for name in (
                "provenance.json",
                "outer_seal.json",
                "results.json",
                "calibration-development.png",
                "calibration-recent.png",
            ):
                client.log_artifact(run_id, str(folder / name))
            client.log_artifact(run_id, str(folder / policy / "controls.json"))


@dataclass(frozen=True)
class Comparison:
    protocol: str
    study: str
    panel: FeaturePanel
    features: Callable
    designs: Callable
    parameters: dict


SCHEDULE_COMPARISON = Comparison(
    PROTOCOL,
    "StrengthOfSchedule",
    SCHEDULE,
    prepare_features,
    schedule_designs,
    {"rating_days": WINDOW.days, "rating_penalty": PENALTY},
)


def execute(run_id: str, revision: str, folder: Path, comparison=SCHEDULE_COMPARISON) -> None:
    import xgboost as xgb

    subprocess.run(
        ["git", "merge-base", "--is-ancestor", comparison.protocol, revision], check=True
    )
    folder.mkdir(exist_ok=False)
    try:
        snapshot = verified_a06()
        manifest = fingerprint(snapshot / "manifest.json")
        runtime = verify_runtime(manifest)
        params = comparison.parameters | {"protocol": comparison.protocol}
        write_record(
            folder / "provenance.json",
            {
                "study": "retrospective",
                "evidence": "revised_only",
                "snapshot": A06,
                "source_manifest": manifest,
                "run_id": run_id,
                "git_revision": revision,
                "protocol_approval": comparison.protocol,
                "pipeline_approval": PIPELINE,
                "generated_at_utc": now(),
                "runtime": runtime | {"current_xgboost_build": xgb.build_info()},
                "parameters": params
                | {
                    "logistic": SETTINGS,
                    "xgboost": PARAMETERS,
                    "parents": comparison.panel.parents,
                },
                "packages": {dist.metadata["Name"]: dist.version for dist in distributions()},
            },
        )
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as primary,
            closing(readonly(snapshot / "inputs.sqlite3")) as lagged,
            closing(readonly(snapshot / "results.sqlite3")) as historical,
            threadpool_limits(limits=1, user_api="blas"),
            tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=tuple(comparison.panel.feature_tests),
                study=comparison.study,
                model_params=params,
            ) as (client, ids),
        ):
            prepared = {}
            for policy, inputs in zip(POLICIES, (primary, lagged), strict=True):
                print(
                    f"{policy}: building cutoff-scoped features and verifying frozen controls",
                    flush=True,
                )
                prepared[policy] = prepare_policy(
                    xgb, inputs, historical, folder / policy, policy, comparison.features
                )
            calendars = {policy: state[1] for policy, state in prepared.items()}
            if calendars["primary"] != calendars["sensitivity"]:
                raise CoverageError("Registered policies disagree on targets or cutoffs.")
            fits = sum(
                forecast_policy(xgb, folder / policy, policy, state, comparison)
                for policy, state in prepared.items()
            )
            if fits != 122 * len(POLICIES) * len(comparison.panel.feature_tests):
                raise CoverageError(f"Unexpected number of registered weekly fits: {fits}.")
            with closing(readonly(snapshot / "results.sqlite3")) as evaluation_results:
                report = evaluate(
                    folder,
                    calendars,
                    partial(result_score, evaluation_results),
                    panel=comparison.panel,
                )
            write_record(folder / "results.json", report | {"augmented_predictive_fits": fits})
            plot_reliability(folder, report, panel=comparison.panel)
            log_runs(client, ids, report, folder)
    except Exception as error:
        write_record(
            folder / "status.json",
            {"status": "failed", "ended_at_utc": now(), "error": str(error)},
        )
        raise
    write_record(folder / "status.json", {"status": "finished", "ended_at_utc": now()})


def run(run_id: str, revision: str, folder: Path, comparison=SCHEDULE_COMPARISON) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    with (folder.parent / ".a06-run.lock").open("a") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        if next(folder.parent.glob("*/results.json"), None) is not None:
            raise ValueError("The registered outer evaluation already has a result.")
        execute(run_id, revision, folder, comparison)


if __name__ == "__main__":
    run_cli(run, OUTPUT, __doc__)

"""Run the approved P01 development comparison on verified local A06."""

import argparse
import json
import re
import sqlite3
import subprocess
from collections.abc import Callable
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from importlib.metadata import distributions
from pathlib import Path
from shutil import copyfile

from threadpoolctl import threadpool_limits

from .p01 import OUTER_START, CandidateInputs, CoverageError, checked_feature_week, verified_a06
from .p01_logistic import SETTINGS
from .p01_run import P01Run
from .p01_scoring import ARMS, Calendar, summarize, target_manifest, verified_predictions
from .p01_selection import PENALTIES
from .retrospective import readonly
from .timing import POLICIES, paired_report

OUTPUT = Path("artifacts/p01")


def _write_json(path: Path, payload: dict) -> None:
    stage = path.with_suffix(".tmp")
    stage.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    stage.replace(path)


def prepare(inputs: sqlite3.Connection, results: sqlite3.Connection, snapshot: str):
    timing = paired_report(inputs, results, snapshot)
    candidate = CandidateInputs(inputs, results, snapshot)
    features = {}
    failures = []
    for week in timing:
        if week["season"] >= 2011:
            rows, errors = checked_feature_week(candidate, week)
            features.update(rows)
            failures.extend(errors)
    if failures:
        raise CoverageError(f"{len(failures)} feature rows failed coverage: {failures[:5]}")
    calendar: Calendar = {}
    for season, week, game, cutoff in inputs.execute(
        "SELECT season,week,game_id,cutoff_utc FROM targets WHERE season>=? ORDER BY season,week,game_id",
        (OUTER_START,),
    ):
        calendar.setdefault((season, week), {})[game] = cutoff
    return candidate, features, calendar


def evaluate(
    db: sqlite3.Connection,
    run_id: str,
    calendar: Calendar,
    score: Callable[[str], tuple[int, int]],
    folder: Path,
    *,
    draws: int | None = None,
) -> dict:
    """Commit evidence of complete target matching before the first outer score read."""
    forecasts = verified_predictions(db, run_id, calendar)
    _write_json(folder / "target_verification.json", target_manifest(calendar))
    options = {} if draws is None else {"draws": draws}
    return summarize(forecasts, calendar, score, **options)


@contextmanager
def tracking(
    folder: Path,
    snapshot: str,
    revision: str,
    run_id: str,
    *,
    dataset: str,
    arms: tuple[str, ...] = ARMS,
    policies: tuple[str, ...] = tuple(POLICIES),
    study: str = "P01",
    model_params: dict | None = None,
):
    from mlflow import MlflowClient

    uri = "sqlite:///" + str(folder.resolve() / "mlflow.sqlite3")
    client = MlflowClient(tracking_uri=uri, registry_uri=uri)
    experiment = client.create_experiment(
        f"{study}-{dataset}-development",
        artifact_location=(folder / "mlflow-artifacts").resolve().as_uri(),
    )
    run_ids: dict[str, dict[str, str]] = {}
    status = "FAILED"
    try:
        for policy in policies:
            lag = POLICIES[policy]
            run_ids[policy] = {}
            for arm in arms:
                run = client.create_run(
                    experiment,
                    run_name=f"{policy}-{arm}",
                    tags={
                        "study": study,
                        "dataset": dataset,
                        "comparison_id": run_id,
                        "git_revision": revision,
                        "snapshot": snapshot,
                        "policy": policy,
                        "arm": arm,
                        "evidence": "revised_only",
                    },
                )
                mlflow_id = run.info.run_id
                run_ids[policy][arm] = mlflow_id
                _write_json(folder / "mlflow_runs.json", run_ids)
                params = {"cutoff_hours": 24, "extra_weeks": lag, "outer_start": OUTER_START}
                if model_params is not None:
                    params.update(model_params)
                elif arm != "reference":
                    params.update(SETTINGS | {"C_grid": ",".join(map(str, PENALTIES))})
                for key, value in params.items():
                    client.log_param(mlflow_id, key, value)
        yield client, run_ids
        status = "FINISHED"
    finally:
        for arms in run_ids.values():
            for mlflow_id in arms.values():
                client.set_terminated(mlflow_id, status=status)


def log_results(client, run_ids: dict, report: dict, folder: Path) -> None:
    for policy, arms in run_ids.items():
        for arm, run_id in arms.items():
            for period, result in report["policies"][policy].items():
                for metric in ("games", "log_loss", "brier"):
                    client.log_metric(run_id, f"{period}_{metric}", result["arms"][arm][metric])
                if arm == "HM":
                    contrast = result["contrasts"]["HM_minus_B"]
                    client.log_metric(run_id, f"{period}_HM_minus_B", contrast["mean"])
                    for block, (lower, upper) in contrast.get(
                        "interval_95_by_block_weeks", {}
                    ).items():
                        client.log_metric(run_id, f"{period}_block_{block}_lower", lower)
                        client.log_metric(run_id, f"{period}_block_{block}_upper", upper)
            for name in (
                "results.json",
                "target_verification.json",
                "provenance.json",
                "annual_selections.json",
            ):
                client.log_artifact(run_id, str(folder / name))


def run_development(run_id: str, revision: str, folder: Path) -> None:
    snapshot = verified_a06()
    folder.mkdir(parents=True, exist_ok=False)
    starts = datetime.now(UTC).isoformat()
    provenance = {
        "study": "P01 retrospective",
        "run_id": run_id,
        "git_revision": revision,
        "snapshot": snapshot.name,
        "started_at_utc": starts,
        "pipeline_approval": "0e7c20b",
        "methodology_approval": "f3da676",
        "blas_threads": 1,
        "ledger": "predictions.sqlite3",
        "packages": dict(
            sorted((dist.metadata["Name"], dist.version) for dist in distributions())
        ),
    }
    copyfile(snapshot / "manifest.json", folder / "source_manifest.json")
    _write_json(folder / "provenance.json", provenance)
    try:
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
            closing(readonly(snapshot / "results.sqlite3")) as results,
            closing(sqlite3.connect(folder / "predictions.sqlite3")) as ledger,
            tracking(folder, snapshot.name, revision, run_id, dataset="A06") as (client, runs),
            threadpool_limits(limits=1, user_api="blas"),
        ):
            candidate, features, calendar = prepare(inputs, results, snapshot.name)
            run = P01Run(ledger, run_id, revision, candidate, features)
            selections = {}
            for policy in POLICIES:
                for season in sorted({year for year, _ in calendar}):
                    print(f"{policy} {season}: annual selection and weekly fits", flush=True)
                    run.select(policy, season)
                    for y, week in calendar:
                        if y == season:
                            run.forecast(policy, season, week)
                selections[policy] = {
                    year: json.loads(payload)
                    for year, payload in ledger.execute(
                        """SELECT season,payload_json FROM p01_records
                           WHERE run_id=? AND kind='selection' AND policy=? ORDER BY season""",
                        (run_id, policy),
                    )
                }

            def read_outer_score(game: str) -> tuple[int, int]:
                row = results.execute(
                    "SELECT home_score,away_score FROM results WHERE game_id=?", (game,)
                ).fetchone()
                if row is None:
                    raise CoverageError(f"Missing outer evaluation result for {game}.")
                return row

            _write_json(folder / "annual_selections.json", selections)
            report = evaluate(ledger, run_id, calendar, read_outer_score, folder)
            _write_json(folder / "results.json", report)
            log_results(client, runs, report, folder)
    except Exception as error:
        _write_json(
            folder / "status.json",
            {
                "status": "failed",
                "ended_at_utc": datetime.now(UTC).isoformat(),
                "error": f"{type(error).__name__}: {error}",
            },
        )
        raise
    _write_json(
        folder / "status.json",
        {"status": "finished", "ended_at_utc": datetime.now(UTC).isoformat()},
    )
    print(f"P01 complete: {folder}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", help="Unique name for this local development attempt.")
    args = parser.parse_args()
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id) is None:
        parser.error("Use a run ID of up to 64 letters, digits, underscores or hyphens.")
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        raise SystemExit("Commit the P01 execution code before opening A06 for development.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    run_development(args.run_id, revision, OUTPUT / args.run_id)


if __name__ == "__main__":
    main()

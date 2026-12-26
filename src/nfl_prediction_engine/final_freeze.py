"""Freeze and independently verify the two final Model B fits using pinned A06 only."""

import argparse
import json
import platform
import re
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_limits

from .baseline import _model_version, write_record
from .final_controls import (
    FIT_APPROVALS,
    STUDY,
    Fixture,
    eligible_games,
    fixtures_by_game,
    require_approvals,
    slate_cutoff,
    verify_files,
)
from .p01 import A06, CoverageError, result_score, verified_a06
from .p01_development import prepare, tracking
from .p01_logistic import SETTINGS, fit_estimator, fit_logistic
from .p01_selection import (
    BASE,
    NEUTRAL,
    PENALTIES,
    Groups,
    P01Study,
    _log_loss,
    fit_scaling,
    transform,
)
from .retrospective import fingerprint, readonly
from .timing import POLICIES

ROOT = Path("artifacts/p01-final")
CONFIG = Path("config/p01_final.json")
INNER = (2021, 2022, 2023)
TRAIN_FIRST = 2011
FILES = {"provenance.json", "source_manifest.json", "mlflow_runs.json"} | {
    f"{policy}-{record}.json" for policy in POLICIES for record in ("model", "selection")
}
FILES |= {f"{policy}-trial-{penalty}.json" for policy in POLICIES for penalty in PENALTIES}
VERIFIED_FILES = FILES | {"freeze.json", "verification.json"}


def _read(path: Path) -> dict:
    return json.loads(path.read_text())


def _fitting_scope(config: dict) -> dict:
    return config | {"approvals": {name: config["approvals"][name] for name in FIT_APPROVALS}}


def _time() -> str:
    return datetime.now(UTC).isoformat()


def _membership(rows) -> list[list[str]]:
    return [[row.key.game_id, row.key.cutoff_utc] for row in rows]


def _fit_policy(folder, policy, candidate, features, calendar, revision):
    study = P01Study(candidate, features, policy, fit_logistic)
    folds = {slate: study.fold(*slate) for slate in sorted(calendar) if slate[0] in INNER}
    if {year for year, _ in folds} != set(INNER):
        raise CoverageError("Require all three registered inner seasons.")
    records = [
        {
            "season": year,
            "week": week,
            "targets": _membership(targets),
            "training": _membership(training),
        }
        for (year, week), (targets, training, _) in folds.items()
    ]
    trials = []
    for penalty in PENALTIES:
        predictions = {
            slate: study.predict_fold(*fold, Groups(), penalty) for slate, fold in folds.items()
        }
        trial_path = folder / f"{policy}-trial-{penalty}.json"
        trial = {
            "C": penalty,
            "weeks": [
                {"season": y, "week": w, "rows": [[key.game_id, p] for key, p in rows]}
                for (y, w), rows in predictions.items()
            ],
        }
        write_record(trial_path, trial)
        losses = [
            _log_loss(p, int(home > away))
            for week in _read(trial_path)["weeks"]
            for game, p in week["rows"]
            for home, away in (candidate.score(game),)
        ]
        trials.append(trial | {"pooled_log_loss": mean(losses)})
    chosen = min(trials, key=lambda item: (item["pooled_log_loss"], item["C"]))["C"]
    write_record(
        folder / f"{policy}-selection.json",
        {"folds": records, "trials": trials, "selected_C": chosen},
    )

    training = tuple(
        sorted(
            (row for key, row in features.items() if key.policy == policy),
            key=lambda row: row.key.game_id,
        )
    )
    labels = tuple(
        int(home > away)
        for row in training
        for home, away in (candidate.score(row.key.game_id),)
    )
    scaling = fit_scaling(training, BASE)
    design = tuple(transform(row, Groups(), scaling) for row in training)
    fit = fit_estimator(design, labels, chosen)
    payload = {
        "study": STUDY,
        "snapshot": A06,
        "policy": policy,
        "arm": "B",
        "git_revision": revision,
        "C": chosen,
        "learner": SETTINGS,
        "columns": list(BASE),
        "training": _membership(training),
        "scaling": {name: list(values) for name, values in scaling.items()},
        "coefficients": fit.coef_[0].tolist(),
        "intercept": float(fit.intercept_[0]),
        "reference_probability": mean(labels),
    }
    write_record(
        folder / f"{policy}-model.json", payload | {"model_version": _model_version(payload)}
    )
    return payload


def _check_snapshot(folder: Path, snapshot: Path) -> None:
    if snapshot.name != A06 or _read(folder / "source_manifest.json") != _read(
        snapshot / "manifest.json"
    ):
        raise CoverageError("Run source manifest differs from verified A06.")


def freeze(folder: Path, config: dict, revision: str) -> None:
    require_approvals(config)
    snapshot = verified_a06()
    provenance = {
        "study": STUDY,
        "snapshot": A06,
        "git_revision": revision,
        "config": _fitting_scope(config),
        "run_id": folder.name,
        "python": platform.python_version(),
        "packages": {
            name: version(name)
            for name in ("polars", "numpy", "scipy", "scikit-learn", "threadpoolctl", "mlflow")
        },
        "blas_threads": 1,
        "inner_seasons": list(INNER),
        "training_seasons": [TRAIN_FIRST, INNER[-1]],
        "C_grid": list(PENALTIES),
        "learner": SETTINGS,
        "generated_at_utc": _time(),
    }
    write_record(folder / "provenance.json", provenance)
    if (folder / "freeze.json").exists():
        verify_files(folder, _read(folder / "freeze.json")["files"], FILES)
        _check_snapshot(folder, snapshot)
        return
    # An interrupted attempt keeps all first evidence. A retry may use a new
    # attempt ID with the same config, source bytes and execution revision.
    if (folder / "mlflow_runs.json").exists():
        raise CoverageError("Interrupted tracking attempt retained. Use a new attempt ID.")
    write_record(folder / "source_manifest.json", _read(snapshot / "manifest.json"))
    # The source file has its own formatting. Compare its parsed content here
    # and on verification after checking its sealed byte fingerprint.
    try:
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
            closing(readonly(snapshot / "results.sqlite3")) as results,
            threadpool_limits(limits=1, user_api="blas"),
            tracking(
                folder, A06, revision, folder.name, dataset="A06", arms=("B",), study=STUDY
            ) as (client, runs),
        ):
            candidate, features, calendar = prepare(inputs, results, A06)
            for policy in POLICIES:
                print(f"{policy}: registered A06 selection and fixed fit", flush=True)
                model = _fit_policy(folder, policy, candidate, features, calendar, revision)
                client.log_param(runs[policy]["B"], "chosen_C", model["C"])
                client.log_param(runs[policy]["B"], "fit_games", len(model["training"]))
        write_record(
            folder / "freeze.json",
            {
                "study": STUDY,
                "snapshot": A06,
                "files": {name: fingerprint(folder / name) for name in sorted(FILES)},
                "generated_at_utc": _time(),
            },
        )
    except Exception as error:
        write_record(
            folder / "failure.json",
            {"error": f"{type(error).__name__}: {error}", "generated_at_utc": _time()},
        )
        raise


def _independent_calendar(inputs):
    games = fixtures_by_game(
        Fixture(game, year, week, datetime.fromisoformat(kickoff), home, away)
        for game, year, week, kickoff, home, away in inputs.execute(
            "SELECT game_id,season,week,kickoff_utc,home_franchise,away_franchise FROM games"
        )
    )
    if {game.season for game in games.values()} != set(range(2010, 2024)):
        raise CoverageError("Require exactly A06 season keys.")
    slates = {}
    for game in games.values():
        slates.setdefault((game.season, game.week), []).append(game)
    cutoffs = {slate: slate_cutoff(rows) for slate, rows in slates.items()}
    return games, slates, cutoffs


def _keys(keys, games, cutoffs):
    return [
        [game, cutoffs[games[game].season, games[game].week].strftime("%Y-%m-%dT%H:%M:%SZ")]
        for game in sorted(keys)
    ]


def _verify_selection(selection, policy, games, slates, cutoffs, scores, folder):
    inner_slates = sorted(slate for slate in slates if slate[0] in INNER)
    training_keys = {game for game, fixture in games.items() if fixture.season >= TRAIN_FIRST}
    independent = {
        (year, week): {
            "season": year,
            "week": week,
            "targets": _keys((f.game for f in slates[year, week]), games, cutoffs),
            "training": _keys(
                eligible_games(games.values(), policy, year, week, cutoffs[year, week])
                & training_keys,
                games,
                cutoffs,
            ),
        }
        for year, week in inner_slates
    }
    if selection["folds"] != list(independent.values()):
        raise CoverageError(f"Inner fold membership or cutoff mismatch: {policy}.")
    if tuple(trial["C"] for trial in selection["trials"]) != PENALTIES:
        raise CoverageError(f"Unexpected penalty grid: {policy}.")
    losses = {}
    for trial in selection["trials"]:
        penalty = trial["C"]
        raw = _read(folder / f"{policy}-trial-{penalty}.json")
        if raw != {"C": penalty, "weeks": trial["weeks"]}:
            raise CoverageError(
                f"Trial predictions differ from the first persisted record: {policy}."
            )
        weeks = trial["weeks"]
        if [(w["season"], w["week"]) for w in weeks] != inner_slates:
            raise CoverageError(f"Trial calendar mismatch: {policy}.")
        values = []
        for week in weeks:
            slate = week["season"], week["week"]
            if [game for game, _ in week["rows"]] != [
                row[0] for row in independent[slate]["targets"]
            ]:
                raise CoverageError(f"Trial target mismatch: {policy}, {slate}.")
            for game, p in week["rows"]:
                if not 0 <= p <= 1:
                    raise CoverageError("Unexpected inner probability.")
                values.append(_log_loss(p, scores[game]))
        losses[penalty] = mean(values)
        if losses[penalty] != trial["pooled_log_loss"]:
            raise CoverageError(f"Trial loss mismatch: {policy}.")
    chosen = min(PENALTIES, key=lambda penalty: (losses[penalty], penalty))
    if selection["selected_C"] != chosen:
        raise CoverageError(f"Selected penalty mismatch: {policy}.")
    return chosen, len(inner_slates), len(values)


def _verify_model(model, expected, features, scores, chosen, policy, revision):
    identity = (STUDY, A06, policy, "B", revision, chosen, SETTINGS, list(BASE))
    fields = ("study", "snapshot", "policy", "arm", "git_revision", "C", "learner", "columns")
    if (
        tuple(model[key] for key in fields) != identity
        or model["model_version"]
        != _model_version({k: v for k, v in model.items() if k != "model_version"})
        or model["training"] != expected
    ):
        raise CoverageError(f"Frozen model identity or fitting membership mismatch: {policy}.")
    data = np.array([[features[game][name] for name in BASE] for game, _ in expected])
    labels = np.array([scores[game] for game, _ in expected])
    scales = np.array([model["scaling"][name] for name in BASE if name != NEUTRAL])
    raw = data[:, :-1]
    if (
        set(model["scaling"]) != set(BASE) - {NEUTRAL}
        or model["reference_probability"] != float(labels.mean())
        or not np.allclose(scales[:, 0], raw.mean(axis=0), atol=1e-12, rtol=0)
        or not np.allclose(scales[:, 1], raw.std(axis=0), atol=1e-12, rtol=0)
    ):
        raise CoverageError(f"Scaler or home-win reference mismatch: {policy}.")
    center, spread = scales.T
    data[:, :-1] = np.divide(raw - center, spread, out=np.zeros_like(raw), where=spread != 0)
    coefficients = np.array(model["coefficients"])
    residual = expit(data @ coefficients + model["intercept"]) - labels
    gradient = (data.T @ residual + coefficients / chosen) / len(labels)
    max_gradient = float(max(np.max(np.abs(gradient)), abs(residual.mean())))
    if not np.isfinite(max_gradient) or max_gradient > 2e-6:
        raise CoverageError(f"Frozen coefficients fail the L2 first-order check: {policy}.")
    return max_gradient


def verify_freeze(folder: Path, config: dict) -> dict:
    require_approvals(config)
    snapshot = verified_a06()
    freeze_record = _read(folder / "freeze.json")
    verify_files(folder, freeze_record["files"], FILES)
    provenance = _read(folder / "provenance.json")
    if (
        provenance["config"] != _fitting_scope(config)
        or provenance["snapshot"] != A06
        or _read(folder / "source_manifest.json") != _read(snapshot / "manifest.json")
    ):
        raise CoverageError("Freeze configuration or pinned A06 source has changed.")
    from mlflow import MlflowClient

    client = MlflowClient(
        tracking_uri="sqlite:///" + str((folder / "mlflow.sqlite3").resolve())
    )
    tracking_runs = _read(folder / "mlflow_runs.json")
    report = {}
    with (
        closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
        closing(readonly(snapshot / "results.sqlite3")) as results,
        threadpool_limits(limits=1, user_api="blas"),
    ):
        games, slates, cutoffs = _independent_calendar(inputs)
        expected = _keys(
            (g.game for g in games.values() if g.season >= TRAIN_FIRST), games, cutoffs
        )
        scores = {
            game: int(home > away)
            for game, _ in expected
            for home, away in (result_score(results, game),)
        }
        _, features, _ = prepare(inputs, results, A06)
        for policy in POLICIES:
            run = client.get_run(tracking_runs[policy]["B"])
            if run.info.status != "FINISHED" or any(
                run.data.tags.get(key) != value
                for key, value in {
                    "snapshot": A06,
                    "policy": policy,
                    "study": STUDY,
                    "git_revision": provenance["git_revision"],
                    "comparison_id": folder.name,
                }.items()
            ):
                raise CoverageError(f"MLflow run identity or status mismatch: {policy}.")
            selection = _read(folder / f"{policy}-selection.json")
            chosen, weeks, games_scored = _verify_selection(
                selection, policy, games, slates, cutoffs, scores, folder
            )
            model = _read(folder / f"{policy}-model.json")
            boundary = {
                key.game_id: row.values for key, row in features.items() if key.policy == policy
            }
            gradient = _verify_model(
                model, expected, boundary, scores, chosen, policy, provenance["git_revision"]
            )
            report[policy] = {
                "inner_weeks": weeks,
                "inner_games_per_trial": games_scored,
                "training_games": len(expected),
                "selected_C": chosen,
                "reference_probability": model["reference_probability"],
                "max_abs_objective_gradient": gradient,
                "model_version": model["model_version"],
                "mlflow_run_id": run.info.run_id,
            }
    write_record(
        folder / "verification.json", {"policies": report, "generated_at_utc": _time()}
    )
    seal = {
        "status": "verified",
        "study": STUDY,
        "snapshot": A06,
        "reviewed_revision": config["reviewed_revision"],
        "policies": list(POLICIES),
        "files": {name: fingerprint(folder / name) for name in sorted(VERIFIED_FILES)},
        "generated_at_utc": _time(),
    }
    write_record(folder / "fit_seal.json", seal)
    verify_files(folder, _read(folder / "fit_seal.json")["files"], VERIFIED_FILES)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "verify"))
    parser.add_argument("run_id")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        parser.error("Use a run ID of up to 64 letters, digits, underscores or hyphens.")
    config = _read(CONFIG)
    folder = ROOT / args.run_id
    if args.stage == "freeze":
        if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
            parser.error("Freeze from a clean committed checkout.")
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        freeze(folder, config, revision)
    else:
        revision = _read(folder / "provenance.json")["git_revision"]
        differences = subprocess.run(
            [
                "git",
                "diff",
                "--quiet",
                revision,
                "--",
                "src",
                "sql/local",
                "pyproject.toml",
                "requirements",
            ],
            check=False,
        )
        if differences.returncode:
            parser.error(
                "Verification requires the execution revision's code and configuration."
            )
        print(json.dumps(verify_freeze(folder, config), indent=2))


if __name__ == "__main__":
    main()

"""Freeze and verify the approved Version 1 predictors using A06 only."""

import argparse
import subprocess
from contextlib import closing
from datetime import date, datetime
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import numpy as np
from scipy.special import expit
from threadpoolctl import threadpool_limits

from .baseline import write_record
from .dynamic_scoring import NEW_COLUMNS, TEAM_PENALTY, expected_points
from .final_combined import REDUCED, preflight
from .final_controls import SEASONS, STUDY, verify_files
from .p01 import A06, CoverageError, verified_a06
from .p01_logistic import SETTINGS, fit_estimator
from .p01_selection import BASE, fit_scaling, transform
from .retrospective import fingerprint, readonly
from .schedule_comparison import ScheduleGroup
from .timing import POLICIES
from .xgboost_controls import read_json

APPROVAL = "fad445e8f4bde4df2d718a904e8828fe3e62cdec"
CONFIG = Path("config/version_one_final.json")
FOLDER = Path("artifacts/version_one/final-a06-freeze")
ARMS = {"B": BASE, "dynamic": BASE + NEW_COLUMNS}
FREEZE_FILES = {f"{policy}.json" for policy in POLICIES} | {"preflight.json", "method.json"}


def approvals(config, *, access=False):
    if (
        config.get("study"),
        config.get("reviewed_revision"),
        config.get("holdout_seasons"),
    ) != (STUDY, APPROVAL, list(SEASONS)):
        raise CoverageError("Unexpected Version 1 approval scope.")
    required = (
        ("methodology", "pipeline", "source_scope", "holdout_access")
        if access
        else ("methodology", "pipeline")
    )
    for key in required:
        try:
            stamp = config["approvals"][key]
            if date.fromisoformat(stamp).isoformat() != stamp:
                raise ValueError
        except (ValueError, TypeError, KeyError) as exc:
            raise CoverageError(f"Missing dated approval for {key}.") from exc


def points(fixtures, history, scores, targets, cutoff):
    source = [fixtures[game] for game in history]
    return expected_points(
        [(g.home, g.away, g.location) for g in source],
        [scores(game) for game in history],
        [(cutoff - g.kickoff).total_seconds() / 86400 for g in source],
        [(g.home, g.away, g.location) for g in targets],
        120,
    )


def predict(model, values):
    vector = [
        (values[col] - model["scaling"][col][0]) / model["scaling"][col][1]
        if col in model["scaling"] and model["scaling"][col][1]
        else (0.0 if col in model["scaling"] else values[col])
        for col in model["columns"]
    ]
    return float(expit(np.dot(vector, model["coef"]) + model["intercept"]))


def verify_fit(matrix, labels, fit):
    matrix = np.asarray(matrix)
    coef = np.array(fit["coef"])
    errors = expit(matrix @ coef + fit["intercept"]) - labels
    gradient = matrix.T @ errors + coef / 0.01
    if max(abs(errors.sum()), np.max(np.abs(gradient))) / len(labels) > 2e-7:
        raise CoverageError(
            "Frozen coefficients fail the independent logistic optimality check."
        )


def freeze(folder=FOLDER):
    config = read_json(CONFIG)
    approvals(config)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", APPROVAL, revision], check=True)
    folder.mkdir(exist_ok=False)
    snapshot = verified_a06()
    source = fingerprint(snapshot / "manifest.json")
    with (
        closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
        closing(readonly(snapshot / "results.sqlite3")) as historical,
        threadpool_limits(limits=1, user_api="blas"),
    ):
        cand, _, rows, fixtures, settings, features, scopes = preflight(
            inputs, historical, folder, source
        )
        keys = sorted(rows)
        labels = np.array([int(a > b) for a, b in map(cand.score, keys)])
        for policy in POLICIES:
            baseline, dynamic = settings[policy]
            if (baseline[0][2023], dynamic[0][2023], dynamic[2][2023], TEAM_PENALTY) != (
                0.01,
                0.01,
                120,
                8,
            ):
                raise CoverageError("Frozen 2023 settings differ from approval.")
            history, _ = scopes[policy]
            frame = features[policy]
            ratings = {}
            for game in keys:
                target = fixtures[game]
                if target.slate not in ratings:
                    batch = [g for g in frame if fixtures[g].slate == target.slate]
                    values = points(
                        fixtures,
                        history[target.slate],
                        cand.score,
                        [fixtures[g] for g in batch],
                        datetime.fromisoformat(target.cutoff),
                    )
                    ratings[target.slate] = dict(zip(batch, values, strict=True))
            training = tuple(frame[g] for g in keys)
            fits = {}
            for arm, columns in ARMS.items():
                groups = ScheduleGroup(added=columns[len(BASE) :])
                if arm == "dynamic":
                    from dataclasses import replace

                    training = tuple(
                        replace(
                            row,
                            values=row.values
                            | dict(
                                zip(
                                    NEW_COLUMNS,
                                    ratings[fixtures[row.key.game_id].slate][row.key.game_id],
                                    strict=True,
                                )
                            ),
                        )
                        for row in training
                    )
                scaling = fit_scaling(training, columns)
                matrix = tuple(transform(row, groups, scaling) for row in training)
                model = fit_estimator(matrix, tuple(labels), 0.01)
                payload = {
                    "columns": columns,
                    "C": 0.01,
                    "scaling": scaling,
                    "coef": model.coef_[0].tolist(),
                    "intercept": float(model.intercept_[0]),
                }
                verify_fit(matrix, labels, payload)
                probabilities = [predict(payload, row.values) for row in training]
                np.testing.assert_allclose(
                    probabilities, model.predict_proba(matrix)[:, 1], rtol=0, atol=1e-14
                )
                payload["design_sha256"] = sha256(
                    np.asarray(matrix, dtype="<f8").tobytes()
                ).hexdigest()
                fits[arm] = payload
            write_record(
                folder / f"{policy}.json",
                {
                    "snapshot": A06,
                    "policy": policy,
                    "models": fits,
                    "reference": float(labels.mean()),
                    "training": [[game, rows[game]["cutoff_utc"]] for game in keys],
                    "labels_sha256": sha256(bytes(map(int, labels))).hexdigest(),
                    "verification": "independent logistic optimality and frozen probability replay",
                },
            )
    write_record(
        folder / "method.json",
        {
            "config": config,
            "snapshot": A06,
            "revision": revision,
            "source": source,
            "learner": SETTINGS,
            "days": 120,
            "franchise_penalty": 8,
            "packages": {
                name: version(name) for name in ("numpy", "scipy", "scikit-learn", "polars")
            },
        },
    )
    write_record(
        folder / "fit_seal.json",
        {
            "status": "verified",
            "snapshot": A06,
            "reviewed_revision": APPROVAL,
            "files": {name: fingerprint(folder / name) for name in FREEZE_FILES},
        },
    )
    verify_gate(folder)


def verify_gate(folder=FOLDER):
    config = read_json(CONFIG)
    approvals(config, access=True)
    seal = read_json(folder / "fit_seal.json")
    if (seal["status"], seal["snapshot"], seal["reviewed_revision"]) != (
        "verified",
        A06,
        APPROVAL,
    ):
        raise CoverageError("Require the verified A06-only Version 1 freeze.")
    verify_files(folder, seal["files"], FREEZE_FILES)
    spec = read_json(folder / "method.json")
    if spec["config"] != config or spec["snapshot"] != A06:
        raise CoverageError("Frozen method or approvals differ.")
    rows = read_json(REDUCED / "reduced_rows.json")
    if spec["source"] != fingerprint(verified_a06() / "manifest.json") or len(rows) != 2743:
        raise CoverageError("Frozen A06 input identity differs.")
    for policy in POLICIES:
        item = read_json(folder / f"{policy}.json")
        if item["training"] != [[game, rows[game]["cutoff_utc"]] for game in sorted(rows)]:
            raise CoverageError("Frozen fitting membership differs.")
        if (
            item["policy"] != policy
            or item["snapshot"] != A06
            or set(item["models"]) != set(ARMS)
        ):
            raise CoverageError("Frozen fit scope differs.")
    return seal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "verify"))
    if parser.parse_args().stage == "freeze":
        freeze()
    else:
        print(verify_gate())


if __name__ == "__main__":
    main()

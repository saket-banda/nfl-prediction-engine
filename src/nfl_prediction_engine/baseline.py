"""Fit and score Model B on the approved revised A06 development calendar."""

import argparse
import json
import re
import subprocess
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
from math import exp, isfinite
from os import link
from pathlib import Path
from tempfile import NamedTemporaryFile

from threadpoolctl import threadpool_limits

from .audit_inputs import YEARS
from .fold_audit import key_hash
from .p01 import A06, OUTER_START, RECENT_START, CandidateInputs, CoverageError, verified_a06
from .p01_development import prepare, tracking
from .p01_logistic import SETTINGS, fit_estimator, fit_logistic
from .p01_scoring import probability_summary
from .p01_selection import BASE, Groups, P01Study, fit_scaling, transform
from .retrospective import readonly
from .timing import install

OUTPUT = Path("artifacts/baseline")
POLICY = "primary"
STUDY = "retrospective"
EVIDENCE = "revised_only"
SCHEMA = 1


def _json(value: dict) -> str:
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _model_version(payload: dict) -> str:
    return "B-" + sha256(_json(payload).encode()).hexdigest()


def write_record(path: Path, record: dict) -> None:
    """Publish a complete local record once, preserving its timestamp on retry."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=path.parent) as stage:
        stage.write(_json(record) + "\n")
        stage.flush()
        try:
            link(stage.name, path)
        except FileExistsError:
            existing = json.loads(path.read_text())
            if {k: v for k, v in existing.items() if k != "generated_at_utc"} != {
                k: v for k, v in record.items() if k != "generated_at_utc"
            }:
                raise ValueError(f"Existing record differs: {path}") from None


@contextmanager
def _a06():
    snapshot = verified_a06()
    with (
        closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
        closing(readonly(snapshot / "results.sqlite3")) as results,
        threadpool_limits(limits=1, user_api="blas"),
    ):
        yield inputs, results


def fit_baseline(study: P01Study, selection, week: int, revision: str) -> dict:
    """Freeze training-only preprocessing and the fitted B coefficients as JSON."""
    ((arm, trial),) = selection.arms
    if (
        arm != "B"
        or trial.groups != Groups()
        or (selection.snapshot, selection.policy) != (A06, POLICY)
        or (study.candidate.version, study.policy) != (A06, POLICY)
    ):
        raise ValueError("Require a B-only selection on primary A06.")
    targets, training, labels = study.fold(selection.season, week)
    groups = trial.groups
    scaling = fit_scaling(training, BASE)
    design = tuple(transform(row, groups, scaling) for row in training)
    model = fit_estimator(design, labels, trial.penalty)
    payload = {
        "schema": SCHEMA,
        "arm": "B",
        "study": STUDY,
        "evidence": EVIDENCE,
        "snapshot": A06,
        "policy": POLICY,
        "git_revision": revision,
        "sklearn_version": version("scikit-learn"),
        "learner_settings": SETTINGS,
        "columns": list(BASE),
        "season": selection.season,
        "week": week,
        "cutoff_utc": targets[0].key.cutoff_utc,
        "annual_selection": asdict(selection),
        "training_games": len(training),
        "training_keys_sha256": key_hash(frozenset(row.key.game_id for row in training)),
        "training_reference_probability": sum(labels) / len(labels),
        "scaling": {name: list(pair) for name, pair in scaling.items()},
        "coefficients": model.coef_[0].tolist(),
        "intercept": float(model.intercept_[0]),
    }
    # Normalize dataclass tuples to the JSON representation used by readers and retries.
    payload = json.loads(_json(payload))
    return payload | {"model_version": _model_version(payload)}


def _validate_model(model: dict) -> None:
    version = model.get("model_version")
    payload = {k: v for k, v in model.items() if k != "model_version"}
    if version != _model_version(payload) or (
        model["schema"],
        model["arm"],
        model["study"],
        model["evidence"],
        model["snapshot"],
        model["policy"],
        model["columns"],
    ) != (SCHEMA, "B", STUDY, EVIDENCE, A06, POLICY, list(BASE)):
        raise ValueError("Unexpected or modified baseline model artifact.")
    if not (
        len(model["coefficients"]) == len(BASE)
        and all(isfinite(x) for x in (*model["coefficients"], model["intercept"]))
        and set(model["scaling"]) == set(BASE) - {"neutral_site"}
        and all(
            isfinite(center) and isfinite(spread) and spread >= 0
            for center, spread in model["scaling"].values()
        )
    ):
        raise ValueError("Invalid baseline coefficients or scaling.")


def _probability(model: dict, row, groups=None) -> float:
    inputs = transform(row, groups if groups is not None else Groups(), model["scaling"])
    logit = model["intercept"] + sum(
        coefficient * value
        for coefficient, value in zip(model["coefficients"], inputs, strict=True)
    )
    if not isfinite(logit):
        raise CoverageError(f"Invalid logit for {row.key}.")
    if logit >= 0:
        return 1 / (1 + exp(-logit))
    odds = exp(logit)
    return odds / (1 + odds)


def score_slate(candidate: CandidateInputs, model: dict, season: int, week: int) -> dict:
    """Score one complete pinned slate with its own previously frozen model."""
    _validate_model(model)
    if (model["season"], model["week"], candidate.version) != (season, week, A06):
        raise CoverageError("The weekly fit must match the requested A06 slate.")
    fixtures = {
        game: (cutoff, kickoff, home, away)
        for game, cutoff, kickoff, home, away in candidate.inputs.execute(
            """SELECT game_id,cutoff_utc,kickoff_utc,home_team,away_team FROM targets
               WHERE season=? AND week=? ORDER BY game_id""",
            (season, week),
        )
    }
    if not fixtures or {row[0] for row in fixtures.values()} != {model["cutoff_utc"]}:
        raise CoverageError("The model cutoff must match the complete pinned slate.")
    generated = datetime.now(UTC).isoformat()
    predictions = []
    seen = set()
    for key, row, error in candidate.features(POLICY, season, week):
        game = key.game_id
        if error or game not in fixtures or game in seen or row is None:
            raise CoverageError(f"Invalid slate feature row for {key}: {error}")
        cutoff, kickoff, home, away = fixtures[game]
        if row.key != key or (key.snapshot, key.policy, key.cutoff_utc) != (
            A06,
            POLICY,
            cutoff,
        ):
            raise CoverageError(f"Unexpected feature identity for {key}.")
        probability = _probability(model, row)
        predictions.append(
            {
                "game_id": game,
                "kickoff_utc": kickoff,
                "home_team": home,
                "away_team": away,
                "home_win_probability": probability,
                "predicted_winner": home if probability >= 0.5 else away,
            }
        )
        seen.add(game)
    if seen != fixtures.keys():
        raise CoverageError("Some games in the pinned slate have no prediction.")
    return {
        "schema": SCHEMA,
        "study": STUDY,
        "evidence": EVIDENCE,
        "snapshot": A06,
        "policy": POLICY,
        "season": season,
        "week": week,
        "cutoff_utc": model["cutoff_utc"],
        "generated_at_utc": generated,
        "model_version": model["model_version"],
        "predictions": predictions,
    }


def _summary(rows: list[tuple[dict, tuple[int, int]]]) -> dict:
    report = probability_summary(
        [
            (prediction["home_win_probability"], int(home > away))
            for prediction, (home, away) in rows
        ]
    )
    winners = [
        (
            prediction["predicted_winner"],
            prediction["home_team"] if home > away else prediction["away_team"],
        )
        for prediction, (home, away) in rows
        if home != away
    ]
    correct = sum(pick == winner for pick, winner in winners)
    return report | {
        "correct_winner_picks": correct,
        "decided_games": len(winners),
        "tied_games": len(rows) - len(winners),
        "winner_accuracy": correct / len(winners) if winners else None,
    }


def _week_folder(folder: Path, season: int, week: int) -> Path:
    return folder / f"{season}-W{week:02}"


def rehearse(folder: Path, run_id: str, revision: str) -> dict:
    folder.mkdir(parents=True, exist_ok=False)
    try:
        with (
            _a06() as (inputs, results),
            tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06-baseline",
                arms=("B",),
                policies=(POLICY,),
            ) as (client, runs),
        ):
            candidate, features, calendar = prepare(inputs, results, A06)
            study = P01Study(candidate, features, POLICY, fit_logistic)
            for season in sorted({season for season, _ in calendar}):
                print(f"B {season}: select penalty and score weekly slates", flush=True)
                selection = study.select(season, baseline_only=True)
                for year, week in calendar:
                    if year == season:
                        slate = _week_folder(folder, year, week)
                        model = fit_baseline(study, selection, week, revision)
                        write_record(slate / "model.json", model)
                        saved = json.loads((slate / "model.json").read_text())
                        write_record(
                            slate / "predictions.json",
                            score_slate(candidate, saved, year, week),
                        )

            by_year = {}
            verified = []
            for (year, week), targets in calendar.items():
                slate = _week_folder(folder, year, week)
                forecast = json.loads((slate / "predictions.json").read_text())
                model = json.loads((slate / "model.json").read_text())
                predictions = forecast["predictions"]
                keys = {row["game_id"]: forecast["cutoff_utc"] for row in predictions}
                if (
                    keys != targets
                    or len(predictions) != len(targets)
                    or (forecast["season"], forecast["week"]) != (year, week)
                    or forecast["model_version"] != model["model_version"]
                    or any(not 0 <= row["home_win_probability"] <= 1 for row in predictions)
                ):
                    raise CoverageError(f"Persisted slate failed verification: {year} W{week}.")
                verified.append((year, predictions))
            for year, predictions in verified:
                by_year.setdefault(year, []).extend(
                    (row, candidate.score(row["game_id"])) for row in predictions
                )

            report = {
                "study": STUDY,
                "evidence": EVIDENCE,
                "snapshot": A06,
                "policy": POLICY,
                "git_revision": revision,
                "weeks": len(verified),
                "development": _summary([row for rows in by_year.values() for row in rows]),
                "recent": _summary(
                    [
                        row
                        for year, rows in by_year.items()
                        if year >= RECENT_START
                        for row in rows
                    ]
                ),
                "seasons": {str(year): _summary(rows) for year, rows in by_year.items()},
            }
            write_record(folder / "results.json", report)
            mlflow_id = runs[POLICY]["B"]
            for period in ("development", "recent"):
                for metric in ("winner_accuracy", "log_loss", "brier", "games"):
                    client.log_metric(mlflow_id, f"{period}_{metric}", report[period][metric])
            client.log_artifact(mlflow_id, str(folder / "results.json"))
    except Exception as error:
        write_record(folder / "status.json", {"status": "failed", "error": str(error)})
        raise
    write_record(folder / "status.json", {"status": "finished"})
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("fit", "score", "rehearse"):
        command = commands.add_parser(name)
        command.add_argument("run_id")
        if name != "rehearse":
            command.add_argument("season", type=int, choices=range(OUTER_START, YEARS.stop))
            command.add_argument("week", type=int, choices=range(1, 19))
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.run_id):
        parser.error("Use a run ID of up to 64 letters, digits, underscores or hyphens.")
    folder = OUTPUT / args.run_id
    if args.command != "score":
        if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
            parser.error("Commit the workflow before fitting on A06.")
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        if args.command == "rehearse":
            rehearse(folder, args.run_id, revision)
            print(folder / "results.json")
            return
    slate = _week_folder(folder, args.season, args.week)
    with _a06() as (inputs, results):
        if args.command == "fit":
            candidate, features, calendar = prepare(inputs, results, A06)
            if (args.season, args.week) not in calendar:
                parser.error("That slate is absent from the pinned development calendar.")
            study = P01Study(candidate, features, POLICY, fit_logistic)
            selection = study.select(args.season, baseline_only=True)
            model = fit_baseline(study, selection, args.week, revision)
            path = slate / "model.json"
            write_record(path, model)
        else:
            model = json.loads((slate / "model.json").read_text())
            install(inputs, A06)
            forecast = score_slate(
                CandidateInputs(inputs, results, A06), model, args.season, args.week
            )
            path = slate / "predictions.json"
            write_record(path, forecast)
    print(path)


if __name__ == "__main__":
    main()

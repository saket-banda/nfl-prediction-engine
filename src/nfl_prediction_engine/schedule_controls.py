"""Verify selected and sealed raw-feature controls for the schedule comparison."""

import json
from contextlib import closing
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from platform import machine, python_version
from statistics import mean

from .development_comparison import P01, P01_RUN, check_probabilities, frozen_controls
from .p01 import A06, CoverageError
from .p01_selection import PENALTIES, Groups, _log_loss
from .retrospective import fingerprint, readonly
from .xgboost_comparison import GRID, PARAMETERS, Setting, choose
from .xgboost_controls import annual_inner, baseline_selections, check_inner_slates, read_json

XGB_RUN = Path("artifacts/xgboost/xgb-a06-01")
XGB_REVISION = "e943b5db0379dd97ce6e035ccdcad5fbf636bf86"
MODEL_PACKAGES = ("numpy", "scipy", "scikit-learn", "threadpoolctl", "xgboost", "mlflow")


def verify_runtime(manifest: dict, source: Path = XGB_RUN) -> dict:
    record = read_json(source / "provenance.json")
    if (
        read_json(source / "status.json")["status"] != "finished"
        or read_json(source / "outer_seal.json")["snapshot"] != A06
        or (record["snapshot"], record["source_manifest"], record["run_id"])
        != (A06, manifest, source.name)
        or record["git_revision"] != XGB_REVISION
        or (record["study"], record["evidence"]) != ("retrospective", "revised_only")
        or any(record["parameters"][param] != value for param, value in PARAMETERS.items())
        or record["runtime"]["python"] != python_version()
        or record["runtime"]["architecture"] != machine()
        or any(record["packages"][name] != version(name) for name in MODEL_PACKAGES)
    ):
        raise CoverageError("The sealed XGBoost control or its learner runtime differs.")
    return record["runtime"]


def verify_logistic_selections(policy, calendar, folds, years, score) -> dict:
    recorded = baseline_selections(policy, folds, years)
    group = json.dumps(asdict(Groups()), sort_keys=True, separators=(",", ":"))
    with closing(readonly(P01 / "predictions.sqlite3")) as db:
        for year in sorted(years):
            expected = {str(y): {} for y in range(year - 3, year)}
            for slate in annual_inner(calendar, folds, year):
                expected[str(slate[0])].update(calendar[slate])
            rows = db.execute(
                """SELECT c,payload_json FROM p01_records
                   WHERE run_id=? AND policy=? AND season=? AND kind='inner_predictions'
                       AND candidate=? ORDER BY c""",
                (P01_RUN, policy, year, group),
            ).fetchall()
            if tuple(c for c, _ in rows) != PENALTIES:
                raise CoverageError(f"Invalid raw logistic trial grid for {policy} {year}.")
            losses = {}
            for penalty, payload in rows:
                by_year = json.loads(payload)
                if by_year.keys() != expected.keys():
                    raise CoverageError(f"Invalid logistic inner seasons for {policy} {year}.")
                trials = []
                for season, forecasts in by_year.items():
                    cutoffs = {row["game_id"]: row["cutoff_utc"] for row in forecasts}
                    if len(cutoffs) != len(forecasts) or cutoffs != expected[season]:
                        raise CoverageError("Frozen logistic inner targets or cutoffs differ.")
                    check_probabilities(
                        {row["game_id"]: row["home_win_probability"] for row in forecasts},
                        cutoffs,
                    )
                    trials.extend(forecasts)
                losses[penalty] = mean(
                    _log_loss(row["home_win_probability"], int(home > away))
                    for row in trials
                    for home, away in (score(row["game_id"]),)
                )
            if min(losses, key=lambda c: (losses[c], c)) != recorded[year]:
                raise CoverageError(f"Frozen logistic selection differs for {policy} {year}.")
    return recorded


def verify_tree_selection(source, year, calendar, folds, score) -> tuple[Setting, dict]:
    inner = source / "XGB_B" / "inner_predictions" / f"{year}.json"
    selection = source / "XGB_B" / "annual_selections" / f"{year}.json"
    forecasts = read_json(inner)
    recorded = read_json(selection)
    cutoff = folds[year, 1]["cutoff_utc"]
    expected = annual_inner(calendar, folds, year)
    trials = forecasts["trials"]
    if cutoff != forecasts["selection_cutoff_utc"] or [
        dict((key, value) for key, value in trial.items() if key != "slates")
        for trial in trials
    ] != [asdict(setting) for setting in GRID]:
        raise CoverageError(f"Invalid frozen tree trial grid for {year}.")
    for trial in trials:
        check_inner_slates(trial["slates"], expected, calendar)
    losses = [
        {key: value for key, value in trial.items() if key != "slates"}
        | {
            "log_loss": mean(
                _log_loss(p, int(home > away))
                for slate in trial["slates"]
                for game, p in slate["probabilities"].items()
                for home, away in (score(game),)
            ),
        }
        for trial in trials
    ]
    selected = choose(losses)
    if recorded != {
        "cutoff_utc": cutoff,
        "inner_forecasts": fingerprint(inner),
        "selected": selected,
        "trials": losses,
    }:
        raise CoverageError(f"Frozen tree selection differs for {year}.")
    return (
        Setting(selected["max_depth"], selected["rounds"], selected["min_child_weight"]),
        {"inner": fingerprint(inner), "selection": fingerprint(selection)},
    )


def controls(policy, calendar, outer, folds, score, source: Path = XGB_RUN):
    years = {year for year, _ in outer}
    logistic_penalties = verify_logistic_selections(policy, calendar, folds, years, score)
    tree_settings, selections = {}, {}
    policy_folder = source / policy
    for year in sorted(years):
        tree_settings[year], selections[str(year)] = verify_tree_selection(
            policy_folder, year, calendar, folds, score
        )
    logistic, evidence = frozen_controls(outer, include_reference=False, policy=policy)
    sealed = read_json(source / "outer_seal.json")["files"][policy]
    names = {f"{year}-W{week:02}.json" for year, week in outer}
    if set(sealed) != names:
        raise CoverageError("The sealed tree control calendar differs from B.")
    previous = read_json(source / "comparator_verification.json")["policies"][policy]
    if any(previous[key] != value for key, value in evidence.items()):
        raise CoverageError("The registered B and tree control source fingerprints differ.")
    frozen = {}
    for (year, week), keys in outer.items():
        name = f"{year}-W{week:02}.json"
        path = policy_folder / "outer_predictions" / name
        row = read_json(path)
        if (
            fingerprint(path) != sealed[name]
            or (row["snapshot"], row["policy"], row["season"], row["week"])
            != (A06, policy, year, week)
            or row["target_cutoffs"] != keys
            or row["settings"]["XGB_B"] != asdict(tree_settings[year])
            or row["arms"]["B"] != logistic[year, week]["B"]
        ):
            raise CoverageError(f"Invalid sealed tree control for {policy} {year} W{week}.")
        check_probabilities(row["arms"]["XGB_B"], keys)
        frozen[year, week] = {
            "logistic_B": logistic[year, week]["B"],
            "xgboost_B": row["arms"]["XGB_B"],
        }
    return (
        logistic_penalties,
        tree_settings,
        frozen,
        evidence
        | {
            "tree_run": source.name,
            "tree_provenance": fingerprint(source / "provenance.json"),
            "tree_seal": fingerprint(source / "outer_seal.json"),
            "tree_annual_selections": selections,
            "tree_forecasts": sealed,
        },
    )

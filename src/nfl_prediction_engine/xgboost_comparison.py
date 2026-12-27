"""Run the owner-approved, local A06 XGBoost development comparison."""

import json
import subprocess
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from fcntl import LOCK_EX, LOCK_NB, flock
from functools import cache, partial
from importlib.metadata import distributions
from itertools import product
from pathlib import Path
from platform import machine, python_version
from statistics import mean

from threadpoolctl import threadpool_limits

from .baseline import write_record
from .development_comparison import check_probabilities
from .p01 import A06, CoverageError, result_score, verified_a06
from .p01_development import tracking
from .p01_scoring import BOOTSTRAP_SEED
from .p01_selection import _log_loss
from .retrospective import fingerprint, readonly
from .team_form_comparison import run_cli
from .timing import POLICIES
from .xgboost_controls import (
    MATCHES,
    annual_inner,
    check_inner_slates,
    prepare_policy,
    read_json,
)
from .xgboost_evaluation import evaluate, reliability_plot

OUTPUT = Path("artifacts/xgboost")
PROTOCOL = "8621666f173a1345a67536b1344e8e3f3bf868be"
PIPELINE = "0e7c20b"
XGBOOST_VERSION = "3.2.0"
PARAMETERS = {
    "booster": "gbtree",
    "objective": "binary:logistic",
    "tree_method": "hist",
    "device": "cpu",
    "nthread": 1,
    "eta": 0.05,
    "lambda": 5,
    "alpha": 0,
    "gamma": 0,
    "subsample": 1,
    "colsample_bytree": 1,
    "colsample_bylevel": 1,
    "colsample_bynode": 1,
    "seed": BOOTSTRAP_SEED,
    "validate_parameters": True,
}


@dataclass(frozen=True)
class Setting:
    max_depth: int
    rounds: int
    min_child_weight: int


GRID = tuple(Setting(*row) for row in product((1, 2), (100, 200), (5, 15)))


def now() -> str:
    return datetime.now(UTC).isoformat()


def choose(trials: list[dict]) -> dict:
    return min(
        trials,
        key=lambda row: (
            row["log_loss"],
            row["max_depth"],
            row["rounds"],
            -row["min_child_weight"],
        ),
    )


def fit_grid(xgb, matrix, settings: tuple[Setting, ...], examples: dict) -> dict:
    train = xgb.DMatrix(matrix.training, label=matrix.labels, nthread=1)
    target = xgb.DMatrix(matrix.targets, nthread=1)
    by_shape = {}
    for setting in settings:
        by_shape.setdefault((setting.max_depth, setting.min_child_weight), []).append(setting)
    forecasts = {}
    for (depth, weight), trials in by_shape.items():
        # Fixed rounds and learning rate allow scoring the same path at both checkpoints.
        model = xgb.train(
            PARAMETERS | {"max_depth": depth, "min_child_weight": weight},
            train,
            num_boost_round=max(setting.rounds for setting in trials),
        )
        for setting in trials:
            p = model.predict(target, iteration_range=(0, setting.rounds))
            forecasts[setting] = dict(zip(matrix.games, map(float, p), strict=True))
        example = f"depth_{depth}_min_child_weight_{weight}"
        if example not in examples:
            examples[example] = json.loads(model.save_config())
    return forecasts


def select(
    folder: Path,
    season: int,
    cutoff: str,
    slates,
    calendar,
    predictions,
    score,
) -> Setting:
    path = folder / "inner_predictions" / f"{season}.json"
    write_record(
        path,
        {
            "generated_at_utc": now(),
            "selection_cutoff_utc": cutoff,
            "trials": [
                asdict(setting)
                | {
                    "slates": [
                        {
                            "season": year,
                            "week": week,
                            "cutoff_utc": next(iter(calendar[year, week].values())),
                            "probabilities": predictions[year, week][setting],
                        }
                        for year, week in slates
                    ],
                }
                for setting in GRID
            ],
        },
    )
    saved = read_json(path)
    trials = saved["trials"]
    if saved["selection_cutoff_utc"] != cutoff or [
        Setting(row["max_depth"], row["rounds"], row["min_child_weight"]) for row in trials
    ] != list(GRID):
        raise CoverageError(f"Invalid persisted tree selection budget at the {season} opener.")
    for trial in trials:
        check_inner_slates(trial["slates"], slates, calendar)
    losses = [
        {key: value for key, value in row.items() if key != "slates"}
        | {
            "log_loss": mean(
                _log_loss(p, int(home > away))
                for week in row["slates"]
                for game, p in week["probabilities"].items()
                for home, away in (score(game),)
            ),
        }
        for row in trials
    ]
    winner = choose(losses)
    write_record(
        folder / "annual_selections" / f"{season}.json",
        {
            "cutoff_utc": cutoff,
            "trials": losses,
            "selected": winner,
            "inner_forecasts": fingerprint(path),
        },
    )
    return Setting(winner["max_depth"], winner["rounds"], winner["min_child_weight"])


def forecast_policy(xgb, folder: Path, policy: str, preflight) -> None:
    examples = {}

    @cache
    def inner_fit(slate, half_life):
        return fit_grid(xgb, preflight.designs[half_life, slate], GRID, examples)

    for year in sorted({year for year, _ in preflight.outer}):
        cutoff = preflight.folds[year, 1]["cutoff_utc"]
        slates = annual_inner(preflight.all_slates, preflight.folds, year)
        parameters = {}
        for arm, half_life in zip(MATCHES, (None, preflight.half_lives[year]), strict=True):
            annual = {slate: inner_fit(slate, half_life) for slate in slates}
            setting = select(
                folder / arm,
                year,
                cutoff,
                slates,
                preflight.all_slates,
                annual,
                preflight.score,
            )
            parameters[arm] = (half_life, setting)
        for slate, targets in preflight.outer.items():
            season, week = slate
            if season != year:
                continue
            forecasts = dict(preflight.controls[slate])
            for arm, (half_life, setting) in parameters.items():
                forecasts[arm] = fit_grid(
                    xgb, preflight.designs[half_life, slate], (setting,), examples
                )[setting]
                check_probabilities(forecasts[arm], targets)
            write_record(
                folder / "outer_predictions" / f"{year}-W{week:02}.json",
                {
                    "snapshot": A06,
                    "policy": policy,
                    "season": season,
                    "week": week,
                    "generated_at_utc": now(),
                    "target_cutoffs": targets,
                    "feature_half_life_days": preflight.half_lives[year],
                    "settings": {
                        arm: asdict(setting) for arm, (_, setting) in parameters.items()
                    },
                    "arms": forecasts,
                },
            )
        print(f"{policy} {year}: eight-setting selections and matched slates saved", flush=True)
    write_record(folder / "resolved_booster_examples.json", examples)
    inner_fit.cache_clear()


def record_results(folder: Path, client, run_ids: dict, report: dict) -> None:
    for policy, runs in run_ids.items():
        for arm, run_id in runs.items():
            results = report["policies"][policy]["development"]
            for metric in ("log_loss", "brier", "winner_accuracy"):
                client.log_metric(run_id, metric, results["arms"][arm][metric])
            contrast_name = f"{arm}_minus_{MATCHES[arm]}"
            contrast = results["contrasts"][contrast_name]["log_loss"]
            client.log_metric(run_id, "paired_log_loss_difference", contrast["mean"])
            client.log_metric(
                run_id, "passed_log_loss_screen", int(report["screens"][policy][contrast_name])
            )
            for artifact in (
                "provenance.json",
                "comparator_verification.json",
                "outer_seal.json",
                "results.json",
                "calibration.png",
            ):
                client.log_artifact(run_id, str(folder / artifact))


def execute(run_id: str, revision: str, folder: Path) -> None:
    import xgboost as xgb

    if xgb.__version__ != XGBOOST_VERSION:
        raise RuntimeError(f"Require the pinned XGBoost {XGBOOST_VERSION} runtime.")
    subprocess.run(["git", "merge-base", "--is-ancestor", PROTOCOL, revision], check=True)
    folder.mkdir(exist_ok=False)
    params = PARAMETERS | {"grid": json.dumps([asdict(setting) for setting in GRID])}
    try:
        snapshot = verified_a06()
        manifest = fingerprint(snapshot / "manifest.json")
        write_record(
            folder / "provenance.json",
            {
                "study": "retrospective",
                "evidence": "revised_only",
                "snapshot": A06,
                "source_manifest": manifest,
                "run_id": run_id,
                "git_revision": revision,
                "protocol_approval": PROTOCOL,
                "pipeline_approval": PIPELINE,
                "generated_at_utc": now(),
                "parameters": params,
                "runtime": {
                    "python": python_version(),
                    "architecture": machine(),
                    "xgboost_build": xgb.build_info(),
                },
                "packages": {dist.metadata["Name"]: dist.version for dist in distributions()},
            },
        )
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as primary_inputs,
            closing(readonly(snapshot / "inputs.sqlite3")) as lagged_inputs,
            closing(readonly(snapshot / "results.sqlite3")) as historical_results,
            threadpool_limits(limits=1, user_api="blas"),
            tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=tuple(MATCHES),
                study="XGBoost",
                model_params=params | {"protocol": PROTOCOL},
            ) as (client, run_ids),
        ):
            prepared = {}
            for policy, inputs in zip(POLICIES, (primary_inputs, lagged_inputs), strict=True):
                print(
                    f"{policy}: verifying A06 features, folds and frozen comparators",
                    flush=True,
                )
                prepared[policy] = prepare_policy(
                    inputs,
                    historical_results,
                    manifest,
                    folder / policy,
                    policy,
                )
            calendars = {policy: inputs.outer for policy, inputs in prepared.items()}
            if calendars["primary"] != calendars["sensitivity"]:
                raise CoverageError(
                    "Outer target keys or cutoffs disagree between timing policies."
                )
            write_record(
                folder / "comparator_verification.json",
                {
                    "snapshot": A06,
                    "policies": {
                        policy: inputs.fingerprints for policy, inputs in prepared.items()
                    },
                },
            )
            for policy, inputs in prepared.items():
                forecast_policy(xgb, folder / policy, policy, inputs)
            with closing(readonly(snapshot / "results.sqlite3")) as evaluation_results:
                report = evaluate(folder, calendars, partial(result_score, evaluation_results))
            write_record(folder / "results.json", report)
            reliability_plot(folder / "calibration.png", report)
            record_results(folder, client, run_ids, report)
    except Exception as error:
        write_record(
            folder / "status.json",
            {"status": "failed", "ended_at_utc": now(), "error": str(error)},
        )
        raise
    write_record(folder / "status.json", {"status": "finished", "ended_at_utc": now()})


def run(run_id: str, revision: str, folder: Path) -> None:
    folder.parent.mkdir(parents=True, exist_ok=True)
    with (folder.parent / ".a06-run.lock").open("a") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        if next(folder.parent.glob("*/results.json"), None) is not None:
            raise ValueError("The registered outer evaluation already has a result.")
        execute(run_id, revision, folder)


if __name__ == "__main__":
    run_cli(run, OUTPUT, __doc__)

"""Run the approved matched EPA and success-rate experiment on reduced A06."""

import subprocess
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import asdict, replace
from datetime import datetime
from fcntl import LOCK_EX, LOCK_NB, flock
from hashlib import sha256
from importlib.metadata import distributions

import numpy as np
from threadpoolctl import threadpool_limits

from .baseline import write_record
from .development_comparison import check_probabilities
from .epa_features import (
    COLUMNS,
    PRIOR_COUNT,
    ROLES,
    SHAPE,
    expected_points,
    play_pool,
    state_totals,
)
from .epa_preflight import OUTPUT, collect_event_coverage
from .epa_reconciliation import PREFLIGHT, common_scopes, verify_folds
from .fold_audit import key_hash
from .p01 import (
    A06,
    OUTER_START,
    CandidateInputs,
    CoverageError,
    FeatureKey,
    FeatureRow,
    result_score,
    verified_a06,
)
from .p01_development import tracking
from .p01_logistic import SETTINGS, fit_estimator
from .p01_selection import BASE
from .retrospective import fingerprint, readonly
from .schedule_comparison import ScheduleGroup, log_runs
from .schedule_controls import XGB_RUN, verify_runtime
from .schedule_evaluation import FeaturePanel, evaluate, plot_reliability
from .team_form_comparison import frozen_b_folds, run_cli
from .timing import POLICIES
from .xgboost_comparison import GRID, PARAMETERS, Setting, fit_grid, now
from .xgboost_controls import baseline_selections, check_scope, design, read_json

APPROVAL = "c8f5d3d1dfb98a7b8ea0a9fa0e10545b203daef6"
REFERENCE = OUTPUT / "reconciliation-02"
CONTROL = OUTPUT.parent / "situational_efficiency/situational-a06-02"
PANEL = FeaturePanel(dict.fromkeys(COLUMNS, "B"), "EPA and success rate")
ALL_COLUMNS = tuple(column for cols in COLUMNS.values() for column in cols)


def annual_settings(policy, years):
    source = CONTROL / policy / "controls.json"
    control = read_json(source)
    frozen = frozen_b_folds(policy)
    penalties = baseline_selections(policy, frozen, years)
    previous = control["annual_settings"]
    if (
        read_json(CONTROL / "status.json")["status"] != "finished"
        or control["policy"] != policy
        or {int(year) for year in previous} != years
        or control["files"]["tree_provenance"] != fingerprint(XGB_RUN / "provenance.json")
    ):
        raise CoverageError("Frozen raw-B annual settings receipt differs.")
    trees = {}
    for year in sorted(years):
        path = XGB_RUN / policy / "XGB_B/annual_selections" / f"{year}.json"
        item = read_json(path)
        selected = Setting(**{name: item["selected"][name] for name in Setting.__annotations__})
        if (
            item["cutoff_utc"] != frozen[year, 1]["cutoff_utc"]
            or fingerprint(path)
            != control["files"]["tree_annual_selections"][str(year)]["selection"]
            or selected not in GRID
            or previous[str(year)]
            != {"logistic_C": penalties[year], "xgboost": asdict(selected)}
        ):
            raise CoverageError(f"Registered settings differ for {policy} {year}.")
        trees[year] = selected
    return penalties, trees, fingerprint(source)


def eligible_week(inputs, policy, year, week):
    return frozenset(
        game
        for (game,) in inputs.execute(
            """SELECT game_id FROM timing_history WHERE
           policy=? AND forecast_season=? AND forecast_week=?""",
            (policy, year, week),
        )
    )


def verify_training(candidate, rows, outer, outcomes):
    plans = {}
    for name, fold in outer.items():
        year, week = int(name[:4]), int(name[6:])
        cutoff = datetime.fromisoformat(fold["cutoff_utc"])
        selected = set(fold["training"])
        targets = set(fold["targets"])
        if (
            not targets
            or not selected
            or targets & selected
            or len(targets) != len(fold["targets"])
            or len(selected) != len(fold["training"])
            or not (targets | selected) <= outcomes
        ):
            raise CoverageError(f"Invalid reduced predictor fold {name}.")
        labels = tuple(int(a > b) for a, b in map(candidate.score, fold["training"]))
        if set(labels) != {0, 1}:
            raise CoverageError(f"Training labels lack a class in {name}.")
        for policy in POLICIES:
            matches = set()
            for game, own, fit in candidate.inputs.execute(
                """SELECT r.game_id, t.cutoff_utc, r.cutoff_utc FROM timing_result_keys r
                   JOIN timing_targets t ON t.policy=r.policy AND t.game_id=r.game_id
                       AND (t.season,t.week)=(r.source_season,r.source_week)
                   WHERE r.policy=? AND (r.forecast_season,r.forecast_week)=(?,?)""",
                (policy, year, week),
            ):
                if game in selected:
                    if (
                        game in matches
                        or datetime.fromisoformat(own)
                        != datetime.fromisoformat(rows[game]["cutoff_utc"])
                        or not datetime.fromisoformat(own)
                        < datetime.fromisoformat(fit)
                        == cutoff
                    ):
                        raise CoverageError(f"Unmatched training cutoff for {game} in {name}.")
                    matches.add(game)
            if matches != selected:
                raise CoverageError(f"Ineligible label keys for {policy} {name}.")
        plans[year, week] = (fold, labels)
    return plans


def preflight(inputs, historical, folder):
    check_scope(inputs, historical)
    saved = read_json(REFERENCE / "summary.json")
    evidence = {}
    events, coverage = collect_event_coverage(inputs, issue_evidence=evidence)
    quarantine = set(saved["quarantined_games"])
    if (
        coverage != read_json(PREFLIGHT / "result.json")["seasons"]
        or set(evidence) != quarantine
        or any(
            fingerprint(PREFLIGHT / name) != receipt
            for name, receipt in saved["preflight_receipts"].items()
        )
    ):
        raise CoverageError("Approved event-coverage evidence differs.")
    all_rows, rows = common_scopes(inputs, events, quarantine)
    folds = verify_folds(all_rows, rows)
    if rows != read_json(REFERENCE / "reduced_rows.json") or folds != read_json(
        REFERENCE / "reduced_folds.json"
    ):
        raise CoverageError("Reduced cohort diverges from the approval manifests.")
    outer = {name: fold for name, fold in folds.items() if int(name[:4]) >= OUTER_START}
    if (
        len(outer),
        sum(len(fold["targets"]) for fold in outer.values()),
        sum(
            len(fold["targets"]) for name, fold in outer.items() if name[:4] in ("2022", "2023")
        ),
    ) != (122, 1496, 478):
        raise CoverageError("Unexpected outer or recent reduced coverage.")
    candidate = CandidateInputs(inputs, historical, A06)
    outcomes = {game for (game,) in historical.execute("SELECT game_id FROM results")}
    plans = verify_training(candidate, rows, outer, outcomes)
    years = {year for year, _ in plans}
    settings = {policy: annual_settings(policy, years) for policy in POLICIES}
    fixtures = {
        game: (year, week, home, away, location)
        for game, year, week, home, away, location in inputs.execute(
            "SELECT game_id,season,week,home_franchise,away_franchise,location FROM games"
        )
    }
    team_coverage = defaultdict(Counter)
    retained_targets = {game for fold in outer.values() for game in fold["targets"]}
    for game, (year, _, home, away, _) in fixtures.items():
        if year >= OUTER_START:
            for team in (home, away):
                team_coverage[team]["original"] += 1
                team_coverage[team]["retained"] += int(game in retained_targets)
    used = set().union(*(set(fold["targets"] + fold["training"]) for fold, _ in plans.values()))
    features, totals, denominator_ranges = {}, {}, {}
    for policy in POLICIES:
        print(f"{policy}: verifying role denominators and own-cutoff feature keys", flush=True)
        features[policy] = {}
        by_week = defaultdict(list)
        for game in sorted(used):
            by_week[fixtures[game][:2]].append(game)
        denominators = defaultdict(list)
        for (year, week), games in by_week.items():
            history = candidate.history(policy, year, week)
            eligible = eligible_week(inputs, policy, year, week) - quarantine
            totals[policy, year, week] = eligible
            for game in games:
                _, _, home, away, location = fixtures[game]
                row = rows[game]
                expected = row["ep_scopes"][policy]
                focal = expected["focal"]
                excluded = set(focal["home"] + focal["away"])
                training = eligible - excluded
                if (
                    game in eligible
                    or not excluded <= eligible
                    or (len(training), key_hash(training))
                    != (expected["count"], expected["sha256"])
                ):
                    raise CoverageError(f"EP fitting membership differs for {policy} {game}.")
                values, fallbacks = {"neutral_site": int(location == "Neutral")}, []
                for side, team in (("home", home), ("away", away)):
                    history_rows = tuple(history[team])
                    if [item[0] for item in history_rows] != focal[side]:
                        raise CoverageError(f"Raw B and EPA histories differ for {game}.")
                    raw, flags = candidate.team_form(team, history_rows)
                    values.update({f"{side}_{name}": value for name, value in raw.items()})
                    fallbacks.extend(f"{side}_{name}" for name in flags)
                    for role in ROLES:
                        pool = play_pool(events, focal[side], team, role)
                        counts = np.bincount(pool.family, minlength=2)
                        denominators["pass"].append(int(counts[0]))
                        denominators["rush"].append(int(counts[1]))
                        denominators["series"].append(int(pool.series_count))
                if (
                    location not in ("Home", "Neutral")
                    or not np.isfinite([values[col] for col in BASE]).all()
                ):
                    raise CoverageError(f"Invalid raw B row for {game}.")
                key = FeatureKey(A06, policy, game, row["cutoff_utc"])
                features[policy][game] = FeatureRow(key, values, tuple(fallbacks))
        denominator_ranges[policy] = {
            name: [min(v), max(v)] for name, v in denominators.items()
        }
    report = {
        "status": "passed",
        "snapshot": A06,
        "approval": APPROVAL,
        "quarantined_games": sorted(quarantine),
        "approved_receipts": {
            name: fingerprint(REFERENCE / name)
            for name in ("summary.json", "reduced_rows.json", "reduced_folds.json")
        },
        "official_state_coverage": coverage,
        "rows_per_policy": len(used),
        "outer_games": 1496,
        "outer_weeks": 122,
        "recent_games": 478,
        "denominator_ranges": denominator_ranges,
        "outer_team_coverage": team_coverage,
        "class_counts": {
            f"{y}-W{w:02}": dict(Counter(labels)) for (y, w), (_, labels) in plans.items()
        },
        "ep_fits": 0,
        "game_predictor_fits": 0,
    }
    write_record(folder / "preflight.json", report)
    return events, rows, plans, settings, fixtures, features, totals


def build_features(events, rows, fixtures, features, eligible):
    state_counts = {
        game: state_totals(events[game].observations)
        for game in set().union(*eligible.values())
        if events[game].observations
    }
    fits = Counter()
    for policy, frame in features.items():
        tables = {}
        by_week = defaultdict(list)
        for game in frame:
            by_week[fixtures[game][:2]].append(game)
        for (year, week), games in by_week.items():
            history = eligible[policy, year, week]
            pooled = np.sum(
                [state_counts[key] for key in sorted(history) if key in state_counts], axis=0
            )
            for game in games:
                _, _, home, away, _ = fixtures[game]
                scope = rows[game]["ep_scopes"][policy]
                focal = scope["focal"]
                digest = scope["sha256"]
                if digest not in tables:
                    removed = set(focal["home"] + focal["away"])
                    subtracted = sum(
                        (state_counts[k] for k in sorted(removed) if k in state_counts),
                        start=np.zeros_like(pooled),
                    )
                    tables[digest] = expected_points(pooled - subtracted)
                    fits[policy] += 1
                values = {}
                for side, team in (("home", home), ("away", away)):
                    for role in ROLES:
                        summary = play_pool(events, focal[side], team, role).features(
                            tables[digest]
                        )
                        values.update(
                            {f"{side}_{role}_{name}": value for name, value in summary.items()}
                        )
                if (
                    set(values) != set(ALL_COLUMNS)
                    or not np.isfinite(list(values.values())).all()
                ):
                    raise CoverageError(f"Invalid feature vector for {policy} {game}.")
                frame[game] = replace(frame[game], values=frame[game].values | values)
        print(
            f"{policy}: {fits[policy]} cutoff-scoped EP tables and {len(frame)} feature rows",
            flush=True,
        )
    return dict(fits)


def forecast(
    xgb,
    folder,
    policy,
    features,
    plans,
    settings,
    *,
    groups=COLUMNS,
    annual_features=None,
    group_settings=None,
):
    all_columns = tuple(dict.fromkeys(col for columns in groups.values() for col in columns))
    penalties, trees, receipt = settings
    write_record(
        folder / policy / "controls.json",
        {
            "frozen_settings_receipt": receipt,
            "annual_settings": {
                str(year): {"logistic_C": penalties[year], "xgboost": asdict(trees[year])}
                for year in sorted(penalties)
            },
        },
    )
    examples, calendar = {}, {}
    for (year, week), (fold, labels) in plans.items():
        name = f"{year}-W{week:02}.json"
        frame = features if annual_features is None else annual_features(year)
        targets, training = (
            tuple(frame[game] for game in fold[key]) for key in ("targets", "training")
        )
        cutoff = {row.key.game_id: row.key.cutoff_utc for row in targets}
        calendar[year, week] = cutoff
        matrix, manifest = design((targets, training, labels), ScheduleGroup(added=all_columns))
        columns = manifest["columns"]
        if columns != list(BASE + all_columns) or not (
            np.isfinite(matrix.training).all() and np.isfinite(matrix.targets).all()
        ):
            raise CoverageError(f"Invalid ordered fold matrix at {name}.")
        forecasts, design_hashes, used_settings = {}, {}, {}
        for group, added in {"B": (), **groups}.items():
            indices = [columns.index(c) for c in (*BASE, *added)]
            arm = replace(
                matrix,
                training=np.ascontiguousarray(matrix.training[:, indices]),
                targets=np.ascontiguousarray(matrix.targets[:, indices]),
            )
            design_hashes[group] = {
                "columns": [columns[i] for i in indices],
                "training_sha256": sha256(arm.training.tobytes()).hexdigest(),
                "target_sha256": sha256(arm.targets.tobytes()).hexdigest(),
            }
            group_penalty, group_tree = (penalties[year], trees[year])
            if group_settings is not None and group in group_settings:
                other_penalties, other_trees = group_settings[group]
                group_penalty, group_tree = other_penalties[year], other_trees[year]
            used_settings[group] = {"logistic_C": group_penalty, "xgboost": asdict(group_tree)}
            logistic = fit_estimator(arm.training, arm.labels, group_penalty)
            forecasts[f"logistic_{group}"] = dict(
                zip(
                    arm.games,
                    map(float, logistic.predict_proba(arm.targets)[:, 1]),
                    strict=True,
                )
            )
            forecasts[f"xgboost_{group}"] = fit_grid(xgb, arm, (group_tree,), examples)[
                group_tree
            ]
        for probabilities in forecasts.values():
            check_probabilities(probabilities, cutoff)
        write_record(
            folder / policy / "designs" / name,
            manifest
            | {
                "ordered_training_keys": [
                    [row.key.game_id, row.key.cutoff_utc] for row in training
                ],
                "arms": design_hashes,
            },
        )
        write_record(
            folder / policy / "outer_predictions" / name,
            {
                "snapshot": A06,
                "policy": policy,
                "season": year,
                "week": week,
                "generated_at_utc": now(),
                "target_cutoffs": cutoff,
                "arms": forecasts,
                "settings": used_settings if group_settings is not None else used_settings["B"],
            },
        )
        if (year, week + 1) not in plans:
            print(f"{policy} {year}: all registered forecasts saved", flush=True)
    write_record(folder / policy / "resolved_booster_examples.json", examples)
    return calendar


def execute(run_id, revision, folder):
    import xgboost as xgb

    subprocess.run(["git", "merge-base", "--is-ancestor", APPROVAL, revision], check=True)
    folder.mkdir(exist_ok=False)
    try:
        snapshot = verified_a06()
        manifest = fingerprint(snapshot / "manifest.json")
        runtime = verify_runtime(manifest)
        with (
            closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
            closing(readonly(snapshot / "results.sqlite3")) as historical,
            threadpool_limits(limits=1, user_api="blas"),
        ):
            events, rows, plans, settings, fixtures, features, eligible = preflight(
                inputs, historical, folder
            )
            print("Preflight passed before fitting.", flush=True)
            params = {
                "protocol_approval": APPROVAL,
                "pipeline_approval": APPROVAL,
                "ep_prior_count": PRIOR_COUNT,
                "new_tuning_trials": 0,
            }
            write_record(
                folder / "provenance.json",
                {
                    "study": "retrospective",
                    "evidence": "revised_only",
                    "snapshot": A06,
                    "run_id": run_id,
                    "git_revision": revision,
                    "source_manifest": manifest,
                    "preflight": fingerprint(folder / "preflight.json"),
                    "runtime": runtime | {"current_xgboost_build": xgb.build_info()},
                    "packages": {
                        dist.metadata["Name"]: dist.version for dist in distributions()
                    },
                    "parameters": params
                    | {"state_shape": SHAPE, "logistic": SETTINGS, "xgboost": PARAMETERS},
                },
            )
            ep_fits = build_features(events, rows, fixtures, features, eligible)
            del events
            with tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=tuple(PANEL.feature_tests),
                study="ReducedEPA",
                model_params=params,
            ) as (client, ids):
                calendars = {
                    p: forecast(xgb, folder, p, features[p], plans, settings[p])
                    for p in POLICIES
                }
                with closing(readonly(snapshot / "results.sqlite3")) as scores:
                    report = evaluate(
                        folder, calendars, lambda key: result_score(scores, key), panel=PANEL
                    )
                fold_count = sum(map(len, calendars.values()))
                write_record(
                    folder / "results.json",
                    report
                    | {
                        "ep_fits": ep_fits,
                        "augmented_predictive_fits": fold_count * len(PANEL.feature_tests),
                        "control_fits": fold_count * 2,
                    },
                )
                plot_reliability(folder, report, panel=PANEL)
                log_runs(client, ids, report, folder)
    except Exception as error:
        write_record(
            folder / "status.json",
            {"status": "failed", "ended_at_utc": now(), "error": str(error)},
        )
        raise
    write_record(folder / "status.json", {"status": "finished", "ended_at_utc": now()})


def run(run_id, revision, folder):
    with (OUTPUT / ".reduced-run.lock").open("a") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        if next(OUTPUT.glob("*/outer_seal.json"), None) is not None:
            raise CoverageError("The registered reduction already has sealed forecasts.")
        execute(run_id, revision, folder)


if __name__ == "__main__":
    run_cli(run, OUTPUT, __doc__)

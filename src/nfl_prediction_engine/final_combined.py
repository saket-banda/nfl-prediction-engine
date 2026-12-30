"""Run the final registered Version 1 combination screen on reduced A06."""

import subprocess
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import asdict, replace
from datetime import datetime
from fcntl import LOCK_EX, LOCK_NB, flock
from importlib.metadata import distributions
from pathlib import Path
from statistics import mean

import numpy as np
from threadpoolctl import threadpool_limits

from .baseline import write_record
from .dynamic_scoring import HALF_LIVES, NEW_COLUMNS, expected_points
from .epa_comparison import annual_settings, eligible_week, forecast, verify_training
from .epa_features import COLUMNS
from .epa_preflight import collect_event_coverage
from .epa_reconciliation import PREFLIGHT, verify_folds
from .fold_audit import key_hash
from .p01 import (
    A06,
    LOOKBACK,
    OUTER_START,
    RECENT_START,
    CandidateInputs,
    CoverageError,
    FeatureKey,
    FeatureRow,
    result_score,
    verified_a06,
)
from .p01_development import tracking
from .p01_logistic import SETTINGS
from .p01_selection import BASE, PENALTIES
from .qb_comparison import RECEIPTS as REDUCED_RECEIPTS
from .retrospective import fingerprint, readonly
from .schedule_controls import XGB_RUN, verify_runtime
from .schedule_evaluation import LEARNERS, FeaturePanel, evaluate, plot_reliability
from .schedule_features import GROUPS as SCHEDULE_COLUMNS
from .schedule_features import (
    Fixture,
    Ratings,
    adjusted_game,
    history_keys,
    margin_ratings,
    rating_window,
)
from .team_form_comparison import run_cli
from .timing import POLICIES, paired_report
from .xgboost_comparison import GRID, PARAMETERS, Setting, now
from .xgboost_controls import DYNAMIC_RUNS, check_scope, read_json

APPROVAL = "6bfceabf538b8b839e12ac3a53ed7ff9c1a18034"
OUTPUT = Path("artifacts/version_one")
RECEIPTS = {
    path: digest
    for path, digest in REDUCED_RECEIPTS.items()
    if path.parent.name == "reconciliation-02"
}
REDUCED = next(iter(RECEIPTS)).parent
COMPARATORS = {
    XGB_RUN: "88988b18d4231d6d08da4761f2f593787f4a06c97a1f9217fd177333d6189962",
    Path(
        "artifacts/strength_of_schedule/schedule-a06-01"
    ): "b9be274a9203bdcb4d79d125c716133929443bb1af5cf89f24ff1d9986d6b6a6",
    Path(
        "artifacts/epa_success_rate/epa-a06-reduced-01"
    ): "3f854c63fddf3dce2cada582c8598bccaa9f1f7b0dda3899b4342aaa77bc1da5",
}
MARGIN = SCHEDULE_COLUMNS["margin_above_expectation"]
SERIES = COLUMNS["series_success"]
GROUPS = {
    "D": NEW_COLUMNS,
    "M": MARGIN,
    "S": SERIES,
    "D_S": NEW_COLUMNS + SERIES,
    "D_S_M": NEW_COLUMNS + SERIES + MARGIN,
}
CONTROLS = {"D_S": ("B", "D", "M", "S"), "D_S_M": ("B", "D", "M", "S", "D_S")}


class CombinedPanel(FeaturePanel):
    @property
    def arms(self):
        return tuple(f"{learner}_{arm}" for learner in LEARNERS for arm in ("B", *GROUPS))

    @property
    def feature_tests(self):
        return {
            f"{learner}_{arm}_vs_{control}": {
                f"{learner}_{arm}": 1,
                f"{learner}_{control}": -1,
            }
            for learner in LEARNERS
            for arm, controls in CONTROLS.items()
            for control in controls
        }

    @property
    def contrasts(self):
        return (
            self.feature_tests
            | {
                f"learner_{arm}": {f"xgboost_{arm}": 1, f"logistic_{arm}": -1}
                for arm in ("B", *GROUPS)
            }
            | {
                f"{learner}_{arm}_vs_B": {f"{learner}_{arm}": 1, f"{learner}_B": -1}
                for learner in LEARNERS
                for arm in ("D", "M", "S")
            }
        )


PANEL = CombinedPanel(
    {"D_S": "D", "D_S_M": "D_S"}, "Final combined features", "primary_upper_bonferroni"
)


def verify_comparators(outer):
    records = {}
    for root, digest in COMPARATORS.items():
        seal_path = root / "outer_seal.json"
        receipt = fingerprint(seal_path)
        seal = read_json(seal_path)
        if (
            receipt["sha256"] != digest
            or seal["snapshot"] != A06
            or set(seal["files"]) != set(POLICIES)
            or read_json(root / "status.json")["status"] != "finished"
        ):
            raise CoverageError(f"The registered comparator seal differs for {root}.")
        records[root.name] = receipt
        for policy, files in seal["files"].items():
            if set(files) != {name + ".json" for name in outer}:
                raise CoverageError(f"The comparator calendar differs for {root} {policy}.")
            for name, fold in outer.items():
                file = root / policy / "outer_predictions" / (name + ".json")
                saved = read_json(file)
                cutoffs = saved["target_cutoffs"]
                cutoff = datetime.fromisoformat(fold["cutoff_utc"])
                if (
                    fingerprint(file) != files[file.name]
                    or (saved["snapshot"], saved["policy"]) != (A06, policy)
                    or not set(fold["targets"]) <= cutoffs.keys()
                    or any(
                        datetime.fromisoformat(cutoffs[g]) != cutoff for g in fold["targets"]
                    )
                ):
                    raise CoverageError(f"Comparator scope differs for {policy} {name}.")
    return records


def dynamic_settings(policy, plans, manifest):
    comparator = read_json(XGB_RUN / "comparator_verification.json")["policies"][policy]
    source = Path("artifacts/dynamic_scoring") / DYNAMIC_RUNS[policy]
    provenance = source / "provenance.json"
    meta = read_json(provenance)
    if (
        fingerprint(provenance) != comparator["dynamic_provenance"]
        or meta["source_manifest"] != manifest
        or comparator["dynamic_run"] != source.name
        or read_json(source / "status.json")["status"] != "finished"
    ):
        raise CoverageError("The frozen logistic dynamic source differs.")
    penalties, trees, half_lives, receipts = {}, {}, {}, {}
    for year in sorted({y for y, _ in plans}):
        log_path = source / "annual_selections" / f"{year}.json"
        tree_path = XGB_RUN / policy / "XGB_Dynamic/annual_selections" / f"{year}.json"
        log, boosted = map(read_json, (log_path, tree_path))
        half, penalty = (log["selected"][key] for key in ("half_life_days", "C"))
        tree = Setting(**{name: boosted["selected"][name] for name in Setting.__annotations__})
        cutoff = datetime.fromisoformat(plans[year, 1][0]["cutoff_utc"])
        inner = XGB_RUN / policy / "XGB_Dynamic/inner_predictions" / f"{year}.json"
        if (
            half not in HALF_LIVES
            or penalty not in PENALTIES
            or tree not in GRID
            or any(
                datetime.fromisoformat(item["cutoff_utc"]) != cutoff for item in (log, boosted)
            )
            or fingerprint(log_path) != comparator["dynamic_selections"][str(year)]["selection"]
            or fingerprint(inner) != boosted["inner_forecasts"]
        ):
            raise CoverageError(f"Unexpected dynamic settings for {year}.")
        for y, w in plans:
            if y != year:
                continue
            name = f"{y}-W{w:02}.json"
            original = source / "outer_predictions" / name
            tree_row = read_json(XGB_RUN / policy / "outer_predictions" / name)
            log_row = read_json(original)
            if (
                fingerprint(original) != comparator["dynamic_forecasts"][name]
                or (log_row["C"], log_row["half_life_days"]) != (penalty, half)
                or tree_row["settings"]["XGB_Dynamic"] != asdict(tree)
                or tree_row["feature_half_life_days"] != half
            ):
                raise CoverageError(
                    f"Dynamic settings disagree with sealed forecasts for {name}."
                )
        penalties[year], trees[year], half_lives[year] = penalty, tree, half
        receipts[str(year)] = {
            "logistic_C": penalty,
            "xgboost": asdict(tree),
            "half_life_days": half,
            "logistic_selection": fingerprint(log_path),
            "xgboost_selection": fingerprint(tree_path),
        }
    return penalties, trees, half_lives, receipts


def series_rates(events, keys, team):
    converted = [0, 0]
    counts = [0, 0]
    for key in keys:
        event = events[key]
        if event.series_issues or team not in event.series or len(event.series) != 2:
            raise CoverageError(f"Unverified focal series for {key}.")
        for offense, (count, success) in event.series.items():
            if not 0 <= success <= count:
                raise CoverageError(f"Invalid focal series count for {key}.")
            role = int(team != offense)
            counts[role] += count
            converted[role] += success
    if not all(counts):
        raise CoverageError("An offensive or defensive series denominator is empty.")
    return tuple(s / n for s, n in zip(converted, counts, strict=True))


def scoped_ratings(inputs, timing, fixtures, quarantine, policy):
    histories, windows = {}, {}
    for row in timing:
        if row["policy"] != policy:
            continue
        slate = row["season"], row["week"]
        cutoff = datetime.fromisoformat(row["cutoff_utc"])
        original = history_keys(fixtures, slate, cutoff, policy)
        if (
            frozenset(original) != eligible_week(inputs, policy, *slate)
            or key_hash(frozenset(original)) != row["history_keys_sha256"]
        ):
            raise CoverageError(f"Independent rating history mismatch for {policy} {slate}.")
        clean = [game for game in original if game not in quarantine]
        histories[slate] = sorted(clean)
        windows[slate] = rating_window(clean, fixtures, cutoff)
        if slate[0] > 2010 and not windows[slate]:
            raise CoverageError(f"Empty non-warm-up margin history for {policy} {slate}.")
    return histories, windows


def preflight(inputs, historical, folder, manifest):
    receipts = {str(path): fingerprint(path) for path in RECEIPTS}
    if any(receipts[str(path)]["sha256"] != digest for path, digest in RECEIPTS.items()):
        raise CoverageError("Approved reduced A06 receipts changed.")
    summary = read_json(REDUCED / "summary.json")
    if (summary["snapshot"], summary["source"]) != (A06, manifest):
        raise CoverageError("Reduced receipts do not refer to verified A06.")
    check_scope(inputs, historical)
    timing = paired_report(inputs, historical, A06)
    fixtures = {
        game: Fixture(y, w, datetime.fromisoformat(kickoff), cutoff, home, away, location)
        for game, y, w, kickoff, cutoff, home, away, location in inputs.execute(
            """SELECT game_id,season,week,kickoff_utc,cutoff_utc,home_franchise,
                      away_franchise,location FROM targets"""
        )
    }
    rows = read_json(REDUCED / "reduced_rows.json")
    folds = read_json(REDUCED / "reduced_folds.json")
    if verify_folds({game: row.cutoff for game, row in fixtures.items()}, rows) != folds:
        raise CoverageError("Common predictor fit keys differ from the approved folds.")
    outer = {name: fold for name, fold in folds.items() if int(name[:4]) >= OUTER_START}
    if (
        len(outer),
        sum(len(f["targets"]) for f in outer.values()),
        sum(len(f["targets"]) for name, f in outer.items() if int(name[:4]) >= RECENT_START),
    ) != (122, 1496, 478):
        raise CoverageError("Unexpected frozen outer or recent cohort.")
    comparator_receipts = verify_comparators(outer)
    candidate = CandidateInputs(inputs, historical, A06)
    plan = verify_training(candidate, rows, outer, fixtures.keys())
    years = {year for year, _ in plan}
    used = {game for fold, _ in plan.values() for game in fold["targets"] + fold["training"]}
    quarantine = set(summary["quarantined_games"])
    if used != rows.keys() or len(used) != 2743 or len(quarantine) != 39 or used & quarantine:
        raise CoverageError("The final combined cohort or quarantine differs.")
    events, coverage = collect_event_coverage(inputs)
    if coverage != read_json(PREFLIGHT / "result.json")["seasons"] or quarantine != {
        key for key, e in events.items() if e.epa_issues or e.series_issues
    }:
        raise CoverageError("The approved series-event evidence changed.")
    settings, features, scopes = {}, {}, {}
    for policy in POLICIES:
        settings[policy] = (
            annual_settings(policy, years),
            dynamic_settings(policy, plan, manifest),
        )
        scopes[policy] = scoped_ratings(inputs, timing, fixtures, quarantine, policy)
        eligible, _ = scopes[policy]
        by_week = defaultdict(list)
        features[policy] = {}
        for game in sorted(used):
            by_week[fixtures[game].slate].append(game)
        for slate, games in sorted(by_week.items()):
            source = candidate.history(policy, *slate)
            for game in games:
                target = fixtures[game]
                if (
                    datetime.fromisoformat(target.cutoff)
                    != datetime.fromisoformat(rows[game]["cutoff_utc"])
                    or not eligible[slate]
                ):
                    raise CoverageError(f"Unverified rating cutoff for {game}.")
                oriented = (target.home, target.away)
                values = {"neutral_site": 1 - target.venue}
                for side, team in zip(("home", "away"), oriented, strict=True):
                    history = tuple(source[team])
                    focal = [key for key, _, _ in history]
                    if (
                        focal != rows[game]["ep_scopes"][policy]["focal"][side]
                        or len(set(focal)) != LOOKBACK
                        or not set(focal) <= set(eligible[slate])
                    ):
                        raise CoverageError(f"Focal history failed for {game} {side}.")
                    raw, _ = candidate.team_form(team, history)
                    values.update(
                        {
                            f"{side}_{key}": value
                            for key, value in raw.items()
                            if f"{side}_{key}" in BASE
                        }
                    )
                    off, defense = series_rates(events, focal, team)
                    values[f"{side}_offense_series_success"] = off
                    values[f"{side}_defense_series_success"] = defense
                if (
                    set(values) != set(BASE + SERIES)
                    or not np.isfinite(list(values.values())).all()
                ):
                    raise CoverageError(f"Invalid preflight values for {game}.")
                key = FeatureKey(A06, policy, game, rows[game]["cutoff_utc"])
                features[policy][game] = FeatureRow(key, values, ())
    write_record(
        folder / "preflight.json",
        {
            "status": "passed",
            "snapshot": A06,
            "approval": APPROVAL,
            "source": manifest,
            "cohort_receipts": receipts,
            "comparator_receipts": comparator_receipts,
            "quarantine": sorted(quarantine),
            "outer_games": 1496,
            "outer_weeks": 122,
            "recent_games": 478,
            "feature_rows_each_policy": 2743,
            "class_counts": {
                f"{y}-W{w:02}": dict(Counter(labels)) for (y, w), (_, labels) in plan.items()
            },
            "rating_fits": 0,
            "predictor_fits": 0,
        },
    )
    return candidate, plan, rows, fixtures, settings, features, scopes


def rating_features(policy, frames, rows, fixtures, settings, scopes, score, folder):
    history, windows = scopes
    by_week = defaultdict(list)
    for game in frames:
        by_week[fixtures[game].slate].append(game)
    half_lives = sorted(set(settings[2].values()))
    completed = {half: {} for half in half_lives}
    focal = {
        g
        for game in frames
        for ids in rows[game]["ep_scopes"][policy]["focal"].values()
        for g in ids
    }
    margin_slates = {fixtures[game].slate for game in focal}
    margins, receipts = {}, {}
    for slate in sorted(by_week.keys() | margin_slates):
        keys, window = history[slate], windows[slate]
        receipts[f"{slate[0]}-W{slate[1]:02}"] = {
            "league_count": len(keys),
            "league_sha256": key_hash(frozenset(keys)),
            "margin_count": len(window),
            "margin_sha256": key_hash(frozenset(window)),
        }
        if slate in margin_slates:
            strengths, venue = margin_ratings(
                [fixtures[g] for g in window], [score(g) for g in window]
            )
            margins[slate] = Ratings(strengths, venue, {})
    residuals = {
        (game, team): adjusted_game(
            fixtures[game], team, score(game), {}, margins[fixtures[game].slate]
        )[0]["margin_above_expectation"]
        for game in focal
        for team in (fixtures[game].home, fixtures[game].away)
    }
    for slate, games in sorted(by_week.items()):
        keys = history[slate]
        sources = [fixtures[g] for g in keys]
        targets = [fixtures[g] for g in games]
        cutoff = datetime.fromisoformat(targets[0].cutoff)
        if any(target.cutoff != targets[0].cutoff for target in targets):
            raise CoverageError("A rating slate has multiple cutoffs.")
        ages = [(cutoff - item.kickoff).total_seconds() / 86400 for item in sources]
        previous = [(item.home, item.away, item.location) for item in sources]
        scoring_targets = [(item.home, item.away, item.location) for item in targets]
        scores = [score(g) for g in keys]
        for half in half_lives:
            expected = expected_points(previous, scores, ages, scoring_targets, half)
            for game, points, target in zip(games, expected, targets, strict=True):
                values = dict(zip(NEW_COLUMNS, map(float, points), strict=True))
                focal_rows = rows[game]["ep_scopes"][policy]["focal"]
                values.update(
                    {
                        name: mean(
                            residuals[source_game, team] for source_game in focal_rows[side]
                        )
                        for name, side, team in zip(
                            MARGIN, ("home", "away"), (target.home, target.away), strict=True
                        )
                    }
                )
                if not np.isfinite(list(values.values())).all():
                    raise CoverageError(f"Nonfinite final rating features for {game}.")
                completed[half][game] = replace(
                    frames[game], values=frames[game].values | values
                )
    write_record(folder / policy / "rating_scopes.json", receipts)
    return completed


def nomination(report):
    qualifies = {
        f"{learner}_{arm}": all(
            report["screens"][f"{learner}_{arm}_vs_{control}"]["advance"]
            for control in controls
        )
        for learner in LEARNERS
        for arm, controls in CONTROLS.items()
    }
    arms = report["policies"]["primary"]["development"]["arms"]
    eligible = [arm for arm, passed in qualifies.items() if passed]
    selected = min(
        eligible,
        default="logistic_B",
        key=lambda arm: (
            arms[arm]["log_loss"],
            arm.count("_"),
            not arm.startswith("logistic_"),
        ),
    )
    return {"qualifies": qualifies, "nominee": selected}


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
            candidate, plan, rows, fixtures, settings, features, scopes = preflight(
                inputs, historical, folder, manifest
            )
            print("Combined-feature preflight passed before fitting.", flush=True)
            params = {
                "approval": APPROVAL,
                "new_tuning_trials": 0,
                "registered_tests": len(PANEL.feature_tests),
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
                    "parameters": params
                    | {"logistic": SETTINGS, "xgboost": PARAMETERS, "groups": GROUPS},
                    "packages": {
                        dist.metadata["Name"]: dist.version for dist in distributions()
                    },
                },
            )
            ratings = {
                p: rating_features(
                    p,
                    features[p],
                    rows,
                    fixtures,
                    settings[p][1],
                    scopes[p],
                    candidate.score,
                    folder,
                )
                for p in POLICIES
            }
            with tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=PANEL.arms,
                study="VersionOneCombined",
                model_params=params,
            ) as (client, ids):
                calendars = {}
                for policy in POLICIES:
                    baseline, dynamic = settings[policy]
                    write_record(folder / policy / "dynamic_settings.json", dynamic[3])
                    frame = ratings[policy]
                    calendars[policy] = forecast(
                        xgb,
                        folder,
                        policy,
                        features[policy],
                        plan,
                        baseline,
                        groups=GROUPS,
                        annual_features=lambda year, frame=frame, half_lives=dynamic[2]: frame[
                            half_lives[year]
                        ],
                        group_settings={g: dynamic[:2] for g in ("D", *CONTROLS)},
                    )
                with closing(readonly(snapshot / "results.sqlite3")) as scores:
                    report = evaluate(
                        folder, calendars, lambda game: result_score(scores, game), panel=PANEL
                    )
                count = sum(map(len, calendars.values())) * len(PANEL.arms)
                if count != 2928 or len(PANEL.feature_tests) != 18:
                    raise CoverageError("The final predictor budget or test family differs.")
                write_record(
                    folder / "results.json",
                    report | nomination(report) | {"predictor_fits": count},
                )
                plot_reliability(folder, report, panel=PANEL)
                for policy, runs in ids.items():
                    for arm, mlflow_id in runs.items():
                        for metric in ("log_loss", "brier", "winner_accuracy"):
                            value = report["policies"][policy]["development"]["arms"][arm][
                                metric
                            ]
                            client.log_metric(mlflow_id, metric, value)
                        for file in ("results.json", "provenance.json", "outer_seal.json"):
                            client.log_artifact(mlflow_id, str(folder / file))
    except Exception as exc:
        write_record(
            folder / "status.json",
            {"status": "failed", "error": str(exc), "ended_at_utc": now()},
        )
        raise
    write_record(folder / "status.json", {"status": "finished", "ended_at_utc": now()})


def run(run_id, revision, folder):
    with (OUTPUT / ".combined.lock").open("a") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        if next(OUTPUT.glob("*/outer_seal.json"), None):
            raise CoverageError("The single registered combined run already sealed forecasts.")
        execute(run_id, revision, folder)


if __name__ == "__main__":
    run_cli(run, OUTPUT, __doc__)

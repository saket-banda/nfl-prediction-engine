"""Execute the approved matched quarterback comparison on pinned reduced A06."""

import subprocess
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from fcntl import LOCK_EX, LOCK_NB, flock
from importlib.metadata import distributions
from pathlib import Path

import numpy as np
import polars as pl
from threadpoolctl import threadpool_limits

from .audit_inputs import CACHE, YEARS
from .baseline import write_record
from .epa_comparison import annual_settings, forecast, verify_training
from .epa_reconciliation import verify_folds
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
from .p01_selection import BASE
from .qb_audit import RECONCILIATION, previous_leader, valid_attempt
from .retrospective import fingerprint, readonly
from .schedule_comparison import log_runs
from .schedule_controls import verify_runtime
from .schedule_evaluation import FeaturePanel, evaluate, plot_reliability
from .team_form_comparison import run_cli
from .timing import POLICIES, install
from .xgboost_comparison import PARAMETERS, now
from .xgboost_controls import check_scope, read_json

APPROVAL = "d09b7b542366ea578f3a529ef89f6ef020d6e6f6"
OUTPUT = Path("artifacts/quarterback_performance")
RECEIPTS = {
    RECONCILIATION
    / "summary.json": "556da74b5839e733888acb739d532661132859fdc475a24f959826b5fdc5d13b",
    RECONCILIATION
    / "reduced_rows.json": "000b9aab5f1e9335d0d72661d51080c0ad0a85db36a4e1dd83e4eff90f088ea6",
    RECONCILIATION
    / "reduced_folds.json": "d5a485637fa4fb1bfd7a6bd043039cc62e93bd57a38dccbf6567becb0246ed69",
    OUTPUT
    / "source-audit-01.json": "d8e3a262f9761b41da34d67aaae685359ce08d651cac5d7bffb703e426fc454f",
}
FIELDS = ("game_id", "play_id", "passer_player_id", "complete_pass", "interception")
SIDES = ("home", "away")
RATES = ("completion", "interception")
MIN_ATTEMPTS = 30
PRIOR_ATTEMPTS = 50
TEAM_COLUMNS = tuple(f"{side}_team_{rate}" for side in SIDES for rate in RATES)
QB_COLUMNS = tuple(f"{side}_qb_{rate}_delta" for side in SIDES for rate in RATES)
GROUPS = {"team_rates": TEAM_COLUMNS, "lead_passer": TEAM_COLUMNS + QB_COLUMNS}
PANEL = FeaturePanel(
    {"team_rates": "B", "lead_passer": "team_rates"},
    "Quarterback performance",
    "primary_upper_98_75",
)


def match_attempts(expected, plays):
    """Enforce one pinned row per eligible key before admitting any attempt."""
    matched = set()
    for game, play, passer, complete, intercepted in plays:
        key = game, play
        if key not in expected:
            continue
        if key in matched or not valid_attempt(passer, complete, intercepted):
            raise CoverageError(f"Duplicate or invalid approved QB attempt {key}.")
        matched.add(key)
        yield game, expected[key], passer, int(complete), int(intercepted)
    if matched != expected.keys():
        raise CoverageError("Incomplete approved QB attempt join.")


def load_attempts(inputs, audit):
    attempts = defaultdict(list)
    for season in sorted(YEARS):
        expected = {
            (game, play): team
            for game, play, team in inputs.execute(
                """SELECT game_id,play_id,offense_franchise FROM events JOIN games USING(game_id)
                   WHERE season=? AND disposition='pass' AND play_family='pass'""",
                (season,),
            )
        }
        if len(expected) != audit["source_seasons"][str(season)]["valid_attempt"]:
            raise CoverageError(f"Approved QB attempt count differs for {season}.")
        projected = pl.scan_parquet(CACHE / f"play_by_play_{season}.parquet").select(*FIELDS)
        for game, team, passer, complete, intercepted in match_attempts(
            expected, projected.collect().iter_rows()
        ):
            attempts[game, team].append((passer, complete, intercepted))
    return attempts


def validate_history(history, frozen, rows, slate, cutoff, lag):
    if len(set(history)) != LOOKBACK or history != frozen:
        raise CoverageError("QB history differs from the ordered eight-game focal history.")
    if any(
        rows[game][2] >= cutoff or rows[game][:2] >= (slate[0], slate[1] - lag)
        for game in history
    ):
        raise CoverageError("Ineligible kickoff or source week in QB history.")


def passing_rates(latest, history):
    team_attempts = len(history)
    if not team_attempts:
        raise CoverageError("No eligible attempts in the QB team window.")
    team_rates = tuple(sum(row[i] for row in history) / team_attempts for i in (1, 2))
    leader = previous_leader(Counter(row[0] for row in latest), 0)
    attributed = [row for row in history if row[0] == leader]
    exposure = len(attributed)
    if exposure >= MIN_ATTEMPTS:
        deltas = tuple(
            (sum(row[i] for row in attributed) + PRIOR_ATTEMPTS * rate)
            / (exposure + PRIOR_ATTEMPTS)
            - rate
            for i, rate in enumerate(team_rates, 1)
        )
        return team_rates, deltas, team_attempts, exposure, None
    reason = "no_majority" if leader is None else "insufficient_exposure"
    return team_rates, (0.0, 0.0), team_attempts, exposure, reason


def team_passing_rates(attempts, history, team):
    by_game = [attempts.get((game, team), ()) for game in history]
    pooled = [attempt for batch in by_game for attempt in batch]
    return passing_rates(by_game[0], pooled)


def build_rows(candidate, fixtures, approved, plan, attempts, quarantine, audit):
    used = {game for fold, _ in plan.values() for game in fold["targets"] + fold["training"]}
    if used != approved.keys() or used & quarantine:
        raise CoverageError("The proposed feature membership differs from the frozen scope.")
    by_week = defaultdict(list)
    openers = {}
    for game, (year, week, kickoff, *_) in fixtures.items():
        slate = year, week
        openers[slate] = min(openers.get(slate, kickoff), kickoff)
        if game in used:
            by_week[slate].append(game)

    features, coverage = {}, {}
    for policy, lag in POLICIES.items():
        frame, counts = {}, defaultdict(Counter)
        for slate, games in sorted(by_week.items()):
            histories = candidate.history(policy, *slate)
            cutoff = openers[slate] - timedelta(hours=24)
            for game in sorted(games):
                row = approved[game]
                _, _, _, home, away, location = fixtures[game]
                if datetime.fromisoformat(row["cutoff_utc"]) != cutoff or location not in (
                    "Home",
                    "Neutral",
                ):
                    raise CoverageError(f"Unexpected own-week QB cutoff or site for {game}.")
                values, flags = {"neutral_site": int(location == "Neutral")}, []
                for side, team in zip(SIDES, (home, away), strict=True):
                    history = tuple(histories[team])
                    ids = [item[0] for item in history]
                    validate_history(
                        ids,
                        row["ep_scopes"][policy]["focal"][side],
                        fixtures,
                        slate,
                        cutoff,
                        lag,
                    )
                    if set(ids) & quarantine:
                        raise CoverageError(f"Quarantined QB focal game for {game}.")
                    raw, _ = candidate.team_form(team, history)
                    values.update(
                        {f"{side}_{key}": raw[key] for key in raw if f"{side}_{key}" in BASE}
                    )
                    team_rates, deltas, denominator, exposure, fallback = team_passing_rates(
                        attempts, ids, team
                    )
                    for suffix, team_rate, delta in zip(RATES, team_rates, deltas, strict=True):
                        values[f"{side}_team_{suffix}"] = team_rate
                        values[f"{side}_qb_{suffix}_delta"] = delta
                    if fallback:
                        flags.append(f"{side}_{fallback}")
                    totals = counts[str(slate[0])]
                    totals.update(
                        {
                            "sides": 1,
                            "no_majority": fallback == "no_majority",
                            "insufficient_exposure": fallback == "insufficient_exposure",
                            "team_attempts": denominator,
                            "lead_attempts": exposure,
                        }
                    )
                if (
                    set(values) != set(BASE + TEAM_COLUMNS + QB_COLUMNS)
                    or not np.isfinite(list(values.values())).all()
                ):
                    raise CoverageError(f"Invalid QB base or feature values for {game}.")
                key = FeatureKey(A06, policy, game, row["cutoff_utc"])
                frame[game] = FeatureRow(key, values, tuple(flags))
        for year, totals in counts.items():
            prior = audit["forecast_coverage"][f"{policy} reduced {year}"]
            if (
                totals["sides"],
                totals["sides"] - totals["no_majority"],
                totals["sides"] - totals["no_majority"] - totals["insufficient_exposure"],
            ) != (prior["sides"], prior["sides_with_leader"], prior["sides_with_30_attempts"]):
                raise CoverageError(f"QB denominator coverage differs for {policy} {year}.")
        features[policy], coverage[policy] = frame, counts
    return features, coverage


def preflight(inputs, historical, folder, source):
    receipts = {str(path): fingerprint(path) for path in RECEIPTS}
    if any(receipts[str(path)]["sha256"] != digest for path, digest in RECEIPTS.items()):
        raise CoverageError("Approved QB audit or cohort receipt differs.")
    audit = read_json(OUTPUT / "source-audit-01.json")
    summary = read_json(RECONCILIATION / "summary.json")
    if (audit["snapshot"], summary["snapshot"], audit["manifest"], summary["source"]) != (
        A06,
        A06,
        source,
        source,
    ):
        raise CoverageError("QB receipts differ from the verified A06 snapshot.")
    check_scope(inputs, historical)
    install(inputs, A06)
    approved = read_json(RECONCILIATION / "reduced_rows.json")
    folds = read_json(RECONCILIATION / "reduced_folds.json")
    all_rows = dict(
        inputs.execute(
            "SELECT game_id,cutoff_utc FROM timing_targets WHERE policy='primary' AND season>2010"
        )
    )
    if verify_folds(all_rows, approved) != folds:
        raise CoverageError("The reduced QB folds differ from the original frozen controls.")
    outer = {name: fold for name, fold in folds.items() if int(name[:4]) >= OUTER_START}
    if (
        len(outer),
        sum(len(f["targets"]) for f in outer.values()),
        sum(len(f["targets"]) for name, f in outer.items() if int(name[:4]) >= RECENT_START),
    ) != (122, 1496, 478):
        raise CoverageError("The approved QB outer coverage differs.")
    fixtures = {
        game: (year, week, datetime.fromisoformat(kickoff), home, away, location)
        for game, year, week, kickoff, home, away, location in inputs.execute(
            "SELECT game_id,season,week,kickoff_utc,home_franchise,away_franchise,location FROM games"
        )
    }
    candidate = CandidateInputs(inputs, historical, A06)
    plan = verify_training(candidate, approved, outer, fixtures.keys())
    settings = {
        policy: annual_settings(policy, {year for year, _ in plan}) for policy in POLICIES
    }
    quarantine = set(summary["quarantined_games"])
    if len(quarantine) != 39:
        raise CoverageError("QB source quarantine differs from the approved scope.")
    attempts = load_attempts(inputs, audit)
    features, coverage = build_rows(
        candidate, fixtures, approved, plan, attempts, quarantine, audit
    )
    write_record(
        folder / "preflight.json",
        {
            "status": "passed",
            "snapshot": A06,
            "approval": APPROVAL,
            "source": source,
            "receipts": receipts,
            "quarantined_games": sorted(quarantine),
            "outer_weeks": 122,
            "outer_games": 1496,
            "recent_games": 478,
            "coverage": coverage,
            "fitting_classes": {
                f"{y}-W{w:02}": dict(Counter(labels)) for (y, w), (_, labels) in plan.items()
            },
            "columns": list(BASE + TEAM_COLUMNS + QB_COLUMNS),
            "game_predictor_fits": 0,
            "eligible_attempts": sum(map(len, attempts.values())),
        },
    )
    return plan, features, settings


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
            plan, features, settings = preflight(inputs, historical, folder, manifest)
            print("QB preflight passed before fitting.", flush=True)
            params = {
                "approval": APPROVAL,
                "min_attempts": MIN_ATTEMPTS,
                "prior_attempts": PRIOR_ATTEMPTS,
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
                    | {
                        "logistic": SETTINGS,
                        "xgboost": PARAMETERS,
                        "groups": GROUPS,
                        "parents": PANEL.parents,
                    },
                },
            )
            with tracking(
                folder,
                A06,
                revision,
                run_id,
                dataset="A06",
                arms=tuple(PANEL.feature_tests),
                study="QuarterbackPerformance",
                model_params=params,
            ) as (client, ids):
                calendars = {
                    p: forecast(xgb, folder, p, features[p], plan, settings[p], groups=GROUPS)
                    for p in POLICIES
                }
                with closing(readonly(snapshot / "results.sqlite3")) as scores:
                    report = evaluate(
                        folder, calendars, lambda key: result_score(scores, key), panel=PANEL
                    )
                weeks = sum(map(len, calendars.values()))
                write_record(
                    folder / "results.json",
                    report
                    | {
                        "augmented_predictive_fits": weeks * len(PANEL.feature_tests),
                        "control_fits": weeks * 2,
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
    with (OUTPUT / ".a06-run.lock").open("a") as lock:
        flock(lock, LOCK_EX | LOCK_NB)
        if next(OUTPUT.glob("*/outer_seal.json"), None) is not None:
            raise CoverageError("The registered QB screen already sealed its outer forecasts.")
        execute(run_id, revision, folder)


if __name__ == "__main__":
    run_cli(run, OUTPUT, __doc__)

"""Check the approved EPA source and fit scopes without fitting or reading outcomes."""

import argparse
import re
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .baseline import write_record
from .epa_events import projected_season, reconcile
from .fold_audit import key_hash
from .p01 import A06, LOOKBACK, OUTER_START, CandidateInputs, CoverageError, verified_a06
from .retrospective import fingerprint, readonly
from .situational_comparison import SCHEDULE_REFERENCE
from .timing import POLICIES, paired_report
from .xgboost_controls import check_scope, read_json

APPROVAL = "19957d6207af94634a02896b59bb9cf5f836f76f"
OUTPUT = Path("artifacts/epa_success_rate")
EPA_GROUPS = ("overall_epa", "passing_epa", "rushing_epa", "positive_epa_success")
SERIES_GROUP = "series_success"


def collect_event_coverage(inputs, *, issue_evidence=None):
    all_games, reports = {}, {}
    for season in range(2010, 2024):
        teams = dict(
            (game, (home, away))
            for game, home, away in inputs.execute(
                "SELECT game_id,home_franchise,away_franchise FROM games WHERE season=?",
                (season,),
            )
        )
        keys = defaultdict(dict)
        for game, play, family, offense, defense in inputs.execute(
            """SELECT e.game_id,e.play_id,e.play_family,e.offense_franchise,e.defense_franchise
               FROM events e JOIN games g USING(game_id)
               WHERE g.season=? AND e.play_family IS NOT NULL""",
            (season,),
        ):
            keys[game][play] = (family, offense, defense)
        epa, series, coverage = Counter(), Counter(), Counter()
        families = defaultdict(Counter)
        issue_games = {}
        games = projected_season(season).partition_by(
            "game_id", maintain_order=True, as_dict=True
        )
        if {game for (game,) in games} != teams.keys() or keys.keys() != teams.keys():
            raise CoverageError(f"Scope mismatch for season {season}.")
        for (game,), frame in games.items():
            rows = frame.to_dicts()
            evidence = [] if issue_evidence is not None else None
            item = reconcile(rows, teams[game], keys[game], evidence=evidence)
            known = {int(row["play_id"]) for row in rows if row["qtr"] in (1, 2, 3, 4)}
            expected = Counter(keys[game][key][0] for key in keys[game].keys() & known)
            if item.eligible != expected:
                item.epa_issues["regulation play outside a verified half"] += 1
                item.series_issues["regulation play outside a verified half"] += 1
            if item.valid_transitions != expected:
                item.epa_issues["incomplete eligible transitions"] += 1
            if item.series_candidates != (
                item.series_excluded_kneels + sum(v[0] for v in item.series.values())
            ):
                item.series_issues["incomplete series endpoints"] += 1
            coverage["official_play_rows"] += len(rows)
            coverage["a06_eligible_plays"] += len(keys[game])
            coverage["eligible_ep_states_with_next_score_or_terminal"] += len(item.observations)
            coverage["candidate_series"] += item.series_candidates
            coverage["excluded_kneel_series"] += item.series_excluded_kneels
            coverage["reconciled_series"] += sum(v[0] for v in item.series.values())
            for family in ("pass", "run"):
                families[family]["eligible_regulation"] += expected[family]
                families[family]["known_transition"] += item.valid_transitions[family]
            coverage.update(item.transition_types)
            epa.update(item.epa_issues)
            series.update(item.series_issues)
            if item.epa_issues or item.series_issues:
                issue_games[game] = {
                    "epa": dict(item.epa_issues),
                    "series": dict(item.series_issues),
                }
                if issue_evidence is not None:
                    flagged = {key for flag in evidence for key in flag["play_ids"]}
                    issue_evidence[game] = {
                        "flags": evidence,
                        "plays": {
                            int(row["play_id"]): {
                                field: row[field]
                                for field in (
                                    "order_sequence",
                                    "qtr",
                                    "half_seconds_remaining",
                                    "play_type",
                                    "posteam",
                                    "down",
                                    "ydstogo",
                                    "yardline_100",
                                    "touchdown",
                                    "td_team",
                                    "safety",
                                    "first_down",
                                    "first_down_penalty",
                                    "series",
                                    "series_success",
                                )
                            }
                            for row in rows
                            if int(row["play_id"]) in flagged
                        },
                    }
            all_games[game] = item
        reports[str(season)] = {
            "games": len(teams),
            "coverage": dict(coverage),
            "families": dict(families),
            "epa_issues": dict(epa),
            "series_issues": dict(series),
            "issue_games": issue_games,
        }
    return all_games, reports


def audited_fit_keys(eligible: set[str], focal: set[str], fixtures: dict, slate, cutoff):
    if not focal <= eligible or len(eligible - focal) == 0:
        raise CoverageError(f"Ineligible focal or empty EP fitting history for {slate}.")
    if any(fixtures[game][0:2] >= slate or fixtures[game][2] >= cutoff for game in eligible):
        raise CoverageError(f"Later game leaked into the EP scope for {slate}.")
    return sorted(eligible - focal)


def check_fold_scopes(inputs, results, events, folder):
    timing = paired_report(inputs, results, A06)
    candidate = CandidateInputs(inputs, results, A06)
    fixtures = {
        game: (year, week, datetime.fromisoformat(kickoff), home, away)
        for game, year, week, kickoff, home, away in inputs.execute(
            "SELECT game_id,season,week,kickoff_utc,home_franchise,away_franchise FROM games"
        )
    }
    targets = defaultdict(list)
    for year, week, game in inputs.execute("SELECT season,week,game_id FROM targets"):
        targets[year, week].append(game)
    reports = {}
    for policy in POLICIES:
        per_week, counts = {}, Counter()
        for audited in timing:
            slate = (audited["season"], audited["week"])
            if audited["policy"] != policy or slate[0] <= 2010:
                continue
            cutoff = datetime.fromisoformat(audited["cutoff_utc"])
            name = f"{slate[0]}-W{slate[1]:02}.json"
            reference = SCHEDULE_REFERENCE / policy / "focal_histories" / name
            saved = read_json(reference)
            if (saved["policy"], datetime.fromisoformat(saved["cutoff_utc"])) != (
                policy,
                cutoff,
            ):
                raise CoverageError(
                    f"Verified focal-history receipt differs for {policy} {name}."
                )
            eligible = {
                game
                for (game,) in inputs.execute(
                    """SELECT game_id FROM timing_history WHERE
                       policy=? AND forecast_season=? AND forecast_week=?""",
                    (policy, *slate),
                )
            }
            if key_hash(frozenset(eligible)) != audited["history_keys_sha256"]:
                raise CoverageError(f"Audited history differs for {policy} {name}.")
            histories = candidate.history(policy, *slate)
            if set(saved["games"]) != set(targets[slate]):
                raise CoverageError(f"Focal target keys differ for {policy} {name}.")
            manifests = {}
            ep_bad_history = {game for game in eligible if events[game].epa_issues}
            for game in sorted(targets[slate]):
                home, away = fixtures[game][3:5]
                focal = {
                    side: [row[0] for row in histories[team]]
                    for side, team in (("home", home), ("away", away))
                }
                if focal != saved["games"][game] or any(
                    len(set(v)) != LOOKBACK for v in focal.values()
                ):
                    raise CoverageError(f"Ordered eight-game histories differ for {game}.")
                excluded = set(focal["home"]) | set(focal["away"])
                training = audited_fit_keys(eligible, excluded, fixtures, slate, cutoff)
                ep_focal_blocked = any(events[key].epa_issues for key in excluded)
                ep_fit_blocked = bool(ep_bad_history - excluded)
                series_blocked = any(events[key].series_issues for key in excluded)
                for side, team in (("home", home), ("away", away)):
                    games = focal[side]
                    own = sum(events[key].series[team][0] for key in games)
                    allowed = sum(
                        sum(v[0] for t, v in events[key].series.items() if t != team)
                        for key in games
                    )
                    series_blocked |= not bool(own and allowed)
                    for family in ("pass", "run"):
                        counts_by_role = Counter(
                            offense == team
                            for key in games
                            for offense, play_family, *_ in events[key].plays
                            if play_family == family
                        )
                        ep_focal_blocked |= not all(counts_by_role[r] for r in (True, False))
                checks = {
                    "ep_focal_blocked": ep_focal_blocked,
                    "ep_fit_blocked": ep_fit_blocked,
                    "any_ep_blocked": ep_focal_blocked or ep_fit_blocked,
                    "series_blocked": series_blocked,
                }
                for period in ("all", "outer") if slate[0] >= OUTER_START else ("all",):
                    counts[f"{period}_rows"] += 1
                    counts.update(
                        {f"{period}_{key}": int(value) for key, value in checks.items()}
                    )
                manifests[game] = {
                    "cutoff_utc": audited["cutoff_utc"],
                    "focal": focal,
                    "excluded": sorted(excluded),
                    "ep_fitting_count": len(training),
                    "ep_fitting_keys_sha256": key_hash(frozenset(training)),
                    **checks,
                }
            per_week[name] = {
                "reference": fingerprint(reference),
                "source_keys_sha256": audited["history_keys_sha256"],
                "targets": manifests,
            }
        reports[policy] = dict(counts)
        write_record(folder / f"{policy}_fit_scopes.json", per_week)
    return reports


def preflight(folder):
    """Write evidence for every registered arm and fail closed at the execution gate."""
    folder.mkdir(parents=True, exist_ok=False)
    snapshot = verified_a06()
    with (
        closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
        closing(readonly(snapshot / "results.sqlite3")) as results,
    ):
        check_scope(inputs, results)
        events, seasons = collect_event_coverage(inputs)
        policies = check_fold_scopes(inputs, results, events, folder)
    blocked_ep = any(report["all_any_ep_blocked"] for report in policies.values())
    blocked_series = any(report["all_series_blocked"] for report in policies.values())
    status = dict.fromkeys(EPA_GROUPS, "blocked" if blocked_ep else "eligible")
    status[SERIES_GROUP] = "blocked" if blocked_series else "eligible"
    report = {
        "study": "retrospective",
        "evidence": "revised_only",
        "snapshot": A06,
        "approval": APPROVAL,
        "source": fingerprint(snapshot / "manifest.json"),
        "seasons": seasons,
        "policies": policies,
        "predictor_groups": status,
        "ep_fits": 0,
        "game_predictor_fits": 0,
    }
    write_record(folder / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempt", help="A new local preflight attempt identifier.")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", args.attempt):
        parser.error("Use a short identifier with letters, digits, hyphens or underscores.")
    folder = OUTPUT / args.attempt
    report = preflight(folder)
    print(folder / "result.json")
    for group, result in report["predictor_groups"].items():
        print(f"{group}: {result}")
    if all(value == "blocked" for value in report["predictor_groups"].values()):
        raise SystemExit("No predictor group cleared the registered source preflight.")


if __name__ == "__main__":
    main()

"""Enforce Option C on retrospective play history and fitting keys. No model inputs."""

import csv
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .fold_audit import WARMUP, key_hash, nested_report, weekly_report
from .retrospective import build, fingerprint, readonly

SQL = Path("sql/local/timing.sql")
POLICIES = {"primary": 0, "sensitivity": 1}


def install(inputs: sqlite3.Connection, version: str) -> None:
    """Use a fresh connection. Leave the A06 source files unchanged."""
    if inputs.execute("SELECT * FROM snapshot").fetchall() != [
        (version, "retrospective", "revised_only")
    ]:
        raise ValueError("Require the verified revised-data snapshot.")
    inputs.executescript(SQL.read_text())
    if sorted(inputs.execute("SELECT * FROM timing_rules")) != sorted(POLICIES.items()):
        raise ValueError("The timing rules do not match Option C.")


def paired_report(
    inputs: sqlite3.Connection, results: sqlite3.Connection, version: str
) -> list[dict]:
    # Independently reproduce the earlier Python calendar and both result-key hashes.
    weeks = weekly_report(inputs, results, version)
    nested_report(weeks)  # Require the complete development calendar.
    install(inputs, version)
    sql_hash = fingerprint(SQL)["sha256"]
    by_week = defaultdict(set)
    for s, w, game in inputs.execute("SELECT season,week,game_id FROM games"):
        by_week[s, w].add(game)
    warmup = {g for (s, _), ids in by_week.items() if s == WARMUP for g in ids}
    counts = dict(
        inputs.execute(
            "SELECT game_id,COUNT(*) FROM events WHERE play_family IS NOT NULL GROUP BY game_id"
        )
    )
    if counts.keys() != set.union(*by_week.values()):
        raise ValueError("Missing or unexpected play history.")
    rows = []
    for week in weeks:
        year, number = week["season"], week["week"]
        cutoff = datetime.fromisoformat(week["cutoff_utc"])
        targets = {p: set() for p in POLICIES}
        history = {p: set() for p in POLICIES}
        labels = {p: set() for p in POLICIES}
        for policy, key, stamp in inputs.execute(
            "SELECT policy,game_id,cutoff_utc FROM timing_targets WHERE season=? AND week=?",
            (year, number),
        ):
            if key in targets[policy] or datetime.fromisoformat(stamp) != cutoff:
                raise ValueError("Duplicate target or shifted cutoff.")
            targets[policy].add(key)
        for policy, key, can_fit in inputs.execute(
            """SELECT policy,game_id,fitting_candidate FROM timing_history
               WHERE forecast_season=? AND forecast_week=?""",
            (year, number),
        ):
            if key in history[policy] or key in targets[policy]:
                raise ValueError("Duplicate history or target leakage.")
            history[policy].add(key)
            if can_fit:
                labels[policy].add(key)
        withheld = history["primary"] & by_week.get((year, number - 1), set())
        if (
            len(history["primary"]) != week["prior_games"]
            or history["sensitivity"] != history["primary"] - withheld
        ):
            raise ValueError("Only the preceding in-season week may be withheld.")
        for policy, lag in POLICIES.items():
            ids = frozenset(history[policy])
            candidates = frozenset(labels[policy])
            expected = week["gap_keys_sha256" if lag else "candidate_keys_sha256"]
            if (
                targets[policy] != by_week[year, number]
                or candidates != ids - warmup
                or key_hash(candidates) != expected
            ):
                raise ValueError(
                    "Forecast targets or eligible result keys disagree with Python."
                )
            rows.append(
                dict(
                    mode="retrospective",
                    snapshot=version,
                    policy=policy,
                    extra_weeks=lag,
                    rules_sha256=sql_hash,
                    season=year,
                    week=number,
                    cutoff_utc=week["cutoff_utc"],
                    targets=len(targets[policy]),
                    target_keys_sha256=week["target_keys_sha256"],
                    history_games=len(ids),
                    history_keys_sha256=key_hash(ids),
                    eligible_play_links=sum(counts[g] for g in ids),
                    fitting_candidates=len(candidates),
                    fitting_keys_sha256=expected,
                )
            )
    return rows


def main() -> None:
    folder = build(verify_only=True)
    with (
        closing(readonly(folder / "inputs.sqlite3")) as inputs,
        closing(readonly(folder / "results.sqlite3")) as results,
    ):
        rows = paired_report(inputs, results, folder.name)
    output = Path("artifacts/retrospective_timing.csv")
    output.parent.mkdir(exist_ok=True)
    with output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for policy in POLICIES:
        group = [r for r in rows if r["policy"] == policy]
        print(
            policy,
            len(group),
            "weeks",
            {
                k: sum(r[k] for r in group)
                for k in (
                    "targets",
                    "history_games",
                    "eligible_play_links",
                    "fitting_candidates",
                )
            },
        )
    print("Paired retrospective eligibility only. No scores read or parameters fitted.")


if __name__ == "__main__":
    main()

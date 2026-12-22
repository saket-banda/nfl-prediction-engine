"""Audit the Phase 2C evidence against the strict replay requirements, offline."""

import csv
import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from . import raw_pilot, slate_review
from .audit_inputs import CACHE, verify
from .validation_store import LEDGER, Window, connect


def assess(window: Window, sample: dict) -> dict:
    """One inspected prior game per window. Never promote a pilot to a replay."""
    cutoff, required, _ = window.plan("replay")
    if (
        (sample["season"], sample["week"]) != (window.season, window.week)
        or datetime.fromisoformat(sample["cutoff"]) != cutoff
        or sample["game_id"] not in required.get(window.season, set())
        or not sample["raw_final"]
        or sample["end_markers"] != 1
    ):
        raise ValueError("Pilot evidence does not match this schedule.")
    total = sum(map(len, required.values()))
    reasons = []
    if total > 1:
        reasons.append("unchecked_prior_games")
    if not sample["end_marker_has_time"]:
        reasons.append("missing_exact_end_time")
    if not reasons:
        raise ValueError("Further checks required before admitting new evidence.")
    return dict(
        season=window.season,
        week=window.week,
        cutoff_utc=cutoff.isoformat(),
        schedule_ref=window.schedule_ref,
        schedule_sha256=window.schedule_sha256,
        schedule_pushed=window.available_at.isoformat(),
        raw_pushed=sample["raw_pushed"],
        inspected_game=sample["game_id"],
        prior_games=total,
        inspected_games=1,
        unchecked_games=total - 1,
        end_marker_has_time=sample["end_marker_has_time"],
        status="blocked",
        reasons="|".join(reasons),
    )


def persist(db: sqlite3.Connection, rows: list[dict]) -> None:
    with db:
        for row in rows:
            if row["status"] != "blocked" or not row["reasons"]:
                raise ValueError("This audit stores blocked evidence only.")
            report = json.dumps(row, sort_keys=True)
            digest = hashlib.sha256(report.encode()).hexdigest()
            db.execute(
                """INSERT INTO blocked_pilots VALUES (?,?,?)
                        ON CONFLICT(audit_id) DO NOTHING""",
                (digest, datetime.now(UTC).isoformat(), report),
            )


def main() -> None:
    # Re-run the pinned checks. Comparator statistics never enter the ledger.
    pilot = raw_pilot.pilot_report()
    schedules = json.loads(slate_review.MANIFEST.read_text())
    samples = json.loads(raw_pilot.SAMPLE.read_text())
    rows = []
    for sample, source, schedule in zip(pilot, samples, schedules, strict=True):
        season, week = sample["season"], sample["week"]
        ref = schedule["schedule_commit"]
        if (
            source["game_id"] != sample["game_id"]
            or ref != slate_review.REVISIONS[season, week]
        ):
            raise ValueError("Pilot source changed.")
        path = CACHE / "slates" / f"{ref}.csv"
        verify(path, schedule)
        fixtures, _ = slate_review.read_window(path, season, week, reference=False)
        window = Window(
            season=season,
            week=week,
            schedule_ref=ref,
            schedule_sha256=schedule["sha256"],
            evidence="archive",
            available_at=datetime.fromisoformat(sample["schedule_pushed"]),
            fixtures={g: (y, w, t) for g, (y, w, _, t) in fixtures.items()},
        )
        rows.append(
            assess(window, sample)
            | dict(raw_ref=source["revision"], raw_sha256=source["sha256"])
        )
    with closing(connect(LEDGER)) as db:
        persist(db, rows)
    out = Path("artifacts/validation_coverage.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} pilot windows blocked. No replay inputs frozen. See {out}.")


if __name__ == "__main__":
    main()

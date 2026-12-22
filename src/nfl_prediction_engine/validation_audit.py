"""Recheck Phase 2C files against the replay-only publication bound, offline."""

import csv
import hashlib
import json
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from . import raw_pilot, slate_review
from .audit_inputs import CACHE, verify
from .push_evidence import check_times, load_evidence
from .result_checks import ArchivedResults, check_result_keys
from .validation_store import LEDGER, Window, connect
from .versions import PublishedFinal


def assess(
    window: Window, sample: dict, *, source: dict, receipt: dict
) -> tuple[dict, PublishedFinal]:
    """One inspected prior game per window. Never promote a pilot to a replay."""
    cutoff, required, _ = window.plan("replay")
    key = window.season, window.week
    if (
        window.evidence != "archive"
        or (sample["season"], sample["week"]) != key
        or (source["season"], source["week"]) != key
        or (int(receipt["season"]), int(receipt["week"])) != key
        or receipt["feed"] != "raw"
        or receipt["revision"] != source["revision"]
        or source["game_id"] != sample["game_id"]
        or datetime.fromisoformat(sample["cutoff"]) != cutoff
        or sample["game_id"] not in required.get(window.season, set())
        or datetime.fromisoformat(sample["raw_pushed"]) != check_times(receipt, cutoff)
    ):
        raise ValueError("Pilot evidence does not match this schedule.")
    proof = PublishedFinal(
        game_id=source["game_id"],
        raw_sha256=source["sha256"],
        revision=source["revision"],
        event_id=receipt["event_id"],
        pushed_at=datetime.fromisoformat(receipt["pushed_at"]),
        raw_final=sample["raw_final"],
        end_markers=sample["end_markers"],
    )
    kickoff = window.fixtures[proof.game_id][2]
    qualifies = proof.confirms_before(kickoff, cutoff)
    total = sum(map(len, required.values()))
    reasons = []
    if total > 1:
        reasons.append("unchecked_prior_games")
    if not qualifies:
        reasons.append("no_pre_deadline_completion_bound")
    if not reasons:
        raise ValueError("Further checks required before admitting new evidence.")
    report = dict(
        policy="replay_verified_final_v1",
        season=window.season,
        week=window.week,
        cutoff_utc=cutoff.isoformat(),
        schedule_ref=window.schedule_ref,
        schedule_sha256=window.schedule_sha256,
        schedule_pushed=window.available_at.isoformat(),
        raw_pushed=sample["raw_pushed"],
        raw_ref=proof.revision,
        raw_sha256=proof.raw_sha256,
        public_event_id=proof.event_id,
        inspected_game=sample["game_id"],
        prior_games=total,
        inspected_games=1,
        unchecked_games=total - 1,
        end_marker_has_time=sample["end_marker_has_time"],
        exact_end_utc=None,
        completed_by_utc=proof.pushed_at.isoformat() if qualifies else None,
        bound_before_cutoff=qualifies,
        status="blocked",
        reasons="|".join(reasons),
    )
    return report, proof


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


def pilot_windows() -> Iterator[tuple[Window, ArchivedResults, dict, PublishedFinal, str]]:
    # Re-run the pinned checks. Comparator statistics never enter the ledger.
    pilot = raw_pilot.pilot_report()
    evidence = load_evidence()
    schedules = json.loads(slate_review.MANIFEST.read_text())
    samples = json.loads(raw_pilot.SAMPLE.read_text())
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
        fixtures, scores = slate_review.read_window(path, season, week, reference=False)
        window = Window(
            season=season,
            week=week,
            schedule_ref=ref,
            schedule_sha256=schedule["sha256"],
            evidence="archive",
            available_at=datetime.fromisoformat(sample["schedule_pushed"]),
            fixtures={g: (y, w, t) for g, (y, w, _, t) in fixtures.items()},
        )
        report, proof = assess(
            window, sample, source=source, receipt=evidence[season, week, "raw"]
        )
        receipt = evidence[season, week, "schedule"]
        results = ArchivedResults(
            revision=receipt["revision"],
            sha256=schedule["sha256"],
            published_at=datetime.fromisoformat(receipt["pushed_at"]),
            scores=tuple((key, int(home), int(away)) for key, (home, away) in scores.items()),
        )
        yield window, results, report, proof, receipt["event_id"]


def main() -> None:
    rows = []
    coverage = []
    for window, results, report, proof, score_event_id in pilot_windows():
        rows.append(report)
        confirmations = (proof,) if report["bound_before_cutoff"] else ()
        matched = check_result_keys(window, results, confirmations)
        coverage.append(
            dict(
                mode="replay_audit",
                season=window.season,
                week=window.week,
                cutoff_utc=report["cutoff_utc"],
                score_revision=results.revision,
                score_event_id=score_event_id,
                scores_public_utc=results.published_at.isoformat(),
                prior_score_pairs=len(results.scores),
                keys_with_completion_evidence=len(matched),
                unchecked_game_completions=len(results.scores) - len(matched),
                status=report["status"],
            )
        )
    with closing(connect(LEDGER)) as db:
        persist(db, rows)
    out = Path("artifacts/validation_coverage.csv")
    out.parent.mkdir(exist_ok=True)
    for path, table in ((out, rows), (out.with_name("replay_result_coverage.csv"), coverage)):
        with path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=table[0])
            writer.writeheader()
            writer.writerows(table)
    qualified = sum(row["bound_before_cutoff"] for row in rows)
    print(
        f"{qualified} inspected games have verified bounds. {len(rows)} pilot windows blocked. "
        f"No replay inputs frozen. See {out}."
    )


if __name__ == "__main__":
    main()

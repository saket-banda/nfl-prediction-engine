"""Local, append-only play evidence and weekly inputs. No scores or predictions."""

import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .audit_inputs import YEARS
from .audit_timing import _utc
from .versions import PublishedFinal, Snapshot, select_snapshot

LEDGER = Path("data/warehouse/validation/evidence.sqlite3")
DDL = Path("sql/local/validation.sql")
TABLES = ("play_versions", "batches", "selected", "blocked_pilots")


def _now() -> datetime:
    return datetime.now(UTC)


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA recursive_triggers=ON")
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='snapshot'").fetchone():
            raise ValueError("Keep revised snapshots outside the validation ledger.")
        db.executescript(DDL.read_text())
        # Phase 2D stored only exact times. Preserve all existing values and references.
        with db:
            db.execute("BEGIN IMMEDIATE")
            columns = {r[1] for r in db.execute("PRAGMA table_info(play_versions)")}
            if "completed_by" not in columns:
                db.execute(
                    "ALTER TABLE play_versions RENAME COLUMN last_event_at TO completed_by"
                )
                db.execute("""ALTER TABLE play_versions ADD COLUMN finals_json TEXT
                    CHECK (finals_json IS NULL OR (evidence='archive'
                    AND published_at IS NOT NULL AND completed_by=published_at))""")
                db.execute("""ALTER TABLE play_versions ADD COLUMN last_event_at TEXT
                    GENERATED ALWAYS AS
                    (CASE WHEN finals_json IS NULL THEN completed_by END) VIRTUAL""")
        for table in TABLES:
            for action in ("UPDATE", "DELETE"):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS prevent_{action}_{table}
                    BEFORE {action} ON {table}
                    BEGIN SELECT RAISE(ABORT, 'Append-only ledger'); END""")
        return db
    except Exception:
        db.close()
        raise


def _unique(pairs: list) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key.")
    return result


def _decode(snapshot: Snapshot, payload: bytes) -> dict:
    """Verify a normalized play projection from an upstream reviewed parser."""
    if hashlib.sha256(payload).hexdigest() != snapshot.sha256:
        raise ValueError("Play checksum mismatch.")
    games = json.loads(payload, object_pairs_hook=_unique)
    if not isinstance(games, dict) or not games or games.keys() != snapshot.game_ids:
        raise ValueError("Payload and declared games differ.")
    for game_id, events in games.items():
        if not game_id.strip() or not isinstance(events, list) or not events:
            raise ValueError("Missing game ID or plays.")
        seen = set()
        for event in events:
            if not isinstance(event, dict) or event.keys() != {
                "play_id",
                "disposition",
                "down",
                "possession",
                "yards",
            }:
                raise ValueError("Unexpected play fields.")
            key = event["play_id"]
            if (
                type(key) is not int
                or key <= 0
                or key in seen
                or event["disposition"] not in ("pass", "sack", "run", "scramble")
                or type(event["down"]) is not int
                or event["down"] not in range(1, 5)
                or type(event["yards"]) is not int
                or not isinstance(event["possession"], str)
                or not event["possession"].strip()
            ):
                raise ValueError("Duplicate or invalid play.")
            seen.add(key)
    return games


def _snapshot(row: sqlite3.Row) -> Snapshot:
    proofs = []
    for p in json.loads(row["finals_json"] or "[]"):
        p["pushed_at"] = datetime.fromisoformat(p["pushed_at"])
        proofs.append(PublishedFinal(**p))
    snapshot = Snapshot(
        feed="plays",
        season=row["season"],
        version_ref=row["version_ref"],
        sha256=row["sha256"],
        evidence=row["evidence"],
        published_at=datetime.fromisoformat(row["published_at"])
        if row["published_at"]
        else None,
        captured_at=datetime.fromisoformat(row["captured_at"]),
        last_event_at=datetime.fromisoformat(row["last_event_at"])
        if row["last_event_at"]
        else None,
        game_ids=frozenset(json.loads(row["game_ids"])),
        finals=tuple(proofs),
    )
    if snapshot.completed_by != datetime.fromisoformat(row["completed_by"]):
        raise ValueError("Stored completion bound disagrees with public evidence.")
    return snapshot


def record(db: sqlite3.Connection, version: Snapshot, payload: bytes) -> None:
    """Persist verified evidence. Preserve the first capture on an identical retry."""
    if (
        version.feed != "plays"
        or version.evidence == "revised_only"
        or version.season not in YEARS
        or version.captured_at > _now()
    ):
        raise ValueError("Only documented development play versions are allowed.")
    _decode(version, payload)
    with db:
        db.execute("BEGIN IMMEDIATE")
        now = _now()
        if version.evidence == "capture":
            # External timestamps cannot backdate a live receipt.
            version = replace(version, captured_at=now)
        prior = db.execute(
            "SELECT * FROM play_versions WHERE season=? AND version_ref=?",
            (version.season, version.version_ref),
        ).fetchone()
        if prior:
            first = _snapshot(prior)
            if (
                replace(version, captured_at=first.captured_at) != first
                or version.captured_at < first.captured_at
                or prior["payload"] != payload
            ):
                raise ValueError("Conflicting retry for a stored version.")
            return
        proofs = [asdict(p) | {"pushed_at": p.pushed_at.isoformat()} for p in version.finals]
        db.execute(
            """INSERT INTO play_versions
            (season,version_ref,sha256,evidence,published_at,captured_at,completed_by,
             stored_at,game_ids,payload,finals_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                version.season,
                version.version_ref,
                version.sha256,
                version.evidence,
                version.published_at.isoformat() if version.published_at else None,
                version.captured_at.isoformat(),
                version.completed_by.isoformat(),
                now.isoformat(),
                json.dumps(sorted(version.game_ids)),
                payload,
                json.dumps(proofs, sort_keys=True) if proofs else None,
            ),
        )


@dataclass(frozen=True, kw_only=True)
class Window:
    """A verified regular-season schedule projected to prior games and the target week."""

    season: int
    week: int
    schedule_ref: str
    schedule_sha256: str
    evidence: str
    available_at: datetime  # Archive publication or live receipt, never the commit clock.
    fixtures: dict[str, tuple[int, int, datetime]]

    def plan(self, mode: str) -> tuple[datetime, dict[int, set[str]], str]:
        if (
            self.season not in YEARS
            or self.week not in range(1, 19)
            or not self.schedule_ref.strip()
            or not re.fullmatch("[0-9a-f]{64}", self.schedule_sha256)
            or mode not in ("replay", "live")
            or self.evidence not in ("archive", "capture")
            or (mode == "live" and self.evidence != "capture")
        ):
            raise ValueError("Unsupported schedule, evidence or mode.")
        targets = []
        required = defaultdict(set)
        rows = []
        for game, (year, week, start) in sorted(self.fixtures.items()):
            if (
                not game.strip()
                or year not in YEARS
                or week not in range(1, 19)
                or (year, week) > (self.season, self.week)
            ):
                raise ValueError("Unexpected game in schedule window.")
            if (year, week) == (self.season, self.week):
                targets.append(_utc(start))
            else:
                required[year].add(game)
            rows.append([game, year, week, _utc(start).isoformat()])
        if not targets or not required:
            raise ValueError("Require a forecast week and prior games.")
        cutoff = min(targets) - timedelta(hours=24)
        if _utc(self.available_at) > cutoff or any(
            _utc(self.fixtures[g][2]) >= cutoff for games in required.values() for g in games
        ):
            raise ValueError("Schedule or prior games too late for weekly deadline.")
        request = json.dumps(
            dict(
                schedule_ref=self.schedule_ref,
                schedule_sha256=self.schedule_sha256,
                evidence=self.evidence,
                available_at=_utc(self.available_at).isoformat(),
                fixtures=rows,
            ),
            sort_keys=True,
        )
        return cutoff, dict(required), request


def freeze(db: sqlite3.Connection, window: Window, *, mode: str) -> dict:
    """Select whole versions atomically. A retry reads only the frozen references."""
    cutoff, required, request = window.plan(mode)
    batch = mode, window.season, window.week
    with db:
        db.execute("BEGIN IMMEDIATE")
        stored = db.execute(
            "SELECT * FROM batches WHERE mode=? AND season=? AND week=?", batch
        ).fetchone()
        if stored:
            if stored["request"] != request or stored["cutoff_utc"] != cutoff.isoformat():
                raise ValueError("Conflicting frozen batch.")
        else:
            now = _now()
            if window.available_at > now or (mode == "live" and now > cutoff):
                raise ValueError("Cannot freeze an unseen schedule or backdate live inputs.")
            db.execute(
                "INSERT INTO batches VALUES (?,?,?,?,?,?)",
                (*batch, cutoff.isoformat(), request, now.isoformat()),
            )
            for year, games in required.items():
                versions = db.execute(
                    """SELECT season,version_ref,sha256,evidence,published_at,
                    captured_at,completed_by,last_event_at,finals_json,game_ids
                    FROM play_versions WHERE season=?""",
                    (year,),
                )
                chosen = select_snapshot(
                    map(_snapshot, versions),
                    feed="plays",
                    season=year,
                    mode=mode,
                    cutoff=cutoff,
                    required_games=games,
                )
                db.execute(
                    "INSERT INTO selected VALUES (?,?,?,?,?)",
                    (*batch, year, chosen.version_ref),
                )
        # Read by exact foreign keys even on first construction. A mismatch rolls back all writes.
        rows = db.execute(
            """SELECT v.* FROM selected s JOIN play_versions v
            ON v.season=s.source_season AND v.version_ref=s.version_ref
            WHERE s.mode=? AND s.season=? AND s.week=?""",
            batch,
        )
        output = {}
        for row in rows:
            source = _snapshot(row)
            games = required[source.season]
            if source.game_ids != games or any(
                _utc(window.fixtures[g][2]) >= source.completed_by for g in games
            ):
                raise ValueError("Unexpected games or impossible completion time.")
            output.update(_decode(source, row["payload"]))
        if set(output) != set.union(*required.values()):
            raise ValueError("Incomplete frozen batch.")
        return output

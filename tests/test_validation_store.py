"""Storage and cutoff tests use invented games, timestamps and plays only."""

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine import validation_audit as audit
from nfl_prediction_engine import validation_store as store
from nfl_prediction_engine.versions import PublishedFinal, Snapshot

CUTOFF = datetime(2023, 9, 13, 18, tzinfo=UTC)
HOUR = timedelta(hours=1)
DAY = timedelta(days=1)
WEEK = store.Window(
    season=2023,
    week=2,
    schedule_ref="schedule-1",
    schedule_sha256="c" * 64,
    evidence="archive",
    available_at=CUTOFF - HOUR,
    fixtures={
        "old": (2022, 18, CUTOFF - 250 * DAY),
        "first": (2023, 1, CUTOFF - 4 * DAY),
        "thursday": (2023, 2, CUTOFF + DAY),
        "sunday": (2023, 2, CUTOFF + 4 * DAY),
    },
)
PLAY = dict(play_id=1, disposition="run", down=1, possession="AA", yards=4)


def version(
    ref="v1", games=("first",), *, year=2023, at=CUTOFF - HOUR, yards=4, payload=None, **changes
):
    if payload is None:
        payload = json.dumps({key: [PLAY | dict(yards=yards)] for key in games}).encode()
    source = Snapshot(
        feed="plays",
        season=year,
        version_ref=ref,
        sha256=hashlib.sha256(payload).hexdigest(),
        evidence="archive",
        published_at=at,
        captured_at=CUTOFF + 30 * DAY,
        last_event_at=CUTOFF - (249 if year == 2022 else 3) * DAY,
        game_ids=frozenset(games),
    )
    return replace(source, **changes), payload


@pytest.fixture
def db(tmp_path):
    with closing(store.connect(tmp_path / "evidence.sqlite3")) as conn:
        yield conn


def seed(db):
    store.record(db, *version(games=("old",), year=2022))
    store.record(db, *version())


def count(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_frozen_rows_survive_restart_new_evidence_and_late_correction(tmp_path):
    path = tmp_path / "ledger.sqlite3"
    with closing(store.connect(path)) as db:
        seed(db)
        assert store.freeze(db, WEEK, mode="replay") == {"first": [PLAY], "old": [PLAY]}
    with closing(store.connect(path)) as db:
        # Both a newly discovered timely revision and an actual late change must leave W2 alone.
        store.record(db, *version("found-later", at=CUTOFF, yards=11))
        store.record(db, *version("late", at=CUTOFF + HOUR, yards=99))
        assert store.freeze(db, WEEK, mode="replay") == {"first": [PLAY], "old": [PLAY]}
        assert count(db, "batches") == 1 and count(db, "selected") == 2
        assert {r[0] for r in db.execute("SELECT version_ref FROM selected")} == {"v1"}
        with pytest.raises(ValueError, match="Conflicting frozen"):
            store.freeze(db, replace(WEEK, schedule_ref="moved"), mode="replay")
        # A later week must include the now-completed W2 games, in one new version.
        next_week = replace(
            WEEK,
            week=3,
            schedule_ref="next",
            fixtures=WEEK.fixtures | {"next": (2023, 3, CUTOFF + 8 * DAY)},
        )
        with pytest.raises(ValueError, match="missing required games"):
            store.freeze(db, next_week, mode="replay")
        assert count(db, "batches") == 1 and count(db, "selected") == 2
        store.record(
            db,
            *version(
                "complete",
                ("first", "thursday", "sunday"),
                at=CUTOFF + 6 * DAY,
                last_event_at=CUTOFF + 5 * DAY,
                yards=99,
            ),
        )
        assert store.freeze(db, next_week, mode="replay")["first"][0]["yards"] == 99
        assert store.freeze(db, WEEK, mode="replay")["first"][0]["yards"] == 4


def test_no_partial_batch_or_implicit_fallback(db):
    store.record(db, *version(games=("old",), year=2022))
    for bad in [
        version("late", at=CUTOFF + HOUR),
        version("unfinished", at=CUTOFF, last_event_at=CUTOFF),
    ]:
        store.record(db, *bad)
    with pytest.raises(ValueError, match="No eligible"):
        store.freeze(db, WEEK, mode="replay")
    assert count(db, "batches") == count(db, "selected") == 0
    store.record(db, *version())
    store.record(db, *version("extra", ("first", "thursday"), at=CUTOFF))
    with pytest.raises(ValueError, match="Unexpected games"):
        store.freeze(db, WEEK, mode="replay")
    assert count(db, "batches") == count(db, "selected") == 0


def test_first_week_uses_only_earlier_season_and_handles_exact_publication_boundary(db):
    first_week = replace(
        WEEK, week=1, fixtures={"old": WEEK.fixtures["old"], "opener": (2023, 1, CUTOFF + DAY)}
    )
    store.record(db, *version(games=("old",), year=2022, at=CUTOFF))
    store.record(db, *version("later", games=("old",), year=2022, at=CUTOFF + HOUR, yards=8))
    assert store.freeze(db, first_week, mode="replay") == {"old": [PLAY]}
    assert count(db, "selected") == 1


def test_reject_duplicate_keys_before_json_parser_can_discard_a_game(db):
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        store.record(db, *version(payload=b'{"first":[],"first":[]}'))
    assert count(db, "play_versions") == 0


def test_live_inputs_require_actual_receipt_and_timely_freeze(db, monkeypatch):
    window = replace(WEEK, evidence="capture")
    now = CUTOFF - HOUR
    monkeypatch.setattr(store, "_now", lambda: now)

    def capture(year, key):
        return version(
            games=(key,),
            year=year,
            evidence="capture",
            published_at=None,
            captured_at=CUTOFF - 2 * HOUR,
        )

    store.record(db, *capture(2022, "old"))
    store.record(db, *capture(2023, "first"))
    assert db.execute("SELECT captured_at FROM play_versions").fetchone()[0] == now.isoformat()
    with pytest.raises(ValueError, match="Unsupported"):
        store.freeze(db, WEEK, mode="live")
    assert store.freeze(db, window, mode="live")["first"] == [PLAY]
    now = CUTOFF + HOUR
    store.record(db, *capture(2023, "first"))
    assert count(db, "play_versions") == 2
    assert store.freeze(db, window, mode="live")["first"] == [PLAY]
    # Starting a different live batch with a past cutoff is prohibited.
    other = replace(
        window,
        week=3,
        fixtures={"first": WEEK.fixtures["first"], "new": (2023, 3, CUTOFF + DAY)},
    )
    with pytest.raises(ValueError, match="backdate"):
        store.freeze(db, other, mode="live")


def test_late_ingestion_cannot_be_backdated_via_capture_metadata(db):
    for year, key in [(2022, "old"), (2023, "first")]:
        store.record(
            db, *version(year=year, games=(key,), evidence="capture", captured_at=CUTOFF)
        )
    with pytest.raises(ValueError, match="No eligible"):
        store.freeze(db, WEEK, mode="replay")


def test_conflicting_retries_and_mutation_rejected(db):
    seed(db)
    store.record(db, *version(captured_at=CUTOFF + 40 * DAY))
    assert count(db, "play_versions") == 2
    for changed in (version(yards=2), version(at=CUTOFF), version(captured_at=CUTOFF)):
        with pytest.raises(ValueError, match="Conflicting retry"):
            store.record(db, *changed)
    store.freeze(db, WEEK, mode="replay")
    writable = ",".join(row[1] for row in db.execute("PRAGMA table_info(play_versions)"))
    for statement in (
        "DELETE FROM selected",
        "UPDATE play_versions SET payload=NULL",
        "DELETE FROM batches",
        f"INSERT OR REPLACE INTO play_versions SELECT {writable} FROM play_versions",
    ):
        with pytest.raises(sqlite3.IntegrityError, match="Append-only"), db:
            db.execute(statement)
    assert count(db, "selected") == 2


@pytest.mark.parametrize(
    "changes",
    [
        dict(evidence="revised_only"),
        dict(feed="results"),
        dict(sha256="f" * 64),
        dict(game_ids={"wrong"}),
        dict(season=2024),
        dict(season=2025),
    ],
)
def test_reject_wrong_inputs(db, changes):
    with pytest.raises(ValueError):
        store.record(db, *version(**changes))
    assert count(db, "play_versions") == 0


@pytest.mark.parametrize(
    "items",
    [
        [],
        [PLAY, PLAY],
        [PLAY | dict(home_score=7)],
        [PLAY | dict(down=5)],
        [PLAY | dict(play_id=None)],
        [PLAY | dict(disposition="deleted")],
    ],
)
def test_closed_play_schema(db, items):
    with pytest.raises(ValueError):
        store.record(db, *version(payload=json.dumps({"first": items}).encode()))


@pytest.mark.parametrize(
    "changes",
    [
        dict(season=2024),
        dict(season=2025),
        dict(evidence="revised_only"),
        dict(available_at=CUTOFF + HOUR),
        dict(available_at=CUTOFF.replace(tzinfo=None)),
        dict(fixtures=WEEK.fixtures | {"later": (2023, 3, CUTOFF + 5 * DAY)}),
        dict(fixtures=WEEK.fixtures | {"late": (2023, 1, CUTOFF)}),
        dict(fixtures={}),
        dict(schedule_ref=""),
    ],
)
def test_schedule_gate_rejects_late_or_unsupported_windows(db, changes):
    with pytest.raises(ValueError):
        store.freeze(db, replace(WEEK, **changes), mode="replay")
    assert count(db, "batches") == 0


def test_blocked_evidence_stays_outside_selection(db):
    sample = dict(
        season=2023,
        week=2,
        cutoff=CUTOFF.isoformat(),
        game_id="first",
        raw_final=True,
        end_markers=1,
        end_marker_has_time=False,
        raw_pushed=(CUTOFF - HOUR).isoformat(),
    )
    source = dict(season=2023, week=2, game_id="first", revision="a" * 40, sha256="c" * 64)
    receipt = dict(
        season=2023,
        week=2,
        feed="raw",
        revision="a" * 40,
        event_id="123",
        committed_at=(CUTOFF - 2 * HOUR).isoformat(),
        pushed_at=sample["raw_pushed"],
    )

    def inspect(sample=sample, receipt=receipt):
        return audit.assess(WEEK, sample, source=source, receipt=receipt)[0]

    row = inspect()
    assert row["unchecked_games"] == 1
    assert row["reasons"] == "unchecked_prior_games"
    assert row["completed_by_utc"] == sample["raw_pushed"] and row["exact_end_utc"] is None
    at_deadline = inspect(
        sample | dict(raw_pushed=CUTOFF.isoformat()),
        receipt | dict(pushed_at=CUTOFF.isoformat()),
    )
    assert not at_deadline["bound_before_cutoff"] and at_deadline["completed_by_utc"] is None
    assert "no_pre_deadline_completion_bound" in at_deadline["reasons"]
    with pytest.raises(ValueError, match="match"):
        inspect(receipt=receipt | dict(revision="d" * 40))
    with pytest.raises(ValueError, match="final state"):
        inspect(sample | dict(raw_final=False))
    audit.persist(db, [row])
    audit.persist(db, [row])
    assert count(db, "blocked_pilots") == 1
    assert count(db, "play_versions") == count(db, "batches") == 0
    with pytest.raises(ValueError, match="does not match"):
        inspect(sample | dict(game_id="thursday"))
    with pytest.raises(ValueError, match="blocked evidence"):
        audit.persist(db, [row | dict(status="verified")])


def test_refuse_to_open_revised_database(tmp_path):
    path = tmp_path / "inputs.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE snapshot (id TEXT)")
    with pytest.raises(ValueError, match="revised"):
        store.connect(path)


def test_archive_bound_survives_storage_and_retry_without_a_synthetic_end_time(tmp_path):
    path = tmp_path / "ledger.sqlite3"
    proof = PublishedFinal(
        game_id="first",
        raw_sha256="a" * 64,
        revision="b" * 40,
        event_id="123",
        pushed_at=CUTOFF - HOUR,
        raw_final=True,
        end_markers=1,
    )
    source, payload = version(proof.revision, last_event_at=None, finals=(proof,))
    with closing(store.connect(path)) as db:
        store.record(db, *version(games=("old",), year=2022))
        store.record(db, source, payload)
        assert store.freeze(db, WEEK, mode="replay")["first"] == [PLAY]
    with closing(store.connect(path)) as db:
        row = db.execute("SELECT * FROM play_versions WHERE season=2023").fetchone()
        assert row["last_event_at"] is None
        assert row["completed_by"] == proof.pushed_at.isoformat()
        assert store._snapshot(row) == source
        assert store.freeze(db, WEEK, mode="replay")["first"] == [PLAY]
        with pytest.raises(ValueError, match="Conflicting retry"):
            store.record(db, replace(source, finals=(replace(proof, event_id="987"),)), payload)


def test_legacy_exact_timestamps_are_preserved_on_schema_upgrade(tmp_path):
    path = tmp_path / "prior.sqlite3"
    source, data = version()
    with closing(sqlite3.connect(path)) as prior, prior:
        prior.execute("""CREATE TABLE play_versions(
            season INTEGER NOT NULL,version_ref TEXT NOT NULL,sha256 TEXT,evidence TEXT,
            published_at TEXT,captured_at TEXT,last_event_at TEXT NOT NULL,
            stored_at TEXT,game_ids TEXT,payload BLOB,PRIMARY KEY(season,version_ref))""")
        prior.execute(
            "INSERT INTO play_versions VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                source.season,
                source.version_ref,
                source.sha256,
                source.evidence,
                source.published_at.isoformat(),
                source.captured_at.isoformat(),
                source.last_event_at.isoformat(),
                source.captured_at.isoformat(),
                json.dumps(sorted(source.game_ids)),
                data,
            ),
        )
    for _ in range(2):
        with closing(store.connect(path)) as db:
            row = db.execute("SELECT * FROM play_versions").fetchone()
            assert store._snapshot(row) == source
            assert (
                row["completed_by"] == row["last_event_at"] == source.last_event_at.isoformat()
            )
            assert row["finals_json"] is None and row["payload"] == data
            assert not db.execute("PRAGMA foreign_key_check").fetchall()

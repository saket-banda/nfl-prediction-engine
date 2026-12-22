"""Synthetic snapshots only. No NFL records, downloads or fitted models."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from nfl_prediction_engine.versions import PublishedFinal, Snapshot, select_snapshot

DEADLINE = datetime(2021, 10, 6, 18, tzinfo=UTC)
HOUR = timedelta(hours=1)
BASE = Snapshot(
    feed="plays",
    season=2021,
    version_ref="capture-1",
    sha256="a" * 64,
    evidence="capture",
    published_at=None,
    captured_at=DEADLINE - HOUR,
    last_event_at=DEADLINE - 2 * HOUR,
    game_ids=frozenset({"A", "B"}),
)


def select(*rows, **options):
    request = dict(
        feed="plays", season=2021, cutoff=DEADLINE, mode="live", required_games={"A", "B"}
    )
    return select_snapshot(rows, **(request | options))


def test_late_correction_leaves_original_forecast_untouched():
    correction = replace(
        BASE, version_ref="capture-2", sha256="b" * 64, captured_at=DEADLINE + HOUR
    )
    assert select(correction, BASE) == select(BASE)
    assert select(BASE, correction, cutoff=DEADLINE + HOUR) == correction


def test_only_documented_archives_can_predate_local_capture_in_replay():
    late = replace(BASE, published_at=DEADLINE, captured_at=DEADLINE + HOUR)
    archive = replace(late, version_ref="archive-1", evidence="archive")
    assert select(BASE, archive, mode="replay") == archive
    assert select(archive, BASE) == BASE
    correction = replace(
        archive, version_ref="archive-2", sha256="c" * 64, published_at=DEADLINE + HOUR
    )
    assert select(correction, archive, mode="replay") == archive
    with pytest.raises(ValueError, match="No eligible"):
        select(late, mode="replay")


@pytest.mark.parametrize("mode", ["live", "replay"])
def test_missing_evidence_and_unrelated_feeds_cannot_fill_a_gap(mode):
    with pytest.raises(ValueError, match="No eligible"):
        select(
            replace(BASE, evidence="revised_only"),
            replace(BASE, feed="results"),
            replace(BASE, season=2020),
            mode=mode,
        )


def test_retry_cannot_promote_an_older_version_or_replace_its_bytes():
    retry = replace(BASE, captured_at=DEADLINE)
    newer = replace(BASE, version_ref="newer", sha256="c" * 64, captured_at=DEADLINE)
    assert select(BASE, BASE, retry, newer) == select(newer, retry, BASE) == newer
    with pytest.raises(ValueError, match="Conflicting retry"):
        select(BASE, replace(retry, sha256="d" * 64))
    with pytest.raises(ValueError, match="Ambiguous"):
        select(newer, replace(newer, version_ref="tie", sha256="e" * 64))


def test_latest_snapshot_must_cover_all_required_games_without_backfill():
    partial = replace(
        BASE, version_ref="partial", game_ids=frozenset({"A"}), captured_at=DEADLINE
    )
    with pytest.raises(ValueError, match="missing required games"):
        select(BASE, partial)


def test_event_must_end_before_deadline_and_no_later_than_publication():
    with pytest.raises(ValueError, match="No eligible"):
        select(replace(BASE, last_event_at=DEADLINE, captured_at=DEADLINE))
    with pytest.raises(ValueError, match="order"):
        replace(BASE, last_event_at=DEADLINE + HOUR)
    with pytest.raises(ValueError, match="order"):
        replace(BASE, published_at=DEADLINE)
    with pytest.raises(ValueError, match="order"):
        replace(BASE, published_at=BASE.last_event_at - HOUR)


def test_convert_offsets_and_reject_unzoned_times():
    eastern = DEADLINE.astimezone(timezone(-4 * HOUR))
    chosen = select(replace(BASE, captured_at=eastern), cutoff=eastern)
    assert chosen.captured_at.tzinfo is UTC
    naive = DEADLINE.replace(tzinfo=None)
    with pytest.raises(ValueError, match="timezone-aware"):
        select(BASE, cutoff=naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        replace(BASE, published_at=naive)


def test_invalid_evidence_and_unsupported_requests_fail_closed():
    with pytest.raises(ValueError, match="publication"):
        replace(BASE, evidence="archive")
    for invalid in (dict(version_ref=""), dict(sha256=""), dict(evidence="unverified")):
        with pytest.raises(ValueError):
            replace(BASE, **invalid)
    for invalid in (
        dict(mode="retro"),
        dict(season=2024),
        dict(season=2025),
        dict(required_games=set()),
    ):
        with pytest.raises(ValueError, match="development season"):
            select(BASE, **invalid)


def test_archive_publication_is_a_replay_only_upper_bound():
    proof = PublishedFinal(
        game_id="A",
        raw_sha256="c" * 64,
        revision="f" * 40,
        event_id="25",
        pushed_at=DEADLINE - HOUR,
        raw_final=True,
        end_markers=1,
    )
    second = replace(proof, game_id="B", raw_sha256="d" * 64)
    archive = replace(
        BASE,
        evidence="archive",
        published_at=proof.pushed_at,
        captured_at=DEADLINE + HOUR,
        version_ref=proof.revision,
        last_event_at=None,
        finals=(proof, second),
    )
    assert select(archive, mode="replay").last_event_at is None
    assert archive.completed_by == proof.pushed_at
    with pytest.raises(ValueError, match="No eligible"):
        select(archive)
    with pytest.raises(ValueError, match="No eligible"):
        select(archive, mode="replay", cutoff=proof.pushed_at)
    assert not proof.confirms_before(proof.pushed_at, DEADLINE)
    for change in [
        dict(finals=()),
        dict(finals=(proof,)),
        dict(finals=(proof, proof)),
        dict(finals=(proof, replace(second, event_id="26"))),
        dict(evidence="capture"),
        dict(evidence="revised_only"),
        dict(feed="results"),
        dict(version_ref="1" * 40),
        dict(published_at=DEADLINE),
        dict(last_event_at=DEADLINE - 2 * HOUR),
    ]:
        with pytest.raises(ValueError):
            replace(archive, **change)
    for change in [
        dict(raw_final=False),
        dict(end_markers=2),
        dict(end_markers=0),
        dict(event_id=""),
        dict(raw_sha256=""),
        dict(revision=""),
        dict(pushed_at=DEADLINE.replace(tzinfo=None)),
    ]:
        with pytest.raises(ValueError):
            replace(proof, **change)

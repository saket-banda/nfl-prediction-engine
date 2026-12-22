"""Guard raw source selection, the holdout boundary and late comparator timing."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine import raw_pilot as pilot

CUTOFF = datetime(2023, 11, 30, 1, 15, tzinfo=UTC)
RECORD = dict(season=2023, week=13, game_id="last", revision="b" * 40)
PUSH = dict(
    season="2023",
    week="13",
    feed="raw",
    revision="b" * 40,
    committed_at="2023-11-29T00:00:00Z",
    pushed_at="2023-11-29T00:00:03Z",
)
FIXTURES = {
    "last": (2023, 12, (), CUTOFF - timedelta(days=2)),
    "earlier": (2023, 12, (), CUTOFF - timedelta(days=3)),
    "next": (2023, 13, (), CUTOFF + timedelta(days=1)),
}


def test_game_chosen_by_last_kickoff_and_exact_public_revision():
    assert pilot.validate_game(RECORD, PUSH, FIXTURES, CUTOFF) == datetime.fromisoformat(
        PUSH["pushed_at"]
    )
    for changes in (
        {"game_id": "earlier"},
        {"game_id": "next"},
        {"revision": "c" * 40},
        {"season": 2024},
        {"season": 2025},
    ):
        with pytest.raises(ValueError):
            pilot.validate_game(RECORD | changes, PUSH, FIXTURES, CUTOFF)


@pytest.mark.parametrize(
    "changes",
    [
        dict(feed="schedule"),
        dict(week="16"),
        dict(pushed_at="2023-11-30T01:15:01Z"),
        dict(committed_at="2023-10-10T00:00:00Z", pushed_at="2023-10-10T00:00:01Z"),
    ],
)
def test_reject_wrong_feed_or_event_window(changes):
    with pytest.raises(ValueError):
        pilot.validate_game(RECORD, PUSH | changes, FIXTURES, CUTOFF)


def test_late_file_update_cannot_inherit_earlier_release_time():
    stamp = pilot.comparator_time(
        {"published_at": "2023-11-30T01:00:00Z", "updated_at": "2023-11-30T01:16:00Z"}
    )
    assert stamp > CUTOFF


def test_pins_match_public_push_ids():
    rows = json.loads(pilot.SAMPLE.read_text())
    public = pilot.load_evidence()
    assert [(r["season"], r["week"]) for r in rows] == list(pilot.COMPARISONS)
    for row in rows:
        y, w = row["season"], row["week"]
        assert row["revision"] == public[y, w, "raw"]["revision"]
        assert row["game_id"].startswith(f"{y}_{w - 1:02d}_")
        assert len(row["sha256"]) == 64 and len(row["git_blob"]) == 40


def test_wrong_comparison_period_stops_before_file_access(monkeypatch):
    monkeypatch.setattr(
        pilot.slate_review, "review", lambda *a, **kw: pytest.fail("Unexpected read")
    )
    with pytest.raises(ValueError, match="archive"):
        pilot.audit_game(
            RECORD, RECORD, {}, {"season": "2023", "archive": "2024-09-10"}, fetch=True
        )

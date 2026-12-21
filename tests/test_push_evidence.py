"""Exercise public event validation with tiny synthetic archives."""

import gzip
import json
from datetime import datetime

import pytest

from nfl_prediction_engine import push_evidence as evidence

RECORD = {
    "season": "2023",
    "feed": "raw",
    "event_id": "1234",
    "revision": "a" * 40,
    "committed_at": "2023-09-03T00:00:00Z",
    "pushed_at": "2023-09-03T00:01:00Z",
}
EVENT = {
    "type": "PushEvent",
    "public": True,
    "repo": {"name": "nflverse/nflfastR-raw"},
    "payload": {"ref": "refs/heads/master", "head": RECORD["revision"]},
    "created_at": RECORD["pushed_at"],
    "id": RECORD["event_id"],
}


def test_reviewed_windows_require_a_pair_of_pinned_public_events():
    rows = evidence.load_evidence()
    assert len(rows) == 6
    assert len({r["event_id"] for r in rows.values()}) == 6
    assert {(year, week) for year, week, _ in rows} == {(2022, 2), (2023, 13), (2023, 16)}


def test_commit_alone_cannot_make_late_push_eligible():
    deadline = datetime.fromisoformat(RECORD["pushed_at"])
    assert evidence.check_times(RECORD, deadline) == deadline
    for stamp in ("2023-09-03T00:01:01Z", "2023-09-02T23:59:59Z", "2023-09-03T00:00:00"):
        with pytest.raises(ValueError):
            evidence.check_times(RECORD | {"pushed_at": stamp}, deadline)


def store(path, *events):
    with gzip.open(path, "wt") as stream:
        for event in events:
            print(json.dumps(event), file=stream)


def test_match_unique_event_only(tmp_path):
    archive = tmp_path / "sample.gz"
    store(archive, EVENT | {"type": "CreateEvent"}, EVENT)
    evidence.check_event(archive, RECORD)
    store(archive, EVENT, EVENT)
    with pytest.raises(ValueError, match="found 2"):
        evidence.check_event(archive, RECORD)


@pytest.mark.parametrize(
    "changes",
    [
        dict(public=False),
        dict(repo={"name": "other"}),
        dict(id="1235"),
        dict(created_at="2023-09-03T00:02:00Z"),
        dict(type="PullRequestEvent"),
        dict(payload={"ref": "refs/heads/dev", "head": RECORD["revision"]}),
        dict(
            payload={"ref": "refs/heads/master", "head": "b" * 40, "before": RECORD["revision"]}
        ),
    ],
)
def test_wrong_event_cannot_establish_publication(tmp_path, changes):
    archive = tmp_path / "sample.gz"
    store(archive, EVENT | changes)
    with pytest.raises(ValueError, match="found 0"):
        evidence.check_event(archive, RECORD)

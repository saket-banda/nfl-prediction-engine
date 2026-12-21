"""Check public push times, with an optional rescan of pinned GH Archive hours."""

import argparse
import csv
import gzip
import json
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .audit_inputs import cache_file
from .audit_timing import _utc
from .slate_review import MANIFEST, REVISIONS

FEEDS = {"raw": "nflverse/nflfastR-raw", "schedule": "nflverse/nfldata"}
EVIDENCE = Path("config/push_evidence.csv")


def check_times(record: dict, cutoff: datetime) -> datetime:
    """The public event, not the earlier author/commit timestamp, gates availability."""
    commit, push = (
        _utc(datetime.fromisoformat(record[k])) for k in ("committed_at", "pushed_at")
    )
    if not commit <= push <= _utc(cutoff) or push.year != int(record["season"]):
        raise ValueError("Push evidence is out of order or too late.")
    return push


def load_evidence() -> dict[tuple[int, int, str], dict]:
    schedules = json.loads(MANIFEST.read_text())
    windows = {(s["season"], s["week"]): s for s in schedules}
    if set(windows) != set(REVISIONS) or len(windows) != len(schedules):
        raise ValueError("Unreviewed or duplicate schedule sample.")
    rows = {}
    with EVIDENCE.open() as file:
        for record in csv.DictReader(file):
            key = (int(record["season"]), int(record["week"]))
            feed = record["feed"]
            if key not in windows or feed not in FEEDS or (*key, feed) in rows:
                raise ValueError("Duplicate or unreviewed push.")
            schedule = windows[key]
            if feed == "schedule" and (
                record["revision"] != schedule["schedule_commit"]
                or record["revision"] != REVISIONS[key]
                or record["committed_at"] != schedule["committed_at"]
            ):
                raise ValueError("Schedule and push evidence disagree.")
            if not record["event_id"].isdigit() or not re.fullmatch(
                "[a-f0-9]{40}", record["revision"]
            ):
                raise ValueError("Missing event or revision.")
            check_times(record, datetime.fromisoformat(schedule["cutoff"]))
            rows[*key, feed] = record
    if len(rows) != len(windows) * len(FEEDS):
        raise ValueError("Incomplete public push evidence.")
    return rows


def check_event(path: Path, record: dict) -> None:
    """Retain only the pinned public master push, with no user or message data."""
    head = record["revision"].encode("ascii")
    matches = 0
    with gzip.open(path, "rb") as stream:
        for line in stream:
            if head not in line:
                continue
            event = json.loads(line)
            payload = event.get("payload", {})
            if (
                event.get("id") == record["event_id"]
                and event.get("type") == "PushEvent"
                and event.get("public") is True
                and event.get("repo", {}).get("name") == FEEDS[record["feed"]]
                and payload.get("ref") == "refs/heads/master"
                and payload.get("head") == record["revision"]
                and event.get("created_at") == record["pushed_at"]
            ):
                matches += 1
    if matches != 1:
        raise ValueError(f"Expected one exact public event, found {matches}.")


def scan(folder: Path, *, fetch: bool) -> None:
    for record in load_evidence().values():
        stamp = _utc(datetime.fromisoformat(record["pushed_at"]))
        name = f"{stamp.date()}-{stamp.hour}.json.gz"
        target = folder / name
        cache_file(
            target,
            f"https://data.gharchive.org/{name}",
            dict(record, bytes=int(record["bytes"])),
            fetch=fetch,
        )
        check_event(target, record)
        print(f"Confirmed event {record['event_id']} in {name}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--download", action="store_true", help="Scan six hours in temporary storage"
    )
    mode.add_argument("--directory", type=Path, help="Rescan local hourly gzip files offline")
    args = parser.parse_args()
    if args.download:
        with TemporaryDirectory() as tmp:
            scan(Path(tmp), fetch=True)
    elif args.directory:
        scan(args.directory, fetch=False)
    else:
        print(
            f"Validated {len(load_evidence())} pinned push records without downloading event logs."
        )


if __name__ == "__main__":
    main()

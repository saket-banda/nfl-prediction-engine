"""Compare three published raw games with dated RDS copies, for audit use only."""

import argparse
import csv
import json
import subprocess
from datetime import datetime
from pathlib import Path

import polars as pl

from . import slate_review
from .audit_inputs import CACHE, cache_file, prepare_inputs
from .audit_timing import _utc
from .history import HISTORY, sources
from .play_review import REVIEW_FIELDS, classify_plays
from .push_evidence import check_times, load_evidence
from .raw_compare import compare_game
from .rds import read_regular_plays

SAMPLE = Path("config/raw_pilot.json")
# The comparison versions are fixed, including those arriving after the deadline.
COMPARISONS = {(2022, 2): "2022-10-20", (2023, 13): "2023-11-30", (2023, 16): "2023-12-20"}


def validate_game(record: dict, receipt: dict, fixtures: dict, cutoff: datetime) -> datetime:
    """The game is selected by kickoff only, before any inspection of play values."""
    year, week = record["season"], record["week"]
    if (
        (year, week) not in COMPARISONS
        or (int(receipt["season"]), int(receipt["week"])) != (year, week)
        or receipt["feed"] != "raw"
        or record["revision"] != receipt["revision"]
    ):
        raise ValueError("Unexpected raw pilot revision or schedule.")
    candidates = [
        (time, g) for g, (y, w, _, time) in fixtures.items() if (y, w) == (year, week - 1)
    ]
    if not candidates:
        raise ValueError("Missing prior slate.")
    kickoff, last_game = max(candidates)
    if record["game_id"] != last_game:
        raise ValueError("Expected the last scheduled game in the previous week.")
    push = check_times(receipt, cutoff)
    if push <= kickoff:
        raise ValueError("Raw version precedes the scheduled game.")
    return push


def comparator_time(archive: dict) -> datetime:
    return max(_utc(datetime.fromisoformat(archive[k])) for k in ("published_at", "updated_at"))


def audit_game(
    record: dict, schedule: dict, evidence: dict, archive: dict, *, fetch: bool
) -> dict:
    year, week, game_id = record["season"], record["week"], record["game_id"]
    key = year, week
    if key not in COMPARISONS or key != (schedule["season"], schedule["week"]):
        raise ValueError("Unreviewed forecast.")
    if (int(archive["season"]), archive["archive"]) != (year, COMPARISONS[year, week]):
        raise ValueError("Unexpected comparison archive.")
    slate = slate_review.review(schedule, CACHE / "schedule.csv", fetch=fetch)
    if any(v for k, v in slate.items() if k.endswith("_scores")):
        raise ValueError("Unresolved prior results.")
    fixtures, _ = slate_review.read_window(
        CACHE / "slates" / f"{schedule['schedule_commit']}.csv", year, week, reference=False
    )
    cutoff = slate_review.deadline(fixtures, year, week)
    pushed = validate_game(record, evidence[year, week, "raw"], fixtures, cutoff)
    schedule_time = check_times(evidence[year, week, "schedule"], cutoff)
    path = CACHE / "pilot" / f"{game_id}.json.gz"
    url = f"https://raw.githubusercontent.com/nflverse/nflfastR-raw/{record['revision']}/raw/{year}/{path.name}"
    cache_file(path, url, record, fetch=fetch)
    blob = subprocess.check_output(
        ["git", "hash-object", "--no-filters", str(path)], text=True
    ).strip()
    if blob != record["git_blob"]:
        raise ValueError("Raw payload does not match the pinned Git object.")

    # A later archive is only a comparator. Its data never fills raw fields.
    [(rds, url, info)] = sources([archive])
    cache_file(rds, url, info, fetch=fetch)
    events = read_regular_plays(rds, REVIEW_FIELDS)
    if set(events["season"]) != {year}:
        raise ValueError("Unexpected comparison season.")
    processed = classify_plays(events.filter(pl.col("game_id") == game_id))
    if "review" in processed["disposition"]:
        raise ValueError("Unresolved processed classification.")
    reference_time = comparator_time(archive)
    return {
        "season": year,
        "week": week,
        "game_id": game_id,
        "cutoff": cutoff.isoformat(),
        "raw_pushed": pushed.isoformat(),
        "schedule_pushed": schedule_time.isoformat(),
        "comparison_timestamp": reference_time.isoformat(),
        "comparison_by_cutoff": reference_time <= cutoff,
        **compare_game(path, game_id, processed),
    }


def pilot_report(*, fetch: bool = False) -> list[dict]:
    """Recheck the pinned evidence directly, without trusting previous report files."""
    prepare_inputs()
    evidence = load_evidence()
    samples = json.loads(SAMPLE.read_text())
    if [(r["season"], r["week"]) for r in samples] != list(COMPARISONS):
        raise ValueError("Unexpected raw pilot sample.")
    schedules = {
        (r["season"], r["week"]): r for r in json.loads(slate_review.MANIFEST.read_text())
    }
    with HISTORY.open() as file:
        archives = {r["archive"]: r for r in csv.DictReader(file)}
    report = []
    for sample in samples:
        key = sample["season"], sample["week"]
        report.append(
            audit_game(
                sample, schedules[key], evidence, archives[COMPARISONS[key]], fetch=fetch
            )
        )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Retrieve missing pinned inputs")
    args = parser.parse_args()
    report = pilot_report(fetch=args.fetch)
    output = Path("artifacts/raw_pilot.csv")
    output.parent.mkdir(exist_ok=True)
    pl.DataFrame(report).write_csv(output)
    print(output.read_text())
    print("Descriptive comparison only. No replay or model inputs were built.")


if __name__ == "__main__":
    main()

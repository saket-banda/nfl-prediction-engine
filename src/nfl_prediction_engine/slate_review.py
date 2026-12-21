"""Compare three pre-deadline nfldata revisions to the pre-holdout reference."""

import argparse
import csv
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .audit_inputs import CACHE, YEARS, cache_file, prepare_inputs
from .audit_timing import _utc

MANIFEST = Path("config/slate_review.json")
# An edited manifest cannot silently point the downloader at a later season.
REVISIONS = {
    (2022, 2): "fa8487dfa371201ab3c37abf60b22271a001b394",
    (2023, 13): "2a5bb2e4d81a279ce27aa02dabe0a1ddddbc359a",
    (2023, 16): "120c2d25af26dd68b25753e91f5a0ad4ce080077",
}
EASTERN = ZoneInfo("America/New_York")
DAY = timedelta(hours=24)


def read_window(path: Path, year: int, week: int, *, reference: bool) -> tuple[dict, dict]:
    """Read only fixture metadata and prior result pairs. Mask reference target scores."""
    if (year, week) not in REVISIONS:
        raise ValueError("Outside the reviewed schedule sample.")
    fixtures, results = {}, {}
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            season = int(row["season"])
            if season >= YEARS.stop or (not reference and season > year):
                raise ValueError("Unexpected later season in schedule.")
            if row["game_type"] != "REG" or season not in (year - 1, year):
                continue
            number = int(row["week"])
            if season == year and number > week:
                continue
            key = row["game_id"]
            teams = (row["home_team"], row["away_team"], row["location"])
            if not key or key in fixtures or not all(teams) or teams[0] == teams[1]:
                raise ValueError("Invalid or duplicate scheduled game.")
            stamp = datetime.strptime(f"{row['gameday']} {row['gametime']}", "%Y-%m-%d %H:%M")
            kickoff = stamp.replace(tzinfo=EASTERN).astimezone(UTC)
            fixtures[key] = (season, number, teams, kickoff)
            if (season, number) == (year, week):
                if not reference and any(
                    row[field] not in ("", "NA") for field in ("home_score", "away_score")
                ):
                    raise ValueError("Unexpected score on the forecast slate.")
                continue
            pair = row["home_score"], row["away_score"]
            if all(score.isdigit() for score in pair):
                results[key] = pair
            elif reference:
                raise ValueError("Reference lacks a required prior score.")
    return fixtures, results


def deadline(fixtures: dict, year: int, week: int) -> datetime:
    starts = [time for y, w, _, time in fixtures.values() if (y, w) == (year, week)]
    if not starts:
        raise ValueError("Missing forecast slate.")
    return min(starts) - DAY


def review(record: dict, reference: Path, *, fetch: bool) -> dict:
    year, week = record["season"], record["week"]
    revision = record["schedule_commit"]
    if (year, week) not in REVISIONS or revision != REVISIONS[year, week]:
        raise ValueError("Unreviewed slate or revision.")
    expected, scores = read_window(reference, year, week, reference=True)
    cutoff = deadline(expected, year, week)
    committed = _utc(datetime.fromisoformat(record["committed_at"]))
    if cutoff != _utc(datetime.fromisoformat(record["cutoff"])) or committed > cutoff:
        raise ValueError("Schedule commit or cutoff conflicts with the 24-hour rule.")

    target = CACHE / "slates" / f"{revision}.csv"
    if not fetch and not target.exists():
        raise FileNotFoundError("Run the slate_review module with --fetch first.")
    url = f"https://raw.githubusercontent.com/nflverse/nfldata/{revision}/data/games.csv"
    cache_file(target, url, record, fetch=fetch)
    actual, earlier = read_window(target, year, week, reference=False)
    if deadline(actual, year, week) != cutoff or actual != expected:
        raise ValueError(
            "Game identity, teams, site, week or kickoff changed across revisions."
        )
    summary = {
        "season": year,
        "week": week,
        "cutoff": cutoff.isoformat(),
        "schedule_commit": revision,
        "committed_at": committed.isoformat(),
        "slate_games": len(actual) - len(scores),
    }
    for label, season in (("season_to_date", year), ("previous_season", year - 1)):
        ids = {g for g in scores if actual[g][0] == season}
        if not ids or any(actual[g][-1] >= committed for g in ids):
            raise ValueError("Missing prior games or a kickoff too late for this revision.")
        summary[label + "_games"] = len(ids)
        summary[label + "_missing_scores"] = len(ids - earlier.keys())
        summary[label + "_different_scores"] = sum(
            earlier[g] != scores[g] for g in ids & earlier.keys()
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true", help="Retrieve missing pinned schedules"
    )
    args = parser.parse_args()
    records = json.loads(MANIFEST.read_text())
    if [(r["season"], r["week"]) for r in records] != list(REVISIONS):
        raise ValueError("Review the schedule sample before proceeding.")
    prepare_inputs()
    rows = [review(r, CACHE / "schedule.csv", fetch=args.fetch) for r in records]
    output = Path("artifacts/slate_review.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(output.read_text())
    print("Commit dates alone do not establish when these schedules were public.")


if __name__ == "__main__":
    main()

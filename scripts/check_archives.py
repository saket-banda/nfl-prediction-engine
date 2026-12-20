"""Optional second check of the three timing candidates, using base R for RDS input."""

import argparse
import csv
import json
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

from nfl_prediction_engine.audit import COMPARE_FIELDS, compare_versions, read_schedule, timing
from nfl_prediction_engine.audit_inputs import CACHE, cache_file, prepare_inputs

RDS_FIELDS = """
args <- commandArgs(trailingOnly=TRUE)
d <- readRDS(args[1])
write.csv(d[d$season_type == 'REG', args[-1]], row.names=FALSE)
"""


def check_snapshot(record: dict, schedule: pl.DataFrame, *, fetch: bool) -> dict:
    year, week = record["season"], record["week"]
    tag, revision = record["archive"], record["schedule_commit"]
    cutoff = datetime.fromisoformat(record["cutoff"])
    if (
        (year, week) not in {(2022, 18), (2023, 16), (2023, 18)}
        or datetime.fromisoformat(record["committed_at"]) > cutoff
        or not re.fullmatch("[0-9a-f]{40}", revision)
    ):
        raise ValueError("Unreviewed schedule revision or period.")
    root = CACHE / "candidates" / f"{year}_{week}"
    urls = {
        "csv": f"https://raw.githubusercontent.com/nflverse/nfldata/{revision}/data/games.csv",
        "rds": f"https://github.com/nflverse/nflverse-data-archives/releases/download/archive-{tag}/pbp_play_by_play_{year}.rds",
    }
    for ext, url in urls.items():
        cache_file(root.with_suffix(f".{ext}"), url, record[ext], fetch=fetch)

    with root.with_suffix(".csv").open() as source:
        rows = list(csv.DictReader(source))
    if max(int(r["season"]) for r in rows) > year:
        raise ValueError("Unexpected later season in schedule.")
    slate = [
        r
        for r in rows
        if (int(r["season"]), int(r["week"])) == (year, week) and r["game_type"] == "REG"
    ]
    eastern = ZoneInfo("America/New_York")
    first = min(
        datetime.fromisoformat(f"{r['gameday']}T{r['gametime']}").replace(tzinfo=eastern)
        for r in slate
    )
    if first.astimezone(UTC) - timedelta(hours=24) != cutoff:
        raise ValueError("Historical schedule implies a different cutoff.")
    games = schedule.filter(pl.col("season") == year)
    expected = set(games.filter(pl.col("week") == week)["game_id"])
    if {r["game_id"] for r in slate} != expected or len(slate) != len(expected):
        raise ValueError("Game slate changed after forecast cutoff.")

    fields = ["season", "week", "game_id", "play_id", *COMPARE_FIELDS]
    command = ["Rscript", "--vanilla", "-e", RDS_FIELDS, str(root.with_suffix(".rds")), *fields]
    keys = pl.read_csv(
        subprocess.check_output(command), null_values="NA", infer_schema_length=None
    )
    modern = pl.read_parquet(
        CACHE / f"play_by_play_{year}.parquet", columns=[*fields, "season_type"]
    ).filter(
        (pl.col("season") == year) & (pl.col("season_type") == "REG") & (pl.col("week") < week)
    )
    if set(keys["season"]) != {year} or keys["week"].max() >= week:
        raise ValueError("Archive contains games outside its historical window.")
    prior = games.filter(pl.col("week") < week)
    archived = set(keys.select("week", "game_id").rows())
    reference = set(prior.select("week", "game_id").rows())
    return {
        "season": year,
        "week": week,
        "slate_games": len(slate),
        "prior_games": len(reference),
        "missing": len(reference - archived),
        "extra": len(archived - reference),
        "duplicate_keys": keys.height - keys.select("game_id", "play_id").n_unique(),
        **compare_versions(keys, modern),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Fetch missing candidate inputs")
    args = parser.parse_args()
    prepare_inputs()
    schedule = read_schedule(CACHE / "schedule.csv")
    screens = timing(schedule, Path("config/nflverse_archive_index.csv"))
    records = json.loads(Path("config/nflverse_candidates.json").read_text())
    expected = {
        (r["season"], r["week"], r["cutoff"], r["first_archive_before_opener"][:10])
        for r in screens
        if r["by_cutoff"]
    }
    supplied = {(r["season"], r["week"], r["cutoff"], r["archive"]) for r in records}
    if expected != supplied or len(records) != len(expected):
        raise ValueError("Inspect the archive candidate list before proceeding.")
    results = [check_snapshot(r, schedule, fetch=args.fetch) for r in records]
    output = Path("artifacts/nflverse_candidates.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(results).write_csv(output)
    print(output.read_text())


if __name__ == "__main__":
    main()

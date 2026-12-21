"""Screen historical source evidence independently of model or outcome data."""

import argparse
import csv
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

from .audit import read_schedule
from .audit_inputs import CACHE, cache_file, prepare_inputs
from .audit_timing import _utc
from .play_review import REVIEW_FIELDS, classify_plays
from .rds import read_regular_plays

RAW = CACHE / "metadata/raw-history.git"
RAW_TIP = "e7a0ee58540d289ee94093d9164c10e7d8a03cfd"  # January 7, 2024
RAW_URL = "https://github.com/nflverse/nflfastR-raw.git"
HISTORY = Path("config/nflverse_history.csv")
LEGACY = Path("config/legacy_play_revisions.csv")
SUMMER = {"2022-06-15": 2021, "2023-07-15": 2022}


@dataclass(frozen=True)
class Archive:
    tag: str
    season: int
    timestamp: datetime
    game_ids: frozenset[str]


def sources(records: list[dict]) -> list[tuple[Path, str, dict]]:
    """Validate all input seasons and tags before any network request."""
    result = []
    for row in records:
        tag, year = row["archive"], int(row["season"])
        when = date.fromisoformat(tag)
        if tag != when.isoformat() or year not in (2021, 2022, 2023):
            raise ValueError("Unreviewed archive period.")
        if SUMMER.get(tag) != year and not (
            year in (2022, 2023) and date(year, 9, 1) <= when <= date(year + 1, 1, 7)
        ):
            raise ValueError("Archive outside the audited season.")
        url = (
            "https://github.com/nflverse/nflverse-data-archives/releases/download/"
            f"archive-{tag}/pbp_play_by_play_{year}.rds"
        )
        result.append(
            (CACHE / "history" / f"{tag}.rds", url, dict(row, bytes=int(row["bytes"])))
        )
    if len(result) != len({path for path, _, _ in result}):
        raise ValueError("Duplicate archive tags.")
    return result


def read_archives(games: pl.DataFrame, *, fetch: bool) -> list[Archive]:
    with HISTORY.open() as file:
        inputs = sources(list(csv.DictReader(file)))
    archives, diagnostics = [], []
    for path, url, row in inputs:
        cache_file(path, url, row, fetch=fetch)
        year = int(row["season"])
        stamp = max(
            _utc(datetime.fromisoformat(row[k])) for k in ("published_at", "updated_at")
        )
        plays = classify_plays(read_regular_plays(path, REVIEW_FIELDS))
        if set(plays["season"]) != {year}:
            raise ValueError(f"Unexpected archive season in {path.name}.")
        keys = set(plays.select("week", "game_id").rows())
        expected = set(games.filter(pl.col("season") == year).select("week", "game_id").rows())
        if not keys <= expected:
            raise ValueError(f"Unmatched game or week in {path.name}.")
        ids = frozenset(game for _, game in keys)
        archives.append(Archive(row["archive"], year, stamp, ids))
        diagnostics.append(
            {
                "archive": row["archive"],
                "season": year,
                "timestamp": stamp.isoformat(),
                "games": len(ids),
                "rows": plays.height,
                "needs_review": plays.filter(pl.col("disposition") == "review").height,
            }
        )
    pl.DataFrame(diagnostics).write_csv("artifacts/archive_checks.csv")
    return archives


def find_archive(
    archives: list[Archive],
    season: int,
    required: set[str],
    kickoffs: dict[str, datetime],
    cutoff: datetime,
) -> str | None:
    """Screen game presence only. A kickoff is an optimistic lower time bound."""
    if not required:
        return None
    latest_start = max(_utc(kickoffs[g]) for g in required)
    eligible = [
        a
        for a in archives
        if a.season == season and latest_start < _utc(a.timestamp) <= _utc(cutoff)
    ]
    if not eligible:
        return None
    newest = max(eligible, key=lambda a: a.timestamp)
    if sum(a.timestamp == newest.timestamp for a in eligible) > 1:
        raise ValueError("Conflicting archive timestamps.")
    return newest.tag if required <= newest.game_ids else None


def raw_history(*, fetch: bool) -> list[tuple[datetime, str]]:
    """Read the pinned first-parent history. Fetch no blobs and never check out files."""
    if fetch and not (RAW / "refs/heads/through-2023").exists():
        if not RAW.exists():
            RAW.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["git", "init", "--bare", str(RAW)], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(RAW),
                "-c",
                f"remote.origin.url={RAW_URL}",
                "fetch",
                "--no-tags",
                "--filter=blob:none",
                "origin",
                f"{RAW_TIP}:refs/heads/through-2023",
            ],
            check=True,
        )
    if not RAW.is_dir():
        raise FileNotFoundError("Missing Git history. Run make history-fetch first.")
    log = subprocess.check_output(
        ["git", "-C", str(RAW), "log", "--first-parent", "--format=%ct %H", RAW_TIP], text=True
    )
    return [
        (datetime.fromtimestamp(int(t), UTC), rev)
        for t, rev in (line.split() for line in log.splitlines())
    ]


def raw_ids(revision: str, season: int) -> set[str]:
    """Only filenames. Other files in the tree are irrelevant to this screen."""
    if season not in range(2020, 2024):
        raise ValueError("Outside raw history review.")
    tree = subprocess.check_output(
        [
            "git",
            "-C",
            str(RAW),
            "ls-tree",
            "-r",
            "--name-only",
            revision,
            "--",
            f"raw/{season - 1}/",
            f"raw/{season}/",
        ],
        text=True,
    )
    return {
        Path(p).name.removesuffix(".json.gz")
        for p in tree.splitlines()
        if p.endswith(".json.gz")
        and Path(p).parent in (Path("raw") / str(season), Path("raw") / str(season - 1))
        and Path(p).name.startswith(Path(p).parent.name + "_")
    }


def weekly_evidence(
    games: pl.DataFrame,
    archives: list[Archive],
    raw: list[tuple[datetime, str]],
    legacy: dict[int, list[tuple[datetime, str]]],
) -> list[dict]:
    """Compare a full prior slate with one fixed in-season reporting delay."""
    dates, slates = {}, defaultdict(set)
    zone = ZoneInfo("America/New_York")
    for y, w, gid, day, time in games.select(
        "season", "week", "game_id", "gameday", "gametime"
    ).rows():
        dates[gid] = (
            datetime.fromisoformat(f"{day}T{time}").replace(tzinfo=zone).astimezone(UTC)
        )
        slates[y, w].add(gid)

    rows = []
    for (year, week), slate in sorted(slates.items()):
        if year < 2018:
            continue
        if year > 2023:
            raise ValueError("Reserved season.")
        cutoff = min(dates[g] for g in slate) - timedelta(hours=24)
        prior = {g for (y, _), ids in slates.items() if y == year - 1 for g in ids}
        recent = {g for w in range(1, week) for g in slates.get((year, w), set())}
        if not prior or any((year, w) not in slates for w in range(1, week)):
            raise ValueError("Incomplete schedule.")
        delayed = recent - slates.get((year, week - 1), set())
        lower = max(dates[g] for g in (recent or prior))
        row = dict(
            season=year,
            week=week,
            cutoff=cutoff.isoformat(),
            prior_games=len(prior),
            current_games=len(recent),
            delayed_games=len(delayed),
        )
        if year <= 2021 and week > 1:
            hits = [(t, sha) for t, sha in legacy.get(year, []) if lower < t <= cutoff]
            row["legacy_candidate"] = bool(hits)
            row["legacy_sha"] = max(hits)[1] if hits else None
        if year >= 2020:
            # Git returns the newest first-parent revision first on equal timestamps.
            eligible = [(t, sha) for t, sha in raw if t <= cutoff]
            if not eligible:
                raise ValueError("Incomplete raw history before the forecast cutoff.")
            stamp, rev = max(eligible, key=lambda entry: entry[0])
            found = raw_ids(rev, year)
            row.update(
                raw_revision=rev,
                raw_commit_time=stamp.isoformat(),
                raw_missing_current=len(recent - found),
                raw_missing_prior=len(prior - found),
                raw_candidate=stamp > lower and (prior | recent) <= found,
            )
        if year >= 2022:
            prev = find_archive(archives, year - 1, prior, dates, cutoff)
            row["prior_archive"] = prev
            for name, ids in (("full", recent), ("delayed", delayed)):
                tag = find_archive(archives, year, ids, dates, cutoff)
                row[name + "_archive"] = tag
                row[name + "_candidate"] = bool(prev and (not ids or tag))
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true", help="Retrieve pinned historical inputs"
    )
    args = parser.parse_args()
    prepare_inputs()
    games = read_schedule(CACHE / "schedule.csv")
    Path("artifacts").mkdir(exist_ok=True)
    raw = raw_history(fetch=args.fetch)
    archives = read_archives(games, fetch=args.fetch)
    legacy = defaultdict(list)
    with LEGACY.open() as file:
        for row in csv.DictReader(file):
            stamp = _utc(datetime.fromisoformat(row["committed_at"]))
            legacy[int(row["season"])].append((stamp, row["sha"]))
    records = weekly_evidence(games, archives, raw, legacy)
    report = pl.from_dicts(records, infer_schema_length=None)
    report.write_csv("artifacts/history_windows.csv")
    for season in sorted(set(report["season"])):
        year = report.filter(pl.col("season") == season)
        summary = [
            f"{key} {year[key].sum()}/{year[key].count()}"
            for key in year.columns
            if key.endswith("_candidate") and year[key].count()
        ]
        print(season, *summary)
    print("Candidate screens only. Blank cells in history_windows.csv are outside the screen.")


if __name__ == "__main__":
    main()

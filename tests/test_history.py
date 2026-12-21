"""Exercise the historical evidence screens without reading game data or Git remotes."""

import csv
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import polars as pl
import pytest

from nfl_prediction_engine import history

WHEN = datetime(2023, 9, 21, 0, 15, tzinfo=UTC)
DAY = timedelta(days=1)
FILE = history.Archive("earlier", 2023, WHEN, frozenset({"one"}))


def test_pinned_inventory_matches_the_earlier_release_screen():
    with history.HISTORY.open() as file:
        records = list(csv.DictReader(file))
    sources = history.sources(records)
    assert len(sources) == 29
    tags = {r["archive"]: r for r in records}
    assert history.SUMMER.keys() <= tags.keys()
    with open("config/nflverse_archive_index.csv") as file:
        releases = {r["tag"].removeprefix("archive-"): r for r in csv.DictReader(file)}
    for tag, record in tags.items():
        source = releases[tag]
        assert source["published_at"] == record["published_at"]
        if record["season"] in {"2022", "2023"}:
            assert source[f"pbp_{record['season']}_updated_at"] == record["updated_at"]
    with open("config/nflverse_candidates.json") as file:
        for record in json.load(file):
            assert tags[record["archive"]]["sha256"] == record["rds"]["sha256"]


@pytest.mark.parametrize(
    ("year", "tag"),
    [(2024, "2024-09-12"), (2025, "2025-09-12"), (2023, "2024-09-12"), (2021, "2022-10-20")],
)
def test_archive_guard_precedes_fetch(year, tag):
    with pytest.raises(ValueError, match="archive|Archive"):
        history.sources([dict(archive=tag, season=year, bytes=1)])


def test_reject_ambiguous_and_incomplete_archives():
    def choose(*archives):
        return history.find_archive(list(archives), 2023, {"one"}, {"one": WHEN - DAY}, WHEN)

    assert choose(FILE) == "earlier"
    assert not choose(replace(FILE, timestamp=WHEN - DAY))
    assert not choose(replace(FILE, timestamp=WHEN + timedelta(seconds=1)))
    assert not choose(replace(FILE, season=2022))
    assert not choose(
        replace(FILE, timestamp=WHEN - timedelta(hours=1)), replace(FILE, game_ids=frozenset())
    )
    with pytest.raises(ValueError, match="Conflicting"):
        choose(FILE, replace(FILE, tag="other"))


def schedule():
    # One prior game per year followed by three weeks in 2023.
    rows = [(y, 1, str(y), f"{y}-09-07") for y in range(2017, 2022)] + [
        (2022, 1, "prior", "2022-09-08"),
        (2023, 1, "one", "2023-09-07"),
        (2023, 2, "two", "2023-09-14"),
        (2023, 3, "three", "2023-09-21"),
    ]
    return pl.DataFrame(
        rows, schema=["season", "week", "game_id", "gameday"], orient="row"
    ).with_columns(gametime=pl.lit("20:15"))


def test_week_one_lag_and_late_names(monkeypatch):
    games = schedule()
    summer = history.Archive("summer", 2022, WHEN - 60 * DAY, frozenset({"prior"}))
    revisions = [
        (WHEN + DAY, "future"),
        (WHEN, "at"),
        (WHEN - 15 * DAY, "old"),
        (WHEN - 1800 * DAY, "start"),
    ]

    def names(rev, year):
        assert rev != "future"
        return {"one", "prior"} if rev == "at" else {"prior"}

    monkeypatch.setattr(history, "raw_ids", names)
    rows = history.weekly_evidence(games, [summer, FILE], revisions, {})
    first, second, third = rows[-3:]
    assert first["full_candidate"] and first["prior_archive"] == "summer"
    assert not second["full_candidate"] and second["delayed_candidate"]
    assert third["cutoff"] == WHEN.isoformat()
    assert not third["full_candidate"] and third["delayed_candidate"]
    assert third["delayed_games"] == 1 and third["current_games"] == 2
    assert third["raw_missing_current"] == 1 and not third["raw_candidate"]
    assert third["raw_revision"] == "at"
    assert not history.weekly_evidence(games, [FILE], revisions, {})[-3]["full_candidate"]


def test_legacy_screen_does_not_infer_coverage_from_a_file_name():
    games = schedule().head(2)
    next_week = games.tail(1).with_columns(
        week=pl.lit(2, dtype=pl.Int64), game_id=pl.lit("z"), gameday=pl.lit("2018-09-13")
    )
    cutoff = datetime(2018, 9, 13, 0, 15, tzinfo=UTC)
    legacy = {2018: [(cutoff, "timely"), (cutoff + DAY, "late")]}
    first, second = history.weekly_evidence(pl.concat([games, next_week]), [], [], legacy)
    assert "legacy_candidate" not in first
    assert second["legacy_sha"] == "timely"
    assert "raw_candidate" not in second


def test_raw_screen_requires_correct_game_path_and_format(monkeypatch):
    def listing(args, *, text):
        assert "ls-tree" in args and "--name-only" in args
        return (
            "raw/2022/2022_one.json.gz\nraw/2023/2023_two.rds\n"
            "raw/2022/2023_other.json.gz\nraw/2023/sub/2023_other.json.gz\n"
        )

    monkeypatch.setattr(history.subprocess, "check_output", listing)
    assert history.raw_ids("revision", 2023) == {"2022_one"}
    with pytest.raises(ValueError, match="Outside"):
        history.raw_ids("revision", 2024)


def test_missing_raw_cache_cannot_trigger_network(monkeypatch, tmp_path):
    monkeypatch.setattr(history, "RAW", tmp_path / "missing")
    with pytest.raises(FileNotFoundError):
        history.raw_history(fetch=False)


def test_reject_missing_weeks_and_reserved_schedule_rows(monkeypatch):
    monkeypatch.setattr(history, "raw_ids", lambda *_: set())
    with pytest.raises(ValueError, match="Incomplete schedule"):
        history.weekly_evidence(
            schedule().filter(pl.col("week") != 2), [], [(WHEN - 2000 * DAY, "start")], {}
        )
    for year in (2024, 2025):
        with pytest.raises(ValueError, match="Reserved season"):
            history.weekly_evidence(schedule().tail(1).with_columns(season=year), [], [], {})


def test_legacy_inventory_scopes_shared_revisions_by_season():
    with history.LEGACY.open() as src:
        records = list(csv.DictReader(src))
    assert len(records) == len({(r["season"], r["sha"]) for r in records}) == 218
    assert {r["season"] for r in records} == {"2018", "2019", "2020", "2021"}
    assert all(datetime.fromisoformat(r["committed_at"]).tzinfo == UTC for r in records)

"""Exercise real SQLite views and snapshot publication with miniature local inputs."""

import sqlite3
from contextlib import closing

import polars as pl
import pytest

from nfl_prediction_engine import audit
from nfl_prediction_engine import retrospective as store


def game(key="first", week=9, day="2023-11-02", **changes):
    return (
        dict(
            game_id=key,
            season=2023,
            game_type="REG",
            week=week,
            gameday=day,
            gametime="20:15",
            home_team="LV",
            away_team="LAC",
            location="Home",
            home_score="12",
            away_score="10",
        )
        | changes
    )


def event(key="first", week=9, day="2023-11-02", **changes):
    return (
        dict.fromkeys(store.REVIEW_FIELDS, 0)
        | dict(
            game_id=key,
            season=2023,
            season_type="REG",
            week=week,
            game_date=day,
            home_team="OAK",
            away_team="SD",
            posteam="OAK",
            defteam="SD",
            play_id=1,
            down=1,
            play_type="pass",
            play_type_nfl="PASS",
            yards_gained=4.0,
            pass_attempt=1,
            qb_dropback=1,
        )
        | changes
    )


@pytest.fixture
def databases():
    with closing(sqlite3.connect(":memory:")) as a, closing(sqlite3.connect(":memory:")) as b:
        store._initialize(a, "inputs.sqlite3", "test")
        store._initialize(b, "results.sqlite3", "test")
        yield a, b


def test_calendar_and_history_are_weekly_and_strict(databases):
    inputs, results = databases
    games = pl.DataFrame(
        [
            game("earlier", 18, "2023-01-08", season=2022),
            game(),
            game("sunday", 9, "2023-11-05"),
            game("delayed", 8, "2023-11-01"),  # Exactly at W9 cutoff.
            game("next", 10, "2023-11-09"),
        ]
    )
    store.write_schedule(inputs, results, games, games)
    store.check_calendar(inputs, results)
    assert inputs.execute(
        "SELECT game_id,cutoff_utc FROM targets WHERE week>=9 AND season=2023 ORDER BY kickoff_utc"
    ).fetchall() == [
        ("first", "2023-11-02T00:15:00Z"),
        ("sunday", "2023-11-02T00:15:00Z"),
        ("next", "2023-11-09T01:15:00Z"),  # DST ended.
    ]
    assert inputs.execute(
        "SELECT game_id FROM prior_games WHERE forecast_season=2023 AND forecast_week=9"
    ).fetchall() == [("earlier",)]
    assert inputs.execute(
        "SELECT COUNT(*) FROM prior_games WHERE forecast_season=2022"
    ).fetchone() == (0,)
    results.execute("DELETE FROM results WHERE game_id='sunday'")
    with pytest.raises(ValueError, match="targets or results"):
        store.check_calendar(inputs, results)


@pytest.mark.parametrize(
    "changes",
    [
        dict(season=2024),
        dict(season=2025),
        dict(game_type="POST"),
        dict(home_score="-1"),
        dict(away_score=None),
    ],
)
def test_invalid_fixture_or_outcome(databases, changes):
    rows = pl.DataFrame([game(**changes)])
    with pytest.raises(ValueError):
        store.write_schedule(*databases, rows, rows)


def test_reject_bad_keys(databases):
    rows = pl.DataFrame([game(), game("second")])
    for scores in ([game()], [game(), game()], [game(), game("extra")]):
        with pytest.raises(ValueError, match="one-to-one"):
            store.write_schedule(*databases, rows, pl.DataFrame(scores))


@pytest.mark.parametrize(
    "changes",
    [
        dict(down=5),
        dict(pass_attempt=0),
        dict(play_id=1.5),
        dict(week=10),
        dict(play_deleted=1),
        dict(game_id="extra"),
        dict(season=2024),
    ],
)
def test_invalid_event_or_incomplete_game(databases, changes):
    rows = pl.DataFrame([game()])
    store.write_schedule(*databases, rows, rows)
    with pytest.raises(ValueError):
        store.write_events(databases[0], 2023, rows, pl.DataFrame([event(**changes)]))


@pytest.fixture
def miniature(monkeypatch, tmp_path):
    """Use the production writer on two fake games without a network call."""
    monkeypatch.setattr(store, "CACHE", tmp_path)
    monkeypatch.setattr(store, "ROOT", tmp_path / "published")
    for module in (store, audit):
        monkeypatch.setattr(module, "YEARS", range(2023, 2024))
    monkeypatch.setattr(store, "prepare_inputs", lambda: None)
    spec = {"fixture": "one"}
    monkeypatch.setattr(store, "identity", lambda: spec.copy())
    pl.DataFrame([game(), game("next", 10, "2023-11-09")]).write_csv(tmp_path / "schedule.csv")
    pl.DataFrame(
        [
            event(),
            event(play_id=2, play_deleted=1),
            event("next", 10, "2023-11-09"),
        ]
    ).write_parquet(tmp_path / "play_by_play_2023.parquet")
    return spec


def test_snapshot_retries_and_isolation(miniature):
    with pytest.raises(FileNotFoundError):
        store.build(verify_only=True)
    folder = store.build()
    original = (folder / "manifest.json").read_bytes()
    assert store.build() == store.build(verify_only=True) == folder
    assert (folder / "manifest.json").read_bytes() == original
    with closing(store.readonly(folder / "inputs.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM events").fetchone() == (3,)
        assert db.execute(
            "SELECT forecast_week,game_id,play_id,offense_franchise,defense_franchise FROM prior_plays"
        ).fetchall() == [(10, "first", 1, "LV", "LAC")]
        for relation in ("games", "events", "targets", "prior_games", "prior_plays"):
            assert all(
                "score" not in r[1] for r in db.execute(f"PRAGMA table_info({relation})")
            )
        with pytest.raises(sqlite3.OperationalError, match="no such table"):
            db.execute("SELECT * FROM results")
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            db.execute("DELETE FROM games")
    with closing(store.readonly(folder / "results.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM results").fetchone() == (2,)
    miniature["fixture"] = "two"
    newer = store.build()
    assert newer != folder
    assert (folder / "manifest.json").read_bytes() == original
    path = newer / "results.sqlite3"
    path.chmod(0o644)
    path.write_bytes(b"damaged")
    with pytest.raises(ValueError, match="changed or incomplete"):
        store.build()
    assert path.read_bytes() == b"damaged"


def test_failed_stage_is_never_published(miniature, monkeypatch):
    def change_definition():
        if store.ROOT.exists():
            miniature["fixture"] = "changed"

    monkeypatch.setattr(store, "prepare_inputs", change_definition)
    with pytest.raises(ValueError, match="definition changed"):
        store.build()
    assert list(store.ROOT.iterdir()) == []

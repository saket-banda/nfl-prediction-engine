"""Check both Option C policies on synthetic schedules, isolated from outcome values."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine import retrospective as store
from nfl_prediction_engine import timing


@pytest.fixture
def calendar():
    with (
        closing(sqlite3.connect(":memory:")) as inputs,
        closing(sqlite3.connect(":memory:")) as results,
    ):
        store._initialize(inputs, "inputs.sqlite3", "test")
        store._initialize(results, "results.sqlite3", "test")
        for year in range(2010, 2024):
            for week in range(1, 18 if year < 2021 else 19):
                kickoff = datetime(year, 9, 1, 20, tzinfo=UTC) + timedelta(weeks=week - 1)
                key = f"{year}-{week}"
                inputs.execute(
                    "INSERT INTO games VALUES(?,?,?,?, 'A','B','A','B','Home')",
                    (key, year, week, kickoff.strftime("%Y-%m-%dT%H:%M:%SZ")),
                )
                results.execute("INSERT INTO results VALUES(?,7,3)", (key,))
                inputs.execute(
                    """INSERT INTO events
                    (game_id,play_id,home_team,away_team,offense_franchise,defense_franchise,
                     down,yards_gained,pass_scramble_overlap,disposition,play_family)
                    VALUES (?,1,'A','B','A','B',2,4,0,'run','run')""",
                    (key,),
                )
                inputs.execute(
                    """INSERT INTO events
                    (game_id,play_id,home_team,away_team,pass_scramble_overlap,disposition)
                    VALUES (?,2,'A','B',0,'deleted')""",
                    (key,),
                )
        yield inputs, results


def test_paired_timing_audit_never_reads_scores(calendar):
    inputs, results = calendar

    def protect(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and table == "results" and column != "game_id":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    results.set_authorizer(protect)
    rows = timing.paired_report(inputs, results, "test")
    assert len(rows) == 482
    for primary, delayed in zip(rows[::2], rows[1::2], strict=True):
        assert (primary["policy"], delayed["policy"]) == ("primary", "sensitivity")
        for col in ("snapshot", "rules_sha256", "cutoff_utc", "targets", "target_keys_sha256"):
            assert primary[col] == delayed[col]
        gap = int(primary["week"] > 1)
        assert primary["history_games"] - delayed["history_games"] == gap
        assert primary["eligible_play_links"] == primary["history_games"]
        assert primary["fitting_candidates"] - delayed["fitting_candidates"] == (
            gap if primary["season"] > 2010 else 0
        )
        if not gap:
            assert primary["history_keys_sha256"] == delayed["history_keys_sha256"]


def test_filter_play_and_result_keys_by_the_same_week(calendar):
    inputs, _ = calendar
    timing.install(inputs, "test")

    def keys(table, policy, week):
        return {
            g
            for (g,) in inputs.execute(
                f"""SELECT game_id FROM {table}
            WHERE policy=? AND forecast_season=2011 AND forecast_week=?""",
                (policy, week),
            )
        }

    for table in ("timing_play_keys", "timing_result_keys"):
        warmup = {f"2010-{w}" for w in range(1, 18)} if table == "timing_play_keys" else set()
        assert keys(table, "sensitivity", 1) == keys(table, "primary", 1) == warmup
        assert keys(table, "sensitivity", 2) == warmup
        assert keys(table, "primary", 2) == warmup | {"2011-1"}
        assert keys(table, "sensitivity", 3) == warmup | {"2011-1"}
        assert keys(table, "primary", 3) == warmup | {"2011-1", "2011-2"}
    assert not inputs.execute(
        "SELECT 1 FROM timing_play_keys WHERE play_id=2 LIMIT 1"
    ).fetchone()


def test_delayed_postponement_and_invalid_study(calendar):
    db, _ = calendar
    with pytest.raises(ValueError, match="snapshot"):
        timing.install(db, "other")
    db.execute("""UPDATE games SET kickoff_utc='2011-09-14T20:00:00Z' WHERE game_id='2011-1'""")
    timing.install(db, "test")
    assert not db.execute("""SELECT 1 FROM timing_history WHERE game_id='2011-1'
        AND forecast_season=2011 AND forecast_week=3""").fetchone()
    assert db.execute("""SELECT COUNT(*) FROM timing_history WHERE game_id='2011-1'
        AND forecast_season=2011 AND forecast_week=4""").fetchone() == (2,)


def test_incomplete_play_history(calendar):
    db, results = calendar
    db.execute("DELETE FROM events WHERE game_id='2020-1'")
    with pytest.raises(ValueError, match="play history"):
        timing.paired_report(db, results, "test")


def test_changed_lag_rejected(calendar, tmp_path, monkeypatch):
    db, _ = calendar
    sql = tmp_path / "rules.sql"
    sql.write_text(timing.SQL.read_text().replace("('sensitivity', 1)", "('sensitivity', 0)"))
    with monkeypatch.context() as m:
        m.setattr(timing, "SQL", sql)
        with pytest.raises(ValueError, match="Option C"):
            timing.install(db, "test")

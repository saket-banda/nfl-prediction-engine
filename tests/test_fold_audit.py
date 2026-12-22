"""Synthetic schedules, including postponements, warm-up and malformed result joins."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta, timezone

import pytest

from nfl_prediction_engine import fold_audit as audit
from nfl_prediction_engine import retrospective as store

CUTOFF = datetime(2023, 10, 1, 1, tzinfo=UTC)
DAY = timedelta(days=1)
GAME = audit.Fixture


def test_all_weekly_targets_stay_together_and_history_grows():
    games = [
        GAME("last", 2022, 18, CUTOFF - 250 * DAY),
        GAME("early", 2023, 1, CUTOFF - 7 * DAY),
        GAME("postponed", 2023, 1, CUTOFF),
        GAME("opener", 2023, 2, (CUTOFF + DAY).astimezone(timezone(timedelta(hours=-5)))),
        GAME("later", 2023, 2, CUTOFF + 4 * DAY),
        GAME("next", 2023, 3, CUTOFF + 8 * DAY),
    ]
    folds = list(audit.expanding_weeks(reversed(games)))
    assert folds == list(audit.expanding_weeks(games))
    assert not folds[0].prior
    assert folds[2].cutoff == CUTOFF and folds[2].cutoff.tzinfo is UTC
    assert folds[2].targets == {"opener", "later"}
    assert folds[2].prior == {"early", "last"}
    assert folds[3].prior == {"early", "last", "opener", "later", "postponed"}
    assert all(not f.targets & f.prior for f in folds)


@pytest.mark.parametrize(
    "games",
    [
        [],
        [GAME("a", 2024, 1, CUTOFF)],
        [GAME("a", 2025, 1, CUTOFF)],
        [GAME("a", 2023, 1, CUTOFF.replace(tzinfo=None))],
        [GAME("a", 2023, 1, CUTOFF), GAME("a", 2023, 2, CUTOFF + 7 * DAY)],
        [GAME("a", 2023, 1, CUTOFF), GAME("b", 2023, 2, CUTOFF)],
    ],
)
def test_reject_unsafe_calendar(games):
    with pytest.raises(ValueError):
        list(audit.expanding_weeks(games))


@pytest.fixture
def databases():
    with (
        closing(sqlite3.connect(":memory:")) as inputs,
        closing(sqlite3.connect(":memory:")) as results,
    ):
        store._initialize(inputs, "inputs.sqlite3", "draft")
        store._initialize(results, "results.sqlite3", "draft")
        for game, year, week in [
            ("warm", 2010, 1),
            ("first", 2011, 1),
            ("second", 2011, 2),
            ("next", 2012, 1),
        ]:
            kickoff = f"{year}-09-{week * 7:02d}T20:00:00Z"
            inputs.execute(
                "INSERT INTO games VALUES(?,?,?,?, 'A','B','A','B','Home')",
                (game, year, week, kickoff),
            )
            results.execute("INSERT INTO results VALUES(?,14,7)", (game,))
        yield inputs, results


def test_calendar_uses_only_ids_and_excludes_warmup(databases):
    inputs, results = databases

    def deny_scores(action, table, column, *unused):
        if action == sqlite3.SQLITE_READ and table == "results" and column != "game_id":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    results.set_authorizer(deny_scores)
    with pytest.raises(sqlite3.DatabaseError):
        results.execute("SELECT home_score FROM results")
    rows = audit.weekly_report(inputs, results, "draft")
    assert [r["prior_games"] for r in rows] == [0, 1, 2, 3]
    assert [r["post_warmup_candidates"] for r in rows] == [0, 0, 1, 2]
    assert [r["one_week_gap_candidates"] for r in rows] == [0, 0, 0, 2]
    assert rows[-1]["candidate_keys_sha256"] == audit.key_hash(frozenset({"first", "second"}))
    assert rows[-1]["gap_keys_sha256"] == rows[-1]["candidate_keys_sha256"]


def test_mismatched_result_and_leaky_history_views_fail(databases):
    inputs, results = databases
    with pytest.raises(ValueError, match="snapshot"):
        audit.weekly_report(inputs, results, "wrong")
    inputs.executescript("""DROP VIEW prior_games;
        CREATE VIEW prior_games AS
        SELECT season AS forecast_season,week AS forecast_week,game_id FROM games;""")
    with pytest.raises(ValueError, match="boundaries"):
        audit.weekly_report(inputs, results, "draft")
    results.execute("DELETE FROM results WHERE game_id='first'")
    with pytest.raises(ValueError, match="result keys"):
        audit.weekly_report(inputs, results, "draft")


@pytest.mark.parametrize("late_field", ["cutoff_utc", "latest_target_kickoff_utc"])
def test_three_inner_seasons_end_before_each_selection(late_field):
    calendar = [
        dict(
            season=year,
            week=week,
            targets=1,
            snapshot="draft",
            mode="retrospective",
            post_warmup_candidates=1,
            cutoff_utc=(datetime(year, 9, 1, tzinfo=UTC) + 7 * DAY * week).isoformat(),
            latest_target_kickoff_utc=(
                datetime(year, 9, 4, tzinfo=UTC) + 7 * DAY * week
            ).isoformat(),
        )
        for year in range(2010, 2024)
        for week in range(1, 18 if year < 2021 else 19)
    ]
    rows = audit.nested_report(calendar)
    assert [r["outer_season"] for r in rows] == [*range(2017, 2024), 2022, 2023]
    assert all(
        (r["inner_first"], r["inner_last"]) == (r["outer_season"] - 3, r["outer_season"] - 1)
        for r in rows
    )
    with pytest.raises(ValueError, match="Incomplete"):
        audit.nested_report(calendar[:-1])
    late = next(r for r in calendar if r["season"] == 2016 and r["week"] == 17)
    with pytest.raises(ValueError, match="mix"):
        audit.nested_report([calendar[0] | {"mode": "replay"}, *calendar[1:]])
    late[late_field] = rows[0]["selection_utc"]
    with pytest.raises(ValueError, match="inner"):
        audit.nested_report(calendar)

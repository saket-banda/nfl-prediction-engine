"""Synthetic raw and processed game fixtures for the Phase 2C field audit."""

import gzip
import json

import polars as pl
import pytest

from nfl_prediction_engine.raw_compare import compare_game

GAME = "2023_01_A_B"


def event(i, kind, code=None, yards=0, text="action", **changes):
    stats = [] if code is None else [{"statId": code, "team.abbreviation": "A", "yards": yards}]
    return {
        "playId": i,
        "orderSequence": i,
        "playType": kind,
        "playDeleted": False,
        "playStats": stats,
        "playDescription": text,
        "yards": yards,
        "possessionTeam.abbreviation": "A",
        "down": 2,
    } | changes


def write_game(tmp_path, events, **changes):
    path = tmp_path / f"{GAME}.json.gz"
    game = {
        "homeTeam": {"abbreviation": ["B"]},
        "visitorTeam": {"abbreviation": ["A"]},
        "plays": events,
        "phase": ["FINAL"],
    } | changes
    with gzip.open(path, "wt", encoding="utf8") as target:
        json.dump({"data": {"viewer": {"gameDetail": game}}}, target)
    return path


def reference(*rows):
    return pl.DataFrame(
        rows, orient="row", schema=["play_id", "play_family", "disposition", "yards_gained"]
    ).with_columns(season=2023, week=1, game_id=pl.lit(GAME), posteam=pl.lit("A"), down=2)


def test_rebuild_plays_from_offensive_stats_and_exclude_other_events(tmp_path):
    catch = event(1, "PASS", 15, 8)
    catch["yards"] = 23
    catch["playStats"].append({"statId": 21, "yards": 8})
    path = write_game(
        tmp_path,
        [
            catch,
            event(2, "SACK", 20, -3),
            event(3, "INTERCEPTION", 19),
            event(4, "RUSH", 10, 2, "scrambles upfield"),
            event(5, "RUSH", 11, 4),
            event(6, "PASS", 14, 0, "spikes the ball"),
            event(7, "RUSH", 10, -1, "kneels"),
            event(8, "PASS", 77),
            event(9, "TIMEOUT"),
            event(11, "END_GAME"),
            event(10, "UNSPECIFIED", playDeleted=True),
        ],
    )
    frame = reference(
        (1, "pass", "pass", 8),
        (2, "pass", "sack", -3),
        (3, "pass", "pass", 0),
        (4, "run", "scramble", 2),
        (5, "run", "run", 4),
        (11, None, "missing_type", 0),
    )
    result = compare_game(path, GAME, frame)
    assert result["raw_final"] and not result["end_marker_has_time"]
    assert result["matched_eligible"] == 5
    assert result["raw_pass_count"] == 3 and result["raw_pass_yards"] == 5
    assert result["raw_run_count"] == 2 and result["raw_run_yards"] == 6
    assert result["different_disposition"] == result["different_yards"] == 0
    assert result["top_level_yard_differences"] == 1
    assert result["raw_only"] == 5
    assert result["raw_only_timeout"] == result["raw_only_deleted"] == 1
    assert all(type(v) in (bool, int, float) for v in result.values())


def test_reference_never_supplies_raw_values(tmp_path):
    path = write_game(
        tmp_path, [event(1, "RUSH", 10, 4), event(2, "PASS", 14), event(5, "END_GAME")]
    )
    frame = reference((1, "pass", "pass", 7), (3, "run", "run", 2)).with_columns(
        down=3, posteam=pl.lit("B")
    )
    result = compare_game(path, GAME, frame)
    assert result["eligible_raw_only"] == result["eligible_processed_only"] == 1
    assert result["raw_run_yards"] == 4 and result["processed_run_yards"] == 2
    assert result["different_down"] == result["different_possession"] == 1
    assert result["different_disposition"] == result["different_yards"] == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"phase": ["IN_PROGRESS"]},
        {"plays": [event(1, "PASS", 14)]},
        {"plays": [event(1, "END_GAME"), event(2, "PASS", 14)]},
        {"plays": [event(1, "END_GAME"), event(2, "END_GAME")]},
        {"homeTeam": {"abbreviation": ["X"]}},
    ],
)
def test_guard_completion_and_matchup(tmp_path, changes):
    path = write_game(tmp_path, [event(1, "PASS", 14), event(2, "END_GAME")], **changes)
    with pytest.raises(ValueError, match="completion|matchup"):
        compare_game(path, GAME, reference((1, "pass", "pass", 0)))


@pytest.mark.parametrize(
    "play",
    [
        event(1, "RUSH", 15),
        event(1, "UNKNOWN"),
        event(1, "PASS", 14, down=0),
        event(1, "RUSH", 10, playDeleted=None),
        event(1, "PASS", playStats=[]),
        event(1, "PASS", 15, playDescription=None),
        event(1, "RUSH", 10, **{"possessionTeam.abbreviation": "B"}),
        event(1, "PASS", playStats=[{"statId": 15}, {"statId": 16}]),
        event(1, "PASS", playStats=[{"statId": 15}, {"statId": 23}]),
    ],
)
def test_ambiguous_offensive_fields_fail_closed(tmp_path, play):
    path = write_game(tmp_path, [play, event(2, "END_GAME")])
    with pytest.raises(ValueError, match="stat|offensive"):
        compare_game(path, GAME, reference((1, "pass", "pass", 0)))


def test_reject_duplicated_events_before_comparison(tmp_path):
    row = event(1, "PASS", 14)
    frame = reference((1, "pass", "pass", 0))
    path = write_game(tmp_path, [row, row, event(2, "END_GAME")])
    with pytest.raises(ValueError, match="play key"):
        compare_game(path, GAME, frame)
    path = write_game(tmp_path, [row, event(2, "END_GAME")])
    with pytest.raises(ValueError, match="play key"):
        compare_game(path, GAME, pl.concat([frame, frame]))


def test_reject_reserved_or_unrelated_game_before_opening(tmp_path):
    frame = reference((1, "pass", "pass", 0))
    for year in (2024, 2025):
        game = f"{year}_01_A_B"
        with pytest.raises(ValueError, match="season"):
            compare_game(tmp_path / f"{game}.json.gz", game, frame)
    with pytest.raises(ValueError, match="matching"):
        compare_game(tmp_path / f"{GAME}.json.gz", GAME, frame.with_columns(week=2))

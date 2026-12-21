"""Synthetic event classification and report checks. No NFL inputs required."""

import polars as pl
import pytest

from nfl_prediction_engine import play_review as review


def event(index, **changes):
    return (
        dict(
            season=2015,
            season_type="REG",
            game_id="G",
            play_id=index,
            week=1,
            game_date="2015-09-13",
            home_team="OAK",
            away_team="SD",
            posteam="LV",
            defteam="SD",
            down=2.0,
            yards_gained=3.0,
            play_type="pass",
            play_type_nfl="PASS",
            pass_attempt=1,
            rush_attempt=0,
            qb_dropback=1,
            qb_scramble=0,
            sack=0,
            qb_kneel=0,
            qb_spike=0,
            two_point_attempt=0,
            play_deleted=0,
        )
        | changes
    )


def test_unique_families_and_overlapping_flags():
    run = dict(play_type="run", play_type_nfl="RUSH", pass_attempt=0, rush_attempt=1)
    rows = pl.DataFrame(
        [
            event(1, qb_scramble=1),
            event(2, qb_scramble=1, play_type_nfl="SACK", sack=1),
            event(3, **run, qb_dropback=0),
            event(4, **run, qb_scramble=1),
            event(5, play_type_nfl="INTERCEPTION"),
            event(6, play_type_nfl="UNSPECIFIED"),
            event(7, season_type="POST"),
        ]
    ).with_columns(home_score=0, desc=pl.lit("ignored"))
    result = review.classify_plays(rows)
    assert result["disposition"].to_list() == [
        "pass",
        "sack",
        "run",
        "scramble",
        "pass",
        "pass",
    ]
    assert result["play_family"].to_list() == ["pass", "pass", "run", "run", "pass", "pass"]
    assert result.filter(pl.col("pass_scramble_overlap"))["play_id"].to_list() == [1, 2]
    assert result["home_team"][0] == "OAK"
    assert result["home_franchise"][0] == result["offense_franchise"][0] == "LV"
    assert result["away_franchise"][0] == result["defense_franchise"][0] == "LAC"
    assert not {"home_score", "desc"} & set(result.columns)


def test_exclusions_take_precedence():
    rows = pl.DataFrame(
        [
            event(1, play_deleted=1, qb_scramble=1),
            event(2, play_type="no_play", qb_spike=1),
            event(3, play_type=None),
            event(4, two_point_attempt=1, down=None),
            event(5, qb_kneel=1),
            event(6, play_type="qb_spike"),
            event(7, play_type="extra_point"),
        ]
    )
    result = review.classify_plays(rows)
    assert result["disposition"].to_list() == [
        "deleted",
        "no_play",
        "missing_type",
        "two_point",
        "kneel",
        "spike",
        "kick",
    ]
    assert result["play_family"].null_count() == rows.height


def test_ambiguous_plays_are_quarantined():
    rows = pl.DataFrame(
        [
            event(1, pass_attempt=0),
            event(2, rush_attempt=1),
            event(3, play_deleted=None),
            event(4, down=1.5),
            event(5, yards_gained=float("nan")),
            event(6, qb_scramble=None),
            event(7, qb_scramble=1, play_type_nfl="UNSPECIFIED"),
            event(8, play_type_nfl="SACK", sack=0),
            event(9, defteam="OAK"),
            event(10, qb_kneel=None),
        ]
    )
    result = review.classify_plays(rows)
    assert result["disposition"].to_list() == ["review"] * rows.height
    assert result["play_family"].null_count() == rows.height


@pytest.mark.parametrize("season", [2024, 2025])
def test_reject_holdout_even_if_postseason(season):
    with pytest.raises(ValueError, match="reserved"):
        review.classify_plays(pl.DataFrame([event(1, season=season, season_type="POST")]))


def test_absent_opponent_cannot_pass_matchup_checks():
    result = review.classify_plays(pl.DataFrame([event(1, defteam=None)]))
    assert result["disposition"].to_list() == ["review"]
    assert result["defense_franchise"].to_list() == [None]


def test_reject_duplicate_keys():
    with pytest.raises(ValueError, match="duplicate"):
        review.classify_plays(pl.DataFrame([event(1), event(1)]))


def test_report_partitions_every_row(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(review, "prepare_inputs", lambda: None)
    monkeypatch.setattr(review, "YEARS", [2015])
    monkeypatch.setattr(review, "CACHE", tmp_path)
    rows = pl.DataFrame([event(2, qb_scramble=1), event(1, play_deleted=1), event(3)])
    rows.write_parquet(tmp_path / "play_by_play_2015.parquet")
    review.main()
    report = pl.read_csv("artifacts/nflverse_play_review.csv").row(0, named=True)
    assert (
        sum(report[key] for key in [*review.FAMILIES, *review.EXCLUSIONS])
        == report["events"]
        == 3
    )
    assert report["retained"] == 2
    flagged = pl.read_csv("artifacts/nflverse_play_exceptions.csv")
    assert flagged["play_id"].to_list() == [1, 2]
    assert flagged["disposition"].to_list() == ["deleted", "pass"]

"""Synthetic structural tests. No real games, labels or downloads are required."""

import polars as pl
import pytest

from nfl_prediction_engine.audit import compare_versions, profile_season, read_schedule, timing


@pytest.fixture
def schedule():
    return pl.DataFrame(
        [
            dict(
                season=2015,
                week=2,
                game_id="G",
                gameday="2015-09-17",
                gametime="20:00",
                home_team="OAK",
                away_team="SD",
            )
        ]
    )


def play(**changes):
    return (
        dict(
            season=2015,
            season_type="REG",
            game_id="G",
            game_date="2015-09-17",
            week=2,
            play_id=1.0,
            play_type="run",
            home_team="LV",
            away_team="LAC",
            posteam="LV",
            defteam="LAC",
            down=1.0,
            yards_gained=4.0,
            two_point_attempt=0,
            qb_spike=0,
            qb_kneel=0,
            qb_scramble=0,
            sack=0,
        )
        | changes
    )


def test_version_comparison_separates_unmatched_and_changed_plays():
    old = pl.DataFrame(
        [play(), play(play_id=2.0, play_type=None), play(play_id=3.0, down=None)]
    )
    new = pl.DataFrame(
        [
            play(play_type=None, yards_gained=8.0),
            play(play_id=3.0, down=None),
            play(play_id=7.0),
        ]
    )
    counts = compare_versions(old, new)
    assert counts["archived_only"] == counts["archived_only_null_type"] == 1
    assert counts["modern_only"] == 1
    assert counts["shared_plays"] == 2
    assert counts["any_difference"] == 1
    assert counts["different_play_type"] == counts["different_yards_gained"] == 1
    assert counts["different_down"] == 0


def test_version_comparison_fails_on_missing_or_duplicate_keys():
    valid = pl.DataFrame([play()])
    with pytest.raises(ValueError, match="Missing play key"):
        compare_versions(valid, pl.DataFrame([play(play_id=None)]))
    with pytest.raises(pl.exceptions.ComputeError, match="1:1"):
        compare_versions(pl.DataFrame([play(), play()]), valid)


def test_aliases_conversions_and_postseason(schedule):
    data = pl.DataFrame(
        [
            play(),
            play(play_id=2, down=None, two_point_attempt=1),
            play(play_id=3, play_type=None),
            play(season_type="POST", game_id="P"),
        ]
    )
    row = profile_season(2015, schedule, data)
    assert row["games"] == row["team_code_differences"] == 1
    assert row["unresolved_teams"] == row["invalid_ordinary"] == 0
    assert row["pbp_rows"] == 3
    assert row["pass_run"] == 2
    assert row["missing_down"] == row["missing_down_on_conversion"] == 1
    assert row["ordinary_pass_run"] == row["null_play_type"] == 1


def test_missing_values_are_visible(schedule):
    frame = pl.DataFrame(
        [
            play(qb_spike=None),
            play(play_id=2, down=2.5),
            play(play_id=3, yards_gained=float("nan")),
            play(play_id=4, defteam="X"),
        ]
    )
    row = profile_season(2015, schedule, frame)
    assert row["missing_flags"] == 1
    assert row["ordinary_pass_run"] == row["invalid_ordinary"] == 3


def test_unexplained_team_and_date_changes_are_counted(schedule):
    frame = pl.DataFrame([play(home_team="OTHER", week=3)])
    row = profile_season(2015, schedule, frame)
    assert row["unresolved_teams"] == row["week_or_date_differences"] == 1


@pytest.mark.parametrize(
    ("records", "problem"),
    [
        ([play(), play()], "duplicate play key"),
        ([play(game_id="B")], "Game IDs differ"),
        ([play(), play(play_id=2, week=3)], "Inconsistent game"),
        ([play(season=2024)], "Unexpected season"),
    ],
)
def test_inconsistent_inputs_fail(schedule, records, problem):
    with pytest.raises(ValueError, match=problem):
        profile_season(2015, schedule, pl.DataFrame(records))


def test_schedule_discards_labels_and_rejects_reserved_season(tmp_path):
    path = tmp_path / "test.csv"
    base = dict(
        game_type="REG",
        week=1,
        gameday="2015-09-17",
        gametime="20:00",
        home_team="A",
        away_team="B",
        location="Home",
        home_score=0,
        away_score=0,
    )
    rows = [dict(base, season=year, game_id=str(year)) for year in range(2010, 2024)]
    pl.DataFrame(rows).write_csv(path)
    assert not {"home_score", "away_score"} & set(read_schedule(path).columns)
    pl.DataFrame([*rows, dict(base, season=2024, game_id="reserved")]).write_csv(path)
    with pytest.raises(ValueError, match="reserved"):
        read_schedule(path)


def test_daylight_saving_and_delayed_publication(tmp_path):
    games = pl.DataFrame(
        [
            dict(season=2023, week=1, gameday="2023-11-02", gametime="20:00"),
            dict(season=2023, week=2, gameday="2023-11-09", gametime="20:00"),
        ]
    )
    index = tmp_path / "releases.csv"
    index.write_text(
        "published_at,pbp_2022_updated_at,pbp_2023_updated_at\n"
        "2023-11-09T14:00:00Z,,2023-11-08T15:00:00Z\n"
    )
    (row,) = timing(games, index)
    assert row["previous_last_kickoff"] == "2023-11-03T00:00:00+00:00"
    assert row["cutoff"] == "2023-11-09T01:00:00+00:00"
    assert row["first_archive_before_opener"] == "2023-11-09T14:00:00+00:00"
    assert not row["by_cutoff"]


def test_overlapping_play_flags_are_counted_without_reclassifying(schedule):
    data = pl.DataFrame([play(play_type="pass", sack=1, qb_scramble=1)])
    row = profile_season(2015, schedule, data)
    assert row["pass_marked_scramble"] == row["scramble_also_sack"] == 1
    assert row["ordinary_pass_run"] == 1


def test_pre_archive_years_are_not_negative_observations(schedule, tmp_path):
    index = tmp_path / "index.csv"
    index.write_text("published_at,pbp_2022_updated_at,pbp_2023_updated_at\n")
    assert timing(schedule, index) == []

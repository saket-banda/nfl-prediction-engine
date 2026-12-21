"""Exercise historical fixture and score checks using synthetic CSVs only."""

import csv
import hashlib
from datetime import datetime

import pytest

from nfl_prediction_engine import slate_review as slates


def game(key, season, week, day):
    return dict(
        game_id=key,
        game_type="REG",
        season=season,
        week=week,
        gameday=day,
        gametime="20:15",
        home_team="A",
        away_team="B",
        location="Home",
        home_score="17",
        away_score="0",
    )


def write(path, rows):
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


@pytest.fixture
def files(tmp_path, monkeypatch):
    monkeypatch.setattr(slates, "CACHE", tmp_path)
    reference, snapshot = (
        tmp_path / "reference.csv",
        tmp_path / "slates" / f"{slates.REVISIONS[2022, 2]}.csv",
    )
    snapshot.parent.mkdir()
    rows = [
        game("old", 2021, 18, "2022-01-09"),
        game("prior", 2022, 1, "2022-09-12"),
        game("late", 2022, 2, "2022-09-18"),
        game("opener", 2022, 2, "2022-09-15"),
    ]
    write(reference, rows)
    for row in rows[2:]:
        row.update(home_score="", away_score="NA")

    def check(**settings):
        write(snapshot, rows)
        record = dict(
            season=2022,
            week=2,
            schedule_commit=slates.REVISIONS[2022, 2],
            committed_at="2022-09-15T00:05:12Z",
            cutoff="2022-09-15T00:15:00Z",
            bytes=snapshot.stat().st_size,
            sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),
        )
        return slates.review(record | settings, reference, fetch=False)

    return rows, check


def test_complete_slate_masks_reference_targets_and_counts_prior_games(files):
    rows, check = files
    result = check()
    assert result["slate_games"] == 2
    assert result["cutoff"] == "2022-09-15T00:15:00+00:00"
    assert result["previous_season_games"] == result["season_to_date_games"] == 1
    assert (
        result["season_to_date_missing_scores"]
        == result["season_to_date_different_scores"]
        == 0
    )
    assert not {"home_score", "away_score", "game_id"} & result.keys()
    rows[0]["away_score"] = ""
    rows[1]["home_score"] = "14"
    changed = check()
    assert changed["previous_season_missing_scores"] == 1
    assert changed["previous_season_different_scores"] == 0
    assert changed["season_to_date_different_scores"] == 1


@pytest.mark.parametrize(
    "change",
    [
        dict(away_team="C"),
        dict(game_id="other"),
        dict(location="Neutral"),
        dict(gametime="16:00"),
        dict(gameday="2022-09-19"),
    ],
)
def test_check_entire_slate_even_when_opener_matches(files, change):
    rows, check = files
    rows[2].update(change)
    with pytest.raises(ValueError, match="changed"):
        check()


def test_forecast_score_duplicate_and_reserved_season_are_blocked(files):
    rows, check = files
    rows[-1]["home_score"] = "0"
    with pytest.raises(ValueError, match="forecast slate"):
        check()
    rows[-1]["home_score"] = ""
    rows.append(rows[0])
    with pytest.raises(ValueError, match="duplicate"):
        check()
    rows[-1] = game("future", 2024, 1, "2024-09-01")
    with pytest.raises(ValueError, match="later season"):
        check()


def test_block_wrong_scope_or_clock_before_retrieval(files, monkeypatch):
    _, check = files
    monkeypatch.setattr(
        slates, "cache_file", lambda *_a, **_kw: pytest.fail("Unexpected access")
    )
    for change in [
        dict(season=2025),
        dict(schedule_commit="b" * 40),
        dict(week=3),
        dict(committed_at="2022-09-15T00:15:01Z"),
        dict(cutoff="2022-09-15T01:15:00Z"),
        dict(committed_at="2022-09-15T00:05:12"),
    ]:
        with pytest.raises(ValueError):
            check(**change)


def test_standard_time_before_a_thursday_opener(tmp_path):
    path = tmp_path / "schedule.csv"
    write(path, [game("opener", 2023, 13, "2023-11-30")])
    fixtures, results = slates.read_window(path, 2023, 13, reference=True)
    assert results == {}
    assert slates.deadline(fixtures, 2023, 13) == datetime.fromisoformat("2023-11-30T01:15:00Z")

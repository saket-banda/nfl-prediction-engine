import polars as pl
import pytest

from nfl_prediction_engine import parser_review as review


def test_changed_sample_blocks_download(monkeypatch, tmp_path):
    path = tmp_path / "other.csv"
    path.write_text("season,week\n2024,1\n")
    monkeypatch.setattr(review, "SAMPLE", path)
    monkeypatch.setattr(review.inputs, "sample", lambda: [])
    with pytest.raises(ValueError, match="Changed Phase"):
        review.fetch()


def test_game_agreement_requires_all_keys_and_fields():
    key = "2023_11_A_B"
    event = {
        "playType": "RUSH",
        "playDeleted": False,
        "playStats": [{"statId": 10, "team.abbreviation": "A", "yards": 3}],
        "playDescription": "rush",
        "down": 1,
        "possessionTeam.abbreviation": "A",
    }
    frame = pl.DataFrame(
        dict(
            game_id=[key],
            play_id=[1],
            play_family=["run"],
            disposition=["run"],
            down=[1],
            posteam=["A"],
            yards_gained=[3],
        )
    )
    assert review.compare({1: event}, key, frame) == ("exact", 1)
    assert review.compare({2: event}, key, frame) == ("disagreement", None)
    assert review.compare({1: dict(event, down=2)}, key, frame) == ("disagreement", None)
    assert review.compare({1: {}}, key, frame) == ("unsupported", None)
    assert review.compare({}, key, frame.clear()) == ("reference_gap", None)

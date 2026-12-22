import pytest

from nfl_prediction_engine.raw_v2 import reconstruct, terminal


def event(kind, text, *stats):
    return {
        "playType": kind,
        "playDeleted": False,
        "playDescription": text,
        "down": 2,
        "possessionTeam.abbreviation": "A",
        "playStats": [{"statId": i, "yards": y, "team.abbreviation": "A"} for i, y in stats],
    }


def test_reviewed_exceptions():
    teams = {"A", "B"}
    assert reconstruct(event("PASS", "spiked the ball", (14, 0)), teams) is None
    assert reconstruct(event("PASS", "intercepted", (19, 0)), teams) == ("pass", 2, "A", 0)
    assert reconstruct(event("UNSPECIFIED", "rush", (10, 2)), teams) == ("run", 2, "A", 2)
    with pytest.raises(ValueError):
        reconstruct(event("PASS", "unclear", (19, 0)), teams)


def test_lateral_requires_reconciliation():
    row = event("PASS", "lateral", (15, -3), (21, 1), (23, -4))
    assert reconstruct(row, {"A", "B"}).yards == -3
    row["playStats"][2]["yards"] = 4
    with pytest.raises(ValueError):
        reconstruct(row, {"A", "B"})


def test_overtime_still_needs_one_end_marker():
    end = dict(playType="END_GAME", playId=2, orderSequence=2, playDeleted=False)
    game = dict(
        homeTeam={"abbreviation": ["B"]},
        visitorTeam={"abbreviation": ["A"]},
        phase=["FINAL_OVERTIME"],
        plays=[end],
    )
    assert terminal(game, "2023_11_A_B") == {2: end}
    game["plays"].append(dict(end, playId=3))
    with pytest.raises(ValueError):
        terminal(game, "2023_11_A_B")

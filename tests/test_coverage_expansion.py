"""Frozen development sample, offline command boundaries and synthetic raw observations."""

import gzip
import json
from collections import Counter

import polars as pl
import pytest

from nfl_prediction_engine import coverage_audit as audit
from nfl_prediction_engine import coverage_inputs as inputs

KEY = "2023_12_A_B"


def test_no_replacement_of_frozen_sample():
    rows = inputs.sample()
    assert len({r["game_id"] for r in rows}) == 45
    assert Counter((r["season"], r["week"]) for r in rows) == {
        (2022, 2): 15,
        (2023, 13): 15,
        (2023, 16): 15,
    }
    assert all(len(r["git_blob"]) == 40 for r in rows)
    original = json.loads(inputs.raw_pilot.SAMPLE.read_text())
    assert not {r["game_id"] for r in rows} & {r["game_id"] for r in original}


@pytest.mark.parametrize(
    "edit",
    [
        dict(season=2024),
        dict(season=2025),
        dict(game_id="../other"),
        dict(revision="x" * 40),
        dict(git_blob="f" * 40),
    ],
)
def test_refuse_unreviewed_request_before_filesystem_or_network(edit, monkeypatch):
    monkeypatch.setattr(
        inputs.subprocess, "run", lambda *a, **kw: pytest.fail("unexpected command")
    )
    with pytest.raises(ValueError, match="frozen development"):
        inputs.get_file(inputs.sample()[0] | edit, fetch=True)


def test_drift_of_sample_or_parser_stops_audit(tmp_path, monkeypatch):
    path = tmp_path / "changed"
    path.write_bytes(b"changed")
    with monkeypatch.context() as m:
        m.setattr(inputs, "MANIFEST", path)
        with pytest.raises(ValueError, match="preselected"):
            inputs.sample()
    monkeypatch.setattr(inputs, "FROZEN", {path: "0" * 64})
    with pytest.raises(ValueError, match="frozen parser"):
        inputs.sample()


def test_missing_or_damaged_file_cannot_be_silently_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, "STORE", tmp_path)
    row = inputs.sample()[0]
    with pytest.raises(FileNotFoundError, match="coverage-fetch"):
        inputs.get_file(row, fetch=False)
    path = tmp_path / (row["game_id"] + ".json.gz")
    path.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="Git object"):
        inputs.get_file(row, fetch=True)
    assert path.read_bytes() == b"wrong"


def test_duplicate_or_missing_earlier_games_rejected(monkeypatch):
    rows = inputs.sample()
    first = json.loads(inputs.slate_review.MANIFEST.read_text())[0]
    ids = [r["game_id"] for r in rows[:15]] + [
        json.loads(inputs.raw_pilot.SAMPLE.read_text())[0]["game_id"]
    ]
    fixtures = {key: (2022, 1, None, None) for key in ids}
    monkeypatch.setattr(inputs, "verify", lambda *args: None)
    monkeypatch.setattr(inputs.slate_review, "read_window", lambda *a, **kw: (fixtures, {}))
    inputs.check_slate(rows, first)
    for wrong in (rows[1:], [rows[1], *rows[1:]]):
        with pytest.raises(ValueError, match="remaining"):
            inputs.check_slate(wrong, first)


def fixture():
    play = dict(
        playId=1,
        orderSequence=1,
        playType="PASS",
        playDeleted=False,
        down=2,
        playDescription="synthetic",
        playStats=[{"statId": 14, "team.abbreviation": "A", "yards": 0}],
        **{"possessionTeam.abbreviation": "A"},
    )
    end = dict(playId=2, orderSequence=2, playType="END_GAME", playDeleted=False, playStats=[])
    game = dict(
        phase=["FINAL"],
        homeTeam=dict(abbreviation=["B"]),
        visitorTeam=dict(abbreviation=["A"]),
        plays=[play, end],
    )
    ref = pl.DataFrame(
        [
            dict(
                season=2023,
                week=12,
                game_id=KEY,
                play_id=1,
                play_family="pass",
                disposition="pass",
                down=2,
                posteam="A",
                yards_gained=0,
            )
        ]
    )
    return game, ref


def compare(tmp_path, game, ref):
    path = tmp_path / f"{KEY}.json.gz"
    with gzip.open(path, "wt") as stream:
        json.dump({"data": {"viewer": {"gameDetail": game}}}, stream)
    return audit.comparison(path, KEY, ref)


def test_frozen_completion_gate_cannot_be_relaxed_by_diagnostics():
    game, ref = fixture()
    audit.check_terminal(game, KEY)
    game["phase"] = ["FINAL_OVERTIME"]
    with pytest.raises(ValueError, match="final state"):
        audit.check_terminal(game, KEY)
    assert (
        audit.diagnostics(game, KEY, ref, "terminal_failure")[0]["diagnostic"]
        == "final_overtime"
    )
    game["phase"] = ["FINAL"]
    game["plays"][1]["orderSequence"] = 0
    with pytest.raises(ValueError, match="terminal"):
        audit.check_terminal(game, KEY)


def test_all_keys_and_fields_required_for_agreement(tmp_path):
    game, ref = fixture()
    assert compare(tmp_path, game, ref)["status"] == "matched"
    diff = compare(tmp_path, game, ref.with_columns(yards_gained=1))
    assert diff["status"] == "disagreement" and diff["different_yards"] == 1
    assert compare(tmp_path, game, ref.head(0))["status"] == "reference_gap"
    spikes = ref.with_columns(disposition=pl.lit("spike"), play_family=pl.lit(None))
    check = compare(tmp_path, game, spikes)
    assert check["status"] == "disagreement" and check["eligible_raw_only"] == 1
    assert (
        audit.diagnostics(game, KEY, spikes, check["status"])[0]["diagnostic"]
        == "raw_only_reference_spike"
    )


def test_unsupported_game_still_has_completion_and_no_imputed_differences(tmp_path):
    game, ref = fixture()
    game["plays"][0]["playStats"][0]["statId"] = 19
    audit.check_terminal(game, KEY)
    info = compare(tmp_path, game, ref)
    assert info["status"] == "unsupported"
    assert info["matched_eligible"] is None and info["different_yards"] is None
    assert (
        audit.diagnostics(game, KEY, ref, info["status"])[0]["diagnostic"]
        == "unsupported_PASS_19"
    )

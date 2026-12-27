"""Exercise actual P01 feature and fitting joins with synthetic results."""

import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest

from nfl_prediction_engine import retrospective, timing
from nfl_prediction_engine.baseline import write_record
from nfl_prediction_engine.opponent_adjusted import OpponentStrength, adjusted_features
from nfl_prediction_engine.p01 import CandidateInputs, CoverageError, FeatureKey
from nfl_prediction_engine.p01_selection import BASE
from nfl_prediction_engine.recency import game_weights
from nfl_prediction_engine.team_form_comparison import verify_fold


@pytest.fixture
def calendar():
    with (
        closing(sqlite3.connect(":memory:")) as inputs,
        closing(sqlite3.connect(":memory:")) as results,
    ):
        retrospective._initialize(inputs, "inputs.sqlite3", "synthetic")
        retrospective._initialize(results, "results.sqlite3", "synthetic")
        games = [(f"warm-{w}", 2010, w, f"2010-10-{w:02}T20:00:00Z") for w in range(1, 10)] + [
            ("first", 2011, 1, "2011-09-04T20:00:00Z"),
            ("second", 2011, 2, "2011-09-11T20:00:00Z"),
            ("postponed", 2011, 2, "2011-09-17T20:00:00Z"),
            ("third", 2011, 3, "2011-09-18T20:00:00Z"),
            ("sunday-night", 2011, 3, "2011-09-19T00:00:00Z"),
            ("fourth", 2011, 4, "2011-09-25T20:00:00Z"),
        ]
        for game, season, week, kickoff in games:
            location = "Neutral" if game == "third" else "Home"
            # Alternate designation to exercise franchise-relative margins.
            home, away = ("B", "A") if game == "warm-9" else ("A", "B")
            inputs.execute(
                "INSERT INTO games VALUES(?,?,?,?,?,?,?,?,?)",
                (game, season, week, kickoff, home, away, home, away, location),
            )
            points = (21, 21) if game == "first" else (14, 7)
            results.execute("INSERT INTO results VALUES(?,?,?)", (game, *points))
            # Each team gets 4 early passes, 1 later pass and 1 late run per game.
            # For eight games that is 32 early passes and 16 first-down passes.
            for off, defense, start in (("A", "B", 0), ("B", "A", 10)):
                plays = [(1, 8, "pass"), (2, 8, "pass")] * 2 + [
                    (3, -2, "pass"),
                    (3, 4, "run"),
                ]
                if game == "warm-2" and off == "A":
                    plays += [(4, 14, "pass")]
                for i, (down, yards, family) in enumerate(plays, start + 1):
                    inputs.execute(
                        """INSERT INTO events
                        (game_id,play_id,home_team,away_team,offense_franchise,defense_franchise,
                         down,yards_gained,pass_scramble_overlap,disposition,play_family)
                        VALUES (?,?,?,?,?,?,?,?,0,?,?)""",
                        (game, i, home, away, off, defense, down, yards, family, family),
                    )
        timing.install(inputs, "synthetic")
        yield inputs, results


def test_pooled_features_shared_cutoff_and_fallback(calendar):
    candidate = CandidateInputs(*calendar, "synthetic")
    key, row, error = next(candidate.features("primary", 2011, 1))
    assert error is None
    assert key == FeatureKey("synthetic", "primary", "first", "2011-09-03T20:00:00Z")
    assert row.values["home_point_margin"] == (6 * 7) / 8
    assert row.values["away_point_margin"] == -(6 * 7) / 8
    assert row.values["home_pass_offense_yp"] == pytest.approx((8 * 30 + 14) / 41)
    assert row.values["home_pass_offense_early_delta"] == pytest.approx(8 - (254 / 41))
    assert row.values["home_pass_offense_first_delta"] == 0
    assert "home_pass_offense_first_delta" in row.fallbacks
    assert "home_pass_offense_early_delta" not in row.fallbacks
    assert "home_run_defense_early_delta" in row.fallbacks
    assert len(row.values) == 27
    for policy in ("primary", "sensitivity"):
        rows = list(candidate.features(policy, 2011, 3))
        assert [(k.game_id, r.values["neutral_site"]) for k, r, _ in rows] == [
            ("sunday-night", 0),
            ("third", 1),
        ]
        assert {k.cutoff_utc for k, _, _ in rows} == {"2011-09-17T20:00:00Z"}
        assert all(g != "postponed" for g, *_ in candidate.history(policy, 2011, 3)["A"])
    assert candidate.history("primary", 2011, 1) == candidate.history("sensitivity", 2011, 1)


def test_two_clocks_and_no_target_scores(calendar):
    inputs, results = calendar
    results.execute("DELETE FROM results WHERE game_id IN ('third','sunday-night','postponed')")
    candidate = CandidateInputs(inputs, results, "synthetic")
    features = {
        k: row
        for policy in ("primary", "sensitivity")
        for w in (1, 2, 3)
        for k, row, error in candidate.features(policy, 2011, w)
        if error is None
    }
    assert len(features) == 10
    assert list(candidate.training_rows("primary", 2011, 1, features)) == []
    for policy, expected in (("primary", ["first", "second"]), ("sensitivity", ["first"])):
        rows = list(candidate.training_rows(policy, 2011, 3, features))
        assert [row.key.game_id for row, _ in rows] == expected
        assert [label for _, label in rows] == [0, 1][: len(expected)]
        assert [row.key.cutoff_utc for row, _ in rows] == [
            "2011-09-03T20:00:00Z",
            "2011-09-10T20:00:00Z",
        ][: len(expected)]
        history = {game for game, *_ in candidate.history(policy, 2011, 3)["A"]}
        assert history & {"first", "second", "postponed", "third"} == set(expected)
    key = FeatureKey("synthetic", "primary", "first", "2011-09-03T20:00:00Z")
    row = features.pop(key)
    wrong = replace(key, cutoff_utc="2011-09-17T20:00:00Z")
    features[wrong] = replace(row, key=wrong)
    with pytest.raises(CoverageError, match="own-week feature"):
        list(candidate.training_rows("primary", 2011, 3, features))


def test_recency_unit_weights_and_weighted_play_pooling(calendar):
    candidate = CandidateInputs(*calendar, "synthetic")
    original = {}
    unit = {}
    weighted = {}
    _, baseline, _ = next(candidate.features("primary", 2011, 1, histories=original))
    _, reproduced, _ = next(
        candidate.features("primary", 2011, 1, weights=(1,) * 8, histories=unit)
    )
    weights = game_weights(2)
    _, recent, _ = next(
        candidate.features("primary", 2011, 1, weights=weights, histories=weighted)
    )
    assert set(reproduced.values) == set(BASE)
    assert reproduced.values == {name: baseline.values[name] for name in BASE}
    assert original == unit == weighted
    assert original["first"]["home"] == [f"warm-{week}" for week in range(9, 1, -1)]
    assert weights[2] == 0.5
    assert recent.values["home_point_margin"] == pytest.approx(
        7 * (sum(weights) - 2) / sum(weights)
    )
    assert recent.values["home_pass_offense_yp"] == pytest.approx(
        (30 * sum(weights) + 14 * weights[-1]) / (5 * sum(weights) + weights[-1])
    )


def test_recency_fitting_membership_and_missing_target_scores(calendar):
    inputs, results = calendar
    results.execute("DELETE FROM results WHERE game_id IN ('third','sunday-night','postponed')")
    candidate = CandidateInputs(inputs, results, "synthetic")
    features = {
        key: row
        for week in (1, 2, 3)
        for key, row, error in candidate.features(
            "primary", 2011, week, weights=game_weights(4)
        )
        if error is None
    }
    training, labels = zip(*candidate.training_rows("primary", 2011, 3, features), strict=True)
    targets = tuple(
        row for key, row in features.items() if key.game_id in ("sunday-night", "third")
    )
    cutoff = "2011-09-17T20:00:00Z"
    target_keys = {row.key.game_id: cutoff for row in targets}
    saved = {
        "cutoff_utc": cutoff,
        "targets": list(target_keys),
        "training": [["first", "2011-09-03T20:00:00Z"], ["second", "2011-09-10T20:00:00Z"]],
    }
    assert verify_fold((targets, training, labels), saved, target_keys, (2011, 3))
    saved["training"][0][1] = cutoff
    with pytest.raises(CoverageError, match="membership differs"):
        verify_fold((targets, training, labels), saved, target_keys, (2011, 3))


def test_opponent_strength_shrinks_prior_margins_and_respects_source_cutoff(calendar):
    inputs, results = calendar
    before = OpponentStrength(CandidateInputs(inputs, results, "synthetic"))
    assert before.strength("warm-1", "A") == 0
    assert before.strength("warm-2", "A") == 0  # Warm-1 is exactly at this cutoff.
    assert before.strength("warm-3", "A") == pytest.approx(7 / 5)
    assert before.strength("warm-3", "B") == pytest.approx(-7 / 5)
    rating = before.strength("third", "A")
    record = before.evidence["third"]
    assert record["source_cutoff_utc"] == "2011-09-17T20:00:00Z"
    eligible = record["opponents"]["A"]["games"]
    assert eligible[:2] == ["second", "first"]
    assert not {"third", "sunday-night", "postponed", "fourth"}.intersection(eligible)

    results.execute(
        "DELETE FROM results WHERE game_id IN ('third','sunday-night','postponed','fourth')"
    )
    after = OpponentStrength(CandidateInputs(inputs, results, "synthetic"))
    assert after.strength("third", "A") == rating
    results.execute("DELETE FROM results WHERE game_id='second'")
    incomplete = OpponentStrength(CandidateInputs(inputs, results, "synthetic"))
    with pytest.raises(CoverageError, match="score for second"):
        incomplete.strength("third", "A")


def test_opponent_adjustment_preserves_focal_history_and_retries(calendar, tmp_path):
    candidate = CandidateInputs(*calendar, "synthetic")
    focal = {}
    _, baseline, error = next(candidate.features("primary", 2011, 1, histories=focal))
    assert error is None
    opponent = OpponentStrength(candidate)
    offsets, used = opponent.adjustments(baseline, focal["first"])
    assert used == focal["first"]
    assert adjusted_features(baseline, offsets, 0) == baseline
    changed = adjusted_features(baseline, offsets, 1)
    assert changed.values["away_point_margin"] > baseline.values["away_point_margin"]
    assert all(
        changed.values[name] == baseline.values[name] for name in BASE if name not in offsets
    )
    assert changed.key == baseline.key
    record = tmp_path / "opponent_histories.json"
    write_record(record, opponent.evidence)
    retry = OpponentStrength(candidate)
    retry.adjustments(baseline, focal["first"])
    write_record(record, retry.evidence)
    with pytest.raises(ValueError, match="Existing record differs"):
        write_record(record, {})


def test_duplicate_and_missing_fitting_keys_fail_closed(calendar):
    inputs, results = calendar
    candidate = CandidateInputs(inputs, results, "synthetic")
    features = {k: row for w in (1, 2) for k, row, _ in candidate.features("primary", 2011, w)}
    results.execute("DELETE FROM results WHERE game_id='second'")
    with pytest.raises(CoverageError, match="score for second"):
        list(candidate.training_rows("primary", 2011, 3, features))
    results.execute("INSERT INTO results VALUES('second',14,7)")
    keys_sql = inputs.execute(
        "SELECT sql FROM sqlite_temp_master WHERE name='timing_result_keys'"
    ).fetchone()[0]
    query = keys_sql.split(" AS", 1)[1]
    inputs.executescript(
        f"DROP VIEW timing_result_keys; CREATE TEMP VIEW timing_result_keys AS {query}"
        f" UNION ALL {query}"
    )
    with pytest.raises(CoverageError, match="duplicate key"):
        list(candidate.training_rows("primary", 2011, 3, features))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("DELETE FROM events WHERE game_id='warm-2'", "Missing eligible plays"),
        ("DELETE FROM events WHERE play_family='run'", "Zero qualifying"),
    ],
)
def test_missing_feature_inputs_record_target_and_reason(calendar, change, message):
    inputs, results = calendar
    inputs.execute(change)
    candidate = CandidateInputs(inputs, results, "synthetic")
    key, row, error = next(candidate.features("primary", 2011, 1))
    assert key.game_id == "first"
    assert row is None
    _, row, weighted_error = next(
        candidate.features("primary", 2011, 1, weights=game_weights(2))
    )
    assert row is None
    assert message in weighted_error
    assert message in error


def test_snapshot_mismatch_rejected(calendar):
    with pytest.raises(ValueError, match="matching retrospective"):
        CandidateInputs(*calendar, "different-revision")

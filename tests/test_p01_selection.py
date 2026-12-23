"""Rehearse P01 annual decisions and weekly refits without NFL results."""

import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import replace
from math import log

import pytest

from nfl_prediction_engine import retrospective, timing
from nfl_prediction_engine.p01 import CandidateInputs, CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_selection import BASE, Groups, P01Study, _design

VERSION = "synthetic"


@pytest.fixture
def study_inputs():
    with (
        closing(sqlite3.connect(":memory:")) as inputs,
        closing(sqlite3.connect(":memory:")) as results,
    ):
        retrospective._initialize(inputs, "inputs.sqlite3", VERSION)
        retrospective._initialize(results, "results.sqlite3", VERSION)
        games = [
            ("warm", 2010, 1, "2010-09-05T20:00:00Z", 1),
            ("seed-away", 2011, 1, "2011-09-04T20:00:00Z", 0),
            ("seed-home", 2011, 1, "2011-09-04T23:00:00Z", 1),
        ]
        for year, weeks in ((2014, 2), (2015, 2), (2016, 1)):
            games.extend(
                (f"{year}-w{week}", year, week, f"{year}-09-{week * 7:02}T20:00:00Z", week % 2)
                for week in range(1, weeks + 1)
            )
        games.extend(
            [
                ("opener", 2017, 1, "2017-09-07T20:00:00Z", 1),
                ("postponed", 2017, 1, "2017-09-13T20:00:00Z", None),
                ("next", 2017, 2, "2017-09-14T20:00:00Z", None),
                ("night", 2017, 2, "2017-09-14T23:00:00Z", None),
            ]
        )
        for game, year, week, kickoff, label in games:
            inputs.execute(
                "INSERT INTO games VALUES(?,?,?,?,?,?,?,?,?)",
                (game, year, week, kickoff, "A", "B", "A", "B", "Home"),
            )
            if label is not None:
                # Intentionally use ties for synthetic zero labels.
                results.execute("INSERT INTO results VALUES(?,?,?)", (game, 14 + label, 14))

        timing.install(inputs, VERSION)
        features = {}
        for policy, game, cutoff in inputs.execute(
            "SELECT policy, game_id, cutoff_utc FROM timing_targets WHERE season > 2010"
        ):
            label = next(label for name, *_, label in games if name == game)
            key = FeatureKey(VERSION, policy, game, cutoff)
            values = dict.fromkeys(BASE, 3.0)
            values.update(home_point_margin=float(label or 0), neutral_site=label or 0)
            values["home_pass_offense_yp"] = float(label or 0)
            values["away_pass_defense_yp"] = float(label or 0)
            for side in ("home", "away"):
                for role in ("offense", "defense"):
                    values[f"{side}_pass_{role}_early_delta"] = float(label or 0)
                    values[f"{side}_pass_{role}_first_delta"] = float(label or 0)
                    values[f"{side}_run_{role}_early_delta"] = 2.0
            features[key] = FeatureRow(key, values, ())
        yield CandidateInputs(inputs, results, VERSION), features


@pytest.mark.parametrize(
    ("passing", "rushing", "child", "expected", "trials"),
    [
        (lambda n: 0.7, 0.6, 0.8, Groups("pass", first_down=True), 18),
        (lambda n: 0.7, 0.6, 0.7, Groups("pass"), 18),
        (lambda n: 0.7, 0.7, 0.9, Groups(), 12),
        (lambda n: 0.99 if n < 4 else 0.5, 0.5, 0.9, Groups(), 12),
    ],
)
def test_annual_hierarchy(passing, rushing, child, expected, trials, study_inputs):
    candidate, features = study_inputs
    fits = []

    def fit(rows, labels, c):
        width = len(rows[0])
        neutral = 10
        if width == 11:
            strength = {0.01: 0.6, 0.1: 0.55, 1.0: 0.6}[c]
        elif width == 15 and rows[0][12]:
            strength = passing(len(labels))
        elif width == 15 and rows[0][11]:
            strength = {0.01: 0.55, 0.1: 0.65, 1.0: 0.6}[c]
        elif width == 15:
            strength = rushing
        elif width == 19 and rows[0][-1]:
            strength = child
        else:
            assert width in (19, 23)
            strength = {0.01: 0.6, 0.1: 0.65, 1.0: 0.7}[c]
        fits.append((width, c, len(labels)))
        return lambda row: strength if row[neutral] else 1 - strength

    selected = P01Study(candidate, features, "primary", fit).select(2017)
    arms = dict(selected.arms)
    assert selected.cutoff_utc == "2017-09-06T20:00:00Z"
    assert arms["B"].penalty == 0.01
    assert arms["H"].groups == expected
    assert arms["M"].groups == Groups(matchup=True)
    assert arms["M"].penalty == 0.1
    assert arms["HM"].groups == replace(expected, matchup=True)
    if expected != Groups():
        assert arms["HM"].penalty == 1.0
    if expected == Groups():
        assert arms["H"] == arms["B"]
        assert arms["HM"] == arms["M"]
    assert len(selected.trials) == trials
    assert Counter(size for _, _, size in fits) == dict.fromkeys(range(2, 7), trials)
    for trial in selected.trials:
        assert trial.pooled_loss == pytest.approx(
            sum(
                loss * games for loss, games in zip(trial.season_losses, (2, 2, 1), strict=True)
            )
            / 5
        )
    if expected == Groups() and rushing == 0.5:
        challenger = next(trial for trial in selected.trials if trial.groups == Groups("pass"))
        assert challenger.pooled_loss < arms["B"].pooled_loss
        assert challenger.season_losses == pytest.approx((-log(0.99), -log(0.5), -log(0.5)))


def test_weekly_refits_freeze_choices_and_share_targets(study_inputs):
    candidate, features = study_inputs
    fits = []
    score = candidate.score
    reads = []

    def read(game):
        reads.append(game)
        return score(game)

    def fit(rows, labels, c):
        fits.append((rows, labels, c))
        return lambda _: 0.55

    candidate.score = read
    keys = {}
    for policy in timing.POLICIES:
        study = P01Study(candidate, features, policy, fit)
        reads.clear()
        selected = study.select(2017)
        assert set(reads) == {
            "seed-away",
            "seed-home",
            "2014-w1",
            "2014-w2",
            "2015-w1",
            "2015-w2",
            "2016-w1",
        }
        for week in (1, 2):
            fits.clear()
            reads.clear()
            forecasts = study.forecast(selected, week)
            earlier = week == 2 and policy == "primary"
            expected_labels = (1, 0, 1, 0, 1) + (1,) * earlier + (0, 1)
            assert tuple(forecasts) == ("B", "H", "M", "HM", "reference")
            assert len(fits) == 4
            for (rows, labels, c), (_, trial) in zip(fits, selected.arms, strict=True):
                assert labels == expected_labels
                assert c == trial.penalty
                assert len(rows) == len(labels)
                assert sum(row[0] for row in rows) == pytest.approx(0, abs=1e-12)
                assert tuple(row[10] for row in rows) == labels
            keyset = tuple((key.game_id, key.cutoff_utc) for key, _ in forecasts["B"])
            assert keyset == (
                (("opener", "2017-09-06T20:00:00Z"), ("postponed", "2017-09-06T20:00:00Z"))
                if week == 1
                else (("next", "2017-09-13T20:00:00Z"), ("night", "2017-09-13T20:00:00Z"))
            )
            for arm in forecasts.values():
                assert tuple((key.game_id, key.cutoff_utc) for key, _ in arm) == keyset
            assert {p for _, p in forecasts["reference"]} == {
                sum(expected_labels) / len(expected_labels)
            }
            assert ("opener" in reads) == earlier
            assert not {"warm", "postponed", "next", "night"}.intersection(reads)
            if policy == "primary":
                keys[week] = keyset
            else:
                assert keys[week] == keyset
        with pytest.raises(ValueError, match="different snapshot or timing policy"):
            study.forecast(replace(selected, snapshot="other"), 1)
        with pytest.raises(ValueError, match="outside"):
            study.select(2024)
        with pytest.raises(ValueError, match="outside"):
            study.forecast(replace(selected, season=2025), 1)


def test_scaling_and_four_exact_matchup_products():
    def row(values, neutral):
        return FeatureRow(
            FeatureKey(VERSION, "primary", "game", "2017-09-06T20:00:00Z"),
            dict(zip(BASE, (*values, neutral), strict=True)),
            (),
        )

    low = row(range(10), 1)
    high = row((0, *range(3, 12)), 1)
    target = row((99, 3, 4, 6, 8, 10, 12, 14, 16, 18), 0)
    transform = _design((low, high), Groups(matchup=True))
    assert transform(low) == (0, *(-1,) * 9, 1, 1, 1, 1, 1)
    assert transform(high) == (0, *(1,) * 9, 1, 1, 1, 1, 1)
    # BASE order is margins, home pass/run off/def, then away pass/run off/def.
    # The fixture has unequal standardized magnitudes so each pairing is distinct.
    assert transform(target) == (0, 1, 1, 2, 3, 4, 5, 6, 7, 8, 0, 6, 10, 24, 28)


def test_inner_kickoff_at_annual_cutoff_fails_before_fitting(study_inputs):
    candidate, features = study_inputs
    candidate.inputs.execute(
        "UPDATE games SET kickoff_utc='2017-09-06T20:00:00Z' WHERE game_id='2016-w1'"
    )
    study = P01Study(candidate, features, "primary", lambda *_: pytest.fail("Unexpected fit"))
    with pytest.raises(CoverageError, match="Inner targets must precede"):
        study.select(2017)


def test_inner_scores_open_after_predictions_and_later_labels_become_eligible(study_inputs):
    candidate, features = study_inputs
    score = candidate.score
    events = []

    def read(game):
        events.append(("score", game))
        return score(game)

    def fit(rows, labels, c):
        events.append(("fit", len(labels)))

        def predict(row):
            events.append(("predict", len(labels)))
            return 0.5

        return predict

    candidate.score = read
    P01Study(candidate, features, "primary", fit).select(2017)
    first_reads = events[: events.index(("fit", 3))]
    assert first_reads == [
        ("score", "seed-away"),
        ("score", "seed-home"),
        ("fit", 2),
        ("predict", 2),
        ("score", "2014-w1"),
        ("score", "seed-away"),
        ("score", "seed-home"),
    ]
    first_trial_scores = events[events.index(("predict", 6)) + 1 :][:5]
    assert first_trial_scores == [
        ("score", game) for game in ("2014-w1", "2014-w2", "2015-w1", "2015-w2", "2016-w1")
    ]


def test_weekly_forecast_rejects_a_missing_target_before_fitting(study_inputs):
    candidate, features = study_inputs
    study = P01Study(candidate, features, "primary", lambda *_: lambda _: 0.5)
    selected = study.select(2017)
    missing = FeatureKey(VERSION, "primary", "night", "2017-09-13T20:00:00Z")
    del features[missing]
    study.fit = lambda *_: pytest.fail("Unexpected fit")
    with pytest.raises(CoverageError, match="Missing target features.*night"):
        study.forecast(selected, 2)

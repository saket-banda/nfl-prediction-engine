"""Rehearse P01 annual decisions and weekly refits without NFL results."""

import json
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import replace
from math import log

import pytest

from nfl_prediction_engine import baseline, retrospective, timing
from nfl_prediction_engine.p01 import CandidateInputs, CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_logistic import fit_logistic
from nfl_prediction_engine.p01_run import P01Run
from nfl_prediction_engine.p01_selection import BASE, Groups, P01Study, _design

VERSION = "synthetic"
SYNTHETIC_CODE_REVISION = "0" * 40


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
                    values[f"{side}_run_{role}_first_delta"] = 2.0
            features[key] = FeatureRow(key, values, ())
        yield CandidateInputs(inputs, results, VERSION), features


def test_baseline_artifact_reloads_without_target_labels(study_inputs, tmp_path, monkeypatch):
    candidate, features = study_inputs
    monkeypatch.setattr(baseline, "A06", VERSION)
    study = P01Study(candidate, features, "primary", fit_logistic)
    selection = study.select(2017, baseline_only=True)
    assert len(selection.trials) == 3
    expected = dict(study.forecast(selection, 2)["B"])

    # The fixture has no Week 2 outcomes. Inference must only use its features.
    candidate.features = lambda *args: ((key, features[key], None) for key in expected)
    path = tmp_path / "model.json"
    model = baseline.fit_baseline(study, selection, 2, SYNTHETIC_CODE_REVISION)
    baseline.write_record(path, model)
    saved = json.loads(path.read_text())
    forecast = baseline.score_slate(candidate, saved, 2017, 2)
    assert {
        row["game_id"]: row["home_win_probability"] for row in forecast["predictions"]
    } == pytest.approx({key.game_id: value for key, value in expected.items()})
    with pytest.raises(CoverageError, match="must match"):
        baseline.score_slate(candidate, saved, 2017, 1)
    with pytest.raises(ValueError, match="modified"):
        baseline.score_slate(candidate, saved | {"intercept": 99}, 2017, 2)

    output = tmp_path / "predictions.json"
    baseline.write_record(output, forecast)
    baseline.write_record(output, forecast | {"generated_at_utc": "later"})
    assert json.loads(output.read_text()) == forecast
    with pytest.raises(ValueError, match="Existing record differs"):
        baseline.write_record(output, forecast | {"predictions": []})

    candidate.features = lambda *args: iter(())
    with pytest.raises(CoverageError, match="no prediction"):
        baseline.score_slate(candidate, saved, 2017, 2)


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


def record(db, kind, policy, season, week=0):
    return json.loads(
        db.execute(
            """SELECT payload_json FROM p01_records
               WHERE kind=? AND policy=? AND season=? AND week=?""",
            (kind, policy, season, week),
        ).fetchone()[0]
    )


def test_logistic_run_records_predictions_before_scoring_and_resumes(study_inputs, tmp_path):
    candidate, features = study_inputs
    path = tmp_path / "synthetic.sqlite3"
    score = candidate.score
    trial_counts_at_score = []

    with closing(sqlite3.connect(path)) as reader:

        def read(game):
            # The last inner target is never read as a fitting label during annual selection.
            if game == "2016-w1":
                trial_counts_at_score.append(
                    reader.execute(
                        "SELECT count(*) FROM p01_records WHERE kind='inner_predictions'"
                    ).fetchone()[0]
                )
            return score(game)

        candidate.score = read
        with closing(sqlite3.connect(path)) as writer:
            run = P01Run(writer, "synthetic-run", SYNTHETIC_CODE_REVISION, candidate, features)
            primary = run.select("primary", 2017)
            assert trial_counts_at_score == list(range(1, len(primary.trials) + 1))
            assert (
                record(reader, "selection", "primary", 2017)["cutoff_utc"] == primary.cutoff_utc
            )
            inner = reader.execute(
                """SELECT candidate,c,payload_json FROM p01_records
                   WHERE kind='inner_predictions' AND policy='primary'"""
            ).fetchall()
            assert {c for _, c, _ in inner} == {0.01, 0.1, 1.0}
            for definition, _, payload in inner:
                assert set(json.loads(definition)) == {"family", "first_down", "matchup"}
                predictions = json.loads(payload)
                assert list(predictions) == ["2014", "2015", "2016"]
                assert [len(rows) for rows in predictions.values()] == [2, 2, 1]
            run.select("sensitivity", 2017)

        candidate.score = score
        with closing(sqlite3.connect(path)) as restarted:
            run = P01Run(
                restarted, "synthetic-run", SYNTHETIC_CODE_REVISION, candidate, features
            )
            forecasts = run.forecast("primary", 2017, 2)
            assert set(forecasts) == {"B", "H", "M", "HM", "reference"}
            assert {key.game_id for key, _ in forecasts["B"]} == {"next", "night"}
            assert all(0 < p < 1 for _, p in forecasts["B"])
            run.forecast("sensitivity", 2017, 2)
            for policy in timing.POLICIES:
                fold = record(reader, "fold", policy, 2017, 2)
                outer = record(reader, "outer_predictions", policy, 2017, 2)
                assert fold["targets"] == ["next", "night"]
                assert fold["cutoff_utc"] == "2017-09-13T20:00:00Z"
                assert ("opener" in {key for key, _ in fold["training"]}) == (
                    policy == "primary"
                )
                assert ["2016-w1", "2016-09-06T20:00:00Z"] in fold["training"]
                for rows in outer.values():
                    assert [row["game_id"] for row in rows] == fold["targets"]
                    assert {row["cutoff_utc"] for row in rows} == {fold["cutoff_utc"]}
            before = reader.execute("SELECT * FROM p01_records").fetchall()
            assert run.forecast("primary", 2017, 2) == forecasts
            assert run.select("primary", 2017) == primary
            assert reader.execute("SELECT * FROM p01_records").fetchall() == before
            with pytest.raises(sqlite3.IntegrityError, match="Append-only"), restarted:
                restarted.execute("DELETE FROM p01_records")
            with pytest.raises(ValueError, match="Conflicting P01 run metadata"):
                P01Run(restarted, "synthetic-run", "1" * 40, candidate, features)
            with pytest.raises(ValueError, match="outside"):
                run.forecast("primary", 2024, 1)
            assert not reader.execute("SELECT 1 FROM p01_failures").fetchall()


def test_logistic_run_preserves_evidence_on_partial_failure_and_conflict(
    study_inputs, tmp_path
):
    candidate, features = study_inputs
    score = candidate.score

    def fail_scoring(game):
        if game == "2016-w1":
            raise CoverageError("Synthetic evaluation label unavailable.")
        return score(game)

    with closing(sqlite3.connect(tmp_path / "failure.sqlite3")) as db:
        run = P01Run(db, "synthetic-run", SYNTHETIC_CODE_REVISION, candidate, features)
        candidate.score = fail_scoring
        with pytest.raises(CoverageError, match="label unavailable"):
            run.select("primary", 2017)
        assert not db.execute("SELECT 1 FROM p01_records WHERE kind='selection'").fetchone()
        first = db.execute(
            "SELECT * FROM p01_records WHERE kind='inner_predictions'"
        ).fetchone()
        assert first is not None
        with pytest.raises(CoverageError, match="Record annual selection"):
            run.forecast("primary", 2017, 2)

        candidate.score = score
        run.select("primary", 2017)
        assert (
            first
            in db.execute("SELECT * FROM p01_records WHERE kind='inner_predictions'").fetchall()
        )
        run.forecast("primary", 2017, 2)
        initial = record(db, "outer_predictions", "primary", 2017, 2)
        key = FeatureKey(VERSION, "primary", "next", "2017-09-13T20:00:00Z")
        row = features[key]
        features[key] = replace(row, values=row.values | {"home_point_margin": 5.0})
        with pytest.raises(ValueError, match="Conflicting P01 outer_predictions retry"):
            run.forecast("primary", 2017, 2)
        assert record(db, "outer_predictions", "primary", 2017, 2) == initial
        assert db.execute(
            "SELECT operation,week,error_type FROM p01_failures ORDER BY id"
        ).fetchall() == [
            ("selection", 0, "CoverageError"),
            ("outer_predictions", 2, "CoverageError"),
            ("outer_predictions", 2, "ValueError"),
        ]


def test_run_rejects_shifted_policy_membership(study_inputs, tmp_path):
    candidate, features = study_inputs
    with closing(sqlite3.connect(tmp_path / "pair.sqlite3")) as db:
        run = P01Run(db, "synthetic-run", SYNTHETIC_CODE_REVISION, candidate, features)
        for policy in timing.POLICIES:
            run.select(policy, 2017)
        run.forecast("primary", 2017, 2)
        candidate.inputs.executescript("""
            DROP VIEW temp.timing_targets;
            CREATE TEMP VIEW timing_targets AS
            SELECT r.policy, t.* FROM main.targets t CROSS JOIN timing_rules r
            WHERE NOT (r.policy='sensitivity' AND t.game_id='night');
        """)
        with pytest.raises(CoverageError, match="Option C target or cutoff mismatch"):
            run.forecast("sensitivity", 2017, 2)
        assert not db.execute(
            """SELECT 1 FROM p01_records
               WHERE policy='sensitivity' AND season=2017 AND week=2"""
        ).fetchone()

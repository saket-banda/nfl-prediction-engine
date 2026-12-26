import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine.baseline import _probability, write_record
from nfl_prediction_engine.final_controls import (
    ARMS,
    REVIEWED_REVISION,
    STUDY,
    Fixture,
    Play,
    Score,
    check_source_rows,
    fixtures_by_game,
    open_evaluation,
    require_approvals,
    require_intake,
    scoped_history,
    seal_forecasts,
)
from nfl_prediction_engine.p01 import A06, CoverageError, FeatureKey, FeatureRow
from nfl_prediction_engine.p01_selection import BASE
from nfl_prediction_engine.retrospective import fingerprint
from nfl_prediction_engine.timing import POLICIES


@pytest.fixture
def approvals():
    return {
        "study": STUDY,
        "reviewed_revision": REVIEWED_REVISION,
        "holdout_seasons": [2024, 2025],
        "approvals": dict.fromkeys(("methodology", "pipeline", "holdout_access"), "2026-12-24"),
    }


@pytest.fixture
def fit_seal(tmp_path):
    files = {}
    for policy in POLICIES:
        name = f"{policy}-model.json"
        write_record(tmp_path / name, {"policy": policy})
        files[name] = fingerprint(tmp_path / name)
    return {
        "study": STUDY,
        "status": "verified",
        "snapshot": A06,
        "reviewed_revision": REVIEWED_REVISION,
        "policies": list(POLICIES),
        "files": files,
    }


@pytest.mark.parametrize("missing", ["methodology", "pipeline", "holdout_access"])
def test_intake_denies_each_missing_approval(approvals, fit_seal, tmp_path, missing):
    del approvals["approvals"][missing]
    if missing == "holdout_access":
        require_approvals(approvals)
    else:
        with pytest.raises(CoverageError, match=missing):
            require_approvals(approvals)
    with pytest.raises(CoverageError, match=missing):
        require_intake(approvals, tmp_path, fit_seal, set(fit_seal["files"]), A06)


def test_intake_requires_exact_complete_fit_seal(approvals, fit_seal, tmp_path):
    names = set(fit_seal["files"])
    require_intake(approvals, tmp_path, fit_seal, names, A06)
    for bad in ({}, fit_seal | {"snapshot": "changed"}, fit_seal | {"files": {}}):
        with pytest.raises(CoverageError, match="seal|sealed"):
            require_intake(approvals, tmp_path, bad, names, A06)
    (tmp_path / "primary-model.json").write_text('{"changed": true}')
    with pytest.raises(CoverageError, match="Sealed file changed"):
        require_intake(approvals, tmp_path, fit_seal, names, A06)


@pytest.fixture
def source():
    start = datetime(2025, 9, 1, 20, tzinfo=UTC)
    fixtures = [
        Fixture("prior-season", 2024, 18, start - timedelta(days=243), "A", "B"),
        Fixture("w1", 2025, 1, start, "A", "B"),
        Fixture("w2", 2025, 2, start + timedelta(days=7), "B", "A"),
        Fixture("equal", 2025, 2, start + timedelta(days=13), "C", "D"),
        Fixture("w3", 2025, 3, start + timedelta(days=14), "A", "B"),
        Fixture("future", 2025, 4, start + timedelta(days=21), "B", "A"),
    ]
    scores = [Score(g.game, g.home, g.away, 21, 17) for g in fixtures]
    plays = [Play(g.game, 1, g.home, g.away, "pass", 1, 5) for g in fixtures]
    return fixtures, scores, plays


def test_sources_reconcile_and_scopes_use_week_and_strict_cutoff(source):
    fixtures, scores, plays = source
    games = fixtures_by_game(fixtures)
    score_rows, play_rows = check_source_rows(games, scores, plays)
    for policy in POLICIES:
        first = scoped_history(games, score_rows, play_rows, policy, 2025, 1)
        assert first[0].keys() == first[1].keys() == {"prior-season"}
    main = scoped_history(games, score_rows, play_rows, "primary", 2025, 3)
    lagged = scoped_history(games, score_rows, play_rows, "sensitivity", 2025, 3)
    assert main[0].keys() == main[1].keys() == {"prior-season", "w1", "w2"}
    assert lagged[0].keys() == lagged[1].keys() == {"prior-season", "w1"}


@pytest.mark.parametrize(
    "problem",
    [
        "missing_fixture",
        "duplicate_fixture",
        "missing_score",
        "duplicate_score",
        "score_orientation",
        "missing_play",
        "duplicate_play",
        "play_orientation",
    ],
)
def test_coverage_blocks_broken_source_joins(source, problem):
    fixtures, scores, plays = source
    if problem == "missing_fixture":
        fixtures.pop()
    if problem == "duplicate_fixture":
        fixtures.append(fixtures[0])
    if problem == "missing_score":
        scores.pop()
    if problem == "duplicate_score":
        scores.append(scores[0])
    if problem == "score_orientation":
        scores[0] = replace(scores[0], home="B", away="A")
    if problem == "missing_play":
        plays.pop()
    if problem == "duplicate_play":
        plays.append(plays[0])
    if problem == "play_orientation":
        plays[0] = replace(plays[0], offense="C")
    with pytest.raises(CoverageError):
        check_source_rows(fixtures_by_game(fixtures), scores, plays)


def test_future_scores_and_plays_cannot_change_previous_predictions(source):
    fixtures, raw_scores, raw_plays = source
    games = fixtures_by_game(fixtures)
    model = {
        "coefficients": [0.1] + [0.0] * (len(BASE) - 1),
        "intercept": 0.0,
        "reference_probability": 0.52,
        "scaling": {column: [0.0, 1.0] for column in BASE[:-1]},
    }

    def forecast(scores, plays):
        scope = scoped_history(
            games, *check_source_rows(games, scores, plays), "primary", 2025, 3
        )
        columns = dict.fromkeys(BASE, 0.0)
        columns["home_point_margin"] = sum(
            s.home_points - s.away_points for s in scope[0].values()
        )
        columns["home_point_margin"] += sum(p.yards for rows in scope[1].values() for p in rows)
        row = FeatureRow(FeatureKey("synthetic", "primary", "w3", "cutoff"), columns, ())
        return _probability(model, row), model["reference_probability"]

    original = forecast(raw_scores, raw_plays)
    new_scores = [
        replace(s, home_points=77) if s.game in {"w3", "future"} else s for s in raw_scores
    ]
    new_plays = [replace(p, yards=72) if p.game in {"w3", "future"} else p for p in raw_plays]
    assert forecast(new_scores, new_plays) == original
    new_scores[1] = replace(new_scores[1], home_points=54)
    new_plays[1] = replace(new_plays[1], yards=65)
    changed = forecast(new_scores, new_plays)
    assert changed[0] != original[0]
    assert changed[1] == original[1]


@pytest.fixture
def forecast_records(tmp_path):
    targets = {"one": "2024-09-01T20:00:00Z", "two": "2025-09-01T20:00:00Z"}
    coverage = {"snapshot": "synthetic", "status": "verified"}
    fits = {p: {"model_version": f"fit-{p}", "reference_probability": 0.55} for p in POLICIES}
    files = set()
    for policy in POLICIES:
        for game, cutoff in targets.items():
            name = f"{policy}-{game}.json"
            write_record(
                tmp_path / name,
                {
                    "policy": policy,
                    "snapshot": "synthetic",
                    "model_version": f"fit-{policy}",
                    "cutoff_utc": cutoff,
                    "generated_at_utc": "first",
                    "arms": {
                        arm: [{"game_id": game, "probability": 0.62 if arm == "B" else 0.55}]
                        for arm in ARMS
                    },
                },
            )
            files.add(name)
    return targets, coverage, fits, files


def test_score_open_requires_complete_unchanged_forecast_seal(tmp_path, forecast_records):
    targets, coverage, fits, files = forecast_records
    reads = []

    def open_results():
        reads.append("results")
        return {"one": 1, "two": 0}

    with pytest.raises(CoverageError, match="sealed"):
        open_evaluation(tmp_path, *forecast_records, open_results)
    with pytest.raises(CoverageError, match="Incomplete"):
        seal_forecasts(tmp_path, targets, coverage, fits, files - {"primary-one.json"})
    assert reads == []
    signature = seal_forecasts(tmp_path, *forecast_records)
    assert seal_forecasts(tmp_path, *forecast_records) == signature
    assert open_evaluation(tmp_path, *forecast_records, open_results) == {"one": 1, "two": 0}
    raw = tmp_path / "primary-one.json"
    record = json.loads(raw.read_text())
    write_record(raw, record | {"generated_at_utc": "retry"})
    assert json.loads(raw.read_text())["generated_at_utc"] == "first"
    with pytest.raises(ValueError, match="Existing record differs"):
        write_record(raw, record | {"model_version": "wrong"})
    raw.write_text(json.dumps(record | {"model_version": "tampered"}))
    with pytest.raises(CoverageError, match="Sealed file changed"):
        open_evaluation(tmp_path, *forecast_records, open_results)
    assert reads == ["results"]


def test_interrupted_record_never_publishes(monkeypatch, tmp_path):
    path = tmp_path / "record.json"

    def interrupt(stage, target):
        raise OSError("simulated interruption")

    with monkeypatch.context() as patch:
        patch.setattr("nfl_prediction_engine.baseline.link", interrupt)
        with pytest.raises(OSError, match="interruption"):
            write_record(path, {"generated_at_utc": "first"})
    assert not path.exists()
    write_record(path, {"generated_at_utc": "retry"})
    assert json.loads(path.read_text()) == {"generated_at_utc": "retry"}

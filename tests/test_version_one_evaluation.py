"""Exercise restricted workflow denial paths with synthetic inputs."""

from pathlib import Path

import pytest

from nfl_prediction_engine import version_one_evaluation as evaluation
from nfl_prediction_engine.p01 import CoverageError
from nfl_prediction_engine.version_one_freeze import approvals


def test_missing_access_approval_blocks_reserved_access():
    config = {
        "study": "revised_retrospective_final",
        "reviewed_revision": "fad445e8f4bde4df2d718a904e8828fe3e62cdec",
        "holdout_seasons": [2024, 2025],
        "approvals": {
            "methodology": "2026-12-30",
            "pipeline": "2026-12-30",
            "source_scope": "2026-12-30",
        },
    }
    approvals(config)
    with pytest.raises(CoverageError, match="holdout_access"):
        approvals(config, access=True)


def test_future_history_is_rejected_before_predicting():
    cutoff = "2024-09-04T00:00:00+00:00"
    data = {
        "cutoff": cutoff,
        "policy": "primary",
        "season": 2024,
        "week": 1,
        "history": [["future", 2024, 2, cutoff, "A", "B", "Home", 21, 14]],
        "targets": [["target", "A", "B", "Home"]],
    }
    with pytest.raises(CoverageError, match="ineligible key"):
        evaluation.forecast_slate(data, {}, {"target": cutoff}, set())


def test_unsealed_forecasts_cannot_open_evaluation_labels(tmp_path, monkeypatch):
    paths = []

    def read(path: Path):
        paths.append(path.name)
        raise FileNotFoundError(path)

    monkeypatch.setattr(evaluation, "coverage_for", lambda root: ({}, {}))
    monkeypatch.setattr(evaluation, "read_json", read)
    with pytest.raises(FileNotFoundError):
        evaluation.score(tmp_path)
    assert paths == ["forecast_seal.json"]

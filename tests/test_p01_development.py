"""Check the persisted target gate and the local P01 tracking path."""

import json
import sqlite3
from contextlib import closing
from math import log

import pytest

from nfl_prediction_engine.p01 import CoverageError
from nfl_prediction_engine.p01_development import evaluate, tracking
from nfl_prediction_engine.p01_scoring import ARMS
from nfl_prediction_engine.timing import POLICIES

CUTOFF = "2022-09-07T20:00:00Z"
CALENDAR = {(2022, 1): {"a": CUTOFF, "b": CUTOFF}}


@pytest.mark.parametrize("defect", ("missing", "duplicate", "cutoff", "arm"))
def test_scoring_never_reads_labels_when_targets_differ(defect, tmp_path):
    with closing(sqlite3.connect(":memory:")) as db:
        populate(db, defect)
        with pytest.raises(CoverageError):
            evaluate(
                db, "test", CALENDAR, lambda _: pytest.fail("Label read"), tmp_path, draws=4
            )
        assert not (tmp_path / "target_verification.json").exists()


def test_scoring_uses_paired_probabilities_after_persisting_target_evidence(tmp_path):
    with closing(sqlite3.connect(":memory:")) as db:
        populate(db)
        reads = []

        def score(game):
            assert (tmp_path / "target_verification.json").exists()
            reads.append(game)
            return {"a": (21, 14), "b": (14, 14)}[game]

        report = evaluate(db, "test", CALENDAR, score, tmp_path, draws=4)
        assert reads == ["a", "b"]
        for policy in POLICIES:
            summary = report["policies"][policy]["development"]
            assert summary["arms"]["B"]["log_loss"] == pytest.approx(-log(0.5))
            assert summary["arms"]["HM"]["brier"] == pytest.approx(0.0625)
            assert summary["contrasts"]["HM_minus_B"]["mean"] == pytest.approx(log(0.5 / 0.75))
            assert summary["arms"]["HM"]["calibration"][1]["count"] == 1
            assert summary["arms"]["HM"]["calibration"][3]["count"] == 1
            assert summary == report["policies"][policy]["recent"]


def test_local_mlflow_tracks_every_policy_and_arm(tmp_path):
    mlflow = pytest.importorskip("mlflow")
    with tracking(tmp_path, "synthetic", "a" * 40, "test", dataset="synthetic") as (
        client,
        ids,
    ):
        assert isinstance(client, mlflow.MlflowClient)
        assert set(ids) == set(POLICIES)
        for runs in ids.values():
            assert set(runs) == set(ARMS)
    stored = json.loads((tmp_path / "mlflow_runs.json").read_text())
    assert stored == ids
    assert all(
        client.get_run(run_id).info.status == "FINISHED"
        for arms in stored.values()
        for run_id in arms.values()
    )


def populate(db, defect=None):
    db.execute("""CREATE TABLE p01_records
        (run_id,kind,policy,season,week,payload_json)""")
    for policy in POLICIES:
        arms = {
            arm: [
                {"game_id": game, "cutoff_utc": CUTOFF, "home_win_probability": probability}
                for game, probability in (
                    ("a", 0.75 if arm == "HM" else 0.5),
                    ("b", 0.25 if arm == "HM" else 0.5),
                )
            ]
            for arm in ARMS
        }
        if policy == "sensitivity":
            if defect == "missing":
                continue
            if defect == "duplicate":
                arms["H"][0] = arms["H"][1]
            if defect == "cutoff":
                arms["H"][0]["cutoff_utc"] = "2022-09-07T21:00:00Z"
            if defect == "arm":
                del arms["H"]
        db.execute(
            "INSERT INTO p01_records VALUES ('test','outer_predictions',?,2022,1,?)",
            (policy, json.dumps(arms)),
        )

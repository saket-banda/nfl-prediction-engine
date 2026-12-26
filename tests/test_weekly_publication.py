import base64
import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from nfl_prediction_engine import weekly_publication as weekly
from nfl_prediction_engine.p01 import CoverageError
from nfl_prediction_engine.weekly_plan import due_action, load_plan, planned_jobs


def plan_bytes():
    return json.dumps(
        {
            "season": 2026,
            "week": 18,
            "cutoff_at": "2027-01-08T21:00:00Z",
            "schedule_sha256": "1" * 64,
            "matches": [
                {
                    "game_id": "2026_18_BAL_CIN",
                    "away_team": "BAL",
                    "home_team": "CIN",
                    "kickoff_at": "2027-01-09T21:00:00Z",
                    "event_ticker": "KXNFLGAME-TEST",
                    "market_ticker": "KXNFLGAME-TEST-CIN",
                    "home_label": "Cincinnati",
                    "rules_primary": "Synthetic home winner",
                    "rules_secondary": "",
                }
            ],
        }
    ).encode()


@pytest.fixture
def plan():
    payload = plan_bytes()
    return load_plan(payload, sha256(payload).hexdigest())


def test_weekly_schedule_preserves_cutoff_and_rejects_old_or_changed_plans(plan):
    assert plan.cutoff == datetime(2027, 1, 8, 21, tzinfo=UTC)
    assert due_action(plan, plan.cutoff - timedelta(minutes=30)) == "capture"
    assert due_action(plan, plan.cutoff - timedelta(minutes=1)) is None
    assert due_action(plan, plan.cutoff) == "publish"
    assert due_action(plan, plan.settlement_start) == "settle"
    payload = plan_bytes()
    with pytest.raises(CoverageError, match="differs"):
        load_plan(payload + b" ", plan.digest)
    for adjustments in ({"season": 2025}, {"week": 17}, {"cutoff_at": "2027-01-08T20:00:00Z"}):
        changed = json.dumps(json.loads(payload) | adjustments).encode()
        with pytest.raises(CoverageError):
            load_plan(changed, sha256(changed).hexdigest())


def test_calendar_precheck_runs_before_dependencies_are_installed():
    src = Path(__file__).resolve().parents[1] / "src"
    subprocess.run(
        [sys.executable, "-S", "-c", "import nfl_prediction_engine.weekly_plan"],
        env=os.environ | {"PYTHONPATH": str(src)},
        check=True,
    )


def test_manual_publish_recovers_only_after_cutoff(plan):
    secret = json.dumps({plan.digest: base64.b64encode(plan_bytes()).decode()})
    slate = {"manual_slate": "2026-18", "manual_action": "publish"}
    with pytest.raises(CoverageError):
        planned_jobs(secret, plan.cutoff - timedelta(seconds=1), **slate)
    with pytest.raises(CoverageError):
        planned_jobs(secret, plan.cutoff, **(slate | {"manual_slate": "2026-17"}))
    assert planned_jobs(secret, plan.cutoff, **slate)[0][0] == "publish"


def test_post_cutoff_recovery_replays_archived_rows_without_a_new_capture(
    plan, tmp_path, monkeypatch
):
    plan_file = tmp_path / "plan.json"
    plan_file.write_bytes(plan_bytes())
    statements = []
    monkeypatch.setattr(weekly, "db", statements.append)

    def fail_capture(*args):
        pytest.fail("Post-cutoff recovery tried to generate a new forecast.")

    monkeypatch.setattr(weekly, "capture_tables", fail_capture)
    monkeypatch.setattr(weekly, "read_batch", lambda *_: None)
    with pytest.raises(CoverageError, match="No timely"):
        weekly.run(plan, plan_file, tmp_path, "publish", "")
    assert statements == []
    monkeypatch.setattr(weekly, "read_batch", lambda *_: {"tables": {}})
    weekly.run(plan, plan_file, tmp_path, "publish", "")
    assert statements == ["begin;\ncommit;"]


def test_settlement_waits_for_exchange_payout_and_preserves_release_evidence(
    plan,
    tmp_path,
    monkeypatch,
):
    game, match = next(iter(plan.contracts.items()))
    fixture = {
        game: {"kickoff": match.kickoff_at, "final": True, "home_score": 21, "away_score": 14}
    }
    receipt = {
        "received_at": plan.settlement_start.isoformat(),
        "sha256": "score-fixture",
        "file": "score.json",
    }
    monkeypatch.setattr(weekly, "now", lambda: plan.settlement_start)
    monkeypatch.setattr(weekly, "scoreboard", lambda *_, **__: (fixture, receipt))
    market = {"ticker": match.market_ticker, "settlement_ts": None}
    monkeypatch.setattr(weekly, "_get", lambda _: {"market": market})
    assert weekly.settlement_tables(plan, tmp_path) is None

    market.update(
        settlement_ts=(match.kickoff_at + timedelta(hours=3)).isoformat(),
        settlement_value_dollars=".75",
    )
    tables, receipts, files = weekly.settlement_tables(plan, tmp_path)
    assert tables["results"][0]["home_score"] == 21
    assert tables["settlements"][0]["yes_payout"] == "0.75"
    assert receipts == [receipt]
    assert json.loads(files[f"settlement/{game}.json"].read_text()) == market


def test_capture_builds_one_pair_and_paper_decisions_before_cutoff(plan, tmp_path, monkeypatch):
    game, match = next(iter(plan.contracts.items()))
    fixtures = {
        game: {"home": "CIN", "away": "BAL", "kickoff": match.kickoff_at, "final": False}
    }
    fixture_receipt = {"received_at": (plan.cutoff - timedelta(minutes=8)).isoformat()}
    quote_time = (plan.cutoff - timedelta(seconds=30)).isoformat()
    times = iter(
        [
            plan.cutoff - timedelta(minutes=20),
            plan.cutoff - timedelta(minutes=7),
            plan.cutoff - timedelta(seconds=52),
            plan.cutoff - timedelta(seconds=20),
        ]
    )
    monkeypatch.setattr(weekly, "now", lambda: next(times))
    monkeypatch.setattr(weekly, "history", lambda *_, **__: ([], {}, []))
    monkeypatch.setattr(weekly, "scoreboard", lambda *_, **__: (fixtures, fixture_receipt))
    monkeypatch.setattr(
        weekly,
        "live_forecasts",
        lambda *args: {game: {"B-fixture": 0.70, "dynamic-season-reset-fixture": 0.55}},
    )
    monkeypatch.setattr(weekly, "verify_prospective_match", lambda _: None)
    monkeypatch.setattr(weekly, "_get", lambda path, **_: {"series": {}})
    evidence = {"verified_at": quote_time}
    quote = {
        "game_id": game,
        "cutoff_at": plan.cutoff.isoformat(),
        "study": "prospective",
        "observed_at": quote_time,
        "retrieved_at": quote_time,
        "yes_bid": 0.54,
        "yes_ask": 0.56,
        "yes_fee": 0.02,
        "no_fee": 0.02,
        "yes_ask_size": 2,
        "yes_bid_size": 2,
        "fee_reference": "fixture",
        "evidence_sha256": "2" * 64,
    }
    monkeypatch.setattr(weekly, "quote_with_fees", lambda *_: (quote, evidence))
    tables, receipts, files = weekly.capture_tables(plan, tmp_path, ({}, {}))
    assert tables["snapshots"] == [quote]
    assert [row["side"] for row in tables["paper_decisions"]] == ["yes", "skip"]
    assert len(tables["forecasts"]) == 2
    assert receipts == [fixture_receipt]
    assert f"quotes/{game}.json" in files

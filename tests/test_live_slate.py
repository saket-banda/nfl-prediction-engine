from datetime import UTC, datetime

import pytest

from nfl_prediction_engine import live_slate, live_sources
from nfl_prediction_engine.p01 import CoverageError


def test_publish_generates_an_atomic_retry_check():
    rows = {"games": [{"game_id": "g", "home_team": "' $verify$"}]}
    sql = live_slate._sql(rows)
    assert sql.startswith("begin;")
    assert sql.endswith("commit;")
    assert "on conflict (game_id) do nothing" in sql
    assert "t.home_team is not distinct from p.home_team" in sql
    assert "' $verify$" not in sql


def test_cutoff_job_refuses_to_backdate(monkeypatch, tmp_path):
    monkeypatch.setattr(live_slate, "ROOT", tmp_path)
    monkeypatch.setattr(live_slate, "now", lambda: datetime(2026, 12, 31, 1, 16, tzinfo=UTC))
    monkeypatch.setattr(live_slate, "prepare_slate", lambda *_: pytest.fail("unexpected score"))
    with pytest.raises(CoverageError, match="before the cutoff"):
        live_slate.capture()


def test_scoreboard_rejects_other_weeks_before_fetching(monkeypatch, tmp_path):
    monkeypatch.setattr(live_sources, "receive", lambda *_: pytest.fail("unexpected receipt"))
    with pytest.raises(ValueError, match="2026 regular-season week"):
        live_sources.scoreboard(tmp_path, 19)

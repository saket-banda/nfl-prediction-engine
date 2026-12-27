"""Exercise schedule eligibility and market failure independently of live sources."""

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import pytest

from nfl_prediction_engine import preliminary
from nfl_prediction_engine.forecast_contract import CoverageError


def test_capture_rechecks_kickoff_and_allows_a_missing_quote(monkeypatch, tmp_path):
    clock = datetime(2026, 12, 27, 12, tzinfo=UTC)
    teams = (("CLE", "BAL"), ("TEN", "LV"), ("GB", "CHI"))
    targets = {}
    matches = []
    for i, (away, home) in enumerate(teams):
        key = f"2026_16_{away}_{home}"
        kickoff = clock + timedelta(hours=1 if i < 2 else -1)
        targets[key] = dict(
            game_id=key, away=away, home=home, kickoff=kickoff, pregame=True, final=False
        )
        matches.append(
            dict(game_id=key, away_team=away, home_team=home, kickoff_at=kickoff.isoformat())
        )
    payload = json.dumps(
        dict(season=2026, week=16, schedule_sha256="1" * 64, matches=matches)
    ).encode()
    path = tmp_path / f"plan-{sha256(payload).hexdigest()}.json"
    path.write_bytes(payload)
    receipt = {"received_at": (clock - timedelta(seconds=2)).isoformat(), "sha256": "2" * 64}
    arrived = receipt | {"received_at": (clock + timedelta(seconds=1)).isoformat()}
    transitioned = targets | {
        "2026_16_TEN_LV": targets["2026_16_TEN_LV"] | {"pregame": False},
    }
    boards = iter([(targets, receipt), (transitioned, arrived)])
    history = [{"away": away, "home": home} for away, home in teams for _ in range(8)]
    models = [{"model_version": "B-test"}, {"model_version": "dynamic-season-reset-test"}]
    factors = {
        f"{side}_{name}": 0.0
        for side in ("away", "home")
        for name in preliminary.DISPLAY_FACTORS
    }

    def score(prior, plays, candidates, as_of, baseline, challenger):
        assert {row["game_id"] for row in candidates} == {"2026_16_CLE_BAL", "2026_16_TEN_LV"}
        return {
            row["game_id"]: ({"B-test": 0.55, "dynamic-season-reset-test": 0.62}, factors)
            for row in candidates
        }

    monkeypatch.setattr(preliminary, "now", lambda: clock)
    monkeypatch.setattr(preliminary, "scoreboard", lambda *args, **kwargs: next(boards))
    monkeypatch.setattr(preliminary, "prior_week", lambda *args: 15)
    monkeypatch.setattr(
        preliminary, "history", lambda *args, **kwargs: (history, {}, [receipt])
    )
    monkeypatch.setattr(preliminary, "pinned_models", lambda: models)
    monkeypatch.setattr(preliminary, "live_forecast_details", score)

    batch = preliminary.capture(path, tmp_path)
    [row] = batch["forecasts"]
    assert row["game_id"] == "2026_16_CLE_BAL"
    assert row["model_b_probability"] == 0.55
    assert row["challenger_probability"] == 0.62
    assert row["generated_at"] == batch["scored_as_of"] == clock.isoformat()
    assert row["fixture_received_at"] == arrived["received_at"]
    assert row["history_week"] == 15
    assert "yes_bid" not in row
    assert batch["unavailable"] == {"2026_16_CLE_BAL": "No reviewed Kalshi mapping."}

    path.write_bytes(payload + b" ")
    with pytest.raises(CoverageError, match="reviewed revision"):
        preliminary.load_plan(path)


def test_preliminary_rejects_sealed_season_before_any_source_read(tmp_path):
    payload = b'{"season":2025,"week":16}'
    path = tmp_path / f"plan-{sha256(payload).hexdigest()}.json"
    path.write_bytes(payload)
    with pytest.raises(CoverageError, match="scoped regular-season plan"):
        preliminary.capture(path, tmp_path)

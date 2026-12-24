from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine import kalshi
from nfl_prediction_engine.market_evaluation import (
    evaluate_market,
    paper_decision,
    summarize_paper,
)


def test_archive_uses_only_pre_cutoff_quotes_and_preserves_evidence(monkeypatch):
    cutoff = datetime(2026, 10, 23, tzinfo=UTC)
    kickoff = cutoff + timedelta(days=2)
    match = kalshi.ContractMatch(
        "2026_07_A_B",
        2026,
        cutoff,
        kickoff,
        "KXNFLGAME-26OCT25AB",
        "KXNFLGAME-26OCT25AB-B",
        "B",
        "B wins the full game",
        "Overtime included",
    )
    market = {
        "ticker": match.market_ticker,
        "event_ticker": match.event_ticker,
        "market_type": "binary",
        "yes_sub_title": "B",
        "rules_primary": match.rules_primary,
        "rules_secondary": match.rules_secondary,
        "open_time": (cutoff - timedelta(days=2)).isoformat(),
        "occurrence_datetime": kickoff.isoformat(),
        "settlement_ts": (kickoff + timedelta(hours=4)).isoformat(),
    }
    end = int(cutoff.timestamp())
    bar = {
        "end_period_ts": end - 60,
        "yes_bid": {"close": "0.40"},
        "yes_ask": {"close": "0.50"},
    }
    responses = {
        "/historical/cutoff": {"market_settled_ts": "2026-11-05T00:00:00Z"},
        f"/historical/markets/{match.market_ticker}": {"market": market},
        f"/historical/markets/{match.market_ticker}/candlesticks": {
            "ticker": match.market_ticker,
            "candlesticks": [bar, bar | {"end_period_ts": end}],
        },
    }
    monkeypatch.setattr(kalshi, "_get", lambda path, **kwargs: responses[path])
    row, evidence = kalshi.historical_snapshot(match)
    assert row["observed_at"] == (cutoff - timedelta(minutes=1)).isoformat()
    assert row["yes_ask_size"] is None
    assert row["evidence_sha256"] == kalshi._digest(evidence)
    market["yes_sub_title"] = "A"
    with pytest.raises(ValueError, match="disagrees"):
        kalshi.historical_snapshot(match)


def test_market_evaluation_pairs_combined_and_independent_on_identical_decided_games():
    base = {
        "game_id": "same",
        "cutoff_at": "cutoff",
        "study": "historical",
        "arm": "independent",
        "model_version": "B",
        "season": 2026,
        "week": 4,
        "observed_at": "observed",
        "market_ticker": "ticker",
        "market_probability": 0.6,
        "model_probability": 0.8,
        "home_score": 21,
        "away_score": 7,
        "outcome_revision": "result",
    }
    combined = base | {"arm": "combined", "model_version": "blend", "model_probability": 0.7}
    report = evaluate_market(
        [base, combined, base | {"game_id": "missing_combined"}],
        study="historical",
        versions={"independent": "B", "combined": "blend"},
    )
    assert report["candidate_games"] == 2
    assert report["matched_decided_games"] == 1
    assert report["paired"]["independent_minus_kalshi"]["log_loss"]["mean_difference"] < 0
    assert report["paired"]["combined_minus_independent"]["log_loss"]["interval_95"] is None


def test_paper_strategy_freezes_a_decision_only_with_timely_quote_size_and_fee():
    forecast = {
        "game_id": "fixture",
        "cutoff_at": "2026-10-21T23:00:00+00:00",
        "study": "prospective",
        "model_version": "B",
        "arm": "independent",
        "home_probability": "0.69",
        "generated_at": "2026-10-21T22:58:00+00:00",
    }
    snapshot = {key: forecast[key] for key in ("game_id", "cutoff_at", "study")} | {
        "retrieved_at": "2026-10-21T22:59:30+00:00",
        "yes_bid": "0.56",
        "yes_ask": "0.62",
        "yes_ask_size": "1.50",
        "yes_bid_size": "0.50",
        "fee_reference": "schedule-v1",
        "yes_fee": "0.02",
        "no_fee": "0.02",
    }
    now = datetime(2026, 10, 21, 22, 59, 40, tzinfo=UTC)
    decision = paper_decision(forecast, snapshot, now)
    assert decision["side"] == "yes"
    assert paper_decision(forecast, snapshot | {"yes_ask_size": "0.9"}, now)["side"] == "skip"
    assert paper_decision(forecast, snapshot | {"fee_reference": None}, now)["side"] == "skip"
    with pytest.raises(ValueError, match="timely"):
        paper_decision(forecast, snapshot, now + timedelta(minutes=1))
    settled = decision | {
        "season": 2026,
        "week": 7,
        "net_pnl": "0.36",
        "price": "0.62",
        "fee": "0.02",
    }
    assert float(summarize_paper([settled])["return_on_cost"]) == 0.5625

import pytest
from dashboard.data import CUTOFF, slate_games
from dashboard.market_performance import performance_points

from nfl_prediction_engine.market_evaluation import evaluate_market


def live_quote():
    return {
        "game_id": "2026_17_BAL_CIN",
        "season": 2026,
        "week": 17,
        "study": "prospective",
        "arm": "independent",
        "home_team": "CIN",
        "away_team": "BAL",
        "kickoff_at": "2027-01-01T01:15:00+00:00",
        "cutoff_at": CUTOFF,
        "generated_at": "2026-12-31T01:10:00+00:00",
        "observed_at": "2026-12-31T01:14:30+00:00",
        "market_ticker": "KXNFLGAME-26DEC31BALCIN-CIN",
        "market_probability": 0.55,
        "yes_bid": 0.54,
        "yes_ask": 0.56,
        "home_score": 21,
        "away_score": 14,
        "outcome_revision": "2027-01-01T05:00:00+00:00",
        "model_version": "B-test",
        "model_probability": 0.60,
    }


def test_separately_versioned_shadow_uses_same_cutoff_and_quote():
    b = live_quote()
    shadow = b | {"model_version": "dynamic-season-reset-test", "model_probability": 0.65}
    versions = {"independent": b["model_version"], "shadow": shadow["model_version"]}
    preview = [
        {key: b[key] for key in ("game_id", "home_team", "away_team", "kickoff_at")}
        | {"cutoff_at": "2026-12-31T01:15:00Z"}
    ]
    missing = b | {"game_id": "other"}
    rows = slate_games(preview, [b, shadow, missing], versions)
    paired = next(row for row in rows if row["game_id"] == b["game_id"])
    assert paired["probabilities"] == {"independent": 0.60, "shadow": 0.65}
    with pytest.raises(ValueError, match="disagree"):
        slate_games(preview, [b, shadow | {"yes_ask": 0.75}], versions)
    report = evaluate_market([b, shadow, missing], study="prospective", versions=versions)
    assert report["candidate_games"] == 2
    assert report["matched_decided_games"] == 1
    assert set(report["metrics"]) == {"independent", "shadow", "kalshi"}
    assert report["paired"]["shadow_minus_independent"]["log_loss"]["mean_difference"] < 0


def test_performance_trend_weights_games_and_excludes_unmatched_games():
    first = live_quote()
    second = first | {"game_id": "2026_18_A_B", "week": 18, "home_score": 0}
    third = second | {"game_id": "2026_18_C_D"}
    unmatched = third | {"game_id": "2026_18_E_F", "model_probability": 0}
    shadow_version = "dynamic-season-reset-test"
    rows = [first, second, third, unmatched] + [
        game | {"model_version": shadow_version, "model_probability": 0.65}
        for game in (first, second, third)
    ]
    report = evaluate_market(
        rows,
        study="prospective",
        versions={"independent": first["model_version"], "shadow": shadow_version},
    )
    for arm, metrics in report["metrics"].items():
        weekly = [row for row in report["history"] if row["arm"] == arm]
        for metric in ("log_loss", "brier", "winner_accuracy"):
            points = list(performance_points(weekly, metric, cumulative=False))
            assert points == [
                ("2026 W17", weekly[0][metric], 1),
                ("2026 W18", weekly[1][metric], 2),
            ]
            points = list(performance_points(weekly, metric, cumulative=True))
            assert points[0] == ("2026 W17", weekly[0][metric], 1)
            assert points[1] == ("2026 W18", pytest.approx(metrics[metric]), 3)

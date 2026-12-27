"""Exercise the Streamlit release candidate with the read-view row contract."""

from datetime import UTC, datetime
from pathlib import Path
from subprocess import TimeoutExpired

import pytest
from dashboard import data

from nfl_prediction_engine.market_evaluation import paper_decision

streamlit_test = pytest.importorskip("streamlit.testing.v1")
APP = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"


def quote(week, *, settled):
    day = {16: "24", 17: "31"}[week]
    return {
        "game_id": f"2026_{week}_A_B",
        "season": 2026,
        "week": week,
        "study": "prospective",
        "arm": "independent",
        "home_team": "B",
        "away_team": "A",
        "kickoff_at": ("2026-12-25" if week == 16 else "2027-01-01") + "T01:15:00+00:00",
        "cutoff_at": f"2026-12-{day}T01:15:00+00:00",
        "generated_at": f"2026-12-{day}T01:00:00+00:00",
        "observed_at": f"2026-12-{day}T01:14:30+00:00",
        "retrieved_at": f"2026-12-{day}T01:14:31+00:00",
        "market_ticker": f"synthetic-{week}",
        "market_probability": 0.55,
        "yes_bid": 0.54,
        "yes_ask": 0.56,
        "yes_bid_size": 2,
        "yes_ask_size": 2,
        "yes_fee": 0.02,
        "no_fee": 0.02,
        "fee_reference": "synthetic fees",
        "home_score": 21 if settled else None,
        "away_score": 14 if settled else None,
        "outcome_revision": (
            ("2026-12-25" if week == 16 else "2027-01-01") + "T05:00:00+00:00"
            if settled
            else None
        ),
        "model_version": "B-test",
        "model_probability": 0.70,
    }


def slate(week, *, settled):
    b = quote(week, settled=settled)
    shadow = b | {"model_version": "dynamic-season-reset-test", "model_probability": 0.55}
    decisions = []
    for model in (b, shadow):
        decision = paper_decision(
            model | {"home_probability": model["model_probability"]},
            b,
            datetime.fromisoformat(b["cutoff_at"]),
        )
        selected = decision["side"] == "yes"
        decisions.append(
            {key: model[key] for key in ("season", "week", "home_team", "away_team")}
            | decision
            | {
                "price": 0.56 if selected else None,
                "fee": 0.02 if selected else None,
                "payout": 1 if selected and settled else None,
                "net_pnl": 0.42 if selected and settled else None,
            }
        )
    return {"odds": [b, shadow], "paper": decisions}


def matchup_markup(app):
    return "\n".join(element.proto.body for element in app.get("html"))


@pytest.fixture
def launch(monkeypatch):
    preview = [
        {
            key: row[key]
            for key in ("game_id", "home_team", "away_team", "kickoff_at", "cutoff_at")
        }
        for row in [quote(17, settled=False)]
    ]
    monkeypatch.setattr(data, "preview_fixtures", lambda: preview)

    def run(payload):
        monkeypatch.setattr(data, "read_dashboard", lambda: payload)
        app = streamlit_test.AppTest.from_file(str(APP)).run()
        assert not app.exception
        return app

    return run


@pytest.mark.parametrize("after_cutoff", [False, True])
def test_fixtures_with_no_published_capture(launch, monkeypatch, after_cutoff):
    monkeypatch.setattr(
        data, "now_utc", lambda: datetime(2026, 12, 31, 2 if after_cutoff else 0, tzinfo=UTC)
    )
    app = launch({"odds": [], "paper": []})
    expected = "has not been published" if after_cutoff else "Awaiting the Week 17 cutoff"
    assert any(expected in item.value for item in app.info)
    assert "Awaiting official" in matchup_markup(app)
    assert "Forecast pending" in matchup_markup(app)
    assert any("A06 development" in heading.value for heading in app.subheader)


def test_capture_displays_matched_prices_and_pending_settlement(launch):
    app = launch(slate(17, settled=False))
    assert not app.error
    assert any("1 of 1 games" in caption.value for caption in app.caption)
    markup = matchup_markup(app)
    for metric in (
        "<dt>Model B</dt><dd>70.0%",
        "<dt>Season-reset challenger</dt><dd>55.0%",
        "<dt>Kalshi midpoint</dt><dd>55.0%",
        "<dt>Model B − Kalshi</dt><dd>+15.0 pp",
        "width:30.00000000%",
    ):
        assert metric in markup
    assert app.dataframe[0].value.iloc[0]["Status"] == "Pending"
    assert app.dataframe[1].value.iloc[0]["Decision"] == "Skip"
    assert any("no matched, decided games" in item.value for item in app.info)


def test_settled_slate_displays_cash_flows_history_and_prior_team_form(launch):
    earlier = slate(16, settled=True)
    current = slate(17, settled=True)
    app = launch({key: earlier[key] + current[key] for key in current})
    assert not app.error
    selection = app.dataframe[0].value.iloc[0]
    assert selection["Status"] == "Settled"
    assert (
        selection["Entry price"],
        selection["Fee"],
        selection["Payout"],
        selection["Net P&L"],
    ) == (0.56, 0.02, 1, 0.42)
    assert any(metric.value == "$0.42" for metric in app.metric)
    rankings = next(frame.value for frame in app.dataframe if "Recent games" in frame.value)
    assert list(rankings["Recent point margin per game"]) == [7, -7]
    assert list(rankings["Games"]) == [1, 1]
    app.radio[0].set_value("Cumulative").run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 3
    assert any("2 matched decided games" in caption.value for caption in app.caption)


def test_partial_pair_stays_out_of_market_scoring(launch):
    partial = slate(17, settled=True)
    app = launch({key: rows[:1] for key, rows in partial.items()})
    assert any("0 of 1 games" in caption.value for caption in app.caption)
    assert any("matching Kalshi quotes" in item.value for item in app.info)


def test_mismatched_quote_displays_integrity_error(launch):
    payload = slate(17, settled=True)
    payload["odds"][1]["yes_ask"] = 0.75
    app = launch(payload)
    assert "published rows disagree" in app.error[0].value


def test_read_failure_displays_retryable_error(monkeypatch):
    def unavailable():
        raise TimeoutExpired("psql", 18)

    monkeypatch.setattr(data, "read_dashboard", unavailable)
    app = streamlit_test.AppTest.from_file(str(APP)).run()
    assert not app.exception
    assert "could not load its data" in app.error[0].value


def test_preliminary_uses_separate_cards_and_switches_model(launch, monkeypatch):
    monkeypatch.setattr(data, "now_utc", lambda: datetime(2026, 12, 24, 3, tzinfo=UTC))
    row = quote(16, settled=False) | {
        "game_id": "2026_16_CLE_BAL",
        "home_team": "BAL",
        "away_team": "CLE",
        "model_b_version": "B-test",
        "challenger_version": "dynamic-season-reset-test",
        "model_b_probability": 0.70,
        "challenger_probability": 0.55,
        "model_b_change": 0.01,
        "challenger_change": -0.015,
        "market_observed_at": None,
        "market_probability": None,
        "yes_bid": None,
        "yes_ask": None,
        "history_week": 15,
        "factors": {"home_point_margin": 8.5},
    }
    app = launch({"odds": [], "paper": [], "preliminary": [row]})
    assert app.selectbox[0].value == data.WEEK16
    markup = matchup_markup(app)
    for text in (
        "Baltimore Ravens",
        "Cleveland Browns",
        "500/bal.png",
        "Preliminary",
        "<details ",
        "20.0 pp from 50%",
        "Through Week 15",
        "<dt>Kalshi midpoint</dt><dd>—",
        "<dt>Model B change</dt><dd>+1.00 pp",
        "<dt>Season-reset challenger change</dt><dd>-1.50 pp",
        "Verified model inputs",
    ):
        assert text in markup
    app.button_group[0].set_value("shadow").run()
    assert not app.exception
    assert "5.0 pp from 50%" in matchup_markup(app)
    assert "width:45.00000000%" in matchup_markup(app)
    assert not app.get("plotly_chart")
    assert any("no official forecasts" in item.value for item in app.info)

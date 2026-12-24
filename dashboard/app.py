"""Local Streamlit application for published prospective NFL odds and paper results."""

import subprocess
from datetime import UTC, datetime
from itertools import accumulate
from zoneinfo import ZoneInfo

import plotly.graph_objects as go
import streamlit as st
from dashboard.data import (
    CUTOFF,
    LABELS,
    PREFIX,
    WEEK17,
    preview_fixtures,
    read_dashboard,
    slate_games,
    versions_for,
)
from dashboard.market_performance import render_market_performance

from nfl_prediction_engine.market_evaluation import evaluate_market, summarize_paper

ET = ZoneInfo("America/New_York")
PERCENT = st.column_config.NumberColumn(format="percent")
CENTS = st.column_config.NumberColumn(format="%.1f¢")
DOLLARS = st.column_config.NumberColumn(format="dollar")


def eastern(stamp):
    return datetime.fromisoformat(stamp).astimezone(ET).strftime("%a, %b %d %I:%M %p ET")


def cents(value):
    return None if value is None else 100 * value


def choose_models(odds):
    versions = {}
    for arm in PREFIX:
        options = versions_for(odds, arm)
        if len(options) > 1:
            versions[arm] = st.selectbox(
                f"{LABELS[arm]} version",
                options,
                format_func=lambda version: version.rsplit("-", 1)[-1][:12],
            )
        elif options:
            versions[arm] = options[0]
    return versions


def show_odds(games):
    st.dataframe(
        [
            {
                "Matchup": f"{game['away_team']} at {game['home_team']}",
                "Kickoff": eastern(game["kickoff_at"]),
                "Model B": game["probabilities"].get("independent"),
                "2026-only challenger": game["probabilities"].get("shadow"),
                "Kalshi midpoint": game.get("market_probability"),
                "YES bid": cents(game.get("yes_bid")),
                "YES ask": cents(game.get("yes_ask")),
                "Final (away–home)": (
                    f"{game['away_score']}–{game['home_score']}"
                    if game.get("home_score") is not None
                    else None
                ),
            }
            for game in games
        ],
        hide_index=True,
        column_config={
            "Model B": PERCENT,
            "2026-only challenger": PERCENT,
            "Kalshi midpoint": PERCENT,
            "YES bid": CENTS,
            "YES ask": CENTS,
        },
    )
    st.caption(
        "Probabilities are for a home win. Kalshi midpoint is the average of the YES bid and ask."
    )


def show_paper(paper, all_paper, versions):
    if not paper:
        st.info("Paper decisions will appear after the slate is published.")
        return
    strategies = sorted({row["strategy_version"] for row in paper})
    strategy = (
        st.selectbox("Paper strategy", strategies) if len(strategies) > 1 else strategies[0]
    )
    trend = go.Figure()
    for arm, version in versions.items():
        decisions = [
            row
            for row in paper
            if row["model_version"] == version and row["strategy_version"] == strategy
        ]
        if not decisions:
            continue
        stats = summarize_paper(decisions)
        settled_history = summarize_paper(
            [
                row
                for row in all_paper
                if row["model_version"] == version and row["strategy_version"] == strategy
            ]
        )["weekly_net_pnl"]
        if settled_history:
            trend.add_scatter(
                x=[f"{row['season']} W{row['week']:02}" for row in settled_history],
                y=list(accumulate(float(row["net_pnl"]) for row in settled_history)),
                mode="lines+markers",
                name=LABELS[arm],
            )
        st.subheader(LABELS[arm])
        columns = st.columns(3)
        columns[0].metric("Selections", stats["selections"])
        columns[1].metric("Settled", stats["settled"])
        value = f"${stats['net_pnl']:,.2f}" if stats["settled"] else "—"
        columns[2].metric("Net P&L after fees", value)
        st.dataframe(
            [
                {
                    "Matchup": f"{row['away_team']} at {row['home_team']}",
                    "Decision": {"yes": "Home YES", "no": "Home NO", "skip": "Skip"}[
                        row["side"]
                    ],
                    "Entry price": row["price"],
                    "Fee": row["fee"],
                    "Payout": row["payout"],
                    "Net P&L": row["net_pnl"],
                    "Status": (
                        "Skipped"
                        if row["side"] == "skip"
                        else "Settled"
                        if row["net_pnl"] is not None
                        else "Pending"
                    ),
                }
                for row in decisions
            ],
            hide_index=True,
            column_config=dict.fromkeys(("Entry price", "Fee", "Payout", "Net P&L"), DOLLARS),
        )
    if trend.data:
        trend.update_layout(xaxis_title="NFL week", yaxis_title="Cumulative paper P&L ($)")
        st.plotly_chart(trend)
    st.caption(
        "One hypothetical contract per qualifying game. P&L uses the recorded exchange payout."
    )


@st.fragment(run_every="60s")
def render_dashboard():
    st.button("Refresh")
    try:
        payload = read_dashboard()
        preview = preview_fixtures()
    except (OSError, ValueError, subprocess.SubprocessError):
        st.error("The read-only dashboard could not load its data. Try Refresh.")
        return
    weeks = sorted(
        {(row["season"], row["week"]) for row in payload["odds"]} | {WEEK17}, reverse=True
    )
    week = st.selectbox("Slate", weeks, format_func=lambda key: f"{key[0]} · Week {key[1]}")
    odds = [row for row in payload["odds"] if (row["season"], row["week"]) == week]
    paper = [row for row in payload["paper"] if (row["season"], row["week"]) == week]
    versions = choose_models(odds)
    try:
        games = slate_games(preview if week == WEEK17 else [], odds, versions)
        cutoffs = {datetime.fromisoformat(game["cutoff_at"]) for game in games}
        if len(cutoffs) > 1:
            raise ValueError("The weekly cutoff is inconsistent.")
        evaluation = (
            evaluate_market(payload["odds"], study="prospective", versions=versions)
            if ("independent" in versions and "shadow" in versions)
            else None
        )
    except (KeyError, ValueError):
        st.error("The published rows disagree on the slate, market snapshot, or results.")
        return
    cutoff = next(iter(cutoffs), datetime.fromisoformat(CUTOFF))
    st.caption(f"Forecast cutoff · {eastern(cutoff.isoformat())} · {cutoff:%Y-%m-%d %H:%M} UTC")
    if not odds:
        st.info(
            "Awaiting the Week 17 cutoff capture."
            if datetime.now(UTC) < cutoff
            else "A verified cutoff capture has not been published."
        )
    else:
        paired = sum({"independent", "shadow"} <= row["probabilities"].keys() for row in games)
        st.caption(
            f"{paired} of {len(games)} games with both model forecasts and a Kalshi quote"
        )
    odds_tab, paper_tab, performance_tab = st.tabs(
        ["Odds", "Paper results", "Market performance"]
    )
    with odds_tab:
        if games:
            show_odds(games)
        if versions:
            with st.expander("Model versions and quote timestamps"):
                for arm, version in versions.items():
                    st.text(f"{LABELS[arm]} · {version}")
                st.dataframe(
                    [
                        {
                            "Matchup": f"{r['away_team']} at {r['home_team']}",
                            "Forecast": LABELS[arm],
                            "Generated at": r["generated_at"],
                            "Kalshi quote at": r["observed_at"],
                        }
                        for arm, version in versions.items()
                        for r in odds
                        if r["model_version"] == version
                    ],
                    hide_index=True,
                )
    with paper_tab:
        show_paper(paper, payload["paper"], versions)
    with performance_tab:
        if evaluation is None:
            st.info("Both models and the matching Kalshi quotes are required for comparison.")
        else:
            render_market_performance(st, go, evaluation, labels=LABELS)


st.set_page_config(page_title="NFL odds dashboard", layout="wide")
st.title("NFL odds dashboard")
render_dashboard()

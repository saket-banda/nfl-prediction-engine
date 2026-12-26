"""Local Streamlit application for published prospective NFL odds and paper results."""

import subprocess
from datetime import datetime
from itertools import accumulate
from zoneinfo import ZoneInfo

import plotly.graph_objects as go
import streamlit as st
from dashboard.data import (
    CUTOFF,
    LABELS,
    PREFIX,
    WEEK17,
    now_utc,
    preview_fixtures,
    read_dashboard,
    slate_games,
    versions_for,
)
from dashboard.market_performance import render_market_performance
from dashboard.team_context import team_context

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


def probability_gap(game, arm):
    model = game["probabilities"].get(arm)
    market = game.get("market_probability")
    return None if model is None or market is None else round(100 * (model - market), 1)


def show_odds(games):
    st.dataframe(
        [
            {
                "Matchup": f"{game['away_team']} at {game['home_team']}",
                "Kickoff": eastern(game["kickoff_at"]),
                "Model B": game["probabilities"].get("independent"),
                "Season-reset challenger": game["probabilities"].get("shadow"),
                "Kalshi midpoint": game.get("market_probability"),
                "Model B − Kalshi (pp)": probability_gap(game, "independent"),
                "Challenger − Kalshi (pp)": probability_gap(game, "shadow"),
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
            "Season-reset challenger": PERCENT,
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
        columns = st.columns(4)
        columns[0].metric("Selections", stats["selections"])
        columns[1].metric("Settled", stats["settled"])
        value = f"${stats['net_pnl']:,.2f}" if stats["settled"] else "—"
        columns[2].metric("Net P&L after fees", value)
        roc = stats["return_on_cost"]
        columns[3].metric("Return on settled cost", f"{roc:.1%}" if roc is not None else "—")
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
    preview = []
    if week == WEEK17:
        try:
            preview = preview_fixtures()
        except (OSError, ValueError, KeyError):
            st.warning("The Week 17 fixture preview could not be verified.")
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
            if now_utc() < cutoff
            else "A verified cutoff capture has not been published."
        )
    else:
        paired = sum({"independent", "shadow"} <= row["probabilities"].keys() for row in games)
        st.caption(
            f"{paired} of {len(games)} games with both model forecasts and a Kalshi quote"
        )
    odds_tab, paper_tab, performance_tab, teams_tab, research_tab = st.tabs(
        ["Odds", "Paper results", "Market performance", "Team context", "Research"]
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

    with teams_tab:
        show_team_context(team_context(payload["odds"], *week, cutoff.isoformat()), games)
    with research_tab:
        show_research()


def show_team_context(rows, games):
    st.caption(
        "Published finals from earlier weeks of this season, recorded before the selected "
        "cutoff. Recent point margin uses up to eight visible games. Coverage can be partial."
    )
    if not rows:
        st.info("No earlier published finals were available at this cutoff.")
        return
    by_team = {row["Team"]: row for row in rows}
    st.subheader("Matchup form")
    st.dataframe(
        [
            {"Matchup": f"{game['away_team']} at {game['home_team']}"}
            | {
                f"{name} recent point margin": by_team.get(game[f"{side}_team"], {}).get(
                    "Recent point margin per game"
                )
                for side, name in (("away", "Away"), ("home", "Home"))
            }
            for game in games
        ],
        hide_index=True,
    )
    st.subheader("Team ranking by recent point margin")
    st.dataframe(rows, hide_index=True)


def show_research():
    st.subheader("A06 development results")
    st.caption(
        "Revised-data comparison on 1,839 forecasts from 2017–2023. Accuracy uses 1,832 "
        "decided games. Prospective market performance appears on its own tab."
    )
    st.dataframe(
        [
            {"Forecast": name, "Log loss": loss, "Brier score": brier, "Accuracy": accuracy}
            for name, loss, brier, accuracy in (
                ("Training home-win rate", 0.690190, 0.248518, 0.5453),
                ("Model B", 0.646564, 0.227360, 0.6234),
                ("Dynamic scoring screen", 0.640074, 0.224175, 0.6408),
            )
        ],
        column_config={"Accuracy": PERCENT},
        hide_index=True,
    )
    st.caption(
        "The 2022–2023 subset favored Model B. The live challenger is a separately "
        "versioned season-reset fit."
    )
    st.markdown(
        "[Reproducibility report](https://github.com/saket-banda/nfl-prediction-engine/"
        "blob/codex/phase-2h-pipeline-review/docs/REPRODUCIBILITY_REPORT.md)"
    )


st.set_page_config(page_title="NFL odds dashboard", layout="wide")
st.title("NFL odds dashboard")
render_dashboard()

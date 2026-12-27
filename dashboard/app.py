"""Local Streamlit application for published prospective NFL odds and paper results."""

import subprocess
from datetime import datetime
from itertools import accumulate

import plotly.graph_objects as go
import streamlit as st
from dashboard.data import (
    CUTOFF,
    LABELS,
    PREFIX,
    WEEK16,
    WEEK17,
    now_utc,
    preliminary_games,
    preview_fixtures,
    read_dashboard,
    slate_games,
    versions_for,
)
from dashboard.market_performance import render_market_performance
from dashboard.matchups import eastern, render_matchups
from dashboard.team_context import team_context

from nfl_prediction_engine.market_evaluation import evaluate_market, summarize_paper

PERCENT = st.column_config.NumberColumn(format="percent")
DOLLARS = st.column_config.NumberColumn(format="dollar")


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
    preliminary = payload.get("preliminary", ())
    weeks = sorted(
        {(row["season"], row["week"]) for row in [*payload["odds"], *preliminary]} | {WEEK17},
        reverse=True,
    )
    clock = now_utc()
    week16_active = any(
        (row["season"], row["week"]) == WEEK16
        and datetime.fromisoformat(row["kickoff_at"]) > clock
        for row in preliminary
    )
    if week16_active:
        weeks.remove(WEEK16)
        weeks.insert(0, WEEK16)
    week = st.selectbox("Slate", weeks, format_func=lambda key: f"{key[0]} · Week {key[1]}")
    odds = [row for row in payload["odds"] if (row["season"], row["week"]) == week]
    paper = [row for row in payload["paper"] if (row["season"], row["week"]) == week]
    preliminary = [row for row in preliminary if (row["season"], row["week"]) == week]
    versions = choose_models(odds or payload["odds"])
    preview = []
    if week == WEEK17:
        try:
            preview = preview_fixtures()
        except (OSError, ValueError, KeyError):
            st.warning("The Week 17 fixture preview could not be verified.")
    try:
        games = slate_games(preview, odds, versions)
        live_games = preliminary_games(preliminary)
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
    cutoff = next(iter(cutoffs), datetime.fromisoformat(CUTOFF) if week == WEEK17 else None)
    if cutoff is not None:
        st.caption(
            f"Official cutoff · {eastern(cutoff.isoformat())} · {cutoff:%Y-%m-%d %H:%M} UTC"
        )
    odds_tab, paper_tab, performance_tab, teams_tab, research_tab = st.tabs(
        ["Matchups", "Paper results", "Market performance", "Team context", "Research"]
    )
    team_rows = (
        team_context(payload["odds"], *week, cutoff.isoformat()) if cutoff is not None else []
    )
    with odds_tab:
        arm = st.segmented_control(
            "Model",
            list(PREFIX),
            default="independent",
            format_func=LABELS.__getitem__,
            selection_mode="single",
            required=True,
        )
        st.caption(
            "Confidence is the selected model’s distance from 50% in percentage points. "
            "Statistical uncertainty is unavailable. Kalshi is shown as a home YES midpoint."
        )
        forecast_types = (
            ["Preliminary", "Official"]
            if live_games and not odds
            else ["Official", "Preliminary"]
        )
        sections = dict(zip(forecast_types, st.tabs(forecast_types), strict=True))
        with sections["Official"]:
            if odds:
                paired = sum(
                    {"independent", "shadow"} <= row["probabilities"].keys() for row in games
                )
                st.caption(
                    f"{paired} of {len(games)} games with both model forecasts and a Kalshi quote"
                )
            elif week == WEEK17:
                st.info(
                    "Awaiting the Week 17 cutoff capture."
                    if clock < cutoff
                    else "A verified cutoff capture has not been published."
                )
            else:
                st.info("There are no official forecasts for this slate.")
            if games:
                render_matchups(st, games, arm, {row["Team"]: row for row in team_rows}, clock)
        with sections["Preliminary"]:
            st.caption(
                "Pregame updates are excluded from official performance and paper results. "
                "The latest verified forecast stays visible after kickoff."
            )
            if live_games:
                render_matchups(st, live_games, arm, {}, clock)
            else:
                st.info("There are no verified preliminary forecasts for this slate.")
    with paper_tab:
        show_paper(paper, payload["paper"], versions)
    with performance_tab:
        if evaluation is None:
            st.info("Both models and the matching Kalshi quotes are required for comparison.")
        else:
            render_market_performance(st, go, evaluation, labels=LABELS)

    with teams_tab:
        show_team_context(team_rows, games or live_games)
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


st.set_page_config(page_title="NFL Matchups", page_icon="🏈", layout="wide")
st.title("NFL Matchups")
render_dashboard()

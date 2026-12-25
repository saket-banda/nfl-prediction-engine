"""Read-only section for a Streamlit dashboard with prepared market reports."""

from itertools import accumulate

ARM_LABELS = {"independent": "Independent model", "kalshi": "Kalshi", "combined": "Combined"}
METRIC_LABELS = {"log_loss": "Log loss", "brier": "Brier score", "winner_accuracy": "Accuracy"}


def performance_points(weekly, metric, *, cumulative):
    """Build chart points from weekly scores on the common decided cohort."""
    total_games = 0
    total_score = 0.0
    for row in weekly:
        games = row["games"]
        score = row[metric]
        total_games += games
        total_score += games * score
        yield (
            f"{row['season']} W{row['week']:02}",
            total_score / total_games if cumulative else score,
            total_games if cumulative else games,
        )


def render_market_performance(st, go, evaluation, paper=None, *, labels=None):
    """Render one selected historical or prospective cohort from the read views."""
    labels = ARM_LABELS | (labels or {})
    st.header("Market performance")
    matched = evaluation["matched_decided_games"]
    candidates = evaluation["candidate_games"]
    st.caption(f"{evaluation['study'].title()} · {matched:,} matched decided games")
    st.caption(f"{candidates:,} candidate games with a paired-view record")
    if not matched:
        st.info("The selected cohort has no matched, decided games.")
    else:
        st.dataframe(
            [
                {
                    "Forecast": labels[arm],
                    "Log loss": scores["log_loss"],
                    "Brier score": scores["brier"],
                    "Accuracy": scores["winner_accuracy"],
                }
                for arm, scores in evaluation["metrics"].items()
            ],
            hide_index=True,
        )
        metric = st.selectbox(
            "Performance metric",
            list(METRIC_LABELS),
            format_func=METRIC_LABELS.__getitem__,
        )
        view = st.radio("Trend", ["By week", "Cumulative"], horizontal=True)
        cumulative = view == "Cumulative"
        performance = go.Figure()
        calibration = go.Figure()
        calibration.add_scatter(
            x=[0, 1],
            y=[0, 1],
            mode="lines",
            name="Perfect calibration",
            line={"dash": "dot", "color": "gray"},
        )
        for arm, scores in evaluation["metrics"].items():
            weekly = [row for row in evaluation["history"] if row["arm"] == arm]
            weeks, values, counts = zip(
                *performance_points(weekly, metric, cumulative=cumulative), strict=True
            )
            performance.add_scatter(
                x=weeks,
                y=values,
                customdata=counts,
                hovertemplate="%{x}<br>%{y:.4f}<br>%{customdata} matched games",
                mode="lines+markers",
                name=labels[arm],
            )
            bins = [band for band in scores["calibration"] if band["count"]]
            calibration.add_scatter(
                x=[band["mean_probability"] for band in bins],
                y=[band["observed_rate"] for band in bins],
                text=[f"{band['count']} games" for band in bins],
                mode="lines+markers",
                name=labels[arm],
            )
        metric_label = METRIC_LABELS[metric]
        performance.update_layout(
            xaxis_title="NFL week",
            yaxis_title=f"Cumulative {metric_label.lower()}" if cumulative else metric_label,
        )
        calibration.update_layout(
            xaxis_title="Mean predicted home-win probability",
            yaxis_title="Observed home-win rate",
        )
        st.plotly_chart(performance)
        st.plotly_chart(calibration)
        st.dataframe(
            [
                {
                    "Comparison": " − ".join(labels[arm] for arm in contrast.split("_minus_")),
                    "Metric": METRIC_LABELS[metric_key],
                    "Mean difference": result["mean_difference"],
                    "95% interval": result["interval_95"],
                }
                for contrast, metrics in evaluation["paired"].items()
                for metric_key, result in metrics.items()
            ],
            hide_index=True,
        )
    if paper is not None and evaluation["study"] == "prospective":
        st.subheader("Hypothetical paper results")
        st.caption(f"{paper['settled']:,} settled of {paper['selections']:,} selections")
        st.metric("Net P&L after fees", f"${paper['net_pnl']:,.2f}")
        if paper["return_on_cost"] is not None:
            st.metric("Return on entry cost", f"{paper['return_on_cost']:.1%}")
            weekly = paper["weekly_net_pnl"]
            pnl = go.Figure()
            pnl.add_scatter(
                x=[f"{row['season']} W{row['week']:02}" for row in weekly],
                y=list(accumulate(float(row["net_pnl"]) for row in weekly)),
                mode="lines+markers",
                name="Paper P&L",
            )
            pnl.update_layout(xaxis_title="NFL week", yaxis_title="Cumulative net P&L ($)")
            st.plotly_chart(pnl)

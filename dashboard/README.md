# Streamlit dashboard

Phase 1 reserves this directory for a future read-only Streamlit application.
Use Supabase views for weekly win probabilities, predicted winners, matchup
factors and team rankings. Show the cutoff, generation time and model version.
Plotly charts should compare accuracy, calibration and trends over time.

Separate live forecasts from replays. Show up to three qualifying paper
selections per week in a separate view with original prices and settlement
status. Allow weeks with no selections. Exclude pending outcomes from settled
counts and check totals against the source views.

Keep privileged credentials out of the dashboard. Publishing and settlement
belong to separate jobs described in the [architecture](../docs/ARCHITECTURE.md).

## Market performance section

Use the `nfl_market.paired_games` and `nfl_market.paper_results` read views.
Filter by study and explicit model version before comparing. The [rendering section](market_performance.py)
shows matched cohort size, historical log loss and Brier score, calibration
curves, winner accuracy, paired intervals and prospective cumulative paper
P&L net of fees. Use `nfl_market.market_coverage` for the denominator of
weekly quote coverage when connecting the dashboard. Mark unresolved games and fees as pending.
Allow a separate combined-model comparison when that model has forecasts.
The [market protocol](../docs/MARKET_BENCHMARK.md) defines the cohorts.

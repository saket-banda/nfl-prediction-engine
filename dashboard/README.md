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

# Streamlit dashboard

Planned read-only interface to Supabase views. No application is deployed.
Display game, forecast cutoff, generation time, model version, probability,
hypothetical decision and settlement status. Separate replay from live history.
Show missing and pending outcomes explicitly and exclude unsettled decisions
from settled counts. Verify displayed totals against the source views.

Keep privileged credentials out of the dashboard. Publishing and settlement
belong to separate jobs described in the [architecture](../docs/ARCHITECTURE.md).

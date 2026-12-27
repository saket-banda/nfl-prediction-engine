# NFL market benchmarking

The migration creates a private PostgreSQL schema for schedule keys, approved
Kalshi contract matches, immutable forecasts and quotes, outcome revisions,
exchange settlements and one-contract paper decisions. The deployment target
needs the Supabase database roles. The migration can also be tested in a fresh
temporary PostgreSQL database with those roles using
[the SQL checks](tests/market_benchmark.sql).

Use a server-side writer for the schema. Keep the raw JSON evidence under
local ignored storage or private object storage, keyed by the recorded
digest. Use an insert transaction for related records. For retries, compare
the stored payload by primary key and accept identical rows only. Publish
corrections as new result or settlement revisions. Export reports with the
input revision keys if a scorecard must stay reproducible across corrections.

A prospective forecast and quote must both be available by the same weekly
cutoff. The archived one-minute quote is a historical probability proxy.
Keep historical and prospective cohorts separate. The SQL views expose
matched rows and after-fee paper P&L with version and revision provenance.
The local dashboard uses a separate TLS login granted only the
prospective odds and paper views in
[migration `20261224061847`](migrations/20261224061847_readonly_market_dashboard.sql).
It cannot alter market evidence or view raw tables. See the
[dashboard guide](../dashboard/README.md).

[Migration `20261224052952`](migrations/20261224052952_market_benchmark.sql)
is deployed to the existing `nfl-prediction-engine` Supabase project.
Hosted synthetic pairing, timings and paper settlement tests passed in a
rolled-back transaction. Production capture is pending a verified
prospective slate. See the
[market protocol and coverage probe](../docs/MARKET_BENCHMARK.md).

Migration [`20261227075047`](migrations/20261227075047_preliminary_forecast_publication.sql)
adds the separate preliminary ledger and finals table. The scoped preliminary
publisher has select and insert rights on those tables only. The dashboard
reader can select the latest-revision projection. Preliminary rows carry
actual pregame publication times and have no relationship to the official
evaluation views. Anonymous and authenticated client roles have no schema
access.

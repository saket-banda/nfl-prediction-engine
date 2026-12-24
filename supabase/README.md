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
Give the eventual dashboard its own read-only view access.

The migration and access checks were exercised on local PostgreSQL.
A hosted Supabase project connection and production capture are pending.
See the [market protocol and coverage probe](../docs/MARKET_BENCHMARK.md).

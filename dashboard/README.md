# NFL odds dashboard

Open [the local dashboard](http://127.0.0.1:8501) on the workspace Mac.
The login service `com.nfl-prediction.dashboard` serves the dashboard on
loopback. It refreshes the two Supabase views every minute while open,
with a manual refresh available.

- **Odds** shows Model B, the 2026-only challenger, and Kalshi midpoint,
  YES bid and ask for the same game and weekly cutoff. The model values
  estimate a home win. See the timestamp details for exact model
  versions, forecast generation and market observation.
- **Paper results** shows each strategy decision, entry price, fee,
  exchange payout and net profit or loss for each model separately.
  Pending settlements are excluded from settled P&L.
- **Market performance** compares both models and Kalshi on the same
  decided games using the selected model versions. Choose **By week** or
  **Cumulative** for log loss, Brier score or accuracy. Cumulative scores
  give each game equal weight, and the chart shows the number of matched
  games behind each point. Calibration and paired comparisons appear
  below the trend.

Before the first capture, the app can show the Week 17 schedule from the
locally pinned preflight. The odds fields populate after the verified
batch reaches Supabase. The standard browser app has no write paths.

## Run locally

From the repository root, use the dashboard's dedicated environment.

```sh
python3 -m venv dashboard/.venv
dashboard/.venv/bin/python -m pip install -e '.[audit,dashboard]'
dashboard/.venv/bin/python -m streamlit run dashboard/app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

The server uses the `nfl-dashboard` PostgreSQL service in the ignored
`.supabase/dashboard/pg_service.conf`. The dedicated login defaults to
read-only transactions and can select only
`nfl_market.dashboard_odds` and `nfl_market.dashboard_paper` within the
market schema. Those views serve prospective 2026 and later records
for the two independent model families. There is no access to raw
forecast or settlement tables through this login.

The first setup was verified over hostname-validated TLS and the
dashboard login never uses the Week 17 writer credential. Server logs
are under ignored `artifacts/dashboard/`.

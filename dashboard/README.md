# NFL odds dashboard

Open [the local dashboard](http://127.0.0.1:8501) on the workspace Mac.
The launch agent serves the app on loopback. While open, the app refreshes
the prospective Supabase views every minute.

- **Matchups** shows team logos, team-colored probability bars and
  kickoff times in Eastern Time. Pick Model B or the season-reset
  challenger. Click a card to see both estimates, the Kalshi midpoint
  and YES bid and ask, model-minus-market gaps, final score, available
  team statistics and timestamps. The confidence line is the selected
  probability's distance from 50%, in percentage points.
- **Preliminary** cards archive pregame updates separately. They show
  changes since the previous forecast, latest verified history, play
  and quote receipts, and a stale-quote label after 45 minutes. An
  unavailable quote leaves market fields blank. **Official** cards show
  the immutable weekly cutoff predictions and quotes used for evaluation.
- **Paper results** shows selections and skips, entry prices, fees,
  exchange payouts, net P&L, and return on settled cost for each model.
  Pending positions are excluded from settled P&L and return.
- **Market performance** compares both frozen versions and Kalshi on
  the same decided games. Weekly and cumulative charts show log loss,
  Brier score, or accuracy and the number of matched games. Each game
  receives equal weight in the cumulative view.
- **Team context** ranks teams by average point margin in up to eight
  earlier published games and shows that margin next to each matchup.
  It uses only same-season finals available in the views before the
  selected cutoff. Coverage is typically empty for the first pilot and
  can be partial afterward. A later final revision can supersede the
  earlier visible result. The table does not expose the actual frozen
  feature vectors or account for games outside the published cohort.
- **Research** shows a summary of verified A06 development scores.
  The historical dynamic screen and the prospective season-reset fit
  have separate evidence records.

The Week 17 preview comes from the digest-pinned local schedule proof.
Off-device deployments can omit the optional file and display the pending
status until the first publication. If the deployment has authorized access
to that proof, set `NFL_DASHBOARD_PREVIEW_FILE` to its original digest-named
file. The pinned Week 17 official workflow populates the existing
official read views. The separate
[preliminary job](../ops/README.md#preliminary-refresh-on-the-mac)
populates its own view.

## Run and test locally

From the repo root, install Python 3.14.6 and a PostgreSQL client (`psql`).

```sh
python3.14 -m venv dashboard/.venv
dashboard/.venv/bin/python -m pip install -e '.[dev,audit,dashboard]'
make dashboard-check
dashboard/.venv/bin/python -m streamlit run dashboard/app.py \
  --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

The service defaults to `.supabase/dashboard/pg_service.conf`. Set
`NFL_DASHBOARD_SERVICE_FILE` for another location. Store database credentials
and the Supabase root CA outside Git. Use the existing session pooler and a
service section such as this, with values from the scoped reader setup.

```ini
[nfl-dashboard]
host=<session-pooler-host>
port=5432
dbname=postgres
user=nfl_dashboard_reader.<project-ref>
sslmode=verify-full
sslrootcert=/path/to/ca.crt
passfile=/path/to/pgpass
connect_timeout=10
```

Keep the passfile mode at `0600` and mount it readable by the dashboard
process. The reader can select `nfl_market.dashboard_odds`,
`nfl_market.dashboard_paper` and `nfl_market.dashboard_preliminary`.
The application uses read-only transactions
and checks the actual database role. Browser clients receive the displayed
rows, never the PostgreSQL credentials.

The two-way bar uses the displayed home probability and its complement.
Team names, colors and logo URLs come from the
[ESPN team directory](https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams).

`make dashboard-check` exercises the Streamlit operational states, the
reader projection, and the Kalshi math. With a local PostgreSQL server
installation, also run the isolated database round trip. It creates a
temporary socket-only cluster, applies the migrations there, and stops
the cluster after the checks. It needs no hosted credentials.

```sh
NFL_TEST_POSTGRES_BIN="$(pg_config --bindir)" \
  dashboard/.venv/bin/python -m pytest -q tests/test_dashboard_postgres.py
```

## Deployment options

| Option | Fit | Operational trade-off |
| --- | --- | --- |
| Existing Mac | Private, no added hosting charge. Verified reader setup and loopback service | Viewer access depends on the Mac being available |
| Render Docker web service | The checked-in Dockerfile packages the exact app and `psql`. A free service is suitable for a demo | Free services sleep when idle. Remote access and any paid instance require the owner's approval |
| Streamlit Community Cloud | Free demo candidate if the project can use its sharing settings | Needs a Community Cloud dependency manifest with `postgresql-client` and a way to materialize the protected libpq files. Hosted compatibility remains to be verified |

For the Docker target, build from the repository root and test the
container before provisioning a host.

```sh
docker build -f dashboard/Dockerfile -t nfl-dashboard .
docker run --rm -p 127.0.0.1:8501:8501 \
  --mount type=bind,source=/absolute/path/to/reader-config,target=/run/nfl-db,readonly \
  -e NFL_DASHBOARD_SERVICE_FILE=/run/nfl-db/pg_service.conf nfl-dashboard
```

For Render, use the repository root as the build context and
`dashboard/Dockerfile` as the Dockerfile path. Set
`NFL_DASHBOARD_SERVICE_FILE` to the provisioned service file. Store the
reader passfile and CA in the deployment's server-side secret storage.
If the provider mounts a passfile with unsuitable permissions, copy it at
startup into a process-private directory with mode `0600` and point the
service at that copy. Set HTTP health checks to `/_stcore/health`. This
endpoint checks the app process. Confirm the Supabase read path by loading
the dashboard and viewing Odds and Paper results. Confirm the intended
viewer access before sharing the URL. Roll back by redeploying the last
verified dashboard commit.

[Render free services](https://render.com/docs/free) ·
[Render Docker](https://render.com/docs/docker) ·
[Community Cloud dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) ·
[Supabase database connections](https://supabase.com/docs/guides/database/connecting-to-postgres)

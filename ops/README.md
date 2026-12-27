# Recurring weekly paper forecasts

The [GitHub Actions candidate](weekly-paper.yml) is staged outside the
workflow directory. It has no active schedule. The existing Week 17 pilot
remains the only production publisher until the Phase 7 closeout.

## Release prerequisites

1. Record the verified Week 17 capture and settlement, then verify the
   pushed closeout. Keep the new schedule disabled if the pilot closes
   with a gap until the owner accepts a revised plan.
2. Confirm the next eligible full regular-season slate. The frozen models
   need at least eight completed same-season games for every participating
   team. Byes can delay coverage past Week 9. This candidate consequently
   cannot cover the early season or postseason. A separately approved
   early-season evidence and inference policy is needed for full-season
   service.
3. Review the exact official fixture revision and Kalshi winner mappings
   for each week. Preserve the official revision proof and prepare the
   digest-pinned plan below. Include overlapping slates when the older
   slate may still need settlement.
4. Review the [candidate SQL](../supabase/drafts/weekly_publication.sql)
   in the existing project. Promote it as a versioned migration after
   closeout. It creates a separate, append-only archive and least-privilege
   publisher role. Verify grants and storage capacity in Supabase before
   making the new role a login. Check archive usage during the season.
   Season-to-date play files accumulate as successive revisions.
5. Run the synthetic Postgres checks and a separate hosted rehearsal using
   the new scoped role. The `rehearse` dispatch checks TLS, both frozen
   model fingerprints, and the archive grant, rolling the test write back.
   Check source timing and the dashboard reader on the next eligible slate.
   Approve any cost or expanded source scope before changing infrastructure.

## Reviewed slate inputs

Each plan JSON has integer `season` and `week`, ISO `cutoff_at`,
`schedule_sha256` for the pinned schedule bytes, and a `matches` array.
Each matchup contains `game_id` (`YYYY_WW_AWAY_HOME`), `home_team`,
`away_team`, `kickoff_at`, `event_ticker`, `market_ticker`, `home_label`,
`rules_primary` and `rules_secondary`. Review the exact strike rules and
both kickoff sources. The runner independently checks matchup coverage
against the season/week scoreboard and rechecks the corresponding Kalshi
milestones. On a schedule change, review a replacement plan before any
capture. A published slate remains bound to its original plan digest.

Set these repository variables and encrypted Actions secrets in the
existing GitHub repository after closeout. Keep secret files out of Git.

| Name | Type | Contents |
| --- | --- | --- |
| `NFL_WEEKLY_ENABLED` | Variable | Leave unset until ready. Set to `true` to run |
| `NFL_WEEKLY_DB_HOST` | Variable | Existing Supabase session pooler hostname |
| `NFL_WEEKLY_DB_USER` | Variable | Dedicated `nfl_weekly_publisher.<project-ref>` pooler login |
| `NFL_WEEKLY_DB_PASSWORD` | Secret | Scoped role password, 32–80 URL-safe characters |
| `NFL_WEEKLY_CA` | Secret | Supabase CA certificate in PEM format |
| `NFL_WEEKLY_MODELS` | Secret | Base64 gzip of the two frozen JSON artifacts in order, Model B then challenger, separated by one NUL byte |
| `NFL_WEEKLY_PLANS` | Secret | JSON mapping each plan's SHA-256 to base64 of its exact reviewed bytes |

The runner checks both model hashes against the pilot seals, uses the same
paper-only strategy, and publishes to the existing market tables. The
release branch and Week 17 writer use distinct credentials. Protect changes
to the production workflow and rotate the weekly writer through the existing
secret workflow. Confirm the secret size limit before loading many slates.
Retain a pending week in the plan list until reconciliation is complete.

## Activate and operate

Copy the candidate into `.github/workflows/weekly-paper.yml` on the default
branch after local rehearsal. Enable the variable and dispatch `rehearse`
before introducing a plan with a due scheduled capture. Keep Week 17 receipts
and its closeout history intact. The candidate polls every 20 minutes,
starts capture 5–45 minutes before the verified deadline, and samples
quotes in the final minute. The two-hour recovery window only republishes
an already archived capture. Settlement polls begin five hours after the
last kickoff and end seven days later. A delayed or dropped Actions run can
miss the cutoff. A missed capture is recorded as a gap.

For manual recovery use the workflow dispatch with the reviewed
`YYYY-WW`. A `capture` dispatch obeys the same pre-cutoff window.
`publish` and `settle` require a timely archived capture. A settled slate must reconcile all scheduled games and actual
exchange payouts. Stop future work by clearing `NFL_WEEKLY_ENABLED`.
Keep the archive and database records for audit. Check Actions history
after every cutoff and settlement window and confirm the dashboard cohort
and paper results. Re-enable a public-repository schedule if GitHub pauses
it after inactivity.

[GitHub scheduling behavior](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) ·
[Supabase connection options](https://supabase.com/docs/guides/database/connecting-to-postgres)

## Preliminary refresh on the Mac

The standalone job uses the existing Mac and Supabase project. It runs
every 30 minutes while the Mac and login session are available. It
keeps its own plan, raw receipt and capture files under the ignored
`artifacts/prospective/preliminary/YYYY-wWW/` directory. Each enabled slate
directory contains one `plan-<sha256>.json` whose filename binds its exact
bytes. The plan specifies `season`, `week`, the reviewed official
`schedule_sha256`, and every `matches` row with `game_id`, `away_team`,
`home_team`, `kickoff_at` and an optional reviewed `market` object.
The market object uses the existing event and market tickers, home
label, and exact primary and secondary Kalshi rules. Keep the schedule
revision evidence and market reviews with the plan. The Week 17
preliminary plan was derived from the verified pilot proof.

In the ten days before the opener, a run checks the complete scoped
scoreboard and scores only scheduled games with at least eight
completed, reconciled same-season games per team. Once the preceding
week has finished, the corresponding play revision must reconcile
before it can be used. Pregame captures stop per game at kickoff.
The runner continues to poll for preliminary final score revisions
through seven days after the last kickoff. A missing book leaves the
model forecast available with blank market fields. Any unverified
history or changed schedule holds back the refresh. The last published
revision remains available and keeps its original timestamps.

Configure the dedicated TLS service `nfl-preliminary` in ignored
`.supabase/preliminary/pg_service.conf` with the
`nfl_preliminary_publisher` login and a mode-`0600` passfile. The current
login expires January 20, 2027 at 00:00 UTC. Run a source-only rehearsal,
then publish or install the agent from the project root.

```sh
.venv/bin/python -m nfl_prediction_engine.preliminary
.venv/bin/python -m nfl_prediction_engine.preliminary --publish
.venv/bin/python ops/preliminary_agent.py > /tmp/com.nfl-prediction.preliminary.plist
plutil -lint /tmp/com.nfl-prediction.preliminary.plist
install -m 644 /tmp/com.nfl-prediction.preliminary.plist \
  "$HOME/Library/LaunchAgents/com.nfl-prediction.preliminary.plist"
launchctl bootstrap "gui/$(id -u)" \
  "$HOME/Library/LaunchAgents/com.nfl-prediction.preliminary.plist"
```

The Mac agent logs aggregate counts and blocked reasons to
`artifacts/prospective/preliminary/refresh.log`. Review that log and the
dashboard receipt times when diagnosing a gap. To stop future polling,
run `launchctl bootout "gui/$(id -u)/com.nfl-prediction.preliminary"`.
New weekly slates require a reviewed plan and verified source coverage.
The official Week 17 cloud job uses its existing pinned revision,
credentials, and 24-hour cutoff.

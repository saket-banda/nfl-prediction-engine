# First prospective slate · readiness record

**2026-12-24 UTC.** The [official Week 16 schedule](https://media.nfl.com/news-and-releases/nfl-finalizes-network-assignments-for-week-16)
put its opener at 2026-12-25 01:15 UTC. Its 24-hour cutoff passed before the
request. The [official Week 17 schedule](https://media.nfl.com/news-and-releases/nfl-finalizes-week-17-schedule--broncos-patriots-to-sunday-night)
puts the opener at 2027-01-01 01:15 UTC. The next full-slate cutoff is
**2026-12-31 01:15 UTC** (December 30 at 8:15 p.m. Eastern).

## Verified evidence

- Downloaded the NFL's Week 17 schedule announcement before the cutoff.
  Matched the 16 listed games to Kalshi's 16 full-game home YES strikes and
  corresponding primary NFL Week 17 milestones. Jacksonville uses
  `JAX` in the NFL game key and `JAC` on this exchange listing. The
  Baltimore–Cincinnati strike occurrence time was three hours after the
  milestone's game start. The live reader now verifies kickoff using
  [Kalshi's milestones endpoint](https://docs.kalshi.com/api-reference/milestone/get-milestones)
  and preserves the market rules and game-start evidence.
- Preserved the exact
  [2026-only nflverse play release](https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_2026.parquet)
  received at 2026-12-24 05:34:59 UTC. It has regular-season game keys for
  Weeks 1–15. This establishes receipt and key coverage. Week 16 had yet
  to start, and final-state, terminal-event, score-source and feature
  checks remain outstanding. Production needs a fresh completion-verified
  capture that includes all required Week 16 games.
- Checked the local validation ledger. It contains no frozen prospective
  batches or captured play versions for this slate. The existing validation
  code admits the 2010–2023 development seasons only. Checked the hosted
  Supabase counts for games, forecasts, quotes and decisions. All were zero.

Exact receipts, checksums and mapping evidence stay in the ignored local
`artifacts/prospective/week-17-preflight/` directory. The earlier 15-match
attempt and subsequent Jacksonville resolution are preserved there.

## Approved Week 17 run

The owner approved a separately versioned, same-season challenger while
leaving 2024–2025 sealed. The A06 Model B artifact supplies fixed
coefficients. For the challenger, fit the original broad inputs plus two
opponent-adjusted expected scores on A06 games from 2011–2023 after Week 1.
Construct each rating from eligible games in its own season only. Fix the
120-day half-life and logistic `C = 0.01` based on the most frequently
selected primary A06 settings. Scope the live rating history to 2026.
Neither model updates its logistic coefficients from 2026 outcomes.

Use season- and week-scoped ESPN scoreboard receipts for independent
schedule, home/away, neutral-site and final-score evidence. Match each prior
game to the 2026-only nflverse file. Require one non-deleted terminal
`END GAME` record at the last play and the same score. The actual local
receipts must precede the cutoff. The freezer retains evidence by content
digest and preserves the frozen development parser and source locks.

For the cutoff job, score both frozen models on the same verified history,
recheck all 16 game-start milestones and winner rules, and sample the
Kalshi books in the last minute. Publish the sealed batch to Supabase in
one idempotent transaction. Both model IDs are independent of Kalshi.
The paper-only strategy applies the verified taker rate with conservative
cent rounding, then uses the recorded exchange payout. Only a fully
settled Week 17 slate publishes the settlement batch. Local credentials
are excluded from Git and the publisher role expires on January 11 UTC.

The Mac runs the verification, capture and settlement jobs through launchd.
The cutoff will be missed if the Mac is offline or asleep through the
capture window. A retried publication may upload an already sealed batch.
Do not backdate a new batch when evidence arrives after the cutoff.

## Armed and verified · 2026-12-24 UTC

The committed workflow at `720d191` froze a challenger using 3,168
eligible A06 examples and settings `C=0.01` and 120 days. Its model version
is `dynamic-season-reset-833b995f5366c83afbac48d9ed9713510e3e78bec04f31b3053ed483e0a75cc0`.
The rehearsal reconciled 224 finished prior games from Weeks 1–15 across
the 2026-only play file and independently received scoreboards. It scored
16 targets with each frozen model locally. Its receipt manifest contains
17 sources. Those probabilities were discarded as rehearsal output.

The hosted `nfl_week17_publisher` login used full TLS certificate and
hostname verification. PostgreSQL accepted the full synthetic write and
identical retry and reproduced the expected paper gain after fees.
The test rolled back and retained zero test rows. The publisher's grants
and expiration are in the repository migration. Credential material is
local and outside Git.

| Job | UTC schedule |
| --- | --- |
| Verify Week 16 finals and required inputs | Dec 30 at 18:00 and 23:20 |
| Prepare the paired forecast and capture before 01:15 | Dec 31 at 01:06 and 01:11 |
| Check results and paper settlements | Jan 5, 6, 7 and 9 at 14:00 |

All three jobs were loaded into the Mac's login launchd domain. The
capture worker takes the order books in the final minute before the cutoff
and only publishes after the entire batch passes. The second start can
retry an early failure or an already sealed publication. The jobs report
under ignored `artifacts/prospective/week-17/launchd-*.log`.
Week 16 showed 16 scheduled games and zero finals on December 24.
No real Week 16 validation, Week 17 probabilities, cutoff quotes or paper
results existed when this setup was verified.

## Monitoring · 2026-12-24 UTC

The device-local **Week 17 run watch** is active in the project chat.
It checks the local job logs and read-only dashboard after verification,
capture and settlement. It reports once when the dashboard has both
forecast versions and a matched Kalshi quote for each of the 16 games.
It flags new failures and can retry publication of an already sealed,
timely batch. The first post-cutoff check is December 30 at 8:30 p.m. ET.

After all exchange payouts are available, it reports each model's
selection count, recorded fees, net paper P&L and return on cost. The
watch stops after the settlement recap or reports any unresolved status
after the final scheduled check. The dashboard was healthy at setup and
had no published Week 17 odds or paper rows.

## Cloud preparation · 2026-12-25 UTC

The cloud adapter restores byte-for-byte locked Model B, shadow and
preflight files. The code lives on the project branch. It takes quotes
during the existing final minute, archives the exact source bytes and
receipts privately on the existing Supabase project, and publishes
the archived batch through the ordinary paper workflow. A rehearsal on
this Mac verified 16 targets using 2026 Weeks 1–15. The private database
archive and short-lived cloud role were tested over verified TLS with a
rolled-back transaction that retained no rows.

Standard GitHub-hosted Linux runners are free for this public repository.
The Supabase organization is on Free. Automatic approval review blocked
uploading frozen inputs and the scoped database password to repository
Actions secrets. No GitHub secrets were transferred, and no cloud
schedule was enabled. The Mac capture jobs and local Week 17 watch
are still armed. See [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

## Cloud capture armed · 2026-12-25 UTC

The owner explicitly authorized the encrypted GitHub Actions inputs.
GitHub confirmed all three secrets by name. The input bundle restores and
checks the exact two frozen model artifacts and the Week 17 preflight.
The scoped cloud publisher expires January 11 UTC. Its credentials
and model files remain outside Git and public workflow output.

GitHub default branch `main` at `a3677b0` schedules a reusable runner
pinned to `f9967c8`. [Hosted rehearsal
51737132829](https://github.com/saket-banda/nfl-prediction-engine/actions/runs/51737132829)
passed the same-season reconciliation and scored all 16 targets. The
private archive check rolled back. Hosted odds, paper results and cloud
archive counts remained zero. The dashboard reader has no archive access.

| Cloud job | UTC schedule |
| --- | --- |
| Verify Week 16 inputs | Dec 30 at 18:08 and 23:08 |
| Start the capture runner | Dec 31 at 00:33 and 00:48 |
| Collect contemporaneous quotes | Final minute before Dec 31 at 01:15 |
| Check results and exchange settlements | Jan 5, 6, 7 and 9 at 14:07 |

The second early capture start provides a backup for GitHub scheduling
delays. A late arrival cannot generate a new capture after cutoff.
Verified source files, quote evidence and the sealed batch are archived
privately on the existing Free Supabase project before publication. A
published batch remains accessible to the read-only dashboard when the
Mac is awake. No paid products, resources, larger runners, or GitHub
artifact uploads were enabled.

The cloud **Watch NFL Week 17** task is active. Its first check is
December 30 at 1:35 p.m. ET and its first post-cutoff check is at 8:35 p.m.
It uses GitHub run status and prospective Supabase dashboard data
instead of Mac logs. The three duplicate Mac launch agents are disabled
and the original device watch is paused. The local dashboard service
is still running.

## Week 17 closeout checks

Run the [read-only SQL audit](../supabase/queries/week17_closeout.sql) in
the existing Supabase project using operator access. It checks each model
against the frozen game list, cutoff, dashboard publication, final scores,
exchange settlements and recorded paper cash flows. The paired source
uses the same market snapshot for both models. On December 25 UTC the
hosted audit found zero published games for either model, as expected
before the cutoff, and returned no paper totals.

Once both models show 16 verified games, record the successful live
capture and settlement run links, input and settlement evidence, and
each model's trades, fees, payout, net P&L and return on cost. Verify the
record against the actual exchange settlement rules and note any
exceptions. Use this single slate as an operational check and report
any performance figures as descriptive. Complete the repository checks
and verify the pushed closeout before starting Phase 8.

## Restart prompt after Phase 7

Start a new chat after the matched Week 17 capture and paper settlement
have been verified and the Phase 7 closeout is on GitHub.

> Read AGENTS.md, PROJECT_PLAN.md and the Week 17 run record in
> docs/PROSPECTIVE_SLATE.md. Confirm the Phase 7 closeout and continue
> Phase 8 from the current GitHub branch. Verify the read-only dashboard
> shows Model B, the separately versioned 2026-only challenger and Kalshi
> for the same 16 Week 17 game keys and cutoff. Verify paper fees and
> exchange settlements, then document coverage and limitations. Keep
> 2024–2025 sealed, preserve the 24-hour cutoff, use paper-only tracking,
> and check with me before adding costs. Keep the current engine
> operational and preserve the published evidence.


## Recurring operation after closeout

Ongoing automated weekly forecasts are a product requirement. The
[recurring workflow candidate](../ops/README.md) is staged outside the
active workflow directory. Its role and archive are separate from Week 17.
Use the verified pilot closeout before enabling the default-branch schedule.

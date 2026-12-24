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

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

## Decision and run gate

The registered dynamic predictor estimates ratings from the entire eligible
league score history and chooses settings from prior development seasons.
Using the 2024–2025 games would break the holdout seal. A separate
2026-initialized shadow variant could keep the holdout sealed and use
fixed settings based on the approved A06 training data, after the owner
decides whether to change the live rating history. Record its distinct
identity and scope if selected. Model B's eight-game feature history can
be supplied by 2026 only at this point in the season, subject to complete
verified game, play and score receipts. Its sealed A06 fit is already
available locally.

To qualify, freeze the complete eligible source batch and score both
versions on the official 16 targets by the one cutoff. Recheck kickoff
milestones and capture the 16 contemporaneous books in the final minute.
Only a fully verified run may publish its paired predictions, quote
evidence and paper decisions. Corrected results or payout revisions append
under their own publication times. This preflight produced no forecasts,
cutoff quotes, paper selections, or settlements.

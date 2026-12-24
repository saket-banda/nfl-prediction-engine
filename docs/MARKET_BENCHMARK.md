# Kalshi benchmark · source and evaluation

The independent engine keeps market data out of its features. Compare its
home-win forecasts with the midpoint of the reviewed home-team YES contract.
The midpoint ignores execution costs and is a price-based probability proxy.
An optional blend gets its own version and uses only cutoff-eligible quotes
and chronologically fitted weights. Evaluate a blend on the games and
cutoffs common to all three arms. The blend remains optional and unfit.

## Source and eligibility

Use Kalshi's [official historical partition](https://docs.kalshi.com/getting_started/historical_data),
[minute candles](https://docs.kalshi.com/api-reference/historical/get-historical-market-candlesticks)
and [public order book](https://docs.kalshi.com/api-reference/market/get-market-orderbook).
The host was reachable on 2026-12-24 UTC. Its historical market cutoff was
2026-11-05 UTC at the time of the probe. The exact 2026 archive event
`KXNFLGAME-26OCT25GBDET` had two team strikes. In an exploratory one-hour
window ending 2026-10-22 00:15 UTC, its two strikes had 45 and 25 two-sided
one-minute candles. This was an endpoint coverage check. A reader smoke test also returned a 00:13 UTC bar for a 00:14 UTC request
and rejected adjacent cutoffs that lacked a complete eligible bar. The game has no
recorded engine forecast or independently verified match in this study.
Exact ticker probes for the 2017 and 2023 opening games returned no results
under the tested spellings. Overall 2017–2023 coverage is unresolved.
The archive partition date marks migration between API tiers.
The 2024 and 2025 seasons were excluded from the probes.

Start with the pinned or verified schedule and confirm the event's teams,
game date, time, home orientation and full-game rule text before approving a
mapping. Reject ambiguous, partial-game, moved and duplicate candidates
unless their exact match can be documented. The reader checks the approved
contract identity, exact kickoff, home label, open time and rule text.
Kalshi's [football contract rules](https://assets.kalshi.com/contract_terms/FOOTBALLGAMEWIN.pdf)
include overtime and may pay both sides $0.50 on a tie with no tie strike.
Postponements or suspensions can also use a special exchange settlement.
Track football scores and actual exchange payout separately.

For prospective matches use the exchange's
[football-game milestone](https://docs.kalshi.com/api-reference/milestone/get-milestones)
as the kickoff cross-check. The live adapter requires one primary event
milestone with the official kickoff, NFL regular-season year and week and
the reviewed winner strike. The strike occurrence timestamp can describe
the expected end of the game. See the
[Week 17 preflight](PROSPECTIVE_SLATE.md).

The comparison timestamp is the weekly UTC cutoff. A prospective quote must
arrive by that time. Capture within the prior minute and preserve the
request and receipt times. Historical bars must end strictly before the
cutoff and be at most a minute old. Save the bar end as the quote time.
Archive candles document past prices. Executable depth and fill priority
require prospective book captures. Keep missing quotes visible as coverage
gaps and report matched game counts. Only one quote is chosen at a given
game and cutoff, with its original evidence stored by digest.

## Scoring and paper tracking

Use matched decided games for market log loss, Brier score, winner accuracy
and calibration. This avoids equating a home-win indicator with a fractional
exchange payout on a tie. Publish the independent engine's P01 metrics with
its original tie convention separately. The evaluator calculates paired
differences against Kalshi and for the optional combined arm against the
independent arm. Use the three-week within-season block interval after at
least eight observed weeks and four per included season. Report sparse
coverage before interpreting past performance.

Paper decisions have their own strategy version and a timestamp bounded
by the quote, forecast and cutoff. Use one hypothetical contract at the
recorded ask for the chosen side, require sufficient top-of-book size, and
apply the effective one-contract taker fee from the versioned
[fee schedule](https://kalshi.com/fee-schedule) or verified series rule.
The versioned one-contract strategy requires a two-cent probability margin
after fees and skips unavailable quotes or depth. For NO, the entry ask is
one minus the YES bid. Leave costs and P&L pending
when verified fees, book size or settlement are missing. Report after-cost
P&L and return on total entry cost for settled selections. This is a
top-of-book hypothetical; it does not establish fillability or market edge.
The API client only issues public data GET requests.

The [hosted Supabase migration](../supabase/README.md) and synthetic tests
verify the storage and calculation contract. The first usable comparison requires
a verified schedule-to-contract mapping, immutable matched forecasts and
book receipts, and enough settled games. Start with a prospective cohort.

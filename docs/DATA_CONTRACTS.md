# Phase 2B · Cleaning rules and snapshot design

**Review draft · 2026-12-21 UTC.** The event audit uses the same revised
2010–2023 files as [Phase 2A](NFLVERSE_AUDIT.md). The version selector uses
synthetic metadata. Neither exercise approves historical inputs for training.

## How one play enters a denominator

Count every regular-season event once. Preserve the original game, play,
team codes and flags. Add franchise IDs for the home, away, possessing and
defending teams, using the three alias pairs from Phase 2A. Keep locations
separate. Use the [nflfastR definitions](https://nflfastr.com/reference/fast_scraper.html)
and [implementation](../src/nfl_prediction_engine/play_review.py) to assign
one disposition in the following priority order.

| First matching condition | Count | Treatment |
| --- | ---: | --- |
| Deleted | 1 | Exclude even if other fields describe an ordinary play |
| No play | 59,929 | Exclude nullified plays and other non-plays |
| Missing type | 18,833 | Preserve outside the denominator |
| Two-point attempt | 1,342 | Separate situation with no ordinary down |
| Kneel or spike | 5,595 and 960 | Exclude clock management |
| Kick including punt | 100,699 | Exclude special teams |
| Pass or sack | 250,232 and 17,137 | 267,369 pass plays |
| Run or scramble | 177,750 and 10,899 | 188,649 run plays |
| Needs review | 0 | Quarantine contradictions and missing required evidence |

The total is 643,377 events. The **456,018 retained** differ from the
456,019 in the earlier diagnostic by one deleted pass in 2017 Week 11.
A later version may change the counts. Do not silently drop review rows
before checking whether a team's statistics would be affected.

Require a valid matchup, down 1–4, finite yards, explicit zero exclusion
flags and compatible attempt, dropback and NFL type fields. A source type
of `UNSPECIFIED` can qualify when the detailed indicators agree. Keep sacks
with passes and ordinary quarterback scrambles with runs. This preserves
lost sack yardage and measures the recorded type of play. It cannot recover
the coach's intention or separate designed runs from all broken pass plays.

**Why the 13 exceptions stay visible.** Each row coded both pass and scramble
had a dropback, a pass attempt and no rush attempt in this feed. Seven also
had NFL type PASS and no sack. Six had type SACK with a sack flag. Count
each in the pass family once, retain the overlap flag and require explicit
NFL type for this exception. These fields share a source and can share an
error. Treating every scramble flag as a rush would change both denominators.

Run `make play-review` after [the audit download](../README.md#reproduce-the-source-audit).
Only whitelisted fields enter this review. Scores, text, market prices and
upstream model probabilities stay outside. Both local reports are ignored.

## How one version enters a forecast

The proposed Delta tables below are a logical design. The [local pipeline](PIPELINE.md)
stores classified development events and separates outcomes. The
[snapshot selector](../src/nfl_prediction_engine/versions.py) requires
stronger evidence for forecast validation. No cloud tables have been created.

| Proposed relation | Unique key | Information to retain |
| --- | --- | --- |
| Source version | feed, season, immutable version reference | Payload location, SHA-256, schema, evidence reference and public time when verified |
| Capture receipt | version key, capture ID | UTC arrival, verified digest, validation and failure details. Preserve retries. |
| Scheduled game | schedule version, game ID | Season, week, raw team codes, site and scheduled UTC kickoff as known then |
| Classified event | play version, rules revision, game ID, play ID | Original whitelisted values, category, overlap, exclusion and franchise IDs |
| Completed game and result | result version, game ID | Verified completion time and outcome. Restrict separately from forecast inputs. |
| Forecast input manifest | forecast batch, feed, season | Schedule version, frozen UTC cutoff, mode, rule and code revisions, required games and selected source version |

1. Derive the weekly deadline from a separately verified schedule revision.
   Future fixtures are legitimate schedule entries. Completed event feeds
   require the last event strictly before the cutoff. Never infer completion
   from kickoff alone.
2. Validate hashes and availability evidence for each payload. For a live
   forecast require a local capture by the deadline. In a replay, a verified
   archive may establish earlier publication even when acquired later. Reject
   revised-only inputs in either mode. A timestamp screen alone is insufficient.
3. Choose the latest eligible whole version per feed and season. Identical
   retries keep their earliest receipt. Conflicting retries, ties or a
   missing required game block selection. Avoid mixing individual rows from
   several vintages. Each prior season needed for an early week has its own
   selection. Check completeness of the event fields in addition to game IDs.
4. Join events on the selected version and game ID. Keep only the explicitly
   required games. Freeze the manifest before any later evaluation join.
   A subsequent Thursday correction cannot change Wednesday's inputs.
   Training labels must independently meet the training boundary.

## Local implementation boundary

The [SQLite validation ledger](../sql/local/validation.sql) stores one
normalized play version per season and immutable reference. Its scope is
plays only. Each payload maps game IDs to lists of play ID, disposition,
down, possession and yards. Each must match the required games exactly.
The schedule request, its evidence and the chosen references persist
together. A retry keeps the first receipt and reads that same manifest.

The [pilot audit](PIPELINE.md) records only blocked evidence. Real upstream
payloads still need a verified parser and evidence chain. Under the
[Phase 2E rule](PIPELINE.md#replay-completion-rule) an archive can supply
one verified final state per game from the same public revision. Store
the projection digest separately from each raw digest. Live mode retains
the exact-time requirement. Synthetic tests cannot prove authentic publication, schedule
completeness, label availability or production access control.
The [result check](WEEKLY_BOUNDARIES.md#replay-result-availability) requires
the frozen schedule revision and an exact one-to-one prior-key match.
Audit coverage may be partial. The result join must be complete.
The [approval record](../PROJECT_PLAN.md#approval-record) limits pipeline
approval to local revised-data development. P01 methodology awaits separate
approval.

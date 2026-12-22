# Phase 2C · When could we have seen these files?

**Development pilot, 2026-12-21 to 2026-12-22 UTC.** We found independently archived public
push events for all six selected revisions. These are three examples. No
season has yet passed end-to-end replay verification.

## Selection and timing

We chose three weeks by coverage condition before comparing play values.
The 2022 Week 2 forecast tests the early-season gap, 2023 Week 13 lacks even a
one-week delayed processed archive, and 2023 Week 16 has a timely processed
comparison. Each deadline is 24 hours before that week's first scheduled
kickoff. The schedule is interpreted in Eastern time, including daylight
saving, and converted to UTC. The sample does not use 2024 or 2025 data.

| Forecast | Deadline (UTC) | Raw repository push (UTC) | Schedule and results push (UTC) | Target fixtures | Previous season + current season to date |
| --- | --- | --- | --- | ---: | ---: |
| 2022 W2 | Sep 15 00:15 | Sep 14 02:11:42 | Sep 15 00:05:13 | 16 | 272 + 16 |
| 2023 W13 | Nov 30 01:15 | Nov 28 04:24:15 | Nov 30 00:55:12 | 13 | 271 + 180 |
| 2023 W16 | Dec 21 01:15 | Dec 19 04:36:15 | Dec 21 01:05:12 | 16 | 271 + 224 |

[GH Archive](https://www.gharchive.org/) records public GitHub events by
hour. We matched the exact event ID, public flag, repository, master branch,
head commit and creation time of each PushEvent. The [receipts](../config/push_evidence.csv)
include checksums and byte counts of the corresponding hourly files.
The public event provides evidence of publication by that instant. It does
not measure download latency, first possible access or our own ingestion.

For 2023 Week 13 the 01:05:09 UTC schedule revision beginning `4d83d1d`
had no matching push head in the 01 UTC file. The 01:15:12 push was already
12 seconds late. We used the 00:55:12 public push. It gave identical
audited fixture and score checks. The absence of an event cannot prove the
newer file was unavailable. We cannot guarantee the version was the last
public revision. No deadline was moved.

## Schedules and outcomes

We fetched the [three nfldata schedule versions](../config/slate_review.json)
by commit. Each gave the same deadline as the January 2024 reference ending
in the 2023 NFL season. Compare IDs, season, week, home and away teams,
location category, date and kickoff. All 45 forecast fixtures matched, and
the historical versions contained no score for any of them. Drop those
target labels from the reference before comparison. Use the reference for
auditing only.

Every required previous-season and season-to-date regular game had both
scores present and equal to the reference. The 1,234 game-version checks
cover 767 distinct prior games because the windows overlap. They do not
show that each result was available at its own earlier training boundary.
A scheduled kickoff alone cannot establish completion. Do not promote a
later score or a current reference file into any historical forecast.

## Source terms and data handling

- Credit nflverse, nflfastR and Lee Sharpe's [nfldata](https://github.com/nflverse/nfldata).
  The [nflverse licensing guidance](https://github.com/nflverse#licensing)
  and [release license](https://github.com/nflverse/nflverse-data/blob/main/LICENSE.md)
  indicate [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for
  the standard processed releases in scope. We filter records, reconcile
  keys and compare aggregate diagnostics. We use no FTN data.
- [nflfastR documents local raw game downloads](https://nflfastr.com/reference/save_raw_pbp.html).
  The [raw repository](https://github.com/nflverse/nflfastR-raw) and direct
  historical nfldata revisions do not establish a separate blanket reuse
  license for upstream contents. This pilot limits use to local factual
  checks. Confirm scope before bulk adoption or redistribution.
- Keep payloads, descriptions, scores and full event logs out of Git.
  Keep only publication evidence, reviewed source references, code and
  audit findings in the shared project. The archive scan extracts no
  account information or commit messages.

## Reproduce the publication and fixture checks

After [local setup](../README.md#start-locally), run the following commands.

```sh
make audit-fetch
make slate-fetch
make slate-review
make verify-pushes
```

The slate commands retrieve missing pinned CSVs, then check the receipts
and schedules offline. See `artifacts/slate_review.csv`. The optional last
command downloads the six exact GH Archive hours (about 467 MB compressed)
to temporary storage, verifies hashes and rechecks the events. To recheck
existing logs offline, run `.venv/bin/python -m nfl_prediction_engine.push_evidence --directory PATH`.
The ordinary automated tests use synthetic events and fixtures.

## Can the earlier raw data reconstruct the proposed statistics?

We selected the **last scheduled kickoff of the preceding week** for each
forecast, breaking a tie by greatest game ID. This leaves little time for a
feed to arrive. The [three files](../config/raw_pilot.json) come from the
[raw revisions with matching public events](../config/push_evidence.csv).
We compared their Git object IDs to the entries in those exact repository
trees and pinned the files by size and SHA-256.

| Forecast | Prior game | Eligible plays | Pass plays / net yards | Run plays / yards | Dated processed comparison (UTC) | Available by cutoff under timing screen? |
| --- | --- | ---: | ---: | ---: | --- | --- |
| 2022 W2 | DEN at SEA | 110 | 74 / 507 | 36 / 182 | Oct 20, 2022 15:59:48 | No |
| 2023 W13 | CHI at MIN | 116 | 74 / 368 | 42 / 195 | Nov 30, 2023 16:33:33 | No |
| 2023 W16 | PHI at SEA | 127 | 66 / 340 | 61 / 280 | Dec 20, 2023 20:53:49 | Yes |
| **Total** | **3 games** | **353** | **214 / 1,215** | **139 / 657** | | |

The [processed comparison files](../config/nflverse_history.csv) are checks
only. Use the later of publication and update time for that timing screen.
No value from a comparison file fills a raw field. The first two comparisons
use later versions, so agreement cannot prove the processed versions were
available on time. Raw and processed data also share upstream information.

### What matched and what failed

- Every raw file reported FINAL with one non-deleted END_GAME marker at
  maximum sequence. All three markers lacked a precise wall-clock time.
  The recorded public push bounds when the final state could be observed.
  Do not manufacture an exact completion time or assume the final flag
  guarantees a complete event log.
- Of 529 raw events, 34 had no processed key. They were 30 timeouts and
  four deleted rows. All 495 processed keys were present in the raw files.
  No duplicate keys were found. Compare by game and play ID, independent of
  row order.
- The independently reconstructed eligible sets matched on all 353 keys,
  with zero differences in pass/sack/run/scramble classification, down,
  possession or yardage. Net yards are pooled over the retained plays for
  both teams in each game. These counts are data checks only.
- **A shortcut would change 13 yardage values.** Six of those plays were
  interceptions. The general event-level yards field and the offensive
  statistic answer different questions. Use the primary offensive record
  for this diagnostic and avoid adding a receiver's yards a second time.

The [pilot parser](../src/nfl_prediction_engine/raw_compare.py) checks
the primary offensive stat against possession and play type. It uses IDs
10–11 for runs, 14–16 for passes, 19 for interceptions and 20 for sacks.
See [nflfastR's stat processing](https://github.com/nflverse/nflfastR/blob/master/R/helper_tidy_play_stats.R)
and [play processing](https://github.com/nflverse/nflfastR/blob/master/R/helper_scrape_nfl.R).
It excludes conversions and deleted events and reads action words locally
to identify kneels, spikes and scrambles. It rejects unsupported offensive
combinations including laterals. Wording changes, penalties, unusual plays,
older schemas and version-specific upstream corrections need further tests.
The same three examples informed implementation and verification. They
cannot estimate an error rate on unseen games.

After `make audit-fetch`, run `make pilot-fetch` with Git, curl and base R
on the path. It retrieves only missing pinned schedules, three raw games and
three processed comparators. Run `make pilot` offline for
`artifacts/raw_pilot.csv`. These commands check the stored public event
receipts. Rechecking the underlying logs is a separate step above.

## What the evidence permits us to conclude

| Development seasons | Strongest evidence we have | Missing for full replay |
| --- | --- | --- |
| 2010–2017 | Reconciled revised schedule and plays | Weekly source, schedule and prior result versions |
| 2018–2020 | Older seasonal file commits, partial raw filename coverage in 2020 | Gaps, publication dates, contents and completeness |
| 2021 | All 18 raw filename screens passed | Public push evidence, full content checks and historical schedules |
| 2022–2023 | All 36 raw filename screens passed. Three deadlines have matching events and schedules, one prior raw game each | All other deadlines, complete histories including prior-season warm-up, late corrections and parser coverage |

**No complete season is verified for replay yet.** The study needs every
required input at every training, selection and forecast cutoff. A season
with good forecast evidence can still depend on unverified older inputs.

### Decision for the owner

Keep the 24-hour deadline and 2024–2025 reservation under either approach.

1. **Require documented historical inputs throughout.** Extend the checks to
   more development weeks, resolve gaps and consider a shorter common period
   only after coverage is known. This most directly tests historical
   deployability. It may leave too little history for the planned three
   inner seasons and require a revised validation design.
2. **Separate a retrospective comparison from deployment validation.**
   Use revised 2010–2023 records for a clearly labeled historical methods
   study after approval. Keep chronological splits and filter out future
   games. Evaluate deployability separately on documented snapshots and
   prospective captures. This preserves more development seasons, but late
   corrections may affect the retrospective results.

**Resolved on 2026-12-22 UTC.** The owner selected the second route
(Option B) for [Phase 2D](PIPELINE.md). Never fill a validation gap with
revised records or report a retrospective comparison as an issued forecast.
This decision leaves training approvals and the final holdout split open.

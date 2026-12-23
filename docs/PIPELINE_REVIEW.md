# Phase 2 · Pipeline review

**2026-12-22 UTC.** The owner selected the two retrospective timing rules.
The research methodology and the data pipeline each still need approval.
The weekly cutoff remains 24 hours before the first scheduled kickoff.
NFL seasons 2024 and 2025 remain reserved. No models or transformations
have been fitted and no forecasts have been published.

## Phase 2F readiness by purpose

| Purpose | Verified | Still open |
| --- | --- | --- |
| Retrospective comparison | Pinned 2010–2023 inputs, separate results, reproducible A06 database files, weekly ID checks and both timing policies | Choose the development calendar, review candidate definitions and approval scope, then lock the methodology. Revisions may bias the comparison. |
| Historical replay | Three public schedule revisions, three raw pushes and the factual checks below | The raw parser fails on previously unseen cases. Other prior games and historical training boundaries still need evidence. No week has passed. |
| Live deployment | Synthetic tests of capture time, frozen versions, corrections and retries | No real capture service, deployment or prospective record. Historical upper bounds cannot certify live receipt. |

A decision about the revised data can be made separately from the replay
gaps. Both approvals in the [plan](../PROJECT_PLAN.md) must be explicit
and revision-specific before any fitting, tuning or outcome-driven discovery.
A successful retrospective comparison could inform the choice of methods.
It cannot estimate how the platform would have performed live.

## A10 · What Option C changes

Both policies keep all 3,631 development targets and 241 deadlines.
In Week 6 the primary policy includes earlier games through Week 5.
The sensitivity policy stops after Week 4. The lag applies to prior
plays and fitting outcomes. Keep the previous season at Week 1.
The [paired audit](WEEKLY_BOUNDARIES.md#option-c) gives counts and SQL
entry points. An effect of withholding the latest week could reflect
lost football information, late edits or both.

## A11 · Test on 45 additional games

[Commit 76f713c](https://github.com/saket-banda/nfl-prediction-engine/commit/76f713c423deb70954f39b862fa536b085913b9c)
fixed the sample before downloading the files. It contains all remaining
15 games in the week preceding each [pilot forecast](SOURCE_VERIFICATION.md).
Exclude the three original examples because they informed parser development.
The test covers three selected slates, so it cannot estimate reliability
for the entire league history.

Each download matched the [preselected Git object](../config/coverage_sample.csv)
from the exact public revision. The audit checks the pinned parser hashes,
historical schedule and push receipts before comparing plays. The A05
processed comparators are used only for diagnosis. Two were late. No
processed field fills a missing raw field.

| Forecast | New raw games | Exact agreement | Different play keys | Unsupported play | Completion check failed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2022 W2 | 15 | 1 | 1 | 10 | 3 |
| 2023 W13 | 15 | 9 | 2 | 3 | 1 |
| 2023 W16 | 15 | 9 | 2 | 2 | 2 |
| **Total** | **45** | **19** | **5** | **15** | **6** |

Exact agreement requires equal retained play keys, classifications, downs,
possession and yards. The frozen parser reached a comparison in **24 of 45**
games. Those comparisons contained 2,900 shared eligible plays with matching
audited fields. Seven additional raw plays in five games were classified
as spikes by the processed feed. The 21 games that stopped earlier are
excluded from the play-level denominator. Blank comparison fields indicate
that the check was unavailable. They must never be interpreted as zero
differences.

### Completion and score evidence

The public final-state test passed on **39 of 45** additional games.
With the original sample, 42 games now have a completion bound and
a separate timely prior score pair. Completion can be established even
when the parser cannot interpret an offensive statistic.

| Forecast | Required prior games | Inspected including original | Completion and result verified | Still unconfirmed |
| --- | ---: | ---: | ---: | ---: |
| 2022 W2 | 288 | 16 | 13 | 275 |
| 2023 W13 | 451 | 16 | 15 | 436 |
| 2023 W16 | 495 | 16 | 14 | 481 |

The unconfirmed column includes both uninspected games and the six
completion failures. The required histories overlap. Each row is a
different forecast date. No partial batch was accepted. The earlier
A07, A08 and expanded A11 assessments remain separate in the ledger.

### Follow-up diagnostics

These explanations were investigated **after** the frozen comparison.
They do not modify its results.

- Five games had `FINAL_OVERTIME`, while the frozen check accepts only
  `FINAL`. One other file lacked a play type for one event. A rejected
  check alone cannot establish that a game was unfinished.
- Across 15 unsupported games the original rules rejected 20 PASS records
  with stat 19, two PASS records with stats 15 and 23 among the relevant
  offensive codes, and four UNSPECIFIED records with stat 10. These are
  event counts. One game can have more than one issue.
- The seven extra plays all had the processed spike indicator. A future
  correction must identify spikes using only evidence in the raw version.
  Agreement with a processed file cannot establish that either feed is
  free of errors.

**Recommendation.** Preserve this parser and report. For a new parser
version, test overtime, missing fields, interceptions, laterals and spike
handling on synthetic examples and these diagnostic cases. Validate it
on a newly selected development sample. Reusing these same 45 games would
measure regression behavior after repair. It would no longer test unseen
cases. Defer broader adoption until source scope and data quality support it.

## Reproduction and data handling

Run the [local setup](../README.md#start-locally) and
[three-game pilot setup](SOURCE_VERIFICATION.md#can-the-earlier-raw-data-reconstruct-the-proposed-statistics)
first. Keep the verified development and pilot caches. The only new
network step below is `make coverage-fetch`. It downloads missing pinned
files and rejects changed bytes.

```sh
make ingest
make fold-audit
make timing-audit
make coverage-fetch
make coverage-audit
make check
```

The output under `artifacts/` remains local. `coverage_games.csv`
records per-game status, source references, timing and field counts.
`coverage_windows.csv` records each blocked window. Its `unchecked`
field means all unconfirmed prior games. `coverage_diagnostics.csv`
lists follow-up observations. `make validation-audit` still reproduces
the original three-game baseline separately.

Credit nflverse and nflfastR. The [official download guide](https://nflfastr.com/reference/save_raw_pbp.html)
documents local raw game downloads. The [nflverse licensing summary](https://github.com/nflverse#licensing)
describes standard releases. This local audit makes no blanket
redistribution assumption for the separate [raw repository](https://github.com/nflverse/nflfastR-raw).
Keep data, play descriptions and scores out of Git. No bulk publication
or cloud transfer is part of this work.

## Calendar alternatives considered

The 2017–2023 candidate gives 122 weeks and 1,839 games. The shorter 2022–2023
window gives 36 weeks and 543 games, concentrating on more recent
conditions. The shorter window sits entirely inside the longer window.
The owner selected the longer window with a recent-period breakdown in
[Phase 2H](#phase-2h-pipeline-review). Because the breakdown reuses
games from the primary window, it describes recent seasons within the
same evaluation. Both candidate calendars exclude the reserved seasons.

## Phase 2G parser review

Freeze `c055eb1` fixed the v2 rules and the 29-game manifest before retrieval.
Use the same nflverse revisions and local-use limits as A11. Verify the
schedule, public push, raw Git objects and processed archive separately.
The processed data serve only as a comparison, including late revisions.
One exact game requires a nonempty match on every retained play ID, down,
possession, disposition and yards. A raw completion bound is a separate test.

| Source season and week | Forecast week | Sample | Exact | Disagree | Unsupported |
| --- | ---: | --- | ---: | ---: | ---: |
| 2022 W1 | 2 | Regression | 12 | 2 | 1 |
| 2023 W12 | 13 | Regression | 14 | 0 | 1 |
| 2023 W15 | 16 | Regression | 15 | 0 | 0 |
| 2023 W11 | 13 | New | 13 | 0 | 1 |
| 2023 W14 | 16 | New | 11 | 0 | 4 |

All 74 files passed the revised terminal and publication checks. Including
each original pilot game, confirmed prior result keys were 16/288, 30/451
and 31/495 at the respective deadlines. No window qualifies for replay.
Week 11 and 14 files were checked at Weeks 13 and 16 respectively. This
does not establish availability a week earlier.

Post-audit inspection found unspecified completions, mismatched event types
and offensive stats, and a rejected rush among the new failures. Leave these
unresolved in v2. The two new weeks are disjoint from A11 but share its
archive history. Exact agreement with a processed file cannot establish
ground truth. Repeat with the README commands. The local per-game file
is `artifacts/parser_review.csv`. Blank play counts indicate no exact match.

## Phase 2H pipeline review

**A14 · 2026-12-23 UTC.** The owner chose 2017–2023 as the primary
development period and 2022–2023 as a breakdown of the same predictions.
Both use Option C with matched targets and a shared weekly UTC cutoff 24
hours before the opener. Use the same report membership for every arm
within each policy. Keep NFL seasons 2024 and 2025 reserved.

### Scope for pipeline approval

| Evidence | Use proposed for approval | Limit |
| --- | --- | --- |
| Pinned pre-holdout schedule and 14 nflverse processed play files | Local, revised 2010–2023 regular-season schedules, identifiers, play classifications and history. Use the separate results file for eligible historical labels after both approvals. | The revised fields can contain later edits. The kickoff rule orders history on this calendar and provides no proof of actual completion or timely publication. |
| Exact historical schedule and raw Git revisions with verified push receipts | Local factual coverage, completion and prior result checks at the three specified pilot deadlines. | Every required game and timely input version needs evidence before freezing a batch. Publication bounds cannot measure precise rest or live receipt. |
| Dated processed archives | Diagnostic comparison of audited fields. | Two pilot comparators arrived after the deadline. All comparison files stay outside replay inputs. |
| Synthetic validation data | Test result join cardinality, missing evidence, correction handling and retry behavior. | These tests establish behavior on the fixtures. They carry no real forecast or deployment evidence. |

The [source terms review](SOURCE_VERIFICATION.md#source-terms-and-data-handling)
details attribution and the local factual scope for raw data. Any broader
reuse needs a source-specific terms and version review. Additional team or
player statistics, injuries, travel, forecast weather and odds remain
unreviewed for inclusion in this pipeline. Before adopting any of those
feeds, verify required fields, coverage and availability for the study
that would use them.

### Checks and remaining gaps

- The [pinned A06 snapshot](PIPELINE.md#a06--verification-on-2026-12-22-utc)
  reproduced 3,631 regular-season target and result keys across 241 weeks.
  It retained 456,018 eligible plays from 643,377 events with zero
  unresolved classifications. The audit covers recorded play definitions
  and key reconciliation. Feature-level completeness still needs review
  for the selected lookbacks and later joins.
- The [calendar cross-check](WEEKLY_BOUNDARIES.md#phase-2h-calendar-cross-check)
  confirmed identical targets and deadlines under both timing policies in
  all 241 weeks. The chosen outer window covers 122 weeks and 1,839
  target games. Its recent subset covers 36 weeks and 543 games.
- Replay remains blocked at 2022 W2, 2023 W13 and 2023 W16. The A13
  recheck confirmed completion and prior result evidence for 16/288,
  30/451 and 31/495 required games respectively. These windows overlap.
  Five of the 29 newly checked games remained unsupported by v2. Replay
  additionally needs full usable inputs and label availability evidence
  at each training boundary. No real forecast batch was frozen.
- The owner deferred further raw collection. Preserve both diagnostic
  parser versions and the frozen samples. A future revision would need an
  independently selected sample before claiming improved generalization.
  Deployment validation can use documented complete replay windows or
  prospective capture, subject to a separate scope decision.

Phase 2 closes with the local retrospective pipeline and its evidence
review. The owner explicitly approved the pinned local revised-data
pipeline at `0e7c20b` on 2026-12-23 UTC. The
[approval record](../PROJECT_PLAN.md#approval-record) tracks this decision
and the pending P01 methodology approval. The final holdout and
deployment validation procedure still need separate owner review.

# Phase 4 · Quarterback performance audit and proposed protocol

This outcome-free audit uses the original pinned A06 snapshot and the
existing 2021–2023 processed archives. It tests whether quarterback
attribution can support a revised-data experiment. It does not establish
full historical replay. No model, scaler, group search or game-outcome
evaluation was run. The owner approved the methodology and scoped A06 reuse at `d09b7b5`
on 2026-12-29 UTC.

## Historical field coverage

The audit joined the pinned 2010–2023 regular-season files to the A06
event inventory by game and play ID. A06 assigns the pass, sack and
scramble dispositions and removes administrative plays, nullified plays,
spikes, kneels and tries. This audit checked official GSIS ID format and
binary completion/interception flags, including their mutual exclusion.
The counts describe source integrity and exposure. They do not independently
adjudicate every athlete or play. [nflverse PBP data dictionary](https://nflreadr.nflverse.com/articles/dictionary_pbp.html)

| Attribution check | Valid / eligible |
| --- | ---: |
| Passer ID plus completion/interception flags on non-sack pass attempts | 250,232 / 250,232 |
| Passer ID on A06 sacks | 17,137 / 17,137 |
| Rusher ID on A06 scrambles | 10,899 / 10,899 |
| GSIS starter-reference IDs in pinned final schedule | 7,246 / 7,262 team-games |

A populated schedule field can reflect a retrospective correction or
the actual starter. The pinned final schedule contains no per-row proof
of what quarterback was known at a forecast deadline. The schedule
starter is an audit reference only, and comparison to it measures
agreement with a recorded identity, not accuracy against a verified
announcement. The recorded ID played no role in constructing the proxy
or choosing cohorts. [nflverse schedule data dictionary](https://nflreadr.nflverse.com/articles/dictionary_schedules.html)

The audited proxy is the passer with a strict majority of attempts in
each team's most recent eligible game. On the proposed 1,496-game
cohort, the primary policy found a majority in 2,990 of 2,992 team
appearances, with at least 30 attributed attempts across the eight-game
window in 2,920 (97.6%). The lagged policy found a majority in 2,988,
with sufficient exposure in 2,915 (97.4%). Agreement with the available
final schedule reference was 2,640 of 2,976 comparable sides (88.7%)
primary and 2,412 of 2,974 (81.1%) lagged. The lag can miss a change
under center. A game can also contain relief or trick-play passers.
The team-rate denominators were positive throughout both cohorts.

## Cutoff evidence and source limits

The cutoff audit inspected all 29 existing processed releases in the
[archive lock](../config/nflverse_history.csv), with prior-season summer
copies and in-season 2022 and 2023 files. For each contributing season,
use its newest locked file with the later of publication and asset
update at or before the 24-hour deadline. Check every focal game's
kickoff precedes that timestamp and check both teams' attempts and
attribution. Do not fill gaps from the revised snapshot. For every
passing target below, the eligible attempt IDs, offense, passer,
completion and interception also matched the revised projection in both
eight-game histories.

| Outer cohort, 2022–2023 | Primary targets with archive evidence | Lagged targets with archive evidence | Primary / lagged weeks with all targets covered |
| --- | ---: | ---: | ---: |
| Full A06 | 87 / 543 | 425 / 543 | 5 / 28 of 36 |
| Proposed common cohort | 77 / 478 | 376 / 478 | 5 / 28 of 36 |

This is an archive availability screen for specific fields and focal
games. It does not certify public completion, the original slate version,
or every training-fold input for a replay. The dated processed check
covers no 2017–2021 outer target because those forecast vintages were
outside this archive inventory. As one boundary example, the 2023
Week 2 deadline was September 14 at 00:15 UTC, and the Week 1 processed
file appeared later that day. The raw-file and public event pilot
examined selected games and does not fill the uncovered folds. No
2024 or 2025 game or source version was used. [Historical coverage](HISTORICAL_COVERAGE.md#processed-archive-contents)
· [Publication and fixture pilot](SOURCE_VERIFICATION.md#can-the-earlier-raw-data-reconstruct-the-proposed-statistics)

| Other source | Decision for this protocol |
| --- | --- |
| nflverse weekly player stats | Same processing cadence as PBP. They add no independent publication evidence for the pinned values; season totals can include future games. [Update and availability schedule](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html) |
| PFR snap counts and participation | PFR snap counts begin in 2012. Play-level participation starts in 2016, and the 2023 FTN file is published after the postseason. Keep them out of the proposed scope. [Snap counts](https://nflreadr.nflverse.com/reference/load_snap_counts.html) · [Participation dictionary](https://nflreadr.nflverse.com/articles/dictionary_participation.html) |
| NFL Next Gen Stats, ESPN QBR, and vendor EP-derived fields | Weekly Next Gen Stats begins in 2016 and ESPN QBR in 2006. Separate scope and exact historical release receipts are needed. Vendor QB EPA inherits the estimator provenance issue from the EPA audit. [Next Gen Stats](https://nflreadr.nflverse.com/reference/load_nextgen_stats.html) · [ESPN QBR](https://nflreadr.nflverse.com/reference/load_espn_qbr.html) · [EPA review](EPA_RECONCILIATION.md#vendor-epa-is-unsuitable-for-this-experiment) |
| Injury reports, depth charts and announced starters | Availability is a separate hypothesis. It requires source timestamps, earlier versions and game-to-player identity checks. [Roster and injury update schedule](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html#nflverse-roster-depth-chart-and-injury-data) |

## Approved bounded comparison

**Question.** Do completion and interception rates add to Model B's
yardage and scoring form, and does attributing those same outcomes to
the most recent eligible lead passer add further predictive information?
These are observed outcomes of prior plays. They reflect receivers,
scheme and opponents as well as the passer. Neither the proxy nor its
rates establish who will start, future health, or isolated QB talent.

| Feature set | New columns | Registered comparison |
| --- | ---: | --- |
| Raw B | 0 | Matched control, refit on the common training keys |
| Team passing rates | 4 | Add pooled completion and interception per eligible attempt, home and away. Compare with raw B. |
| Prior lead-passer rates | 4 more | Add each side's passer-specific completion and interception deviations from its corresponding team rates. Compare with Team passing rates. |

Pool all eligible non-sack pass attempts from the original eight prior
games for each franchise, including overtime under A06. Read only
`game_id`, `play_id`, `passer_player_id`, `complete_pass` and
`interception` from the pinned play files for the proposed new inputs.
Obtain team, disposition and eligible play keys from A06. Use official
GSIS identity, without name-based matching, contemporaneous rosters,
or target-game identity fields.

For each side and timing policy, choose the passer with strictly more
than half the qualifying attempts in that side's most recent eligible
game, ordered by pinned kickoff descending and game ID for ties as in B.
Pool that player's attempts only with that franchise in the same eight
games. For each event, let `s` be the player's event count, `n` the
player's attempt count and `r` the pooled team rate. The added value is
`(s + 50*r)/(n + 50) - r`. Use zero deviation if the most recent game
has no strict majority or the passer has fewer than 30 qualifying
attempts. Keep the row and its team rates. Record fallback counts and
do not add missingness indicators. An unexpected missing identity,
invalid flag, nonpositive team denominator or different play key
manifest is a preflight error. Stop before fitting for review.

**Cohort and cutoffs.** Reuse the [frozen reduced-cohort manifest](EPA_RECONCILIATION.md#reduced-cohort-protocol)
including the same 39 quarantined source games. Some of those flags are
specific to EPA or series construction. Reusing the conservative mask
keeps games with known sequencing defects out and avoids a new
outcome-informed selection. It retains 1,496 outer targets across all
122 weeks in 2017–2023 and 478 targets in the recent diagnostic.
The archive screen will not change the revised-data cohort.
Retain the 2010 warm-up, own-week feature rows from 2011 onward, original
common predictor-training keys, a single weekly UTC deadline 24 hours
before kickoff, and both Option C policies. The fixed lag excludes the
preceding in-season week from features and candidate labels. Keep
eligible prior-season games in Week 1. Require identical target and
ordered training membership in both policies, with policy-specific
histories and feature values, and no ineligible fitting labels.

**Fit budget.** Apply logistic regression and XGBoost to identical
ordered matrices within each feature set, using training-only scaling,
the frozen raw-B annual learner settings and their verified runtimes.
Allow zero new tuning trials and at most 1,464 weekly fits, including
488 controls and 976 augmented fits. Register four tests, two
incremental contrasts in each learner. Treat same-feature learner
contrasts, differences in increments, and direct QB-versus-raw-B
contrasts as descriptive. Exclude sacks, scrambles, QB EPA, extra
feature groups, trades, injuries and opponent adjustment from this run.
Margin above expectation remains in its existing combined-feature
candidate register.

**Evaluation.** Seal all outer forecasts before pooled scoring. Use
the existing tie and scoring conventions for log loss, Brier score,
decided-game accuracy and calibration. Report paired 95% intervals using
10,000 shared circular three-week blocks within seasons, seed 42, with
two- and four-week log-loss sensitivity. Each registered contrast needs
mean log-loss improvement of at least 0.005 and a nominal 95% interval
wholly favoring it under both timings. The primary one-sided 98.75%
upper bound must be below zero across four registered tests. The
threshold applies to each comparison against its parent feature set.
Report both component decisions, per-season results and the
2022–2023 diagnostic. Repeated use of A06 and the uneven reduced
cohort limit inference. Any positive screen needs independent
confirmation.

**Execution gate.** Before any fit, verify the exact approved source
and reduced-cohort hashes, one-to-one game/play joins, identity and
rate denominators, own-cutoff ordering, frozen fit membership and both
label classes. Test ties, insufficient exposure, multiple passers,
franchise changes, later corrections and Week 1 handling. Record
quarantine, fallback counts, forecast and design hashes, dependencies,
seeds, metrics and local MLflow IDs. Keep the holdout and Week 17
operations outside this study. Execution is limited to the protocol and pipeline scope approved
at `d09b7b5`.

## Reproduce the source audit

```sh
.venv/bin/python -m nfl_prediction_engine.qb_audit artifacts/quarterback_performance/source-audit-review.json
```

Uses the existing verified caches, base R and the ignored reduced
cohort manifests. The resulting JSON reports coverage and release
receipts by season, cohort and timing policy. The approved A06 snapshot
is read-only. No game labels are queried.

The approved experiment is complete. See the [verified result](EXPERIMENT_LOG.md#phase-4--verified-quarterback-performance-result)
for the matched comparisons, uncertainty and advancement decisions.

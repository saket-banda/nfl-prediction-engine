# Phase 2E · Which games may enter a weekly fit?

**A09 · 2026-12-22 UTC.** This is a rehearsal of chronological splits
and result availability. It uses development keys and synthetic tests.
Neither study has approval to train. NFL seasons 2024–2025 stay reserved.

## Two independent clocks

The deadline is 24 hours before the earliest scheduled kickoff of the
forecast week, calculated in UTC. Even a Sunday game uses the same deadline
as a Thursday opener. A training example has two relevant clocks.

- Its features must represent information allowed at **its own** forecast
  deadline. A later correction cannot be used to rewrite a historical replay.
- Its result can only enter a later fit when available under that study's
  rules. At annual selection, require the inner validation outcomes to be
  available by the selection deadline. Keep forecasts frozen until scoring.

An expanding window keeps eligible old games and adds newly eligible ones.
Large histories may stabilize estimates while retaining outdated strategies.
A random split could put the same team's later performances into an earlier
fit. Grouping by week also prevents results from earlier kickoffs in a week
from influencing predictions for later games in that week.

## Reproduce the calendar check

After `make ingest`, run `make fold-audit` offline. The [split generator](../src/nfl_prediction_engine/fold_audit.py)
requires the pinned A06 snapshot. It reads only fixture metadata and IDs
from SQLite. A synthetic test denies reads of either score column. It checks
one-to-one outcome keys and compares the exact prior and target game sets
and deadline against the SQL views for every week.

All 3,631 games appeared once as targets in 241 weeks. All 435,383 links
to prior games agreed. Postponed kickoffs at or after the cutoff are excluded
even if the week number is earlier. The revised calendar cannot prove the
original schedule or completion time. The first week has no prior history.
These checks alone do not establish feature or label availability.

The two [draft designs](RESEARCH_DESIGN.md) use 2010 for warm-up in this
rehearsal. No 2010 outcome is counted as a fitting candidate. For each
proposed outer season, the three preceding seasons form the inner validation
blocks. Inner deadlines and kickoffs precede the outer opener's deadline.
No annual selections, preprocessing or model fits were performed.

| Calendar example | First inner seasons | Outer development weeks | Target games |
| --- | --- | ---: | ---: |
| P01 truncated to 2017–2023 | 2014–2016 | 122 | 1,839 |
| 2022–2023 development validation | 2019–2021 | 36 | 543 |

The second set of games is contained in the first. Never pool them as
independent evaluations. The earlier window covers more seasons and rule
environments. The shorter one emphasizes recent games and offers fewer
weekly comparisons. Neither implies a choice of final holdout.

### Phase 2H calendar cross-check

Run `make fold-audit` and `make timing-audit` on the pinned A06 snapshot.
Match `weekly_boundaries.csv` and each policy in `retrospective_timing.csv`
by season and week. Check the study, snapshot, deadline, target count and
target-key hash. Compare the timing fitting-candidate count and hash with
the post-warm-up fields for the primary policy and the one-week gap fields
for sensitivity. Confirm that both policies keep identical history and
candidate memberships at Week 1.

In A14, all 241 weeks matched under both policies, including identical
memberships at all 14 season openers. The three preceding inner blocks
fell before their respective outer selection deadline for both candidates.

| Outer development years | Weeks | Targets | Weeks with a change in history | Withheld history links | Withheld fitting links |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017–2023 | 122 | 1,839 | 115 | 1,727 | 1,727 |
| 2022–2023 | 36 | 543 | 34 | 511 | 511 |

A withheld link counts one earlier game paired with one target week.
These counts describe the candidate join boundaries. Actual feature and
fitting eligibility still depend on the approved protocol.
The owner selected 2017–2023 for primary development evaluation and
2022–2023 as a breakdown of the same models' predictions for each policy.
Both calendar examples remain in the audit output to preserve the
rehearsal.

Inspect `artifacts/weekly_boundaries.csv` for UTC deadlines, counts and
SHA-256 hashes of sorted game IDs by role. `artifacts/draft_folds.csv`
lists the proposed inner and outer boundaries. The hashes permit comparison
of membership across runs without recording scores or sharing raw data.

## Retrospective timing choice

For the revised-data study, both candidate rules limit history to earlier
weeks and scheduled kickoffs strictly before the cutoff. The one-week delay
matches the [previous audit](HISTORICAL_COVERAGE.md). It removes the latest
in-season week and retains the previous season at Week 1.

| Proposed outcome history in week W | Candidate game–week links after warm-up | 2023 Week 2 example |
| --- | ---: | ---: |
| Through W−1 | 376,020 | 3,119 prior keys |
| Through W−2 | 372,853 | 3,103 prior keys |

The difference of 3,167 links across 211 weeks counts repeated eligibility
across weekly fits. It is not a count of independent observations. Both
rules gave exactly the same keys at every season opener. An initial trial
incorrectly removed the previous season's finale at Week 1. The corrected
rule has a regression test.

### Option C

**A10 · Adopted by the owner on 2026-12-22 UTC after `856a7c1`.**
Use W−1 as primary and W−2 for sensitivity. Neither recovers missing
publication histories or eliminates all revision bias. The sensitivity
analysis measures dependence on recent information. It cannot isolate
the effect of late corrections because it also removes legitimate news.

Run `make timing-audit` after ingestion. The [SQL views](../sql/local/timing.sql)
apply one policy to play and result keys. The [Python audit](../src/nfl_prediction_engine/timing.py)
compares membership with the earlier calendar, enforces one target per
game and policy, and records counts, key hashes, snapshot and SQL digest
in `artifacts/retrospective_timing.csv`. No scores enter this report.

| Verified membership | Primary | Sensitivity |
| --- | ---: | ---: |
| Weekly deadlines | 241 | 241 |
| Target games | 3,631 | 3,631 |
| Prior game links, including warm-up | 435,383 | 431,976 |
| Eligible play links, including warm-up | 54,814,967 | 54,386,962 |
| Candidate fitting links after warm-up | 376,020 | 372,853 |

All target keys and deadlines matched. History differed on 227 weeks.
Fitting keys differed on 211 because 2010 supplies history only.
All 14 openers matched. A link counts a game or play once for each
forecast week that may use it. These are repeated observations.

Use `timing_targets`, `timing_play_keys` and `timing_result_keys` on a
fresh read-only connection after `timing.install`. Always specify
`policy`, `forecast_season` and `forecast_week` for history. A fitting
row's `source_season` and `source_week` point to its original feature
boundary. Never rebuild that row with the later fit's history. No
outcome join or feature fitting was performed.

## Replay result availability

Run `make validation-audit` after the [pilot setup](PIPELINE.md#forecast-validation).
The [result check](../src/nfl_prediction_engine/result_checks.py) uses the
specific historical nfldata revision and its verified push time. The
[completion bound](PIPELINE.md#replay-completion-rule) comes from the
separate raw play version. A completed game can still lack a usable score.

The pilot requires one valid prior score pair per required game, no target
scores and no missing, extra or duplicate keys. It checks that the score
revision matches the schedule ID, hash and release time. As a conservative
audit check, the score file must be public at or after the verified final
state and no later than the deadline. An earlier file could carry an
in-progress score. This check may exclude an already final score whose
raw publication was delayed. It does not recover the first time a result
became available.

| Forecast | Prior score pairs in the schedule | Keys also checked for completion | Target scores |
| --- | ---: | ---: | ---: |
| 2022 W2 | 288 | 1 | 0 |
| 2023 W13 | 451 | 1 | 0 |
| 2023 W16 | 495 | 1 | 0 |

The 1,234 checks span overlapping histories. Only coverage counts and
references go to `artifacts/replay_result_coverage.csv`. The complete
join refuses partial coverage. Its success path was exercised on synthetic
outcomes only. No real labels entered a training set, no week was certified
for replay and no scores were published.

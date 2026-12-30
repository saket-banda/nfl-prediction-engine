# Research experiment log

This log records proposals, approvals, synthetic rehearsals and observed
results. Environment checks and synthetic tests establish engineering
behavior. Predictive performance comes from the scored cohorts identified
in each [study](RESEARCH_DESIGN.md).

## A11 · 2026-12-22 · Frozen parser on additional games

The [preselected sample](#coverage-sample) and parser were locked at
`76f713c`. Ran `make coverage-fetch` and `make coverage-audit`. All 45 files
matched their Git objects. Of 39 with verified completion bounds, 19 matched
all play checks, five had extra keys and 15 had unsupported plays. Six
others failed the completion check. Seven extra keys corresponded to spikes
in the processed versions. The [review](PIPELINE_REVIEW.md) separates the
original test from subsequent diagnostics. No rule changed after inspection.

Repeating the audits preserved all 19 local CSV hashes and nine ledger
assessments. No forecast batch, model run, holdout use or new approval.

## A10 · 2026-12-22 · Retrospective timing contract

The owner chose Option C after `856a7c1`. Repeated `make timing-audit`
on A06. Both policies preserved all 3,631 targets and 241 deadlines.
The delay removed 3,407 prior-game links including warm-up and 3,167
candidate fitting links excluding warm-up. The [full report](WEEKLY_BOUNDARIES.md#option-c)
reproduced byte for byte. Tested season openers, excluded events, late
kickoffs, drift in lag settings and denied score access. No fits or
performance analysis. Keep the 24-hour deadline and 2024–2025 reservation.

### Coverage sample

**Predeclared before inspecting additional files.** For the same A04
public raw revisions, check all 15 remaining regular games in the
preceding week of each pilot. The [45 Git objects](../config/coverage_sample.csv)
come from the historical schedule IDs and the corresponding Git trees.
Exclude all A05 examples. Freeze the A05 parser and play rules as of
`856a7c1`. Use the same dated comparators only for auditing. Require a
consistent final marker, a timely push, identical retained play keys,
dispositions, downs, possession and yards. Report retrieval failures,
unsupported cases and field discrepancies separately. Never replace a
game after seeing the result. No predictive comparisons or claims of
complete season coverage.

## A09 · 2026-12-22 · Weekly split and prior result checks

From A08 at `ab43897`, ran `make fold-audit` and `make validation-audit`.
All 241 weekly boundaries matched SQL on 3,631 target keys and 435,383
prior-game links. The [calendar rehearsal](WEEKLY_BOUNDARIES.md) counted
1,839 targets across 122 weeks for 2017–2023 and 543 across 36 weeks for
2022–2023. The windows overlap. An initial delay check crossed season
boundaries and excluded the previous finale at Week 1. Corrected it to
match A03 and tested that opening-week key sets agree. The final comparison
counted 376,020 versus 372,853 candidate links after the 2010 warm-up.

All three archived schedules contained the expected prior result keys.
Only one per window also had inspected completion evidence. Partial joins
were blocked. A positive join used synthetic data only. Six reports and
the six stored pilot assessments reproduced unchanged. No fitted folds,
MLflow runs, holdout use, performance claims or additional approvals.

## A08 · 2026-12-22 · Historical replay completion bounds

Following the owner decision on `c4f3180`, repeated `make validation-audit`
using the A04–A05 files and pinned receipts. The [replay audit](PIPELINE.md#replay-completion-rule)
accepted three upper bounds. All exact times stayed unknown. Three windows
remain blocked for 287, 450 and 494 unchecked prior games respectively.
These overlapping counts describe coverage work only. The earlier A07
records and timestamps survived. Repeating the audit reproduced the CSV
and all six ledger records without adding a duplicate.

Synthetic tests checked missing proofs, conflicting revisions, publication
at the deadline, live exclusion and preservation of exact times. A mutation
test initially tried to insert a generated column. Restricting that test
to writable columns exercised the append-only trigger again. `make check`
passed. The A06 snapshot identity was unchanged on `make verify-ingest`.
No training, performance evaluation or reserved-season access.

## A07 · 2026-12-22 · Frozen validation inputs and blocked pilots

Starting from A06 at `cf9534e`, ran `make slate-review`, `make pilot` and
`make validation-audit` offline. The [coverage report](PIPELINE.md)
records one inspected raw game for each of the 288, 451 and 495 prior-game
windows. None of the three inspected end markers had an exact timestamp.
All three stayed blocked. No real play version or batch entered selection.
Repeating the checks reproduced the CSVs and preserved the first block times.

Synthetic storage tests covered a newly discovered timely archive, a late
correction, conflicting retries, a missing season, a database restart and
attempts to backdate live inputs. The frozen version and plays stayed fixed.
Ran `make doctor` and `make check`. No MLflow runs, forecasts, model scores,
training, protocol approval or holdout access. Review the completion
evidence rule separately from the remaining coverage checks.

## A06 · 2026-12-22 · Reproducible retrospective ingestion

The owner chose Option B after `397d51f`. Used `make audit`, `make ingest`
and `make verify-ingest` with the A01 sources and A02 classification.
The [snapshot record](PIPELINE.md) covers all 3,631 fixtures and result
keys, 643,377 regular-season events and 456,018 eligible plays. A scan of
435,383 links between forecast weeks and prior games found zero current,
future or late games. All 241 deadlines passed the independent 24-hour
check. Both database files matched by SHA-256 on a clean second build.
Synthetic cases rejected corrupted files, invalid keys and changes during
ingestion. No model, feature selection, outcome analysis or holdout access.
The use of revised schedules and plays limits any eventual performance claim.

## A05 · 2026-12-21 to 2026-12-22 · Raw play reconstruction

Using the A04 deadlines at `c492ed3`, selected the latest scheduled kickoff
of the preceding week for each of the [three raw samples](../config/raw_pilot.json).
Ran `make pilot-fetch` and repeated `make pilot` offline. The [full report](SOURCE_VERIFICATION.md)
records 529 raw events, 495 processed events and 353 eligible plays on both
sides. The eligible keys, classifications, downs, possession and offensive
yardage agreed. The general yards field differed on 13 eligible plays.
Two processed versions were late and used for comparison only. Final
markers lacked precise end timestamps. All nine audit reports reproduced
byte-for-byte. The parser was developed on these examples. No full season
has been verified, no model was fitted and 2024–2025 remain reserved.

## A04 · 2026-12-21 · Public events and prior results

On the A03 baseline `01ebc5d`, selected 2022 W2 and 2023 W13 and W16 to
cover an early week, a gap and a timely processed comparison. The
[pilot](SOURCE_VERIFICATION.md) verified six public pushes by the 24-hour
deadlines using the [pinned event inventory](../config/push_evidence.csv).
Rescanned six local GH Archive hours with the push evidence module.
For 2023 W13 the 01:05 commit lacked a matching push in its hour. Used
the corroborated 00:55 revision. Ran `make slate-review`. All 45 target
fixtures were unscored. All 1,234 prior result checks matched, covering
767 distinct games. No season approval, training or holdout access.

## A03 · 2026-12-21 · Weekly source coverage and reporting delay

Ran `make history` after the [A02 cleaning rules](DATA_CONTRACTS.md) at
`cbab455`. The [weekly audit](HISTORICAL_COVERAGE.md) inspected 29
[RDS archives](../config/nflverse_history.csv). All passed the field and
play key checks. Including both Week 1 openers gave 5/36 processed candidates
at the draft deadline and 28/36 when omitting the last in-season week.
The 2020–2023 raw Git trees contained the required filenames in 64/71 weeks.
[Older file commit dates](../config/legacy_play_revisions.csv) fit 45/65
in-season windows. The screens differ in scope and evidence. Keep the
draft cutoff and seek independent publication evidence. Repeated reports
matched byte-for-byte. No training, holdout analysis or protocol change.

## A02 · 2026-12-21 · Play definitions and version tests

Ran `make audit` and `make play-review` with the [A01 files](../config/nflverse_audit.json).
The [proposed rules](DATA_CONTRACTS.md) retained 456,018 of 643,377 events.
All 13 overlapping flags were counted once. Checking deletion status removed
one more record than the A01 diagnostic. Test fixtures covered late updates,
retrieval after publication, missing history, conflicting retries and ties.
The version selector uses supplied evidence. No production snapshots, model
runs, holdout records or outcome-based choices were involved.

## A01 · 2026-12-20 · Data audit only

The [source audit](NFLVERSE_AUDIT.md) used the [development manifest](../config/nflverse_audit.json)
and [archive index](../config/nflverse_archive_index.csv) with `make audit`.
All 3,631 regular-season game IDs matched. Franchise aliases accounted for
350 differences. Only 3 of 34 screened weeks in 2022–2023 had a candidate
archive by the proposed cutoff. Earlier years predate the dated inventory.
We also ran `scripts/check_archives.py` with the [three pinned snapshots](../config/nflverse_candidates.json).
All expected prior games were present. On five fields, 22, 16 and 19 shared
play rows differed respectively from current files. The two 2023 windows
overlap. Seek more version evidence before replay. Both approvals are pending.
There was no training, MLflow run, holdout inspection or predictive comparison.

## Planning update · 2026-12-20 · No run

The nine-phase plan adds an alternative split with validation in 2022–2023
and final testing in 2024–2025. Keep both 2024 and 2025 outside exploration
until the owner resolves this choice. The original P01 window below is
retained for comparison. Its 2024 development period is suspended. The
[revised proposal](RESEARCH_DESIGN.md) also separates the comparison of
search strategies from P01's comparison of feature additions. No choice is
frozen and neither approach has been evaluated.

## P01 · 2026-12-20 · Draft comparison for review

**Unapproved and unexecuted.** This entry records proposals only. No data
versions, scores or model runs exist. Annotate changes here before locking a
separate approved protocol against a specific commit.

| Item | Candidate rule |
| --- | --- |
| Hypothesis | Combining hierarchical discovery and matchup products lowers per-game log loss versus baseline team statistics. |
| Forecast | Regular-season home win, ties included in the negative class. Freeze each slate 24 hours before its first scheduled game. |
| Source status | [nflverse schedule and play versions](DATA_SOURCES.md) require historical availability evidence. Season coverage is unverified. |
| Time windows | Warm up in 2010. Start training in 2011. Evaluate 2017–2024 in development. Reserve 2025 for one locked replay. |
| Controls | Same games, as-of inputs, weekly expanding fits, L2 logistic regression and three penalty choices per candidate. Annual selection on three past seasons. |
| Search | Eight prior games. Two early-down groups, at most one deeper comparison, 30-play fallback. Four fixed matchup products. [Full rules](RESEARCH_DESIGN.md). |
| Decision | Primary HM minus B. Candidate practical cutoff −0.005. Require the upper 95% interval endpoint below it to prefer HM. Use paired three-week blocks, 10,000 draws and seed 42. |
| Diagnostics | Brier score, calibration with counts, selection stability, coverage, per-season differences, component comparisons and two- and four-week sensitivity. |

Pending owner review of the forecast, coverage contingency, search limits and
threshold. Both approvals in the [project plan](../PROJECT_PLAN.md) are still
required before any training. If sources force a change, revise the protocol
before measuring performance.

## How to record a comparison

Copy the template below for each planned comparison. Commit the plan before
running it. Link each MLflow run to the comparison ID and record its actual
code commit at execution. Append results, failures and dated corrections.
Preserve the original hypothesis and include inconclusive or abandoned runs.
Keep confidential data and credentials out of this log.

### Template

**Plan**

- Comparison ID, UTC date, owner and question
- Methodology and pipeline approval references
- Hypothesis, primary contrast, direction and minimum meaningful improvement
- Target, population, cutoff, source snapshots and data exclusions
- Development window, fold boundaries, final holdout and weekly update rule
- Feature definitions, learner, controls, search space, budget and seeds
- Primary and secondary scores, uncertainty method and decision rule

**Execution**

- Start and end times in UTC, status and MLflow run IDs by arm
- Git commit, environment lock or runtime, command and resolved configuration
- Data and feature versions, fold manifest, quality and leakage checks
- Deviations, failures, missing predictions and artifact references

**Evidence and decision**

- Game counts, per-fold and aggregate scores, paired contrasts and intervals
- Holdout access date and results, if authorized and evaluated
- Interpretation, limitations, alternative explanations and next decision

## A12 · Freeze Phase 2G rules and sample · 2026-12-22 UTC

Retain A11 as the regression set. Test overtime final states, interception
stat 19 with matching text, stat 10 rushes with unspecified type, past-tense
spikes and reconciled single laterals in raw_v2.py. Reject ambiguity.
Before opening additional raw files, select every game two weeks before
the two 2023 pilot deadlines from their pinned schedule and raw trees.
Weeks 11 and 14 give 14 and 15 games. The 2022 pilot has no Week 0.
Use exact equality of nonempty eligible key sets and disposition, down,
possession and yards for every key. Count failures in the game denominator.
Report completion separately. These games share seasons and sources with
development examples. No general accuracy claim or replay admission follows.

## A13 · Phase 2G comparison · 2026-12-22 UTC

Starting at `c055eb1`, ran `make coverage-audit`, `make parser-fetch` and
`make parser-review`. The original audit reproduced 19/45 exact games.
V2 matched 41/45 on the examples used for repair, with two disagreements
and two unsupported games. On the preselected new sample it matched 24/29,
with five unsupported games. The [per-week review](PIPELINE_REVIEW.md#phase-2g-parser-review)
records remaining coverage gaps. Two offline runs produced identical CSV
hashes. No parser changes followed inspection. No fitting, prediction,
model comparison, MLflow run or change to replay eligibility.

## A14 · Phase 2H calendar and pipeline review · 2026-12-23 UTC

Starting at `0103799`, ran `make audit`, `make ingest`,
`make verify-ingest`, `make fold-audit` and `make timing-audit` on the
verified cache. On the existing A06 snapshot, matched study, snapshot,
UTC deadlines, target membership and candidate fitting membership across
all 241 weeks for both timing policies. The prior-season history stayed
identical at all 14 Week 1 deadlines. Both outer calendar examples
reconciled to their weekly keys and preceding inner blocks. See the
[key cross-check](WEEKLY_BOUNDARIES.md#phase-2h-calendar-cross-check).

Re-ran `make validation-audit`, `make coverage-audit` and
`make parser-review`. The baseline replay checks stayed blocked in all
three weeks. A11 reproduced 19/45 exact matches and A13 reproduced 24/29
exact matches on its preselected new games. The
[closing review](PIPELINE_REVIEW.md#phase-2h-pipeline-review) records
unconfirmed histories and scope by source. These are coverage findings.
`make check` passed 217 tests and 15 subtests.

The owner confirmed Option C, selected 2017–2023 for the primary
retrospective development evaluation and 2022–2023 as a breakdown of
the same predictions, and deferred broader raw collection. Both approvals
remain pending. There was no holdout access, model fit, performance
measurement or MLflow run.

## P01 · 2026-12-23 · Revised development protocol for approval

The owner approved the retrospective pipeline at `0e7c20b` for local
revised-data development and selected P01 as the first experiment. The
[revised protocol](RESEARCH_DESIGN.md) is proposed for separate
methodology approval.

| Item | Proposed rule |
| --- | --- |
| Hypothesis and controls | The combination of situational features and matchup products lowers paired game log loss relative to broad team form. Use B, H, M and HM under L2 logistic regression. Include a training home-win-rate reference. |
| Target and data | Designated home win, with ties coded zero, on the pinned A06 regular-season snapshot. Include neutral site. Use eight eligible games per team for point margin and pass/run efficiency. Omit rest. |
| Calendar and timing | 2010 warm-up, fitting labels from 2011, outer evaluation in 2017–2023, and 2022–2023 as a breakdown of those predictions. One UTC deadline 24 hours before the weekly opener. Apply both Option C policies as specified. |
| Selection and fitting | Three preceding inner seasons, three L2 settings, at most three hierarchical group comparisons and four fixed matchup products. Freeze features and penalties annually and fit coefficients and scaling weekly on eligible earlier rows. |
| Coverage and scoring | Match evaluation game keys across arms and policies. Pause on missing core inputs or forecasts. Paired game-weighted log loss is primary, with game pairs kept together in a season-stratified week-block bootstrap. Report Brier score and calibration as diagnostics. |
| Adoption and holdout | Compare development results with a threshold of 0.005 log-loss units per game. The proposed adoption rule uses the upper interval endpoint on a separately approved locked final evaluation. Keep 2024–2025 sealed. |

During the pre-approval review, a read-only fixture key check counted
3,375 target games from 2011–2023. Both teams had at least eight eligible
prior games at every target under either Option C policy. This check
used neither scores nor play-level values. Feature-value coverage and
training-join cardinality still need checks when those steps are built.
No execution, model runs or performance evidence accompany this plan.

## P01 · 2026-12-23 · Owner methodology approval

The owner explicitly approved the P01 retrospective development
methodology at `f3da676`. The local revised-data pipeline approval
references `0e7c20b`. Phase 3 can begin with the candidate register,
feature coverage and chronological join checks under the approved
protocol. Final evaluation and deployment scope still require separate
review. The 2024–2025 seasons remain sealed. No model run occurred.

## P01 · 2026-12-23 · Phase 3A coverage and chronological joins

Verified the Phase 3 GitHub handoff at `93c6ea0`, the revised pipeline
approval at `0e7c20b` and methodology approval at `f3da676`. Recorded
the [candidate register](P01_CANDIDATES.md) and ran `make p01-audit` on
the verified A06 snapshot. Each Option C policy returned 3,375 complete
feature rows across 2011–2023, including all 1,839 outer targets and 543
keys in the recent-period subset. There were zero subgroup fallbacks.
The audit checked 376,020 primary and 372,853 sensitivity fitting links
using each game's own feature deadline. Counts describe links across
weekly windows and can include the same game many times.

The first run of the synthetic duplicate-key case recreated a temporary
view as a persistent view and failed before exercising the duplicate
check. Recreating it in the temporary schema let the test exercise the
intended guard. The synthetic join tests also cover the postponed kickoff
at the deadline, missing labels and history, franchise-relative margins,
pooled rates, subgroup fallback and a feature supplied under the wrong
deadline.

The audit CSVs matched byte for byte on retry. `make verify-ingest`,
`make fold-audit` and `make timing-audit` passed on the pinned cache.
`make check` passed 223 tests and 15 subtests.

The audit used revised prior scores for margins and read fitting labels
for join checks. It did not fit scaling, select candidates, create
forecasts, analyze outcomes, measure performance or start an MLflow run.
Both reserved seasons stayed sealed. Phase 3 exploration continues with
candidate redundancy and baseline rationale.

## P01 · 2026-12-23 · Phase 3B redundancy and baseline rationale

Starting at `79a7a4c`, ran `make p01-redundancy` on verified A06. Used
the same 1,839 outer feature keys for each Option C policy and took the
543 recent keys from those rows. Counted distinct values and computed
351 signed Pearson correlations among the 27 unscaled inputs for each
pooled window and each individual season, separately by policy.
The 0.90 absolute-correlation flag is descriptive. No column was
constant and no pair reached the flag in any of the checked windows.
The strongest pooled correlations were between passing offense and
point margin. The strongest absolute correlation involving an H
contrast was about 0.114 in either policy across 2017–2023 and about
0.298 primary and 0.306 sensitivity in the recent subset.

The [candidate register](P01_CANDIDATES.md#redundancy-and-baseline-rationale)
documents what the B learner and the training-rate reference control
for. The diagnostic used eligible prior scores for margin and did
not join target labels. No features were pruned. No fold scaling,
interaction products, fitting, prediction, scoring, MLflow run or
holdout access occurred. The audit is descriptive and does not measure
the gain from adding a feature. Phase 3 exploration is complete.

`make check` passed 225 tests and 15 subtests. `make audit` passed on the
pinned source cache. `make p01-audit` and `make p01-redundancy` reproduced
both coverage CSVs and both redundancy CSVs byte for byte.

## P01 · 2026-12-23 · Phase 4A synthetic selection and fitting

Verified GitHub branch tip `03c92b9` and checked the recorded pipeline and
methodology approval revisions. Built on the existing local selection
draft. Exercised the three-season inner selection and weekly refits with
an injected deterministic learner and in-memory synthetic fixtures and
scores. Each trial fixes its inner predictions before scoring them for
selection. An earlier validation game's label can enter a later weekly
fit only through the existing Option C views.

Nine synthetic cases cover the pooled per-game loss calculation, the
regularization tie-break, a hierarchy tie, a pooled improvement in only
one season, parent and child decisions, fold-local population scaling,
constant columns, the neutral-site flag and the four fixed products.
The weekly checks cover shared targets and deadlines, frozen settings,
Week 1 carryover, the sensitivity gap, a kickoff exactly at a cutoff,
missing target features and reserved-season rejection. The first test
run exposed incorrect test expectations for trial counts, sorted labels
and the neutral-site position in the design vector. Those expectations
were corrected and the cases rerun.

`make check` passed 234 tests and 15 subtests. `make fold-audit` and
`make timing-audit` passed on the pinned cache. They confirmed 122 outer
weeks with 1,839 targets, including 36 recent weeks with 543 targets,
and matched the Option C boundary counts without reading scores.

No A06 model was fit, no MLflow run started and no holdout data was
accessed. The real L2 logistic learner, durable fold and prediction
records, and the development comparison are pending.

## P01 · 2026-12-23 · Phase 4B learner and durable run records

Verified the Phase 4A base at GitHub revision `57c11b9`. Implemented
scikit-learn 1.8.0 binary L2 logistic regression with an intercept and
the approved inverse-strength grid `C = 0.01, 0.1, 1`. The L-BFGS solver
uses a fixed tolerance and iteration limit. A convergence warning
fails the fit. No random seed is needed by this solver. Synthetic cases
checked the penalized first-order condition at all three strengths and
recovered the class prevalence in an intercept-only fit.

Verified that a separate SQLite connection could read complete inner
trial predictions before the last evaluation label was opened. A reopened
run used the stored annual selection to forecast the weekly slate.
Synthetic checks covered both Option C windows, durable own-week keys,
identical retry timestamps, failed selection recovery, conflicting
forecasts, changed run metadata, paired target mismatches and reserved
season rejection. During verification, the append-only test left a
failed write transaction open. Wrapping that test write in a transaction
context allowed the following metadata test to reach its intended check.

`make install`, `make doctor` and `make check` passed. The full suite
passed 241 tests and 15 subtests. `make ingest` and `make verify-ingest`
confirmed the existing A06 snapshot. `make fold-audit` and
`make timing-audit` reconfirmed the pinned calendar, including 1,839
outer targets and the 543-game recent subset. All fitted probabilities
in this checkpoint used synthetic data. No A06 fit, MLflow run, outer
scoring or holdout access occurred.

## P01 · 2026-12-23 · Planned A06 development execution

Use the P01 approvals at `0e7c20b` and `f3da676` and the verified
Phase 4B base `fd3c4ed`. Test whether HM lowers paired per-game log
loss against B in Option C primary. The comparison uses the earlier-week
lag as a sensitivity test, the same targets for every arm, annual
L2 selection on three preceding seasons, and weekly expanding refits.
Use the pinned A06 schedule, with one UTC cutoff 24 hours before the
weekly opener. The 2022–2023 results are a subset of the 2017–2023
predictions. Keep 2024–2025 sealed.

Check all persisted prediction keys and cutoffs against the audited
outer calendar before evaluating. Use the registered grid and group
budget. Report paired log-loss differences, Brier scores, five calibration
bands and the circular season-stratified week bootstrap with 10,000
draws and seed 42. Use the 0.005 natural-log-unit threshold for context.
Report the other arm contrasts as exploratory. Keep the adoption rule
for a separate final evaluation. Track each policy and arm in local
MLflow and preserve the run ledger and aggregate evidence in ignored
local storage. Execution status and run IDs will be appended after the run.

## P01 · 2026-12-23 · A06 development results

Ran `p01-a06-development-01` at Git revision
`e5e99136b27f467a6a83fea20b7cc29683e44441` from 06:11:35 to 06:15:02 UTC.
The snapshot was
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Used the pinned L2 learner with one BLAS thread and local MLflow 3.19.0.
The local directory `artifacts/p01/p01-a06-development-01/` holds the
source manifest, dependency versions, SQLite prediction ledger, annual
selections, aggregate results and MLflow tracking database.

Before outer scoring, the runner verified that all five arms in both
policies had the same game IDs and cutoffs as the 122 audited weeks.
The recent slice reused 543 of the 1,839 predictions per arm and policy.
Independent checks matched all 346 recorded folds to the timing audit's
target and fitting key hashes and recalculated the primary contrast for
both periods and policies. There were no recorded fitting failures or
target subgroup fallbacks. `make fold-audit` and `make timing-audit` passed.

| Policy and period | Games | B log loss | HM log loss | HM minus B | 95% interval, three-week blocks |
| --- | ---: | ---: | ---: | ---: | --- |
| Primary, 2017–2023 | 1,839 | 0.646564 | 0.649480 | +0.002916 | [+0.000684, +0.005161] |
| Sensitivity, 2017–2023 | 1,839 | 0.649001 | 0.651882 | +0.002881 | [+0.000348, +0.005470] |
| Primary, 2022–2023 | 543 | 0.649004 | 0.653025 | +0.004021 | [+0.001518, +0.006564] |
| Sensitivity, 2022–2023 | 543 | 0.648604 | 0.654357 | +0.005752 | [+0.002751, +0.009090] |

Positive differences favor B. Both two- and four-week block intervals
also favored B in each window. B had the lowest pooled log loss and
Brier score among the five arms under either policy. On the primary
policy, the pooled exploratory H-minus-B and M-minus-B contrasts were
+0.001601 and +0.001297. The hierarchy kept early-down passing for 2018
and 2019 under both policies, and early-down rushing for primary 2021
and sensitivity 2017. No first-down child passed. In 2022–2023, H
equaled B and HM equaled M under both policies.

The run gives no development evidence of the prespecified 0.005 log-loss
improvement for HM. The block intervals condition on the forecasts and
the revised development calendar. Keep the 2024–2025 holdout sealed
and leave final evaluation and adoption for separate review.

| Policy | B | H | M | HM | Reference |
| --- | --- | --- | --- | --- | --- |
| Primary | `c0f2b73dddc3400fa5354067860ab27a` | `e8a7d631bd8f481d800a0690eb1fbb15` | `1a157d684bc9489da08235c331e8cf87` | `695c2a8c13604f80a6fbe64cfa0e23a0` | `ba010ac275044c40af003f5287383efe` |
| Sensitivity | `a14abdc02976401da8349ebe5d966d4c` | `e9faddd271ca4da583cfa2296990559e` | `ab4a03edf1d84c6d862e2d5dbfc34c35` | `d878dd6ef2f24fc3aae2b0c9bc2a2757` | `3978381517a7471cb08027070be00a7e` |

All 10 MLflow runs finished. The tracking API confirmed their revision
and snapshot tags, metrics and four registered artifacts per run. No
holdout, replay or live evaluation ran.

## P01 · 2026-12-23 · Owner decision and draft final evaluation

After reviewing `167673d` and the season-level results, the owner asked
to carry B forward, defer the follow-up comparison and draft the locked
final evaluation for review. B led on pooled log loss and Brier score
under both timing policies. The [draft protocol](P01_FINAL_EVALUATION.md)
proposes a fixed A06 fit, an A06 home-win-rate reference, and weekly
updates to team form. Proposed approvals include cutoff-scoped use of
earlier holdout scores for point-margin inputs and the B-minus-reference
decision rule. No new fits, reserved-season access or final-methodology
approval occurred.

## Model B · Planned development engine rehearsal

The owner redirected work toward an operational B baseline and focused
challengers. Reuse the approved A06 retrospective pipeline and the approved
P01 B inner selection and weekly fitting rules under Option C primary.
The rehearsal checks packaging and forecast equivalence on the same 122
outer weeks and 1,839 target games. It keeps 2024–2025 sealed.

Require complete pinned slates, preserved fit identities and probabilities
matching the existing primary B ledger within absolute tolerance 1e-12.
Run the full calendar once after synthetic checks, with retries only to
diagnose execution failures. Report pooled and recent-subset log loss,
Brier score, five calibration bands, and winner accuracy among decided
games. Assign exact 0.5 forecasts to the designated home team for the pick.
Count ties separately and keep ties as non-home-wins in probability scores.
The rehearsal tests the interface and measures existing development
predictions. It introduces no challenger or new feature search.

## Model B · Verified development engine rehearsal

Ran `b-a06-rehearsal-01` at
`625258075335dee39d1f2ec34d463d20f8dd3456` against the existing A06 snapshot
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Used the approved primary Option C weekly fits, the P01 L2 grid,
scikit-learn 1.8.0 and one BLAS thread. The learner and selection were
deterministic. Local MLflow 3.19.0 recorded finished run
`2bfa03263de64934984a98b34c52ba89`. The ignored run folder contains
the models, forecasts, summary, tracking database and an independent
`rehearsal_verification.json` report.

| Period | Targets | Correct / decided | Ties | Winner accuracy | Log loss | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2017–2023 | 1,839 | 1,142 / 1,832 | 7 | 62.34% | 0.646564 | 0.227360 |
| 2022–2023 subset | 543 | 329 / 541 | 2 | 60.81% | 0.649004 | 0.228684 |

The full development calibration bands, from lowest to highest, had mean
probabilities of 16.25%, 33.13%, 50.89%, 68.64% and 84.52%, versus observed
home-win rates of 22.22%, 32.24%, 49.32%, 66.86% and 79.35%. The band counts
were 18, 304, 734, 691 and 92. The recent period is a subset of the same
forecasts. These are retrospective results on revised data.

Independent checks matched 122 model identities, fitting key hashes,
target slates and cutoffs against the original primary P01 ledger. The
maximum per-game probability difference was 2.22e-16. Standalone run
`b-a06-slate-01` fit 2023 Week 18, scored all 16 games in another process,
and retried the same score successfully. Its fit and predictions matched
the rehearsal after excluding generation time. No rehearsal execution
failures were recorded.

`make doctor`, `make check` (248 tests, 15 subtests), `make fold-audit`,
`make timing-audit` and `make validation-audit` passed. Validation still
reported three blocked replay windows and zero frozen replay batches.
The rehearsal read no reserved seasons and produced no verified
prospective forecast. The next proposed experiment is a small chronological
Elo benchmark against B on matched A06 slates under a reviewed protocol.

## Elo benchmark · Draft for approval

The [draft protocol](ELO_BENCHMARK.md) proposes a results-only comparison
against the frozen B and home-win-rate forecasts. It uses the same primary
A06 targets and closes the search after three prespecified K settings
and one complete outer comparison. It records the paired log-loss
advancement rule and secondary winner accuracy, Brier and calibration
metrics. Methodology and pipeline scope are pending review. No Elo fit,
run ID, performance result or reserved-season access occurred.

## Elo benchmark · Owner approval

On 2026-12-23 UTC, the owner explicitly approved the methodology and
reuse of the A06 pipeline at `5f064be`. The approval covers the
registered development benchmark and its advancement rule. The
2024–2025 holdout remains sealed.

## Elo benchmark · First attempt stopped at cutoff verification

Run `elo-a06-01` at `d058f38` recorded failed MLflow run
`8fe31a18ffa647df945e392966bfe8e2`. The first outer opener check
compared the timing audit's `+00:00` string with the pinned calendar's
equivalent `Z` string. It stopped before any Elo forecast, annual
selection or outcome scoring. The failed attempt is retained locally.
The retry compares parsed UTC instants while preserving the pinned
timestamp in the artifacts. The approved data, rules and targets stay
the same.

## Elo benchmark · Verified A06 result

Completed `elo-a06-02` at
`9fe8f388dddea035ff2d5ccdc12a8f8eccf6b02a` on 2026-12-23 UTC after the
cutoff-format correction. Snapshot
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
The provenance file records the runtime and fingerprints the frozen
comparators. Local MLflow run `e608fec777334b7da9e2a541ec5f0c23`
finished. This was the only completed outer comparison.

| Arm, 2017–2023 | Games | Winner accuracy | Log loss | Brier |
| --- | ---: | ---: | ---: | ---: |
| Elo | 1,839 | 62.72% (1,149 / 1,832) | 0.645874 | 0.227037 |
| Model B | 1,839 | 62.34% (1,142 / 1,832) | 0.646564 | 0.227360 |
| Training home-win rate | 1,839 | 54.53% (999 / 1,832) | 0.690190 | 0.248518 |

All probability scores include the seven ties. Elo minus B was
**−0.000690** log-loss units per game, with a three-week-block 95%
interval of **[−0.012114, +0.010450]**. Elo beat the home-win-rate
reference by 0.044316 log-loss units per game. The 2022–2023 subset
had Elo minus B **+0.007680**, favoring B on those 543 games.
The outer-season contrasts vary in sign. In every outer season,
inner selection picked K=40, the upper edge of the registered grid.

Elo's five calibration bands had mean probabilities of 17.21%, 32.56%,
50.66%, 68.76% and 84.18%, versus observed home-win rates of 28.57%,
33.69%, 47.52%, 66.85% and 79.35%. Counts were 14, 279, 745, 709 and 92.
The full local report provides all arm calibration bands and season
and recent-period breakdowns.

Independent verification matched 173 rating-history slates to the pinned
eligibility rule, all seven annual selections to their eligible inner
predictions, and 1,839 outer keys to 122 audited slates. It recomputed
probability scores, winner accuracy and the 10,000-draw paired interval
with seed 42. The ignored `artifacts/elo/elo-a06-02/` folder retains
the report, verification, forecasts, histories, annual choices and MLflow
database. The failed attempt remains separate. `make check` passed 251
tests and 15 subtests. The fold, timing and privacy checks passed.

**Decision under the approved rule.** Elo did not advance. The point
improvement was below 0.005 and the interval included zero. Keep B as the
engine candidate and Elo as a benchmark. The registered comparison is
closed, including the K grid. These are revised retrospective results.
Neither reserved season was accessed, and no prospective forecast ran.

## Recency-weighted team form · Draft for approval

The [draft protocol](RECENCY_WEIGHTED_FORM.md) tests recency weighting on
the same eight prior team games as B. It proposes two half-lives crossed
with the three existing L2 strengths, one chronological outer run on
matched A06 slates, and the paired log-loss advancement rule. Methodology
and pipeline scope are pending review. No recency fits, metrics or
reserved-season access occurred.

## Recency-weighted team form · Owner approval

On 2026-12-23 UTC, the owner approved the recency-weighted protocol and
reuse of the A06 pipeline at `2910c74`. The approval covers the six
settings, chronological development comparison and advancement rule.
The 2024–2025 holdout remains sealed.

## Recency-weighted team form · Verified A06 result

Completed `recency-a06-01` at
`010d5768d08ee21beaa80830c40b6cdf48fe74cf` on 2026-12-23 UTC against
A06 snapshot `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Local MLflow run `4bbba15fe86e46c8840ba0966ee0a965` finished. The
deterministic L2 fits used scikit-learn 1.8.0 and one BLAS thread.
The provenance file records dependencies, source and comparator
fingerprints, and the approved budget. No execution retry was needed.

| Arm, 2017–2023 | Games | Winner accuracy | Log loss | Brier |
| --- | ---: | ---: | ---: | ---: |
| Recency-weighted B | 1,839 | 61.74% (1,131 / 1,832) | 0.647292 | 0.227882 |
| Frozen Model B | 1,839 | 62.34% (1,142 / 1,832) | 0.646564 | 0.227360 |

There were seven ties. Recency minus B was **+0.000728** log-loss
units per game, with a paired three-week-block 95% interval of
**[−0.002567, +0.004013]**. The 543-game recent subset favored B on
log loss by 0.003876. The season-level log-loss differences favored
recency in 2017–2019 and B in 2020–2023. Inner selection chose a
four-game half-life in every outer season. The selected C was 0.1 in
2017, 1.0 in 2021, and 0.01 in the other five seasons.

Recency's five development calibration bands had mean probabilities
of 15.79%, 32.89%, 50.66%, 68.27% and 84.67%, versus observed home-win
rates of 22.22%, 33.69%, 47.99%, 66.33% and 83.70%. Counts were
18, 282, 746, 701 and 92. The local results include both models'
bands and the seasonal breakdowns.

Independent verification reconstructed 224 ordered weekly feature
histories from pinned fixtures, matched 173 fitting-fold hashes to
the timing audit, and recomputed selection from all six inner
settings for each outer year. It checked 122 outer slates with
1,839 matched keys and reproduced the metrics and paired interval
from saved predictions. The ignored `artifacts/recency/recency-a06-01/`
folder contains the evidence and tracking database. `make check`
passed 253 tests and 15 subtests. The source, P01 coverage, fold, timing
and privacy checks passed.

**Decision under the approved rule.** Recency-weighted B did not advance.
It missed the 0.005 improvement criterion and its confidence interval
crossed zero. Keep B as the engine candidate and close the registered
comparison. These are revised retrospective results. Neither reserved
season was accessed and no prospective forecast ran.

## Opponent-adjusted team strength · Draft for approval

The [draft protocol](OPPONENT_ADJUSTED_STRENGTH.md) proposes adjusting B's
point margins by a shrunken measure of each prior opponent's pregame
strength. It uses the same primary A06 slates, two correction strengths
and the existing three L2 settings. It carries forward the paired
log-loss advancement rule. Methodology and pipeline scope are pending
review. No fit, outcome evaluation or reserved-season access occurred.

## Opponent-adjusted team strength · Owner approval

On 2026-12-23 UTC, the owner explicitly approved the opponent-adjustment
methodology and reuse of the A06 pipeline at `9c24b18`. The approval
covers the six settings, chronological comparison and advancement rule.
The 2024–2025 holdout remains sealed.

## Opponent-adjusted team strength · Verified A06 result

Completed `opponent-a06-01` at
`35cac59589c7b0e7155a3217c38593cd92526742` on 2026-12-23 UTC against
A06 snapshot `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Local MLflow run `82db8edb81b045acabb215c5f61fb3a5` finished. The
deterministic L2 fits used scikit-learn 1.8.0 and one BLAS thread.
The provenance records the code and source revisions, comparator
fingerprints and approved settings. No execution retry was needed.

| Arm, 2017–2023 | Games | Winner accuracy | Log loss | Brier |
| --- | ---: | ---: | ---: | ---: |
| Opponent-adjusted B | 1,839 | 62.83% (1,151 / 1,832) | 0.646957 | 0.227462 |
| Frozen Model B | 1,839 | 62.34% (1,142 / 1,832) | 0.646564 | 0.227360 |

The probability scores include seven ties. Opponent-adjusted B minus B
was **+0.000393** log-loss units per game with a paired three-week-block
95% interval of **[−0.000712, +0.001465]**. In the 543-game recent
subset, the difference was +0.000168 and the adjusted model picked nine
more winners. Season-level log-loss differences favored the adjustment
in 2017, 2019 and 2022. Inner selection picked a correction of 1.0 in
2018 and 2022 and 0.5 in the other five outer seasons. The settings file
records every tested pair and chosen L2 strength.

The adjusted model's five development calibration bands had mean
probabilities of 16.33%, 32.95%, 50.85%, 68.70% and 84.86%, versus
observed home-win rates of 26.32%, 33.89%, 48.64%, 67.05% and 76.14%.
Counts were 19, 298, 736, 698 and 88. The local results include the same
breakdowns for B and for each period.

Independent verification reconstructed the focal histories for 224
slates and checked 6,974 opponent histories across 3,489 source games.
It rebuilt the shrinkage calculation, matched 173 fitting-fold hashes,
verified all six inner settings and seven annual selections, and
recomputed the metrics and paired interval from the 122 stored slates.
The ignored `artifacts/opponent_adjusted/opponent-a06-01/` folder holds
this evidence and the tracking database. `make check` passed 255 tests
and 15 subtests. The P01 coverage, fold, timing and privacy checks passed.

**Decision under the approved rule.** Opponent-adjusted B did not
advance. Log loss increased and the paired interval crossed zero.
Keep B as the engine candidate and close the registered comparison.
Both reserved seasons remain sealed. These are revised retrospective
results.

## Phase 4 · Owner decision and closeout

On 2026-12-24 UTC, after reviewing `4f5afe4`, the owner closed Phase 4
with Model B as the candidate and deferred both starting-QB coverage
and the bounded XGBoost comparison. No new experiment was run for the
closeout. P01's combined challenger, Elo, recency weighting and opponent
adjustment each missed their registered criteria for advancing over B.
The Model B development rehearsal remains the verified local baseline.

QB coverage can be reconsidered when a timestamped source supports
cutoff-scoped player identity. XGBoost remains a separate future
model-family comparison. The next phase prepares the B-only final
evaluation and restricted pipeline for approval. Final methodology,
pipeline and holdout access remain pending. The 2024–2025 seasons
remain sealed.

## Phase 6 · B-only final evaluation draft for owner review

The [protocol](P01_FINAL_EVALUATION.md) proposes one fixed A06 fit per
Option C policy and B minus a fixed training home-win rate as the paired
contrast. The primary evidence rule uses the latest eligible week and
the upper endpoint of its three-week-block 95% interval. Weekly feature
histories can use eligible prior holdout scores. Both seasons stay
excluded from the fits, reference rates and penalty selection.

The [restricted pipeline plan](P01_RESTRICTED_PIPELINE.md) specifies a
separate source lock, forecast history access by policy and slate, a
coverage gate, and a complete forecast seal before evaluation scoring.
The existing A06 scorer remains bound to development slates. This
checkpoint produced review documents. No final fit, reserved-source
discovery, data access, coverage results, scores or run IDs were produced.
The three owner approvals remain pending.

## Phase 6 · Owner approval for final evaluation

On 2026-12-24 UTC the owner explicitly approved the final methodology,
the restricted pipeline and 2024–2025 holdout access at `a5befb8`.
The approved sequence rehearses the controls and freezes and independently
verifies both A06 fits before intake. The decisions are recorded in the
[project plan](../PROJECT_PLAN.md#approval-record).

The synthetic rehearsal passed 16 tests of the local controls. It covered
approval and fit seals, missing and duplicated input rows, result
orientation, strict kickoff eligibility, Week 1 and the prior-week lag,
future-row isolation, interrupted and conflicting writes, and the
complete-ledger requirement before opening evaluation results.
`make check` passed 271 tests and 15 subtests. The pinned A06 fold and
timing audits passed. The fixture rehearsal establishes control behavior
on synthetic inputs.

## Phase 6 · Verified A06 final fit freeze

Completed `b-a06-final-freeze-01` on 2026-12-24 UTC using
execution revision `ea030d36f098623330b2fcfe6a67643a75c0e1d9` and
pinned A06 `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
The execution used Python 3.14.6, scikit-learn 1.8.0 and one BLAS thread.
The local provenance records the approved scope, package versions,
solver settings and fixed grid. The L2 solver used no random seed.

| Policy | Inner games per setting | Fixed fit games | Selected C | Reference home-win rate | Local MLflow run |
| --- | ---: | ---: | ---: | ---: | --- |
| Primary | 815 | 3,375 | 0.01 | 55.4963% | `37bea43789b348319cfe96f869646cae` |
| Sensitivity | 815 | 3,375 | 0.01 | 55.4963% | `31f168e0b53347908fcafaffe04151eb` |

The verifier derived all 54 inner weeks and fit keys per policy from the
pinned A06 fixtures, reproduced the selection from persisted probabilities,
and checked the frozen training membership, own-week cutoffs, scalers,
references and L2 objective gradients. Maximum absolute gradients were
5.59e-9 and 8.10e-9 for primary and sensitivity. Both MLflow runs finished.
The verified seal and its inputs are local under
`artifacts/p01-final/b-a06-final-freeze-01/`. The seal SHA-256 is
`23a7e9373510e94294299e4902573a8cb61fc165234211a08076cc1863a7dbd0`.
The intake approval and fit-seal checks passed without accessing either
reserved season. Exact restricted asset identities, coverage and the
comparison of A06 fit membership against the actual first 2024 cutoff
remain pending. No holdout forecasts or outcome scores were produced.

## Phase 4 · Dynamic scoring screen

The [registered screen](DYNAMIC_SCORING.md) used pinned A06
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
The primary execution `dynamic-a06-01` ran at
`d9b2e33f352eddb21dbd69db8734313ef399926a` and finished local MLflow run
`338e5824f59e4606a125007731869e51`. The one-week-lag confirmation
`dynamic-a06-lag-01` ran the same grid at
`58cc42e6a1341d53a34f8554a25658c840445721` and finished local MLflow run
`066159c114554062911958534a9e4e8b`. The lag run's comparator provenance
retained the baseline rehearsal label in its display field. Its persisted
fingerprint and forecasts identify the P01 sensitivity ledger, which was
independently verified. The runner now names that comparator explicitly.

| Policy and arm | Log loss | Brier | Winner accuracy |
| --- | ---: | ---: | ---: |
| Primary · B | 0.646564 | 0.227360 | 62.34% |
| Primary · dynamic scoring | 0.640074 | 0.224175 | 64.08% |
| Sensitivity · B | 0.649001 | 0.228465 | 62.34% |
| Sensitivity · dynamic scoring | 0.643471 | 0.225866 | 63.43% |

Both policies matched the same 122 slates and 1,839 games. Probability
scores include seven ties and accuracy uses 1,832 decided games. Dynamic
minus B was −0.006491 with a paired 95% interval [−0.011653, −0.001257]
on primary and −0.005530 [−0.010406, −0.000666] under sensitivity. Both
pass the registered advancement rule. The 2022–2023 subset favored B by
0.001546 and 0.002615 log-loss units respectively, driven by 2023. Primary
dynamic forecasts in the 0.4–0.6 band averaged 50.65% versus 50.56%
observed. Its lowest band averaged 16.25% versus 26.19% observed (42
games, versus 18 in B's lowest band). This suggests checking probability
extremes and recent-season stability prospectively before promotion.

Each run retained six tested settings, seven annual selections, 224
rating history hashes, 173 fit memberships and 122 complete outer slates.
Verification matched histories and folds to regenerated key-only timing
audits, recalculated annual log-loss choices and outer metrics from
saved forecasts, and checked both B comparators against the P01 ledger.
Python 3.14.6, NumPy 2.5.5 and scikit-learn 1.8.0 ran with one BLAS thread.
The deterministic model fits used no random seed. Paired intervals used
10,000 three-week circular-block draws with seed 42.
The records are under ignored `artifacts/dynamic_scoring/`.

Carry the challenger forward with its fixed procedure and keep B as the
operational benchmark. The weaker recent slice and repeated use of the
same development years favor prospective confirmation over further A06
tuning. There were no holdout accesses or prospective predictions.

## Phase 7 workstream · Kalshi benchmark foundation

The [market protocol](MARKET_BENCHMARK.md) records the official API sample,
coverage limits, contract matching and fee requirements. Verified local
PostgreSQL storage and synthetic paired scoring support model and market
probabilities, an optional combined arm and hypothetical paper decisions.
No matched NFL performance, returns or advantage can be established
from the endpoint probe.

## Phase 7 workstream · Hosted market schema verification

On 2026-12-24 UTC, applied the checked-in market migration from `e9863bf`
to the existing NFL Supabase project. Supabase recorded it as
`20261224052952_market_benchmark`. The checked-in migration version now
matches the hosted migration history. PostgreSQL 17.12 reported seven
market tables, three read views and seven enabled append-only triggers.
The writer had insert and view-read privileges and lacked forecast update
privileges. Both client roles lacked schema access. Supabase security
advisors reported no findings.

The hosted smoke test checked forecast and quote pairing, appended outcome
revisions, fee-adjusted paper settlement, and rejection of late forecasts
and early decisions. The test transaction rolled back. Hosted forecasts,
snapshots, paired games and paper results were empty after verification.
The next checkpoint is a prospective slate with verified inputs and
timely market quotes. No reserved-season data was accessed.

## Phase 7 workstream · First prospective preflight

The [readiness record](PROSPECTIVE_SLATE.md) documents the missed Week 16
deadline, the Week 17 deadline and the positive match of 16 prospective
fixture identities to 16 Kalshi kickoff milestones and winner strikes.
An initial pass had one ticker mismatch. The exchange's Jacksonville
alias resolved it. The 2026-only play feed receipt covered Weeks 1–15 by
game key. No complete live history was certified. The reserved seasons
remain sealed and Supabase had zero slate or paper records. An owner
decision on the registered dynamic predictor's history scope is pending.

## Phase 7 workstream · Week 17 run armed

At execution revision `720d191`, froze the separately versioned same-season
challenger on 3,168 A06 games with a 120-day half-life and fixed
`C=0.01`. The A06 contracts, replay cache and holdout stayed separate.
An initial test found that the live adapter edit had touched the frozen
play review file. Reverted that file byte-for-byte and reused its play
expressions from the live adapter. The pinned A06 baseline and its saved
fit seal passed the rehearsal checks.

The local source rehearsal reconciled 224 completed 2026 games in Weeks
1–15 and scored both models on all 16 Week 17 targets. An initial
Rams-key conversion appended a literal dollar sign and was corrected
before the verified run. The SQL publisher passed an insert, identical
retry, paired score and paper P&L test using the scoped TLS login.
The transaction rolled back. Approved launch agents were loaded for
Dec 30 source verification, Dec 31 capture, and Jan 5–9 settlement
checks. See the [run record](PROSPECTIVE_SLATE.md).

## Phase 8 workstream · Local read-only dashboard

Deployed hosted migration `20261224061847` with a dedicated read-only
login and two prospective views filtered to 2026 or later and the two
independent model families. Verified TLS, the login's read-only default,
and its lack of raw forecast reads or inserts. Anonymous and
authenticated roles lacked market schema access. A rolled-back hosted
fixture verified both prospective model rows, exclusion of a synthetic
historical row, and a paper result net of fees. It retained zero fixture
rows.

Streamlit 1.69.0 and Plotly 7.3.0 run in a separate local environment.
An app rehearsal displayed the populated odds, matched-cohort metrics
and both models' paper-result paths. The actual browser showed the 16
upcoming matchups and pending capture status with no persisted odds or
paper results. The local login service is bound to loopback and the
Week 17 capture jobs remain armed. No reserved seasons were accessed.

## Phase 7 workstream · Cloud preparation checkpoint

Tested the locked cloud bootstrap on this Mac with an isolated temporary
workspace. It loaded the two pinned model artifacts and the Week 17
preflight, reconciled 2026 Weeks 1–15, and scored 16 targets. The separate
scoped cloud role connected to the existing Free Supabase project over
verified TLS. Its private archive copy test rolled back with no retained
rows. No cloud workflow ran. Automatic approval review blocked transferring
the input bundle and password to encrypted Actions secrets. The local
jobs are active while authorization is pending.

## Phase 7 workstream · Cloud cutover verified

On 2026-12-25 the owner authorized the encrypted Actions inputs. An
initial bundle exceeded GitHub's secret size limit. Compressing the
three byte-pinned JSON files together fit within the limit. Only the
encrypted bundle, expiring writer authentication and public TLS CA were
stored as Actions secrets. No files or credentials entered Git.

GitHub-hosted rehearsal `51737132829` passed using runner `f9967c8`
and default-branch scheduler `a3677b0`. It reconciled verified 2026
Weeks 1–15, scored all 16 Week 17 targets and exercised the private
receipt archive in a rollback-only check. Supabase showed zero archived
files, odds and paper results afterward. The scheduler and cloud watch
are active and the duplicate Mac capture, verify, settlement and
monitoring jobs are paused. Actual capture and settlement remain pending.
The capture evidence and costs are tracked in the
[prospective run record](PROSPECTIVE_SLATE.md#cloud-capture-armed--2026-12-25-utc).

### Week 17 closeout audit preparation · 2026-12-25 UTC

Checked the hosted dashboard before the cutoff with a read-only query
for the 16 pinned games and two frozen model versions. Both had zero
published rows and no paper totals. GitHub still showed only the
successful rehearsal. The audit reports missing or inconsistent rows by
game and suppresses each model's totals until all 16 checks pass. This
checkpoint did not produce prospective performance evidence. The live
capture and exchange settlement remain the Phase 7 exit gates.
A separate synthetic SQL check passed a complete all-skip model and a
complete selected-trade model, with the expected fees, payout and net
P&L. The hosted check used read-only query fixtures and wrote no rows.

### Phase 8 dashboard preparation · Cumulative performance trends

Extended the existing market-performance chart with a cumulative view of
log loss, Brier score and accuracy. Each game receives equal weight even
when weeks have different matched game counts. The chart uses the existing
prospective evaluator and the same model versions and decided games in
each series. A synthetic unit test verified unequal week sizes and an
unmatched game. A Streamlit app test switched to the cumulative view on two
synthetic weeks and verified three traces and their game counts. No live
results or reserved data were used. This dashboard checkpoint does not
close Phase 7.

### Phase 9 report preparation · 2026-12-25 UTC

Drafted the [reproducibility report](REPRODUCIBILITY_REPORT.md). Reverified
the pinned A06 cache, snapshot and chronological splits. Recomputed
log loss, Brier score and accuracy from saved forecasts for B and both
dynamic-scoring policies using the read-only A06 result database. All
1,839 game-and-cutoff keys matched and the recomputed scores agreed
with the original reports. The original fit seal digest matched.
This checkpoint used saved forecasts and ran no new fits. Week 17
and both reserved seasons contributed no results to the draft.


### Dashboard release candidate and recurring publication preparation

Ran the dashboard through pending and missed capture, complete and incomplete
paired odds, quote disagreement, pending and completed paper settlement,
multiweek performance and read failure. A disposable PostgreSQL rehearsal
applied the migrations and used the actual read views in Streamlit. The
fixture showed a 0.55 midpoint and $0.42 after the recorded 0.56 entry and
0.02 fee. The hosted reader connected over verified TLS, could query both
views and had zero pre-cutoff rows. The dashboard login had no raw forecast
or archive access, and the anonymous role lacked schema access.

The separate recurring candidate reuses the frozen models and paper strategy.
Tests exercised plan digest and cutoff enforcement, archive retries and
conflicts, and the block on generating a late capture. The dummy settlement
fixtures checked that a missing exchange payout leaves a slate pending.
The candidate workflow and archive are staged. The Week 17 scheduler and
frozen artifacts remain pinned. Neither reserved season was accessed.

## Preliminary Week 16 and matchup dashboard · 2026-12-27 UTC

The owner authorized a Week 16 preliminary-only cutoff exception and
approved an expiring, scoped Supabase refresh login. The NFL's December
14 schedule announcement matched the 16 Week 16 fixtures in the season
scoreboard. Ten were scheduled and six were already final. The scorer
reconciled 224 earlier games through Week 15 with 16 scoped receipts
and applied the existing frozen artifacts. Each of the ten upcoming
games had both model forecasts and a home YES Kalshi book. Week 17
preliminary coverage was 16 of 16, also through Week 15. Nothing was
fitted and neither reserved season was accessed.

The first production batch and the separate Mac agent's startup refresh
each stored ten Week 16 and sixteen Week 17 rows. The second Week 16
batch generated at 07:55:48 UTC and published at 07:55:49 UTC.
The official odds, paper and Week 17 cloud archive views had zero
production rows at verification. This checkpoint supplies no performance
or settlement results.

Kept the Week 16 schedule PDF and exact source revisions locally.
The schedule SHA-256 was
`16c1aebd6653627940201f230879658c367526134e98255b6076e50d77b09b75`.
The reviewed preliminary plan SHA-256 values were
`a79b14dadd8d93b6a904ded185480d123c0ab0cee24b00de0849f37378de879d`
for Week 16 and
`947484909d2170b698b20b53e72c0ca2195ecdb9ce110b424ac13b7a84a93c87`
for Week 17. The exact per-refresh play and schedule receipts, Kalshi
proofs and forecast times remain in ignored local evidence. During
setup the first publication transaction rolled back on a final-score
comparison error. The corrected transaction and the startup refresh
appended rows successfully.

Verified the live dashboard on this Mac. Week 16 opened on Preliminary
with team logos, split probability bars and both model choices. The
expanded Cardinals–Saints card showed both probabilities, the midpoint,
bid and ask, model-to-market gaps, change, source times and team statistics.
Switching models changed the probabilities in the closed card. Its
Official tab showed no official Week 16 forecasts. The dashboard reports
distance from 50% as a descriptive confidence signal. The frozen
methodology has no validated game-level intervals or injury/QB features.
The scheduled official Week 17 cutoff remains December 31 at 01:15 UTC.

`make doctor` verified the reference environment and both Git hooks.
`make check` passed with 299 tests, four environment-dependent skips
and 15 passing subtests. The dashboard suite passed 14 tests. The
disposable PostgreSQL suite passed three tests covering official
settlement, archive retry behavior, and preliminary append and access
isolation. The scheduled Mac service reported a 1,800-second interval.

## Repository integration review · 2026-12-27 UTC

GitHub attributed all 44 development commits ahead of `main` to
`saket-banda`. All other development branch tips were ancestors of this
work. The isolated candidate merged cleanly with the latest `main`.
The scheduled Week 17 workflow and its pinned callable runner matched
their prior bytes.

The full local suite passed 303 tests and 15 subtests with the tracking,
dashboard and socket-only PostgreSQL integrations enabled. The dashboard
suite passed 14 tests. A source-only rehearsal scored all ten Week 16
and sixteen Week 17 fixtures using the frozen models. The hosted
read-only dashboard projection showed those same slate counts and a
Kalshi quote for each game. The rehearsal left production rows and
scheduled capture untouched. See
[pull request #1](https://github.com/saket-banda/nfl-prediction-engine/pull/1).

## Phase 4 · XGBoost protocol for approval

**2026-12-27 UTC · Proposed.** The owner reopened Phase 4 for independent
predictive development. The [protocol](XGBOOST_PROTOCOL.md) registers two
matched XGBoost comparisons, one on Model B's 11 inputs and one on the
dynamic model's 13 inputs. It reuses the approved pinned A06 pipeline and
both fixed Option C policies. It proposes eight settings per annual
selection, paired log loss as the decision metric, and accuracy, Brier
score, calibration and paired uncertainty as reporting requirements.

Methodology and the A06 reuse scope await approval at the reviewed
revision. Execution is pending. The 2024–2025 holdout remains sealed.
Preliminary and official Week 17 forecasts and settlements retain their
separate operational workflow. Append the approved revision, run
provenance, all matched scores and intervals, deviations and limitations
when the experiment runs.

## Phase 4 · XGBoost owner approval

**2026-12-27 UTC.** The owner explicitly approved the XGBoost methodology
and reuse of the existing A06 pipeline at `8621666`, including
implementation, fitting and evaluation. The 2024–2025 seasons stay sealed
and live prediction evaluation continues independently.

## Phase 4 · Verified A06 XGBoost result

**2026-12-27 UTC · Completed.** Run `xgb-a06-01` executed at
`e943b5db0379dd97ce6e035ccdcad5fbf636bf86` under the
[approved protocol](XGBOOST_PROTOCOL.md) at `8621666`. The read-only
snapshot was `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Rebuilt and verified 173 weekly fold designs per timing policy against
the frozen B and dynamic scoring records. The regenerated logistic
forecasts reproduced the saved probabilities within 1e-12. The search
evaluated eight settings at each of 28 annual selections across the two
feature sets and two timing policies. Both policies matched all 122
outer slates and 1,839 games. Accuracy uses 1,832 decided games.

| Timing and arm, 2017–2023 | Correct / decided | Accuracy | Log loss | Brier |
| --- | ---: | ---: | ---: | ---: |
| Primary · Model B | 1,142 / 1,832 | 62.34% | 0.646564 | 0.227360 |
| Primary · XGBoost on B inputs | 1,164 / 1,832 | 63.54% | 0.644384 | 0.226391 |
| Primary · Dynamic scoring | 1,174 / 1,832 | 64.08% | 0.640074 | 0.224175 |
| Primary · XGBoost on dynamic inputs | 1,188 / 1,832 | 64.85% | 0.641264 | 0.224681 |
| One-week lag · Model B | 1,142 / 1,832 | 62.34% | 0.649001 | 0.228465 |
| One-week lag · XGBoost on B inputs | 1,159 / 1,832 | 63.26% | 0.645598 | 0.226930 |
| One-week lag · Dynamic scoring | 1,162 / 1,832 | 63.43% | 0.643471 | 0.225866 |
| One-week lag · XGBoost on dynamic inputs | 1,172 / 1,832 | 63.97% | 0.642858 | 0.225645 |

All contrasts are XGBoost minus its matched incumbent. Intervals use the
registered 10,000 season-stratified three-week block draws with seed 42.

| Policy and comparator | Log-loss difference [95% interval] | Brier difference [95% interval] | Accuracy change in percentage points [95% interval] |
| --- | ---: | ---: | ---: |
| Primary · Model B | −0.002180 [−0.007422, +0.003213] | −0.000968 [−0.003235, +0.001417] | +1.20 [−0.22, +2.59] |
| Primary · Dynamic scoring | +0.001190 [−0.003246, +0.005725] | +0.000506 [−0.001413, +0.002473] | +0.76 [−0.44, +1.99] |
| One-week lag · Model B | −0.003403 [−0.007924, +0.001160] | −0.001536 [−0.003549, +0.000455] | +0.93 [−0.28, +2.09] |
| One-week lag · Dynamic scoring | −0.000613 [−0.004309, +0.003153] | −0.000221 [−0.001857, +0.001441] | +0.55 [−0.49, +1.57] |

All four log-loss differences missed the 0.005 improvement threshold and
all four intervals included zero. Two- and four-week blocks reached the
same full-cohort conclusion. On the 543 recent games, both primary
contrasts favored the incumbents (+0.004595 for B and +0.007834 for
dynamic scoring), and both lagged contrasts favored XGBoost (−0.007177
and −0.007068). The recent lagged dynamic interval was [−0.013615,
−0.000300]. The recent slice overlaps the development cohort. The
direction change across timing policies limits the case for a robust gain.

In the primary 40–60% band, XGBoost on B inputs averaged a 50.28% home-win
forecast versus 47.81% observed (755 games). On dynamic inputs it averaged
50.00% versus 49.34% observed (752 games). The lowest primary band
contained just two XGBoost forecasts on B inputs and 18 on dynamic
inputs. The local report includes all five bands with counts, each
season's metrics, recent and full paired comparisons, and the block
length sensitivity. A06 contains revised data and seasons used to inform
earlier model choices. The intervals describe these paired predictions,
with prospective and final generalization still open.

**Decision.** Close the registered XGBoost search. The two frozen live
models, preliminary forecasts and official Week 17 workflow continue
independently. The 2024–2025 holdout remains sealed. The next planned
research topic is strength-of-schedule adjustment under a separately
reviewed protocol.

The run pinned Python 3.14.6, XGBoost 3.2.0, NumPy 2.5.5, scikit-learn
1.8.0 and MLflow 3.19.0 in its own local environment. Both boosting-round
checkpoints on an identical training path reproduced standalone
synthetic fits exactly. The independent rescore verified both cohorts
and all 244 sealed policy slates, the paired intervals, all annual
selections and the four finished MLflow records below.

| Timing | XGBoost on B inputs | XGBoost on dynamic inputs |
| --- | --- | --- |
| Primary | `9e380b24375d4efcbc5337e49a252efc` | `69ba34bbaedd4368ba1e5f9c36f78e52` |
| One-week lag | `59985ae492fa464d9f044d0c8275e2ac` | `7b373a9d2e894bab884272cd3120a3d1` |

Ignored `artifacts/xgboost/xgb-a06-01/` holds the source fingerprints,
runtime and resolved settings, selections, inner and outer forecasts,
seal, MLflow database and `results.json`. The reviewed calibration image
`calibration-review.png` adjusts only the layout of the original
`calibration.png`, which remains in the run record. Model outputs were
generated in one A06 attempt.

## Phase 4 · Strength-of-schedule proposal

**2026-12-27 UTC · Proposed.** The owner requested schedule strength
before nonlinear reevaluation of legacy features. The
[draft protocol](STRENGTH_OF_SCHEDULE.md) retains B's raw inputs and
proposes five separate additions built from prior opponents and games.
The earlier point-margin replacement missed its advancement rule.
Dynamic scoring tested expected points for the upcoming game. This
proposal summarizes prior opponents and specifies new rating definitions,
within-learner controls and between-learner contrasts before execution.

The draft reuses frozen annual learner settings and the pinned A06
folds under both timing policies, with one joint outer evaluation.
The existing log-loss advancement threshold and paired intervals are
supplemented by a multiplicity screen across the ten group–learner
pairs. Record each future legacy set in its own approved protocol.
Approval of the schedule methodology and A06 reuse is pending.
No new ratings, fits, selections, evaluations or run IDs were created.
The holdout and live prediction workflows retain their existing scope.

## Phase 4 · Strength-of-schedule owner approval

**2026-12-29 UTC.** The owner approved the schedule methodology and
pinned A06 reuse at `e4cc3cd`, including implementation, fitting and
evaluation. Both reserved seasons stay sealed and live forecasts
continue independently.

## Phase 4 · Verified A06 strength-of-schedule result

**2026-12-29 UTC · Completed.** Run `schedule-a06-01` executed at
`b4efec3322db9c2f89e75d53e13dc9671dfbd9dd` under the
[approved protocol](STRENGTH_OF_SCHEDULE.md) at `e4cc3cd`. The read-only
snapshot was `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Verified 173 raw-feature fold designs per policy, reproduced the
two frozen controls on every outer slate, and checked the existing
annual selections against their inner forecasts. The registered run
fit 2,440 augmented weekly models with those fixed settings. Each
policy matched 122 outer slates and 1,839 games. Accuracy uses
1,832 decided games.

All differences below are additions minus the same learner on raw
B. Brackets contain the nominal 95% paired three-week-block interval.
The last column is the primary one-sided 99.5% upper bound for the
ten registered tests.

| Feature group | Learner | Primary log-loss change [95% interval] | Lagged log-loss change [95% interval] | Adjusted primary upper |
| --- | --- | ---: | ---: | ---: |
| Schedule strength | Logistic | +0.000535 [−0.000738, +0.001797] | +0.000079 [−0.000788, +0.000899] | +0.002257 |
| Schedule strength | XGBoost | −0.000154 [−0.001295, +0.000981] | −0.000088 [−0.000649, +0.000458] | +0.001360 |
| Adjusted margin | Logistic | +0.000129 [−0.001160, +0.001398] | +0.000113 [−0.000904, +0.001117] | +0.001830 |
| Adjusted margin | XGBoost | +0.001329 [−0.000892, +0.003487] | −0.000081 [−0.002467, +0.002296] | +0.004100 |
| Adjusted passing | Logistic | +0.000586 [−0.000113, +0.001295] | +0.000459 [−0.000280, +0.001183] | +0.001510 |
| Adjusted passing | XGBoost | +0.000243 [−0.000804, +0.001294] | +0.000131 [−0.000731, +0.001032] | +0.001629 |
| Adjusted rushing | Logistic | −0.000546 [−0.000900, −0.000175] | −0.000454 [−0.000996, +0.000059] | −0.000051 |
| Adjusted rushing | XGBoost | +0.000119 [−0.000303, +0.000535] | −0.000216 [−0.000738, +0.000288] | +0.000675 |
| Margin above expectation | Logistic | −0.002423 [−0.004215, −0.000721] | −0.002628 [−0.004388, −0.000787] | −0.000176 |
| Margin above expectation | XGBoost | −0.000022 [−0.000681, +0.000596] | −0.000307 [−0.000875, +0.000273] | +0.000763 |

**Decision.** None of the ten pairs reached a 0.005 mean log-loss
improvement under either timing policy. Close the registered study.
Margin above expectation with logistic regression cleared the
uncertainty checks under both policies and fell short of the
practical gain. It picked 1,156 of 1,832 winners under primary
timing, up from 1,142, and lowered Brier score from 0.227360 to
0.226292. The same feature added essentially zero primary log-loss
gain for XGBoost. The primary difference in feature effects between
the learners was +0.002401 [0.000906, 0.003897] on log loss and is
descriptive. Adjusted margin with logistic regression increased
primary accuracy by 1.31 percentage points while increasing log
loss by 0.000129.

On the 543-game 2022–2023 subset, the logistic margin-above-expectation
differences were −0.001622 [−0.003602, +0.000252] under primary
timing and −0.001834 [−0.003579, −0.000102] under the lag.
XGBoost adjusted passing improved primary log loss in that subset
by 0.002037 with interval [−0.003792, −0.000298], while the primary
full cohort had slightly higher loss. This subset overlaps the
pooled cohort.

In the primary 40–60% band, logistic margin above expectation
averaged 50.77% versus 48.79% observed across 746 games. Raw logistic
B averaged 50.89% versus 49.32% across 734 games in that band.
Full calibration, accuracy, Brier score, learner comparisons,
feature-by-learner differences, per-season estimates and two- and
four-week log-loss sensitivity are in `results.json`.

All training-fold diagnostic matrices had centered rank 25 across
the raw features and all standalone additions. The strongest
correlations involved raw and adjusted offensive passing rates,
reaching 0.989 to three decimals under both policies. The
diagnostic matrices measure overlap. Forecasts used single-group
additions. A06 contains revised data, and prior development used
the same seasons. The 99.5% bounds address the ten new comparisons
within this run. Fresh evidence would require an independent study.

The independent artifact check rebuilt all 463 source-cutoff history
memberships, verified 244 sealed outer slates, and reproduced the
scoring metrics, calibration, paired contrasts, log-loss intervals and
multiplicity bounds. There were no missing core inputs or adjustment
fallbacks on the observed A06 focal histories. Synthetic tests covered
cutoff boundaries, venue signs, sparse and zero-play histories, sealed
cohorts and retries. The run reused Python 3.14.6, XGBoost 3.2.0,
NumPy 2.5.5, scikit-learn 1.8.0 and MLflow 3.19.0. The local artifacts
retain the package versions, settings, seeds, rating and feature
manifests, and both cohort calibration plots.

| Feature group | Primary logistic | Primary XGBoost | Lagged logistic | Lagged XGBoost |
| --- | --- | --- | --- | --- |
| Schedule strength | `621ba6397f634e06b4e70e5ef18fb46f` | `68eb38a5cb3542958be7bb3bacb44787` | `be6e689b39854e769f28b84ba2c6821d` | `d27aa5f7e86d42eaa5aa92e920d918f1` |
| Adjusted margin | `9a483f0c123644b0bed2aecde8084d99` | `b5f59e9985324df3bfcf4ddf935340df` | `2b918ad79ff4437d9557672f14fdf015` | `2fad3ba4cad94d62a0e516de9fde2850` |
| Adjusted passing | `f2b2ab0fe42b463f94643ddcb8ce0e02` | `fe53104235ea42b885ca5e2d84403c45` | `18929165af474807bb1df3d0f23280b3` | `7d2a1518804d4e008cc40c03aae2a697` |
| Adjusted rushing | `3aaf5e097ba342b9970d270f6990c1b1` | `1c2ff6ffcbe742df8e0a53476d4ccaf4` | `5789da17ea48421dbe879b4e8ad4e595` | `6a971bc321d24aaf8d3ca5a7ecb12eef` |
| Margin above expectation | `953682ab07ba44d1840051e14ece62cc` | `9f69508937c247c8a3680cd8c2fbb179` | `ecd2941f60504156b3cd7dcb5833d49d` | `48df6d563a1d49ba9aecf7b974bf9c51` |

All 20 MLflow runs finished. Ignored
`artifacts/strength_of_schedule/schedule-a06-01/` holds the run record.
The 2024–2025 holdout stays sealed and official Week 17 and preliminary
forecasts continue independently. Legacy feature comparisons require
their own registration and approval.

## Phase 4 · Situational efficiency proposal

**2026-12-29 UTC · Proposed.** The [protocol](SITUATIONAL_EFFICIENCY.md)
registers six fixed feature increments for passing and rushing in both
learners. It reuses verified settings and matched A06 folds and protects
the twelve primary comparisons with a Bonferroni screen. The historical
P01 hierarchy is closed. Margin above expectation remains in the
[candidate register](P01_CANDIDATES.md#retained-candidate-for-combined-feature-research)
for a separately registered combination. Approval is pending and fitting
has not begun. The holdout stays sealed and live forecasting is separate.

## Phase 4 · Situational efficiency owner approval

**2026-12-29 UTC.** The owner approved the situational methodology and
pinned A06 reuse at `80a812f` for implementation, fitting and evaluation.
The 2024–2025 holdout stays sealed and the operational forecast scope is unchanged.

Attempt `situational-a06-01` at `1058ba1` stopped before forecasting.
The preflight compared two spellings of the same UTC deadline as strings
at 2011 Week 1. The stored focal game keys matched. The recovery compares
parsed instants and tests both equivalent spellings and a genuinely
different deadline. The protocol and cohort are unchanged.

## Phase 4 · Verified A06 situational efficiency result

**2026-12-29 UTC · Completed.** Run `situational-a06-02` executed at
`0f253964e72483ee5a2150bab50ff95fce5fed5d` under the
[approved protocol](SITUATIONAL_EFFICIENCY.md) at `80a812f`. It used
the pinned A06 snapshot and the same Python 3.14.6, XGBoost 3.2.0,
NumPy 2.5.5 and scikit-learn 1.8.0 runtime as the schedule study.
The runner verified the frozen controls and 173 shared fold designs
per policy. It made 2,928 new weekly fits with zero tuning trials.
Each policy matched 122 slates and 1,839 games, including 1,832 with
a winner. The 3,375 feature rows per policy had zero subgroup fallbacks.

All contrasts are within the same learner. Early-down groups use raw B
as control. First-down and matchup groups use their own early-down
parent. Brackets contain the paired nominal 95% interval with
three-week blocks. The last column gives the one-sided primary upper
bound adjusted for the twelve tests.

| Increment | Learner | Primary log-loss change [95% interval] | Lagged log-loss change [95% interval] | Adjusted primary upper |
| --- | --- | ---: | ---: | ---: |
| Early-down passing | Logistic | +0.001092 [−0.001028, +0.003199] | −0.000317 [−0.002125, +0.001499] | +0.003877 |
| Early-down passing | XGBoost | +0.000794 [−0.000313, +0.001896] | +0.000073 [−0.000856, +0.001009] | +0.002230 |
| Early-down rushing | Logistic | +0.001421 [−0.000299, +0.003148] | +0.001108 [−0.000696, +0.002956] | +0.003747 |
| Early-down rushing | XGBoost | +0.000384 [−0.000673, +0.001445] | −0.000149 [−0.001488, +0.001228] | +0.001805 |
| First-down passing | Logistic | +0.002828 [+0.000899, +0.004808] | +0.001738 [+0.000486, +0.003010] | +0.005463 |
| First-down passing | XGBoost | +0.000486 [−0.000975, +0.002073] | +0.000427 [−0.001192, +0.001994] | +0.002710 |
| First-down rushing | Logistic | +0.001190 [−0.000597, +0.003031] | +0.001158 [−0.000472, +0.002816] | +0.003676 |
| First-down rushing | XGBoost | +0.000352 [−0.001197, +0.001838] | −0.000769 [−0.002690, +0.001180] | +0.002314 |
| Early-down passing matchup | Logistic | +0.000529 [+0.000087, +0.001016] | +0.000827 [−0.000003, +0.001635] | +0.001216 |
| Early-down passing matchup | XGBoost | +0.000356 [+0.000010, +0.000666] | −0.000264 [−0.000695, +0.000196] | +0.000763 |
| Early-down rushing matchup | Logistic | +0.000315 [−0.000644, +0.001334] | +0.000214 [−0.000621, +0.001018] | +0.001691 |
| Early-down rushing matchup | XGBoost | −0.000504 [−0.002089, +0.001057] | +0.000989 [−0.000153, +0.002150] | +0.001527 |

**Decision.** Close the registered comparison. None of the twelve
increments reached a 0.005 mean improvement under either policy.
The strongest primary result, XGBoost's early-down rushing matchup,
changed log loss by −0.000504 and Brier score by −0.000292 while
accuracy fell by 0.11 percentage points relative to its parent.
Its lagged log loss increased by 0.000989. The strongest lagged
increment was XGBoost first-down rushing at −0.000769, with a nominal
interval crossing zero. Logistic first-down passing increased log loss
under both policies, with both nominal intervals entirely positive.

On the overlapping 543-game recent subset, primary XGBoost rushing
matchups changed log loss by −0.000549 [−0.003486, +0.002311]. The
largest mean gain in the recent lagged slice was logistic early-down
passing at −0.001644 [−0.004486, +0.001250]. In the primary 40–60%
band, logistic early-down passing averaged 50.58% versus 47.93%
observed (724 games). The analogous XGBoost band averaged 50.27%
versus 46.83% observed (758 games). Five-band tables, Brier scores,
accuracy, per-season results, direct learner contrasts, feature-by-learner
differences, child comparisons with B and two- and four-week sensitivities
are in the local report.

An independent check verified 448 ordered focal-history manifests,
244 sealed outer slates, all model metrics and calibration, the paired
contrasts, log-loss intervals and multiplicity bounds, and the 24
finished local MLflow runs. These estimates use revised A06 seasons
already used in development. The 2024–2025 holdout stays sealed and
operational forecasts continue independently.

| Increment | Primary logistic | Primary XGBoost | Lagged logistic | Lagged XGBoost |
| --- | --- | --- | --- | --- |
| Early-down passing | `23f027fe4959473287eecb512d6a4514` | `c622c1b3557d437c8c1820994bc9a3d8` | `baba09108c284ef7941bda080aaae0c8` | `10fd80d1753c43039ca20902e6df632a` |
| Early-down rushing | `409dc4e3ae68449a81c773e8b0af0419` | `768cbf827ebd4a40b93941b4e501403c` | `14a711b31dcc475aa830b544183518ec` | `b260ccaae79742c49b4112e9103b88fe` |
| First-down passing | `71e8b639a42b4767a2f4337e9900ade5` | `e88cde2f3e6b4c19b732b83f44aeaae6` | `3e92ed6ef44d4ddeb92659f184c755b7` | `38e0202a90f24051b97af4e1ff1a5c40` |
| First-down rushing | `9de117f38a85416eb4724500c0c158ca` | `67e0ae5ddf354a8386a39dcc10df447f` | `47daf8e4e4ec418b856a4f7814053b37` | `6cc4b17e45d740bda8b22b13df7e726c` |
| Early-down passing matchup | `df54110435c340c88b81c783ebb060af` | `12a503b11c23412ebc18416cc6c40048` | `9b8b5cb56811414fb84b248a5296ddc8` | `dcd5521f76874dacb52d3d4d279dca47` |
| Early-down rushing matchup | `218bd3fc173c4beea48c4cf14660fece` | `3f60688d37c64b3c9e58b9a55ab105b5` | `f6f0d85b08d74a49bff7331d212d1ec3` | `fc5199fc97a143e48ffa056404a0db54` |

Ignored `artifacts/situational_efficiency/situational-a06-02/` contains
the sealed forecasts, fold and feature manifests, runtime, settings,
seeds, MLflow database, results and both calibration plots. Margin
above expectation stays in the candidate register. The next focus is
new EPA and success-rate features under separately reviewed protocols.

## Phase 4 · EPA and success-rate audit and proposal

**2026-12-29 UTC · Audited and proposed.** The read-only A06 join matched
456,018 eligible play keys in the 14 pinned season files. EPA and
EPA-positive success each covered 456,016 plays. The 201,707 oriented
series keys on screened plays had consistent vendor series labels.
Repeated the aggregate audit byte for byte. Exact vendor EP training
provenance and full event endpoints still require separate evidence.
The [protocol](EPA_SUCCESS_RATE.md) proposes a cutoff-scoped project EP
estimator, observed series conversion and five matched feature groups.
Methodology and scoped A06 field reuse await approval. No fits or
predictive comparisons occurred. Live and reserved-season work stay separate.

## Phase 4 · EPA and success-rate owner approval

**2026-12-29 UTC.** The owner approved methodology and scoped A06 field
reuse at `19957d6`, including implementation, complete preflight and
evaluation. The reserved seasons stay sealed and Week 17 operations
retain their independent scope.

## Phase 4 · EPA and success-rate source preflight

**2026-12-29 UTC · Blocked before fitting.** The owner-approved
`19957d6` design ran source preflight at `6a4f667` on the read-only
pinned A06 snapshot. Reconciled the source projection to 643,377 event
rows and 456,018 eligible A06 play keys. The
regulation checks produced the following coverage and issues. Passing
these row-level checks alone would still require a clear fitting scope.

| Source check | Count |
| --- | ---: |
| Passing regulation plays with a classified transition | 265,569 / 265,576 |
| Rushing regulation plays with a classified transition | 187,278 / 187,288 |
| Valid state observations with an identified next score or half terminal | 505,365 |
| Series reconciled after excluding 226 terminal-kneel series | 200,080 / 200,094 |
| Games carrying EPA preflight issues | 31 |
| Games carrying series preflight issues | 18 |

The event scan used the pinned provider's official order sequence and
treated play IDs as identities. Some official sequences tied across
scrimmage plays. In Detroit at New Orleans, 2011 Week 13, the pinned
records include two plays at 9:47 in the second quarter for the same
three-yard Detroit rush. They have distinct play IDs and different
series IDs. A later event in the supplied sequence returns the clock
to 11:44. That is evidence of overlapping event blocks. The report also
records 17 unresolved intervening events, scoring-flag disagreements
with the running score, and series endpoint disagreements. These issue
counts may overlap. No independent version of the overlapping game was
present in the approved local cache.

Both cutoff policies matched the verified ordered eight-game histories
for 3,375 feature rows. Each row's planned EP fitting set excluded both
teams' focal games and was bound to only eligible earlier games. All
1,839 outer EP scopes per policy still included games with unresolved
source issues. The series arm had 132 blocked primary and 130 blocked
lagged outer rows. The protocol requires the matched cohort and verified
inputs. **All five arms are blocked.** The gate produced zero EP fits,
zero game-predictor fits and zero predictive evaluations. No performance
metrics, forecast files or MLflow IDs were created.

Ignored `artifacts/epa_success_rate/preflight-01/` contains the per-season
coverage, per-game issue keys and both fold-scope manifests. The
second preflight reproduced all three JSON files byte for byte.
Synthetic tests cover scoring credit, half closures, tied sequences,
missing keys and focal exclusions. A source repair would need an
independently verified event version and reconciliation against the
pinned keys. Review that repair before changing inputs or the cohort.
Keep A06, margin above expectation, the sealed holdout and Week 17
operations in their existing scopes.

## Phase 4 · EPA reconciliation and common-cohort verification

On 2026-12-29 UTC, local audit `reconciliation-02` reproduced the exact
season-level source reports of `preflight-02` and recorded the associated
play IDs, successor records and series outcomes. The
[source review](EPA_RECONCILIATION.md) reconciles specific event facts in six
flagged games, including raw duplicates, scoring penalties, fair-catch
kicks and inconsistent derived series labels. No repaired game was
admitted. The same 39 games are quarantined across all proposed arms.

The audit reproduced original per-row EP membership hashes and ordered
focal histories, then verified the revised chronology and common
predictor training membership against both frozen policy ledgers.
The proposed evaluation has 1,496 of 1,839 original targets, 122 weeks
and 478 of 543 recent diagnostic targets. See the
[coverage and decision rules](EPA_RECONCILIATION.md#reduced-cohort-protocol)
for denominators and limitations. Pinned audit, source verification and
scope checking were read-only. Zero fits, no scores, no MLflow run and
no changes to the holdout, operational forecasts or Week 17 workflow.
The revised cohort is proposed and requires owner approval.

## Phase 4 · Reduced-cohort EPA owner approval

On 2026-12-29 UTC the owner approved the reduced-cohort methodology and
pinned A06 scope at `c8f5d3d`. The execution gate requires completed
preflight before any model fitting. The holdout and Week 17 operations
remain outside scope.

## Phase 4 · Verified reduced-cohort EPA and success-rate result

Run `epa-a06-reduced-01` finished on 2026-12-29 UTC at execution revision
`3d32701bc228c8cab5f1b984de69f7f60f6bab16` under the owner's approval at
`c8f5d3d`. It used pinned A06
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`
and the frozen [reduced cohort](EPA_RECONCILIATION.md#reduced-cohort-protocol).
The default project environment lacked XGBoost, so the execution used the
existing sealed-control environment with Python 3.14.6, XGBoost 3.2.0,
NumPy 2.5.5, scikit-learn 1.8.0, Polars 2.2.0 and MLflow 3.19.0.
The initial launch stopped at import before opening A06 or fitting.

Preflight reproduced the source flags, quarantined 39 games, and verified
the ordered eight-game focal histories, label eligibility, both binary
classes in every training fold and common outer membership. Both policies
used 2,743 own-cutoff feature rows and 1,496 outer games across 122 weeks,
including 478 recent games (2022–2023). Accuracy used 1,491 decided games.
Each team's offense and defense had at least 184 qualifying passes, 130
rushes and 172 eligible series in its pooled histories. Coverage varied by
team. Kansas City retained 79 of 115 outer games (68.7%).

The run fit 2,743 cutoff-specific EP tables per policy using the frozen
state bins and shrinkage toward the parent and grand means. It refit 488
raw-B controls and 2,440 augmented game predictors on matched training
keys, with zero new tuning trials. It used frozen annual learner settings
and training-only scaling. The common cohort includes both timing-policy
exclusions. Final outcomes were scored after the 244 policy-slate
forecast files were sealed. An independent pass reproduced the sealed
forecasts' game keys, metrics, calibration bins, paired contrasts,
log-loss intervals and multiplicity bounds, and verified all 20 finished
local MLflow runs.

**None of the ten registered comparisons advanced.** XGBoost with series
conversion had the largest mean log-loss decrease in both policies.
Its nominal intervals and primary adjusted bound supported a decrease,
but the gains of 0.004503 primary and 0.004367 lagged were both below
0.005. Its 2022–2023 gain was smaller (0.002468 primary and 0.001318 lagged).
The XGBoost-minus-logistic series increment had a primary 95% interval
of [−0.004488, +0.001168], so the apparent difference in feature benefit
between learners remains uncertain. Passing EPA and positive-EPA success
helped XGBoost in the primary policy by the nominal interval. Neither
passed the adjusted screen, and neither showed a supported gain under
the lagged policy.

| Feature and learner | Primary Δ log loss [95% interval] | Lagged Δ log loss [95% interval] | Primary 99.5% upper bound |
| --- | ---: | ---: | ---: |
| Overall EPA · Logistic | -0.001931 [-0.004127, +0.000293] | -0.001768 [-0.004102, +0.000603] | +0.000888 |
| Overall EPA · XGBoost | -0.002707 [-0.005713, +0.000364] | -0.001565 [-0.004690, +0.001610] | +0.001311 |
| Passing EPA · Logistic | -0.000361 [-0.002281, +0.001588] | -0.000472 [-0.002605, +0.001688] | +0.002222 |
| Passing EPA · XGBoost | -0.002049 [-0.003824, -0.000305] | +0.000828 [-0.000728, +0.002418] | +0.000172 |
| Rushing EPA · Logistic | +0.000053 [-0.002212, +0.002384] | +0.000500 [-0.001787, +0.002826] | +0.003063 |
| Rushing EPA · XGBoost | -0.001712 [-0.004634, +0.001165] | -0.000018 [-0.002135, +0.002114] | +0.001916 |
| Positive-EPA play success · Logistic | -0.001902 [-0.004925, +0.001066] | -0.001063 [-0.003901, +0.001718] | +0.001958 |
| Positive-EPA play success · XGBoost | -0.003008 [-0.005394, -0.000415] | -0.000261 [-0.002697, +0.002184] | +0.000435 |
| Series conversion · Logistic | -0.002901 [-0.005902, +0.000137] | -0.002541 [-0.005408, +0.000325] | +0.001035 |
| Series conversion · XGBoost | -0.004503 [-0.007419, -0.001539] | -0.004367 [-0.007889, -0.000750] | -0.000548 |

Differences are added-feature minus matched raw-B control, so negative
log-loss changes favor the addition. Intervals use 10,000 paired
season-stratified circular three-week draws, seed 42. The saved report
also includes two- and four-week log-loss sensitivity, Brier and accuracy
contrasts, per-season scores, calibration bins and recent diagnostics.

| Matched arm | Primary log loss | Primary Brier | Primary accuracy | Lagged log loss | Lagged Brier | Lagged accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw B · Logistic | 0.647116 | 0.227435 | 62.91% | 0.649096 | 0.228354 | 62.51% |
| Raw B · XGBoost | 0.648011 | 0.227920 | 63.58% | 0.646439 | 0.227403 | 63.65% |
| Series conversion · Logistic | 0.644216 | 0.226001 | 63.85% | 0.646555 | 0.227130 | 63.31% |
| Series conversion · XGBoost | 0.643509 | 0.225878 | 63.65% | 0.642072 | 0.225291 | 63.78% |

**Decision.** Close this registered EPA screen. Preserve margin above
expectation in the existing combined-feature candidate register. The
reduced cohort estimates performance on games with clean eight-game
inputs under both policies and has uneven season and team coverage.
The A06 data are revised and have guided repeated studies. The
multiplicity check covers this family of ten comparisons. The work
supports no full-cohort, historical replay or deployment claim. The
2024–2025 holdout and all Week 17 operations remained intact. The next
research priority is a separately registered quarterback-performance
source audit and protocol.

Local artifacts are under `artifacts/epa_success_rate/epa-a06-reduced-01/`.
The `preflight.json`, `provenance.json`, `outer_seal.json` and `results.json`
files record the source receipt, execution configuration, cutoff and
forecast evidence and full evaluation. The two calibration plots and
per-fold design records are in the same run directory. The forecast-seal
SHA-256 is `3f854c63fddf3dce2cada582c8598bccaa9f1f7b0dda3899b4342aaa77bc1da5`.
The results SHA-256 is
`2d08524f78846c7dad4f63bce0ef4bb27803a253f6d024425bc2c493a9f8c37d`.

| Feature and learner | Primary local MLflow run | Lagged local MLflow run |
| --- | --- | --- |
| Overall EPA · Logistic | `c9afebd56a7141438a82d940a60d275f` | `039874ed59e746e4afdeca8dc23a8b61` |
| Overall EPA · XGBoost | `04ffc32de3e84630b58cdf14016bdf69` | `60c5badaf5504e61a086f23932e6ac12` |
| Passing EPA · Logistic | `1f25b25530c5412da493a2b23ff9490c` | `abc41b7e8f2a44ca8b81da6f63ad8e5d` |
| Passing EPA · XGBoost | `5df3af17407445e7abd8ad5ad27a0db8` | `5f9cd8e364da4d4ead95549561a43655` |
| Rushing EPA · Logistic | `9b0a454e994a4bafb39962f77c109c4d` | `4578b4ec6ba7469fbda838a618a4cf78` |
| Rushing EPA · XGBoost | `399af582b2bf4dc7bc6fb4e949a4ae3f` | `bf3fa246dd364180b13e7f015ce2bc01` |
| Positive-EPA play success · Logistic | `b8885c687e9d491e8e9105b91a99024e` | `04700118178b400fa5f0345b3d0e807d` |
| Positive-EPA play success · XGBoost | `f5827f7e788a44e2857b71bd9fc403b6` | `8c41d16e31e14e438bb8155b34f9acdb` |
| Series conversion · Logistic | `b7911e0f6a854aa39c661f0b3d9aae50` | `6afb6517442b474287ac0a8914c6cd8b` |
| Series conversion · XGBoost | `e4154a03ef354e7a9a38e5449d8c1e9d` | `c187af0eab5d45129c6575bc45f9b10c` |

## Phase 4 · Quarterback source audit and proposed performance screen

On 2026-12-29 UTC, local audit `source-audit-01` read the verified
2010–2023 A06 play keys,
pinned schedule identity fields for comparison only, and 29 locked
processed archives. Passer identity and binary event flags were usable
on all 250,232 qualifying non-sack attempts. Among the 478 recent
reduced-cohort targets, archived focal pass records were present by the
deadline for 77 primary and 376 lagged targets. Those archives do not
verify historical replay. No read of game labels, feature search,
preprocessing fit, scoring or MLflow run took place.

The [quarterback audit and proposed protocol](QUARTERBACK_PERFORMANCE.md)
registers a team-rate comparison with matched raw B and an incremental
lead-passer comparison with team rates. Source audit report SHA-256 is
`d8e3a262f9761b41da34d67aaae685359ce08d651cac5d7bffb703e426fc454f`.
The exact source scope and proposed methodology require owner approval.
The 2024–2025 holdout and Week 17 operations remain outside scope.

## Phase 4 · Quarterback performance owner approval

On 2026-12-29 UTC the owner approved the quarterback performance
protocol and scoped A06 reuse at `d09b7b5`. Complete preflight before
fitting. Preserve the sealed 2024–2025 holdout and Week 17 operations.

## Phase 4 · Verified quarterback performance result

Run `qb-a06-01` finished on 2026-12-29 UTC at execution revision
`70e94ea1cea75cef4270ecc10f09aea102f382e2` under the owner's approval
at `d09b7b5`. Preflight verified the pinned A06 source manifest, the
250,232 eligible non-sack attempts, scope receipts, chronological
joins, frozen histories and both label classes in every training fold.
The standalone check and execution recorded byte-identical preflight
results. The default local environment lacked XGBoost, so the preflight
and evaluation used the existing verified model runtime with Python
3.14.6, XGBoost 3.2.0, scikit-learn 1.8.0, NumPy 2.5.5 and MLflow 3.19.0.

Both policies used 2,743 own-week feature rows and 1,496 outer games
over 122 weeks, including 478 recent games (2022–2023). Accuracy used
1,491 decided games. Of the 2,992 outer team appearances per policy,
72 primary and 77 lagged used the registered zero-deviation fallback.
Missing majorities accounted for 2 and 4 respectively, with insufficient
exposure accounting for the remaining 70 and 73. Team rates were retained
for those rows. Final starter fields, injuries and vendor QB EPA were
outside the experiment.

The run refit 488 raw-B controls and 976 augmented models with zero new
tuning trials. It used the frozen annual settings and fold-only scaling.
It sealed 244 policy-slate forecast files before scoring. Independent
recomputation matched all sealed files to the approved folds, reproduced
the raw-B probabilities from the preceding reduced-cohort EPA experiment,
and verified the metrics, calibration bins, paired point estimates and
log-loss intervals, multiplicity bounds, and eight finished local
MLflow records.

**No registered comparison advanced.** Lead-passer attribution increased
mean log loss relative to team rates in both learners under both
policies. All four paired log-loss intervals included zero in both
policies. Logistic team rates had small mean gains in both policies.
Lagged XGBoost team rates had the largest single-policy gain, 0.000919.
All four feature additions increased mean loss relative to their
respective parents in the 2022–2023 diagnostic, in both timing policies.
On primary XGBoost, the lead-passer arm picked more winners than raw B
(64.19% versus 63.58%), while its log loss rose from 0.648011 to 0.648987.

| Registered contrast | Primary Δ log loss [95% interval] | Lagged Δ log loss [95% interval] | Primary 98.75% upper bound |
| --- | ---: | ---: | ---: |
| Team rates vs. raw B · Logistic | -0.000135 [-0.002473, +0.002188] | -0.000371 [-0.002634, +0.001907] | +0.002537 |
| Team rates vs. raw B · XGBoost | +0.000218 [-0.002425, +0.002739] | -0.000919 [-0.003856, +0.001961] | +0.003112 |
| Lead passer vs. team rates · Logistic | +0.000246 [-0.003808, +0.004458] | +0.001294 [-0.001761, +0.004208] | +0.005018 |
| Lead passer vs. team rates · XGBoost | +0.000758 [-0.001614, +0.003150] | +0.000892 [-0.000710, +0.002500] | +0.003477 |

Negative changes favor the feature addition. The interval uses 10,000
paired season-stratified circular three-week draws with seed 42.
Advancement required at least 0.005 mean improvement and a nominal
95% interval wholly favoring the addition in both policies, plus the
primary multiplicity-adjusted upper bound below zero.

| Arm | Primary log loss | Primary Brier | Primary accuracy | Lagged log loss | Lagged Brier | Lagged accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Raw B · Logistic | 0.647116 | 0.227435 | 62.91% | 0.649096 | 0.228354 | 62.51% |
| Team rates · Logistic | 0.646982 | 0.227255 | 63.04% | 0.648725 | 0.228062 | 62.84% |
| Lead passer · Logistic | 0.647228 | 0.227352 | 63.58% | 0.650020 | 0.228541 | 64.12% |
| Raw B · XGBoost | 0.648011 | 0.227920 | 63.58% | 0.646439 | 0.227403 | 63.65% |
| Team rates · XGBoost | 0.648229 | 0.227970 | 64.05% | 0.645519 | 0.226939 | 63.72% |
| Lead passer · XGBoost | 0.648987 | 0.228329 | 64.19% | 0.646411 | 0.227355 | 63.85% |

The result estimates the value of rate attribution to a prior-game
proxy on the revised, selected A06 cohort. It leaves the question of
verified starter availability open. The coverage audit documented
partial point-in-time evidence and proxy mismatches. Repeated A06 use
limits generalization. Close this registered screen and retain margin
above expectation in the candidate register. Player availability is
the next separately registered workstream. The 2024–2025 holdout
stayed sealed and Week 17 operations remained unchanged.

Local `artifacts/quarterback_performance/qb-a06-01/` contains
`preflight.json`, `provenance.json`, `outer_seal.json`, `results.json`,
calibration plots and per-fold design records. The evaluation includes
year and recent scores, same-feature learner contrasts, Brier and
accuracy intervals, and log-loss block-length sensitivity. SHA-256
for the forecast seal is
`2a95d230ff5fbcc6559d6193cb8cc7faa844b12d21c3ff209a95ec25c00daefb`.
SHA-256 for the results is
`42b41ac4e3b761e9ae7c357ccc4dc3b287e12001cf866ec40d10021f08361427`.

| Feature and learner | Primary MLflow run | One-week lag MLflow run |
| --- | --- | --- |
| Team rates vs. raw B · Logistic | `34972e5690da448783934e208996a325` | `649db95e25c64805851f3a1709edcdcc` |
| Team rates vs. raw B · XGBoost | `8dd0b4d2b30f457c9b58a96f7c9a99f4` | `2da16adc1c03401e808deb9d237df98f` |
| Lead passer vs. team rates · Logistic | `aacf65036898472b814b6f90b38fb343` | `20970c71f4c845dead975e7dba3d33e3` |
| Lead passer vs. team rates · XGBoost | `b56dd6215f484408a271c4ea21feea05` | `8d69de97b1ea4abeb304a0b83121ad76` |

## Phase 4 · Version 1 availability audit and final proposals

On 2026-12-30 UTC the [availability source audit](PLAYER_AVAILABILITY.md)
screened three season-scoped injury files against pinned A06. Of 799
games, 104 had any timestamp-screened game status on each team. The
sample does not establish complete status for the two rosters or
historical availability of the exact starter. Defer to Version 2.
Seventeen injury rows for two unmatched team-week keys were counted
and excluded. The first coverage check identified those keys and
stopped before producing a report. No outcomes, fitting or tuning.

A keys-only check matched the dynamic XGBoost, margin and series
forecast seals to all 1,496 reduced A06 targets and deadlines under
both policies. The [combined protocol](FINAL_COMBINED_FEATURES.md)
proposes refitting controls and two nested combinations on matched
training keys. The [final evaluation proposal](VERSION_ONE_FINAL_EVALUATION.md)
awaits a separate approval and A06 freeze after the registered result.
January 9, 2027 is the target for Version 1 closeout. Both reserved
seasons and Week 17 operations are outside this work.

## Phase 4 · Final combined-feature owner approval

On 2026-12-30 UTC the owner approved the final combined-feature
methodology and scoped A06 reuse at `6bfceab`. The run must pass
preflight before fitting. Permanently close Version 1 exploration after
the evaluation. Holdout and live operations are outside this approval.

## Phase 4 · Verified final combined-feature result

Run `combined-a06-01` finished on 2026-12-30 UTC at execution revision
`0e41c97fdd40a4401e08defecfd02c452172f81e` under approval `6bfceab`.
The initial standalone preflight blocked on equivalent UTC timestamps
represented in different text forms. The check now compares normalized
timestamps and preserves the approved ledger representation. The
rerun and execution preflight matched byte for byte before fitting.

The run verified the pinned A06 snapshot, the prior comparator seals
and deterministic rating memberships. It kept 39 source games out
of every feature and fitting scope, and used the same 2,743 own-cutoff
rows and 1,496 outer targets per policy over 122 weeks. The recent
slice has 478 targets. It ran 2,928 game-predictor fits and zero tuning
trials using the frozen settings and runtime. Raw B and the individual
series arm reproduced their probabilities from the earlier reduced
EPA experiment exactly. An independent rescore verified all 244 sealed
policy slates, counts, log loss, Brier score, accuracy, calibration,
paired loss intervals and multiplicity bounds, and 24 local MLflow
runs. Dynamic and margin use only earlier league-game keys at their
specified cutoffs. Series uses observed endpoints without EP fitting.

**None of the 18 registered contrasts passed, and no combination
qualified.** Logistic dynamic scoring plus series had the lowest
primary pooled log loss, 0.639746. Against raw B its loss fell by
0.007370 primary and 0.005004 lagged. The lagged nominal interval
included zero and the primary multiplicity bound included zero.
Against dynamic scoring alone, the same addition improved loss by
0.001058 primary and 0.000839 lagged, with both intervals including
zero and both gains below 0.005. Adding margin to that pair increased
log loss in both learners under both policies. XGBoost series alone
had the lowest lagged loss. The registered fallback nominates
logistic Model B for the separately approved final procedure.

| Registered comparison | Primary Δ log loss [95% interval] | Lagged Δ log loss [95% interval] | Primary adjusted upper bound |
| --- | ---: | ---: | ---: |
| Logistic Dynamic + series + margin vs. Raw B | -0.007073 [-0.012332, -0.001686] | -0.004643 [-0.009817, +0.000592] | +0.000494 |
| Logistic Dynamic + series + margin vs. Dynamic | -0.000761 [-0.002969, +0.001484] | -0.000478 [-0.002533, +0.001619] | +0.002408 |
| Logistic Dynamic + series + margin vs. Dynamic + series | +0.000297 [-0.000675, +0.001218] | +0.000361 [-0.000714, +0.001458] | +0.001571 |
| Logistic Dynamic + series + margin vs. Margin | -0.005669 [-0.010812, -0.000353] | -0.002910 [-0.007981, +0.002207] | +0.001840 |
| Logistic Dynamic + series + margin vs. Series | -0.004172 [-0.009411, +0.000965] | -0.002102 [-0.006756, +0.002449] | +0.003112 |
| Logistic Dynamic + series vs. Raw B | -0.007370 [-0.012622, -0.001922] | -0.005004 [-0.010153, +0.000239] | +0.000278 |
| Logistic Dynamic + series vs. Dynamic | -0.001058 [-0.003035, +0.000993] | -0.000839 [-0.002901, +0.001268] | +0.001771 |
| Logistic Dynamic + series vs. Margin | -0.005966 [-0.011193, -0.000535] | -0.003271 [-0.008576, +0.002143] | +0.001681 |
| Logistic Dynamic + series vs. Series | -0.004469 [-0.009523, +0.000671] | -0.002463 [-0.006926, +0.001973] | +0.002972 |
| XGBoost Dynamic + series + margin vs. Raw B | -0.002872 [-0.008759, +0.003236] | +0.001297 [-0.005374, +0.008091] | +0.005874 |
| XGBoost Dynamic + series + margin vs. Dynamic | -0.002642 [-0.004708, -0.000465] | -0.002714 [-0.006010, +0.000743] | +0.000327 |
| XGBoost Dynamic + series + margin vs. Dynamic + series | +0.000263 [-0.000481, +0.001068] | +0.000272 [-0.000334, +0.000896] | +0.001403 |
| XGBoost Dynamic + series + margin vs. Margin | -0.003384 [-0.009265, +0.002783] | +0.001155 [-0.005369, +0.007824] | +0.005577 |
| XGBoost Dynamic + series + margin vs. Series | +0.001631 [-0.003631, +0.007045] | +0.005663 [+0.000050, +0.011384] | +0.009323 |
| XGBoost Dynamic + series vs. Raw B | -0.003135 [-0.009025, +0.003027] | +0.001025 [-0.005543, +0.007839] | +0.005623 |
| XGBoost Dynamic + series vs. Dynamic | -0.002904 [-0.004832, -0.000970] | -0.002986 [-0.006258, +0.000409] | -0.000160 |
| XGBoost Dynamic + series vs. Margin | -0.003646 [-0.009554, +0.002567] | +0.000883 [-0.005519, +0.007543] | +0.005390 |
| XGBoost Dynamic + series vs. Series | +0.001368 [-0.003868, +0.006854] | +0.005392 [-0.000107, +0.011002] | +0.009198 |

The paired intervals use 10,000 circular three-week draws within
seasons, seed 42. The primary multiplicity correction uses the
one-sided 1 − 0.05/18 quantile. Negative differences favor the
first arm. The run also reports per-season and recent results and
two- and four-week log-loss sensitivity.

| Learner and arm | Primary log loss | Primary Brier | Primary accuracy | Lagged log loss | Lagged Brier | Lagged accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic Raw B | 0.647116 | 0.227435 | 62.91% | 0.649096 | 0.228354 | 62.51% |
| Logistic Dynamic | 0.640804 | 0.224413 | 63.92% | 0.644931 | 0.226443 | 63.85% |
| Logistic Margin | 0.645712 | 0.226835 | 62.44% | 0.647363 | 0.227566 | 63.58% |
| Logistic Series | 0.644216 | 0.226001 | 63.85% | 0.646555 | 0.227130 | 63.31% |
| Logistic Dynamic + series | 0.639746 | 0.223900 | 64.12% | 0.644092 | 0.226063 | 63.92% |
| Logistic Dynamic + series + margin | 0.640043 | 0.224066 | 63.85% | 0.644453 | 0.226226 | 63.85% |
| XGBoost Raw B | 0.648011 | 0.227920 | 63.58% | 0.646439 | 0.227403 | 63.65% |
| XGBoost Dynamic | 0.647781 | 0.227541 | 63.45% | 0.650449 | 0.229021 | 62.98% |
| XGBoost Margin | 0.648523 | 0.228140 | 63.78% | 0.646580 | 0.227469 | 63.72% |
| XGBoost Series | 0.643509 | 0.225878 | 63.65% | 0.642072 | 0.225291 | 63.78% |
| XGBoost Dynamic + series | 0.644877 | 0.226198 | 63.65% | 0.647464 | 0.227472 | 64.12% |
| XGBoost Dynamic + series + margin | 0.645139 | 0.226363 | 63.45% | 0.647735 | 0.227585 | 64.05% |

Repeated use of revised A06 and the reduced cohort limit inference.
This comparison estimates the effect of the registered feature and
learner procedures on the selected games. It does not establish a
future forecasting or operational advantage.

**Phase 4 exploration is permanently closed for Version 1.** No
further exploratory tests are scheduled. Model B is nominated for
owner review under the [final selection and holdout protocol](VERSION_ONE_FINAL_EVALUATION.md).
The 2024–2025 holdout remains sealed. Week 17 and the dashboard are
unchanged. The project concludes after Version 1.
[Future Research](FUTURE_RESEARCH.md)

Local artifacts are in `artifacts/version_one/combined-a06-01/`.
The saved provenance records the Python and package versions, approval,
scope receipts and all model settings. Forecast seal SHA-256 is
`0d85fcced8b2cbcd2bf0a97b4b4e3e7396da8f56ff9792687aa91e8ee0788990`.
Results SHA-256 is
`d49fe522d8fa01d24d33642bd60e7d9f55cca8629cb62383dfcecebe837f124c`.

| Learner and arm | Primary local MLflow run | Lagged local MLflow run |
| --- | --- | --- |
| Logistic Raw B | `d61e46ef62d74fcf813f7ce6972cf312` | `08a2989559134d1284e3998d0ec1f6b5` |
| Logistic Dynamic | `998405f59a0041b192b8f409632866ff` | `711ffe8bd9474f058601378064a889b2` |
| Logistic Margin | `5b2d9e9d8b5e4e21bd03ba6114934654` | `1bf71981bdc044fba36afb11329fa120` |
| Logistic Series | `f0dc5a891a8642bf8be33937ac956594` | `d3ef27e5257041aca530d82efd657098` |
| Logistic Dynamic + series | `31d67db3a9c141e986fce46a6b29c335` | `348124a8ced644578e174a864427fe0a` |
| Logistic Dynamic + series + margin | `6aee2088cf7d4464a0b4ee675ff41a6c` | `e7b2c670abf5438691760f39ef3ddcba` |
| XGBoost Raw B | `912f7551c8b241c2a3a234ced7c7b120` | `8b5ce990dc55493ca60725d1ef9fe457` |
| XGBoost Dynamic | `3a8bf2efb3a74a18a00128d57424edca` | `df5d0359250c4e92b709794e3e45b17b` |
| XGBoost Margin | `c6d0c58cbf844ccabe702d5758cc2d4a` | `79beb454685746bcab3e682c5de68ccc` |
| XGBoost Series | `539e65cf72e84b4cba2965cd2d2b1ebd` | `ad32780ef29a4d65a10bf4acf61a9ddb` |
| XGBoost Dynamic + series | `834811ee7e1b435a95b42ca3bd5ec108` | `3d7f5979bf21460eb9e69726a5ae34ce` |
| XGBoost Dynamic + series + margin | `c9673b5924304e479617275487182539` | `79f9b2afdab54d4e872a74f656662e90` |

## Version 1 · Verified final holdout evaluation

The owner approved the final Model B procedure at `fad445e` on
2026-12-30 UTC. Execution froze four logistic fits on 2,743 common
A06 fitting games at `8742831` before any reserved asset lookup.
The independent verification checked logistic objective residuals,
replayed probabilities and bound all fit artifacts to A06 and the
approved training manifest. The first intake command stopped at the
A06 gate because an interim shared classifier edit would change the
pinned snapshot identity. The edit was reverted and restricted intake
reused the original classifier expression in a separately scoped
adapter. A06 files and the original classifier stayed intact.

The restricted snapshot is
`3a3e0b907f66f443ec0090c5d0552a35c6bec540f75d04a3d91db98a7a99b6f0`.
The fixture source is the approved NFLVerse nfldata commit
`79fe552fea78ae59ba10c1035a08caca97c8540b`. The season-specific
processed play-by-play asset IDs are 896858931 (2024) and
896856943 (2025). Source checksums and revisions are captured in the
restricted source lock. Intake verified 544 regular-season targets
and 72 policy-slate histories. A separate fixture-date check found zero
regular-season mismatches in either season. Forecast and score code was sealed at
`e28ae043bb909e15a4a92f7787cbf57c404af935`. The scoring process opened
the separate label store once after all forecasts passed their seal,
at 2026-12-30 04:05:31 UTC.

Primary Model B log loss was 0.632042 against the constant 0.691538.
Paired change was −0.059496 with interval [−0.092243, −0.023271].
The registered directional rule supported Model B. The
[research report](VERSION_ONE_RESEARCH_REPORT.md) contains accuracy,
Brier score, calibration, sensitivity, per-season results and
limitations. Metrics and intervals were independently verified.
The dynamic comparison remains descriptive. No development decision
or refit followed reserved access.

Local data and receipts are under `artifacts/version_one/`.
Fit seal SHA-256 is
`077e183b6ff032ad9555a5d88b60913e5c4735da8787ce84d525863aa7d3b18e`.
Forecast seal SHA-256 is
`4cf4149eae8bc65e95122eea731f7dd8f2bd3e5e082a0d1f41aa6e4907411af8`.
Results SHA-256 is
`fc915d3826c9e803b323a4112cc59913d07a9e1d0b6377498cf6ace721a6d7d8`.

| Arm | Primary local MLflow run | Lagged local MLflow run |
| --- | --- | --- |
| B | `9514ff3874954a9aa42baf1ac2aa0244` | `ef4f41dbd7fd4aeb9142c6d671f74a59` |
| dynamic | `4d9b394694204ccba178080f2a39a25f` | `dd3dd1b2c39944408252bffc6c18d89c` |
| reference | `13f7c8a03a8048719854e401b109f590` | `701336ca026e4165bd718cf72f923cb7` |

### Dashboard and Week 17 release gate

All 17 dashboard, market and isolated PostgreSQL acceptance checks
passed in the dashboard environment. The sandboxed attempt could not
initialize the disposable PostgreSQL cluster. The authorized local
retry passed all cases without connecting to the hosted project.
The XGBoost tests also passed in their pinned runtime. A read-only
GitHub check confirmed the Week 17 paper pilot remains active. No jobs
were dispatched and no workflow or dashboard code changed. Real
Week 17 capture and settlement are pending.

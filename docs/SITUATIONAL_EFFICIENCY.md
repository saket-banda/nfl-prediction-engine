# Situational efficiency · Phase 4 development protocol

**Approved on 2026-12-29 UTC at `80a812f`.** The owner approved the
methodology and pinned A06 reuse. See the
[verified results](EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result).
The 2024–2025 holdout stays sealed.
The frozen live models, preliminary forecasts and official Week 17
workflow continue independently.

## Question and relationship to P01

Do down-specific passing and rushing efficiencies add more predictive
value in shallow boosted trees than in L2 logistic regression? P01 used
logistic regression with an annual hierarchy. The hierarchy sometimes
selected an early-down group, and no first-down child passed. Its
matchup products used all-down rates. The initial XGBoost comparison
held incumbent inputs fixed. This proposal tests fixed situational
groups in both learners and introduces two sets of early-down matchup
products. The archived P01 hierarchy and all-down products serve as
historical context. See the [candidate register](P01_CANDIDATES.md) and
[P01 results](EXPERIMENT_LOG.md#p01--2026-12-23--a06-development-results).

## Features and registered contrasts

Use Model B's 11 raw columns and its same eight eligible regular-season
games per franchise. Reuse the A06 qualifying play definitions,
orientation and pooled yards per play for both teams' offenses and
defenses. Early-down efficiency is downs 1–2 minus all-down efficiency.
First-down efficiency is down 1 minus downs 1–2. Keep the P01 minimum
of 30 qualifying plays for each narrower team, role and family rate.
Below that count the contrast is zero and its fallback is recorded.
Missing core inputs or a missing game are coverage failures.

An early-down matchup arm adds the home offense × away defense and
away offense × home defense products for one play family. Multiply
the corresponding early-down contrasts after they have been standardized
on the training fold. Positive defensive contrasts mean more yards
allowed on early downs relative to the all-down rate. If either component
uses the sparse-coverage fallback or is constant in training, set the
product to zero after scaling. Keep the two main effects for each
product and apply no second scaling. This tests whether relative
early-down performance on one side changes the predictive value of
the opposing side's early-down performance.

| Added group | New columns | Same-learner comparator |
| --- | ---: | --- |
| Early-down passing | 4 | Raw B |
| Early-down rushing | 4 | Raw B |
| First-down passing | 4 | B plus early-down passing |
| First-down rushing | 4 | B plus early-down rushing |
| Early-down passing matchups | 2 | B plus early-down passing |
| Early-down rushing matchups | 2 | B plus early-down rushing |

Register all six comparisons before execution. A first-down or matchup
arm retains its own early-down parent only. The fixed design evaluates
child increments even if their parent's pooled result falls short.
The contrasts against each parent
isolate the increment. Also report each complete child arm against B
as descriptive context for any future review.

## Cohort, controls and fit budget

- Use read-only pinned A06 at pipeline approval `0e7c20b`, with the
  same snapshot, timing views, ordered feature histories and expanding
  training folds as the [schedule study](STRENGTH_OF_SCHEDULE.md). Use 2010
  for warm-up and training labels from 2011 onward. Build features at
  each row's own 24-hour UTC weekly cutoff and check label eligibility
  at the later fitting cutoff. Use primary Option C and the fixed
  one-week-lag sensitivity for both history and labels. At Week 1,
  retain eligible prior-season games.
- Score the same 122 slates and 1,839 games in 2017–2023 for all arms
  and policies. Report 2022–2023 as the same 543-game diagnostic subset.
  A06 enforces chronological eligibility on revised data. Historical
  publication and prospective validation require separate evidence.
- Reuse the frozen logistic B forecasts from `b-a06-rehearsal-01`
  (primary) and `p01-a06-development-01` (lagged), and the sealed
  `XGB_B` forecasts from `xgb-a06-01` for both policies. Verify the
  saved annual settings against their three preceding inner seasons.
  Freeze each learner's existing year- and policy-specific settings
  across every arm and refit weekly. Retain the learner runtimes and
  unweighted labels. Both learners receive identical ordered values
  and training-only scaling per feature set. Keep raw B inputs and
  transforms identical across arms.
- Run at most **2,928 new weekly fits** (six feature arms × two learners
  × two timing policies × 122 weeks), plus frozen control verification.
  Reuse the early-down forecasts in all matching comparisons. Use one
  sealed outer evaluation and zero new tuning trials. The budget
  covers neither cross-family combinations nor first-down products.
  A failed execution may be retried with the same design and separate
  records. Design changes require review.

## Scoring and decision

Report game-weighted log loss and Brier score, winner accuracy on
decided games, and five equal-width calibration bands with counts, mean
forecasts and observed rates. Use existing tie, probability clipping
and 0.5 pick conventions. Report each within-learner feature increment
and its paired interval, the paired XGBoost-minus-logistic difference on
each identical feature set, and the difference in feature increments
between learners. Treat learner and increment-difference contrasts as
descriptive. Report per-season results and full and recent paired
intervals. Use the shared 10,000 circular three-week draws within
seasons with seed 42 and the two- and four-week log-loss sensitivity.

For research consideration, require an incremental **0.005 mean
log-loss reduction per game** and a nominal 95% paired interval wholly
below zero **under both policies**. Also require the primary one-sided
upper bootstrap percentile at `1 - 0.05 / 12` (about 99.5833%) below
zero, using the schedule study's Bonferroni procedure for these twelve
feature–learner tests. Report every registered test. Previous A06 use
limits independent inference beyond this within-study screen.
A qualifying result can inform a separate confirmation protocol.
Close this experiment after the registered run and prioritize new
features on the [roadmap](../PROJECT_PLAN.md#reopened-phase-4-sequence).

## Preflight and records

After approval, test synthetic histories for cutoffs, lag, one-to-one
joins, subgroup fallback, product orientation, fold-local scaling,
missing records and retries. Verify both policies, frozen controls,
ordered feature rows and training memberships on A06. Seal all outer
forecasts before the evaluation join. Pause on missing or conflicting
evidence, with the cohort intact. Preserve snapshot, code and protocol
revisions, settings, feature and fold hashes, fallbacks, predictions,
seeds, results, failures and MLflow links in ignored local storage and
the [experiment log](EXPERIMENT_LOG.md#phase-4--situational-efficiency-proposal).

Keep [margin above expectation](P01_CANDIDATES.md#retained-candidate-for-combined-feature-research)
in the candidate register for a separately proposed combined-feature
experiment.

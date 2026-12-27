# XGBoost · Phase 4 development protocol

**Proposed and approved on 2026-12-27 UTC.** The owner approved this
methodology and A06 pipeline reuse at `8621666`. See the
[verified run](EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result).
The owner reopened Phase 4 for predictive development, starting with
XGBoost. The study runs independently of the live evaluation.
Model B and dynamic scoring continue to serve preliminary and
official forecasts under their existing procedures. Both reserved seasons,
2024 and 2025, stay sealed. The earlier restricted B-only intake remains paused.

## Question and matched comparisons

Can shallow, regularized boosted trees improve home-win probabilities by
learning nonlinear relationships among the same inputs used by the two
existing logistic models?

| Registered comparison | Incumbent development forecasts | Inputs shared by both learners |
| --- | --- | --- |
| XGBoost vs. Model B | Primary `b-a06-rehearsal-01`, verified against `p01-a06-development-01`. Lagged B from the same P01 ledger. | The 11 B columns in their existing order. Eight-game point margin and all-down passing and rushing yards per play for offense and defense on each side, plus the neutral-site flag. |
| XGBoost vs. dynamic scoring | `dynamic-a06-01` and `dynamic-a06-lag-01`. | The same 11 columns plus implied home and away points. Both learners use the rating formula and the same recorded annual half-life for that season and timing policy. |

Register both XGBoost variants before running. Use the dynamic run's
annual half-life for the corresponding selection year's inner and outer
folds. Read it from the frozen selection record and verify that its
selection used only eligible earlier seasons. Keep that choice fixed
throughout the tree search. Compute the ratings for each historical row
at its own cutoff using the eligible scores and the registered team-effect
penalty of 8. The two variants isolate the learner change separately on
each incumbent's inputs. A comparison across input sets combines feature
and learner differences and is descriptive.

Apply the corresponding incumbent's existing fold-local transformation to
both sides of each comparison. Calculate scaling from training rows only,
retain the binary neutral-site flag and apply the existing constant-column
rule. Before using the saved incumbent forecasts, verify the source
fingerprints, feature definitions and order, rating-history keys, annual
selections, ordered training keys with own-week cutoffs, and outer target
keys with cutoffs against the pinned A06 records. Verify that regenerated
inputs for each matched pair are identical before fitting. If required
comparator evidence is unavailable or disagrees, stop and log the mismatch.
The named forecasts are retrospective weekly fits from the
[Model B rehearsal](EXPERIMENT_LOG.md#model-b--verified-development-engine-rehearsal)
and [dynamic scoring screen](EXPERIMENT_LOG.md#phase-4--dynamic-scoring-screen).

## Source and chronological folds

- Use the read-only local input and results databases for the approved
  [Phase 2H A06 snapshot](PIPELINE_REVIEW.md#phase-2h-pipeline-review) at
  `0e7c20b`. Verify snapshot
  `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`
  against the existing pinned pipeline. Scope every input and result to
  2010–2023 and tag all outputs `retrospective` and `revised_only`. Source
  revisions and the regular-season calendar come from the pinned cache.
- Use 2010 for warm-up. In every inner and outer week, refit on the
  expanding set of eligible earlier game labels from 2011 onward. Each
  example uses its own weekly feature cutoff and its label must satisfy
  the later fit's eligibility boundary. Require a distinct game key for
  each training and target row, disjoint training and target sets, and
  one complete target slate at the pinned UTC deadline 24 hours before
  its first kickoff.
- At the first cutoff of each outer season from 2017 through 2023, select
  hyperparameters using the three preceding seasons as weekly inner
  validation folds (2014–2016 for 2017, through 2020–2022 for 2023). Use
  the frozen P01 fold calendar and verify that every inner target label
  is eligible by that outer season opener. Lock the selection for the
  whole season and refit each outer week. Earlier outer labels may enter
  later folds only through these prespecified eligibility rules.
- Run both Option C policies. The primary uses the latest eligible week.
  The lagged sensitivity withholds the previous in-season week from both
  play and rating histories and candidate training labels. Week 1
  retains eligible previous-season history under both policies. Each
  policy uses its own registered annual selections with the same grid.
- Require the same 122 outer slates and 1,839 games in both policies and
  all arms, with exact game IDs and cutoffs. Report 2022–2023 (36 slates
  and 543 games) from those same outer predictions. A missing core input,
  label or forecast, a duplicate, a nonfinite value, or an invalid
  cutoff blocks the affected comparison before scoring. Record the
  failure and keep the registered cohort intact.

## Hyperparameter budget

Use the XGBoost tree booster with `binary:logistic`, CPU histogram trees,
and one thread. Fix the learning rate at 0.05, L2 penalty at 5, L1 penalty
and split gamma at 0, and both row and column sampling at 1. Use seed 42,
unweighted game labels, and otherwise the defaults of the exact version
recorded before execution. Pin the experimental runtime and dependency
versions in its own local environment and record the resolved settings.

Test exactly eight configurations from this grid.

| Parameter | Values |
| --- | --- |
| Maximum depth | 1, 2 |
| Boosting rounds | 100, 200 |
| Minimum child weight | 5, 15 |

Select separately for each outer season, feature set and policy by pooled
per-game inner log loss. Break exact ties by shallower depth, then fewer
rounds, then higher minimum child weight. Freeze the chosen setting before
producing outer forecasts. The registered run has at most 56 inner trial
evaluations per feature set and policy (eight settings at seven season
openers), with one weekly outer fit for each selected arm and policy.
Use one full outer evaluation. Early stopping, post-hoc recalibration,
feature selection, extra settings, and selecting a variant or policy
from the outer results are outside the budget. An execution failure can
be retried with the same protocol and inputs under a separate recorded
attempt. Any design or budget change returns for review before fitting.

## Scoring, uncertainty and decision

Store complete inner predictions before opening their validation labels
for selection. Seal and independently verify the complete outer forecast
records before opening the outer evaluation join for scoring. Historical
label use for eligible training and rating calculations follows the fold
rules above.

- For each arm and policy, report per-game log loss and Brier score.
  Designated home wins are positive and ties are non-home-wins. Clip
  probabilities to `[1e-15, 1 - 1e-15]` for log loss only. Report winner
  accuracy as correct picks over decided games, with a separate tie
  count. Pick the designated home team at exactly 0.5.
- Report reliability plots and tables using the existing five equal-width
  bands over 0–1. Give each band's count, mean forecast and observed
  home-win rate. Mark empty bands and flag small samples when interpreting
  extreme probabilities. Show pooled and recent metrics, per-season
  score differences and annual settings. Publish accuracy, log loss,
  Brier score and calibration for both incumbents alongside the two
  challengers.
- For each matched contrast, report XGBoost minus its incumbent for mean
  log loss, mean Brier score and accuracy in percentage points. Report
  paired 95% percentile intervals for these differences on the full
  development cohort and the recent subset. Resample 10,000 circular
  three-week blocks within each season with seed 42, trimming each
  season to its original week count and keeping all paired games in
  each selected week together. Recompute each metric with equal weight
  per eligible game. Use common draws across arms and report two- and
  four-week block sensitivity for log loss. Negative loss differences
  and positive accuracy differences favor XGBoost.
- For further research consideration, require an average log-loss
  reduction of at least 0.005 per game and a three-week paired interval
  wholly below zero for **both matched comparisons under both policies**.
  The per-contrast intervals are nominal and the rule requires all four
  screens to pass. The 2022–2023 results, calibration and secondary
  metrics are diagnostics. Report disagreements among metrics, policies
  or seasons. If a screen misses the rule, record the result and close
  this registered search at its budget. A pass warrants owner review
  for independent confirmation. Any change to an operational model or
  final-evaluation scope requires a separate decision.

A06 uses revised data and its outer seasons have already informed
research decisions. The paired intervals quantify sampling variability
for these predictions but cannot account for repeated design choices,
source revisions or uncertainty in future seasons. The recent subset
overlaps the full cohort and contains only two seasons. Read the results
as continued development evidence.

## Records and scope

Before any fit, record the owner's approval and the exact reviewed
protocol revision in the [project plan](../PROJECT_PLAN.md#approval-record).
After approval, verify fold boundaries, join cardinality, late corrections,
missing data, holdout isolation and retry behavior with synthetic outcomes
before executing on A06. Keep all run artifacts in separate ignored local
storage. Save the study and run IDs, snapshot and comparator fingerprints,
code and protocol revisions, configuration, dependency versions, seeds,
fold and feature manifests, trial losses, selections and timestamped
probabilities. Append results, matched comparisons, failure and recovery
records, limitations and local MLflow run IDs to the
[experiment log](EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result).

The run uses local compute and separate research outputs. It has no publication
path into the frozen models, preliminary forecast ledger, dashboard or official
Week 17 capture and settlement. Live prediction evidence stays with the
[prospective study](PROSPECTIVE_SLATE.md).

# Phase 4 · Final combined-feature protocol

Run one registered experiment on pinned A06 and then close Version 1
exploratory model development. The owner approved the methodology and scoped A06 reuse at
`6bfceab` on 2026-12-30 UTC. Holdout access is outside scope. [Availability audit](PLAYER_AVAILABILITY.md)

## Fixed comparisons

Does observed series conversion add to opponent-adjusted expected
scoring, and do recent scoring surprises add information after both are
included? Dynamic scoring previously improved log loss on the full A06
cohort. Margin above expectation and XGBoost series conversion showed
supported gains below the practical threshold. Their earlier estimates
came from different comparisons and serve as motivation. [Prior results](EXPERIMENT_LOG.md)

| Arm | Inputs | Role |
| --- | --- | --- |
| B | Raw Model B | Yardage and scoring control |
| D | B + dynamic opponent-adjusted scoring | Individual scoring control |
| M | B + margin above expectation | Individual residual control |
| S | B + series conversion efficiency | Individual non-yardage control |
| D+S | B + dynamic scoring + series conversion | Tests whether series conversion adds information to expected scoring |
| D+S+M | B + dynamic scoring + series conversion + margin above expectation | Tests whether recent scoring surprises add to the combination |

Evaluate logistic regression and XGBoost in every arm. Hold learner
settings fixed between D and both combinations so the increment against
D isolates the feature addition. A contrast against a control with a
different frozen setting compares the full procedures. Same-input
learner contrasts and comparisons between individual controls are
descriptive. No other subsets, interactions, recalibration or blends.

## Cohort, features and budget

- Use the [frozen reduced A06 scope](EPA_RECONCILIATION.md#reduced-cohort-protocol).
  It has 2,743 own-cutoff feature rows per policy, 1,496 outer games
  across 122 weeks in 2017–2023 and 478 recent games. Require the same
  ordered training and target keys and deadlines for all arms under both
  policies. Apply the fixed 39-game quarantine to all training and
  target keys, focal histories and league histories used for ratings.
  Keep the frozen eight-game focal order and no substitute games.
- A keys-only check verified the saved outer seals for the dynamic
  XGBoost comparison, schedule study and EPA study. In each policy,
  all 122 slates contain the 1,496 frozen target keys at their exact
  cutoffs. Series already evaluated those exact targets. Refit every
  individual control on the common training scope instead of comparing
  against forecasts fit on fuller histories. Preserve original runs.
- D adds the two fixed offense/defense matchup score estimates, with
  venue and franchise penalty 8. Apply the frozen policy-specific
  dynamic half-life for each outer year to training rows at their
  own cutoffs and to targets in those folds. [Dynamic scoring rules](DYNAMIC_SCORING.md)
- M averages each side's margin above expectation over the fixed eight
  games. Compute each expected margin at that source game's own cutoff
  using eligible non-quarantined league history, the fixed 365-day
  window and penalty 8. Its actual margin enters only when the game
  later qualifies for a forecast's focal history. [Margin rules](STRENGTH_OF_SCHEDULE.md#margin-based-strength)
- S uses the four approved pooled offensive and defensive conversion
  rates from reconciled regulation series, the existing kneel exclusion
  and positive role denominators. It uses observed endpoints without
  estimating EP. [Series rules](EPA_SUCCESS_RATE.md#proposed-cutoff-scoped-ep-and-success-definitions)

Freeze the ordered reduced-row and fold receipts at SHA-256
`000b9aab5f1e9335d0d72661d51080c0ad0a85db36a4e1dd83e4eff90f088ea6`
and `d5a485637fa4fb1bfd7a6bd043039cc62e93bd57a38dccbf6567becb0246ed69`
respectively. Record the comparator seals and exact per-setting receipts
in the execution record.

Keep the 2010 warm-up, training labels from 2011, prior-season Week 1
history, the 24-hour UTC deadline and both fixed Option C policies.
B/M/S use the frozen annual raw-B settings in each learner. D and both
combinations use the original dynamic logistic and XGB_Dynamic annual
settings. Verify exact selection receipts and runtime. Share ordered
raw features between learners and scale only within training folds.
Allow **zero tuning trials and at most 2,928 predictor fits**
(122 weeks × 2 timing policies × 6 arms × 2 learners).

Before fitting, verify the exact A06 and reduced manifest identities,
one-to-one chronological joins, both label classes, rating eligibility
and source-cutoff membership, series denominators and frozen settings.
A failed check blocks fitting for review. Keep feature provenance,
fit keys, dependencies, seeds and MLflow records local. Seal the matched
predictions before pooled scoring.

## Scoring and closing the screen

For each combination and learner, register comparisons against B, D,
M and S. Also register D+S+M minus D+S in each learner. This gives
**18 registered contrasts**. To qualify, a candidate must pass every
comparison registered for it.

Require at least **0.005 lower mean log loss** and a nominal paired
95% interval wholly below zero in **both** timing policies. Require
the primary one-sided bootstrap upper bound at the 99.7222% percentile
(exactly 1 − 0.05/18) below zero. Use 10,000 shared season-stratified
circular three-week bootstrap draws with seed 42 and two- and four-week
log-loss sensitivity. Report paired log loss, Brier score, decided-game
accuracy, five-band calibration, counts, recent and individual seasons.
Apply the existing label and tie conventions. Recent results and
cross-learner differences are descriptive.

A06 reuse limits inference. A qualifying result nominates a candidate
for final testing. Whether or not a model qualifies, close Phase 4
exploration when this experiment ends. Report every registered decision
and preserve failures and any deviations.
[Final selection and holdout proposal](VERSION_ONE_FINAL_EVALUATION.md)

The [verified result](EXPERIMENT_LOG.md#phase-4--verified-final-combined-feature-result) closes Version 1
exploration and records the logistic Model B nomination.

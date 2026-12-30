# NFL prediction engine · Version 1 research report

## Findings

**Model B beat the preregistered home-win reference on the complete
2024–2025 regular-season holdout.** Under primary timing its mean log
loss was 0.632042 versus 0.691538. The paired difference was **−0.059496**
with a **95% interval of [−0.092243, −0.023271]**. The interval was wholly
below zero, satisfying the registered decision rule. The conclusion
applies to revised retrospective data under the fixed procedure.
[Approved evaluation protocol](VERSION_ONE_FINAL_EVALUATION.md)

| Timing | Arm | Log loss | Brier score | Correct / decided | Accuracy |
| --- | --- | ---: | ---: | ---: | ---: |
| Primary | Model B | 0.632042 | 0.221091 | 347 / 543 | 63.90% |
| Primary | Dynamic scoring | 0.627542 | 0.219128 | 357 / 543 | 65.75% |
| Primary | Home-win reference | 0.691538 | 0.249192 | 291 / 543 | 53.59% |
| One-week lag | Model B | 0.633847 | 0.221849 | 345 / 543 | 63.54% |
| One-week lag | Dynamic scoring | 0.629648 | 0.220173 | 349 / 543 | 64.27% |
| One-week lag | Home-win reference | 0.691538 | 0.249192 | 291 / 543 | 53.59% |

All arms scored **544 games across 36 slates**. One tie counted as a
non-home-win in probability scores and was excluded from accuracy.
The reference assigned a constant 55.52% home-win probability from
the frozen A06 training cohort. The lagged B-minus-reference change
was −0.057691 (95% interval [−0.090607, −0.022278]). The primary
two- and four-week intervals were [−0.089133, −0.027110] and
[−0.091805, −0.022427], respectively.

Dynamic scoring had lower pooled primary loss than B by 0.004499,
with a paired descriptive interval of [−0.011214, +0.002033]. Its
primary loss was lower in 2024 and higher in 2025. The holdout leaves
the Model B nomination and operational models intact.

| Season | Primary B log loss | Primary dynamic log loss | Primary reference log loss |
| --- | ---: | ---: | ---: |
| 2024 | 0.636733 | 0.625666 | 0.691946 |
| 2025 | 0.627350 | 0.629419 | 0.691130 |

### Primary Model B calibration

| Predicted home-win band | Games | Mean forecast | Observed home-win rate |
| --- | ---: | ---: | ---: |
| 0–20% | 5 | 17.94% | 20.00% |
| 20–40% | 93 | 33.84% | 32.26% |
| 40–60% | 228 | 50.46% | 45.61% |
| 60–80% | 189 | 68.25% | 69.31% |
| 80–100% | 29 | 83.56% | 86.21% |

Sparse extreme bins limit calibration conclusions. The middle band
contains 228 games and averaged a forecast 4.85 percentage points above
its observed home-win rate.

## Methodology and reproducibility

Exploratory work used pinned 2010–2023 A06 data. In the last experiment,
the six registered feature arms shared 1,496 targets and chronological
training keys across logistic regression and XGBoost. No contrast
cleared the 0.005 practical gain and uncertainty rules. The registered
fallback nominated logistic Model B and exploratory development closed.
[Development findings](EXPERIMENT_LOG.md#phase-4--verified-final-combined-feature-result)

Both holdout logistic arms were fit once per timing policy on the same
2,743 reduced A06 games, with C = 0.01 and training-only scaling. The
dynamic comparator used a 120-day half-life and franchise penalty 8.
Model B uses eight eligible prior games per team, pooling scoring margin
and offensive and defensive passing and rushing rates, plus the venue
flag. The forecast history could advance using eligible earlier holdout
plays and scores. The fit, scaling, thresholds and reference stayed
fixed. The 24-hour weekly UTC cutoff applied to every game on a slate.
The sensitivity policy also excluded the preceding in-season week.

The four A06 fits passed an independent logistic optimality check and
probability replay before the first reserved lookup. Restricted intake
locked the approved season-specific play-by-play assets and immutable
fixture revision, verified full schedule and play coverage, and
materialized only eligible prior history for each of 72 policy slates.
The complete forecast ledger was sealed before evaluation labels were
opened. Independent checks reproduced the metrics, calibration counts
and both policies' paired log-loss intervals from the sealed forecasts.
Uncertainty used 10,000 circular three-week blocks within season with
seed 42. The historical fixtures and play inputs come from
nfldata and nflverse. [Provenance and run record](EXPERIMENT_LOG.md#version-1--verified-final-holdout-evaluation)

## Limitations

- Revised schedules, scores and play records can incorporate later
  corrections. The chronological eligibility rules reduce leakage in
  the revised study. They do not certify exact source publication at
  historical cutoffs.
- A06 was reused for development and the final freeze used a reduced
  training cohort. Final coverage includes both complete held-out
  seasons. That provides an independent evaluation of this fixed
  procedure over these two seasons, with limited generalizability to
  other seasons and operating conditions.
- The only confirmatory contrast was B versus the home-win reference.
  The dynamic comparator, year slices and fixed reporting lag are
  descriptive. The results do not establish market profitability or
  timely live performance.

## Dashboard and operational validation

The 17 dashboard and market acceptance checks passed, including
the disposable PostgreSQL capture-and-settlement round trip,
preliminary revision isolation and immutable archive retries.
The existing Week 17 GitHub workflow was verified active in a
read-only check. Its schedule, pinned runner and dashboard code
were unchanged. Real-slate dashboard acceptance still depends on
the verified official capture and settlement.

## Week 17 prospective results · Pending

This section remains pending until the existing automated capture and
settlement have been verified. The prospective slate is a separate
operational record. A delayed or incomplete capture or settlement
will be recorded as a gap. [Week 17 closeout checks](PROSPECTIVE_SLATE.md#week-17-closeout-checks)

1. Verify the on-time capture receipt, the 24-hour cutoff, the shared
   quote snapshot, and the matching 16 official games for both models.
   Check Official and Preliminary dashboard separation.
2. Verify finals and exchange settlement for every market. Reconcile
   trades, costs, fees, payouts, net paper P&L and return on cost.
   Record the Actions links and any gaps in this section.
3. Run the final checks, confirm the report agrees with the dashboard
   and archive the Version 1 release by the January 9, 2027 target.
   Leave the existing Week 17 automation in place.

## Future Research

The project concludes with Version 1. The [Future Research section](FUTURE_RESEARCH.md)
documents potential benefits, limitations and data requirements for
availability, coaching, player matchups, tracking and vision, neural
networks and ensembles, and additional sources and infrastructure.
These directions remain unimplemented.

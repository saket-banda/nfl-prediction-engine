# NFL prediction engine · Phase 9 reproducibility report

**Draft · 2026-12-25 UTC.** Model B remains the operating benchmark.
Revised-data development results and engineering checks are available.
Week 17 capture and paper settlement are pending. The 2024–2025 holdout
remains sealed. This draft records the existing evidence and the steps
to check it. Phase 9 remains open.

## Question and evidence boundaries

Can more detailed team statistics or opponent-adjusted scoring improve
weekly home-win probabilities? Compare forecasts on identical games and
UTC deadlines, 24 hours before the first kickoff of each NFL week. Log
loss is primary. Brier score, winner accuracy and calibration complement it.

| Evidence | What it answers | Status |
| --- | --- | --- |
| Revised retrospective A06 | How the registered methods compare across chronological development slates | Verified on 2017–2023 outer predictions from the approved 2010–2023 cache |
| Historical replay | Whether exact source revisions were public and complete by historical cutoffs | Selected games audited. No complete season or frozen replay batch verified |
| Final holdout | How a locked procedure performs on reserved games | Both seasons sealed. A06 fit freeze verified |
| Prospective publication | Whether the engine can capture, publish and settle the same games with timely market evidence | Hosted rehearsal passed. Actual Week 17 run pending |

A06 contains later revisions. Its chronological split controls which
games may enter a fold. Publication eligibility requires a separate
receipt or exact revision check. The 2022–2023 slice reuses the
development predictions. Consult the [research design](RESEARCH_DESIGN.md),
[weekly boundaries](WEEKLY_BOUNDARIES.md) and [pipeline review](PIPELINE_REVIEW.md)
for the original rules and replay gaps.

## Verify the environment and snapshot

Use a clean committed checkout, Python 3.14.6 and the dependency constraints
from the execution revision. Follow the [local setup](../README.md#start-locally),
including both Git privacy hooks. The completed A06 model runs used
scikit-learn 1.8.0 and one BLAS thread. MLflow 3.19.0 is optional for
reading the JSON reports and required to regenerate the tracked runs.

Use the existing verified cache under `data/audit/`. If absent, recover
only the exact 2010–2023 assets and pre-holdout schedule pinned by
[`config/nflverse_audit.json`](../config/nflverse_audit.json) as described
in the [source audit](../README.md#reproduce-the-source-audit). If the
pinned bytes cannot be recovered, record the gap and stop the affected
reproduction. Keep local caches and artifacts ignored.

Run the following checks from the repository root with the cache present.

```sh
make doctor
make audit
make ingest
make verify-ingest
make fold-audit
make timing-audit
make check
```

The expected snapshot ID is
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Verify 3,631 regular-season game keys and 643,377 play rows, zero unresolved
team aliases, and 241 audited weekly boundaries in the source calendar.
The outer development window has 122 weeks and 1,839 targets. The recent
subset has 36 weeks and 543 targets. For raw-play and historical-receipt
samples, follow the [pinned pilot and parser procedures](../README.md#reproduce-the-expanded-coverage-check).

## Trace and reproduce model results

Start by reading the saved run reports and their completed tracking
records. Match source snapshot, Git revision, game IDs, cutoffs and
training membership to the pinned audit. Read outcomes only from the
separate A06 results database and join after predictions are available.
Check that both Option C policies have the same target keys and cutoffs.
The primary policy includes the latest eligible week. The sensitivity
policy withholds the preceding in-season week from features and fitting
labels. Each learned transformation is fit inside its training fold.

The table gives the original execution revisions and local output folders.
Paths are relative to `artifacts/`. The [experiment log](EXPERIMENT_LOG.md)
supplies full revisions, MLflow IDs, paired intervals and historical failures.

| Run | Git revision | Local evidence |
| --- | --- | --- |
| P01 development comparison | `e5e9913` | `p01/p01-a06-development-01/` |
| Model B engine rehearsal | `6252580` | `baseline/b-a06-rehearsal-01/` |
| Elo | `9fe8f38` | `elo/elo-a06-02/` |
| Recency-weighted form | `010d576` | `recency/recency-a06-01/` |
| Opponent-adjusted form | `35cac59` | `opponent_adjusted/opponent-a06-01/` |
| Dynamic scoring, primary | `d9b2e33` | `dynamic_scoring/dynamic-a06-01/` |
| Dynamic scoring, sensitivity | `58cc42e` | `dynamic_scoring/dynamic-a06-lag-01/` |
| Model B fixed A06 fit and seal | `ea030d3` | `p01-final/b-a06-final-freeze-01/` |

For a full rerun, use a separate local checkout with the verified A06
cache and a writable, empty artifact directory. Switch to each execution
revision from the table before running its command. Install the revision's
editable package and locked dependencies, including
`.[tracking]` using `requirements/dev-constraints.txt`. Execute the commands
in order where one run needs another. The challenger runners resolve
the P01 and B rehearsal under the original directory names shown below.
If those verified comparators already exist, copy only those A06 run
directories privately into the scratch checkout and skip their fits.
Keep the original runs out of the scratch output path for everything
else. Use unique new run IDs for any reruns in an existing checkout.

```sh
.venv/bin/python -m nfl_prediction_engine.p01_development p01-a06-development-01
.venv/bin/python -m nfl_prediction_engine.baseline rehearse b-a06-rehearsal-01
.venv/bin/python -m nfl_prediction_engine.elo_benchmark repro-elo-a06
.venv/bin/python -m nfl_prediction_engine.recency repro-recency-a06
.venv/bin/python -m nfl_prediction_engine.opponent_adjusted repro-opponent-a06
.venv/bin/python -m nfl_prediction_engine.dynamic_scoring repro-dynamic-primary
.venv/bin/python -m nfl_prediction_engine.dynamic_scoring repro-dynamic-lag --policy sensitivity
```

Use only the archived settings and budget for each reproduction.
Compare targets, fold hashes, annual choices, probabilities and
aggregate scores against the original `results.json` and verification
records. New runs have their own timestamps and tracking IDs. To
recompute the published uncertainty intervals, use the registered
within-season circular bootstrap over weekly blocks. The primary
interval uses three-week blocks, 10,000 draws and seed 42. For
calibration checks compare predicted means with observed rates and
counts in the five recorded probability bands.

For a standalone engine smoke test at the B rehearsal revision, run
`baseline fit` and `baseline score` as separate processes using the
[2023 Week 18 example](../README.md#fit-and-score-a-model-b-development-slate).
Repeat the score command and check that it retains the original
timestamped predictions.

### Verified development results

Probability scores use all 1,839 targets and count a tie as a
non-home-win. Winner accuracy uses 1,832 decided games and picks the
designated home team at exactly 0.5.

| Model and timing policy | Log loss | Brier score | Winner accuracy |
| --- | ---: | ---: | ---: |
| Training home-win rate, primary | 0.690190 | 0.248518 | 54.53% |
| Model B, primary | 0.646564 | 0.227360 | 62.34% |
| P01 hierarchy and matchups (HM), primary | 0.649480 | 0.228639 | Unreported |
| Elo, primary | 0.645874 | 0.227037 | 62.72% |
| Recency-weighted B, primary | 0.647292 | 0.227882 | 61.74% |
| Opponent-adjusted B, primary | 0.646957 | 0.227462 | 62.83% |
| Dynamic scoring, primary | 0.640074 | 0.224175 | 64.08% |
| Model B, sensitivity | 0.649001 | 0.228465 | 62.34% |
| Dynamic scoring, sensitivity | 0.643471 | 0.225866 | 63.43% |

HM increased primary log loss by 0.002916. Elo's small improvement
missed the registered 0.005 threshold and its interval included zero. Recency
and opponent adjustment worsened pooled log loss. Dynamic scoring lowered
log loss by 0.006491 on primary (95% paired reduction interval
[0.001257, 0.011653]) and 0.005530 on sensitivity. Both passed the
registered screen. B led on the 2022–2023 slice under both policies,
and the primary dynamic forecast's lowest probability band contained
42 games with a 16.25% mean forecast and a 26.19% observed win rate.
Those results support keeping B operational and checking the challenger
on fresh games. See the [original comparisons](EXPERIMENT_LOG.md#phase-4--dynamic-scoring-screen).

The first Elo attempt stopped at cutoff verification. It compared UTC
strings that expressed the same instant in different formats. The
verified attempt normalized them and checked keys again. The dynamic
sensitivity run retained an outdated comparator display label. The
saved fingerprint identifies the correct sensitivity comparator. Keep
these deviations and the rejected experiments in the evidence trail.
Starting-QB coverage and XGBoost remain deferred.

### Check the fixed Model B fits without opening the holdout

Review the archived `verification.json` and `fit_seal.json` for
`b-a06-final-freeze-01`. The original seal SHA-256 is
`23a7e9373510e94294299e4902573a8cb61fc165234211a08076cc1863a7dbd0`.
Both fits chose `C=0.01` and used 3,375 A06 training games. The
verifier checked the fold membership, scaling, reference rate and
objective gradients. The following commands repeat the A06-only fit and
verification in a disposable checkout at `ea030d3`.

```sh
.venv/bin/python -m nfl_prediction_engine.final_freeze freeze repro-b-a06-freeze
.venv/bin/python -m nfl_prediction_engine.final_freeze verify repro-b-a06-freeze
```

This verifies the A06 fit stage. Access to reserved inputs and outcomes
is outside this draft's scope. Follow the
[original fit-freeze record](EXPERIMENT_LOG.md#phase-6--verified-a06-final-fit-freeze)
for the existing provenance.

## Publication and dashboard checks

Run the offline market and dashboard tests with the following command.

```sh
.venv/bin/python -m pytest -q tests/test_market_benchmark.py tests/test_cloud_week17.py tests/test_dashboard_data.py
```

The hosted [rehearsal run](https://github.com/saket-banda/nfl-prediction-engine/actions/runs/51737132829)
used scheduler `a3677b0` and pinned runner `f9967c8`. It reconciled
224 completed 2026 games from Weeks 1–15, scored 16 targets with each
frozen model and tested the private receipt archive in a rollback.
The synthetic settlement checks verified fees and payouts. The
read-only [dashboard](../dashboard/README.md) has synthetic evidence for
matched display and performance trends. There were no retained
rehearsal predictions, quotes or paper results.

The dashboard release candidate was exercised using synthetic fixtures for
pre-cutoff and missed capture states, paired publication, incomplete pairs,
pending and completed paper settlement, mismatched quotes and read failures.
A disposable PostgreSQL instance applied the checked-in market migrations.
Streamlit read the real SQL projections and showed a synthetic midpoint
of 0.55 and a settled hypothetical net result of 0.42 after a 0.56 entry
and 0.02 fee. The existing hosted reader also passed its scoped read
against the empty pre-cutoff views. These are engineering checks with
synthetic outcomes where applicable. See the [dashboard guide](../dashboard/README.md).

The [recurring schedule candidate](../ops/README.md) preserves the existing
24-hour cutoff and both frozen model files. It remains staged pending Week
17 closeout, the next verified slate and a hosted rehearsal with its own
publisher. Early-season coverage requires an agreed policy when the
verified same-season lookback is insufficient.

**Week 17 remains pending.** The deadline is 2026-12-31 01:15 UTC
(December 30, 8:15 p.m. ET). The separate challenger fit uses season-reset
features, with live ratings derived from 2026 games only. The historic
A06 dynamic metrics above describe the screened challenger procedure.
To complete the prospective evidence, record the live capture and
settlement run links, both exact versions, the 16 matched game keys
and quote observation and receipt times. Run the
[read-only closeout audit](../supabase/queries/week17_closeout.sql)
after the slate settles. Preserve the original predictions and snapshots
and record any outcome revisions separately. Use the verified exchange
payouts for all paper results.

Compare B, the challenger and Kalshi on the same decided games. Kalshi's
midpoint is a market probability proxy. Paper entry uses the available
side-specific ask, verified liquidity and fees. The combined model
remains optional and unfit. The archived market coverage probes did
not establish complete historical coverage. One settled slate can
verify the workflow, while market edge requires a larger prospective
cohort with paired uncertainty estimates. See the
[market protocol](MARKET_BENCHMARK.md) and [Week 17 run record](PROSPECTIVE_SLATE.md).

## Checks performed for this draft

- Reverified the existing A06 cache and ingestion, and reran the fold
  and timing audits and `make doctor` and `make check` (284 tests and
  15 subtests).
- Recomputed pooled log loss, Brier score and winner accuracy from the
  original saved B forecasts and both saved dynamic-scoring comparisons.
  All matched their aggregate reports and shared the full 1,839
  game-and-cutoff keys. Cross-checked the original fit seal digest.
- Documented the full rerun procedures from the registered runners.
  Model fitting, full replay, reserved evaluation, and live capture or
  settlement were outside this draft's verification pass.

## Phase 4 follow-up · XGBoost

The [verified development run](EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result)
links the approved protocol, execution revision, pinned A06 source and
four local MLflow records. All four matched log-loss contrasts missed the
advancement rule. The underlying run directory has 244 sealed outer
slates, each annual selection and a calibration report. An independent
rescore verified the paired metrics and intervals. This follow-up has
no reserved-season or live evaluation evidence.

## Phase 4 follow-up · Strength of schedule

The [schedule experiment record](EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result)
links the approved protocol, two frozen controls per policy, execution
revision, read-only A06 snapshot and twenty local MLflow runs. An
independent rescore verified 463 rating histories, 244 sealed slates,
the evaluation metrics and calibration bands, and the paired log-loss
intervals and multiplicity bounds. The best mean gain missed the
registered advancement threshold under both policies. The results
cover revised retrospective development.

## Phase 4 follow-up · Situational efficiency

The [verified report](EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result)
records the preflight recovery, 2,928 registered fits, twelve paired
tests, matched feature controls, and local run evidence. No contrast
passed the advancement rule. Forecast seals and reported results were
independently verified on pinned revised A06.

## Phase 4 follow-up · EPA and success-rate preflight

The [blocked source preflight](EXPERIMENT_LOG.md#phase-4--epa-and-success-rate-source-preflight)
records event-order and endpoint conflicts, coverage by family and the
affected feature and EP training scopes. The gate stopped all groups
before fitting or model evaluation. The pinned snapshot and prospective
work retain their separate scopes.

## Phase 4 closeout · Final combined features

The [verified run](EXPERIMENT_LOG.md#phase-4--verified-final-combined-feature-result)
records the fixed A06 cohort, matched fits, 244 sealed policy slates and
18 paired contrasts. The independent rescore reproduced the exact
control probabilities on the previously matched series and B arms,
and verified the metrics, calibration and multiplicity bounds.
No registered contrast passed. The fallback nominated logistic Model
B. All Version 1 exploratory work is closed.

The [final evaluation protocol](VERSION_ONE_FINAL_EVALUATION.md)
contains the remaining approval, freeze, and restricted access gates.

## Future Research

The project concludes after Version 1. The [research directions](FUTURE_RESEARCH.md)
describe possible benefits, limitations and data requirements for
availability, coaching, matchups, tracking, neural models, ensembles
and better source infrastructure.

## Version 1 final evaluation

The [research report](VERSION_ONE_RESEARCH_REPORT.md) and
[final run record](EXPERIMENT_LOG.md#version-1--verified-final-holdout-evaluation)
document the verified A06 fit seal, restricted source lock, 72 sealed
slates, single outcome join and independent statistical checks.
The four frozen fits and restricted row-level artifacts are local.
Week 17 prospective evidence remains a separate pending section.

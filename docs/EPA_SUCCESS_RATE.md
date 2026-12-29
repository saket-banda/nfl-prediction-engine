# EPA and success rate · Phase 4 audit and protocol

**Approved on 2026-12-29 UTC at `19957d6`.** The
[completed preflight](EXPERIMENT_LOG.md#phase-4--epa-and-success-rate-source-preflight)
blocked all five groups before fitting. Its source evidence and scope
manifests are available for review.
Both reserved seasons stay sealed. Live forecasts and the official
Week 17 evaluation continue independently.

## Coverage audit

Verified the existing [source lock](../config/nflverse_audit.json) and
read-only A06 snapshot
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
Joined only the cached 2010–2023 regular-season files to eligible A06
plays by game ID and play ID. The join matched all 456,018 keys across
3,631 games, including 267,369 passing and 188,649 rushing plays. No
eligible keys were duplicated or missing. All 14 pinned files contained
the audited state and derived fields.

| Audit measure | Observed coverage |
| --- | ---: |
| Finite vendor expected points (`ep`) | 456,018 / 456,018 |
| Finite vendor EPA (`epa`) | 456,016 / 456,018 |
| Binary vendor `success` | 456,016 / 456,018 |
| Vendor successes agreeing with EPA > 0 on comparable rows | 456,016 / 456,016 |
| Binary vendor `series_success` | 456,018 / 456,018 |
| Unique game–possession-team–series keys with consistent labels on screened plays | 201,707 / 201,707 |

The two missing EPA and success values were in 2010 and 2019. The audit
also counted 3,154 overtime plays. Quarter, clock, down, distance, field
position, possession, defense and drive were present on all screened
plays. These are play-key and field coverage checks. They establish
neither full transition coverage nor complete series endpoints. For
example, the retained pass and rush rows omit field-goal events needed
to reconstruct next scores. The pinned full event sequences need their
own reconciliation before fitting. Repeat the aggregate audit with
`.venv/bin/python scripts/audit_epa_coverage.py`. It writes ignored
`artifacts/epa_coverage.json`. No game outcomes were joined or predictive
models fitted during the audit.

## Source availability and leakage

The locked assets were updated in November and December 2026. Their
hashes identify the bytes and their metadata dates bound those revisions.
The existing [archive audit](HISTORICAL_COVERAGE.md) leaves gaps in
cutoff-scoped version coverage. A normal publication schedule and
tentative correction window provide context for obtaining new receipts.
They do not establish publication of an exact revision at a past cutoff.
[nflverse update guide](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)

EPA measures how much a play changes expected points from the original
offense's perspective. State, possession changes, scoring and terminal
boundaries matter. The 2026 nflfastR rebuild uses a spline EP model
derived from a boosted teacher, adds a newer era and changes scoring
values and downstream EPA. Public documentation describes rebuilding
play-by-play back to 2001. The training source uses seasons through the
most recent season at build time. The exact fitted artifact and its
training membership are unverified for each locked file. The older
published season-held-out calibration also used other seasons on both
sides of the held-out year. Vendor EP/EPA can therefore carry
future-season or held-out information into an earlier row, and vendor
`success` inherits the same risk. All three fields are audit-only in
this study. [Rebuild review](https://github.com/nflverse/nflfastR/pull/644)
[Training code](https://github.com/nflverse/nflfastR/blob/master/data-raw/ep_model.R)
[Rebuilt play-by-play notice](https://opensourcefootball.com/posts/2026-12-11-nflverse-news/index.html)
[Original calibration study](https://opensourcefootball.com/posts/2020-09-28-nflfastr-ep-wp-and-cp-models/)

The proposed predictors use deterministic observed states and events
from pinned data and a project-fit EP estimator. This is a revised
retrospective study with chronological eligibility checks. Historical
replay and live use require verified source versions, completion and
an EP artifact trained within their approved time boundary.

## Proposed cutoff-scoped EP and success definitions

- **EP training.** For every feature row at its own weekly cutoff, use
  regulation states in eligible earlier games under that row's Option C
  policy. Exclude the union of both teams' eight focal games from the EP
  fit, including all their events and labels. The remaining games, from
  2010 onward, supply the next unambiguous TD, made field goal or safety
  within each half. Value it at signed 7, 3 or 2 points from the state's
  offense perspective. Use zero for a complete half with no later score.
  Count scoring on the state’s own play. Use a fixed down-by-distance-
  by-field-position-by-clock table. Distance bins are 1–2, 3–6, 7–10
  and 11+. Field position uses ten bins on yards to opponent goal
  (1–10 through 91–100, with 0 in the first bin). Clock bins in
  seconds remaining in the half are 0–120, 121–300, 301–900 and
  901–1800. Shrink each cell mean toward the same down, distance and
  field-position cell pooled over clocks using 50 pseudo-observations.
  Shrink that parent toward the overall eligible-state mean using 50
  pseudo-observations. Empty cells use their prior mean. An empty
  fitting history blocks the EPA arms. Use no league-wide table fitted
  on the full snapshot and no model or bucket search.
- **EPA calculation.** For a qualifying regulation pass or rush, take
  the same-half expected value at the next official pre-snap scrimmage
  state, including punt or field-goal formations for state continuity.
  Express it in the original offense's direction and subtract the
  play's pre-snap EP. A score on the play is terminal at signed 7, 3
  or 2. A non-scoring regulation half ending is terminal at zero.
  Unresolved intervening events, ambiguous possession or score credit,
  invalid state fields or missing endpoints block the affected EPA
  group. This convention values progress toward the next score and
  makes no attempt to match vendor values.
- **Play success.** Use the share of those same eligible plays with
  strictly positive project EPA. On defense report the opposing
  offense's positive-EPA share allowed. This tests the frequency of
  beneficial plays as a separate summary of the approved EPA estimates.
- **Series success.** Count once per oriented regulation series that
  contains an eligible pass or rush. A success is a new first down or
  an offensive touchdown by the possessing team. Exclude series that
  end in kneels. Endpoints must reconcile to raw same-game events. The
  supplied series fields are coverage and reconciliation aids. Require
  an unambiguous series boundary, offense and defense, and terminal
  outcome. Defense reports opposing conversions allowed. This feature
  uses actual conversion outcomes and needs no fitted EP artifact.
  [nflfastR series conversion definitions](https://github.com/nflverse/nflfastR/blob/master/R/calculate_series_conversion_rates.R)

EPA state fits use regular-season regulation states with valid
possession, down 1–4, positive distance, field position and clock.
Skip administrative rows when identifying adjacent valid states and
require checks that no relevant change was skipped. Group qualifying
plays using the same A06 family rules as B, including sacks as pass
plays and scrambles as runs. Restrict aggregation to the same eight
eligible games per franchise as B. Pool totals and counts across games.
Defense is opponent EPA or success allowed, so higher is worse. Report
denominators and validate a nonzero count for each required team and
role. Use the existing B values, including B's original overtime
policy, in every arm. A preflight failure leaves the cohort intact and
blocks the affected group. Any choice that changes transitions,
fallbacks, grouping or coverage returns for review before fitting.

## Registered comparisons and decisions

Use pinned A06 and the same chronological design and control records
as the [situational study](SITUATIONAL_EFFICIENCY.md#cohort-controls-and-fit-budget).
Keep the 24-hour UTC cutoff, the 2010 warm-up, training labels from 2011
and expanding training fits. Both learners share the 122 outer slates
and 1,839 games in 2017–2023, with a 543-game 2022–2023 diagnostic slice.
Apply primary and fixed lagged Option C throughout the history, EP
training and label joins. Retain eligible previous-season games at
Week 1. Freeze each learner's raw-B annual settings before the run.
Use identical ordered matrices and training-only transformations in
both learners.

| Addition to raw B | New columns | Incremental question |
| --- | ---: | --- |
| Overall EPA per play | 4 | Does average state value gained or allowed across passing and rushing add useful information? |
| Passing EPA per play | 4 | Does passing value on offense and defense improve on raw form? |
| Rushing EPA per play | 4 | Does rushing value on offense and defense improve on raw form? |
| Positive-EPA play success rate | 4 | Does the frequency of positive-value plays add information? |
| Series conversion rate | 4 | Does observed first-down or touchdown conversion and prevention add information? |

Each row is a standalone addition with raw B as the matched control
within each learner. Compare the two learners on each shared set and
report whether the feature increment differs between them. Treat
cross-learner contrasts as descriptive. Use zero tuning trials and
at most 2,440 new weekly game-predictor fits across five additions,
two learners and two policies. Train at most one fixed EP table per
policy and forecast row's distinct eligible history and exclusion
set. Use one sealed outer evaluation. If only the series arm clears
preflight, approval can cover its standalone evaluation on the same
cohort and with the full registered multiplicity denominator.

Apply the [existing scoring rules](XGBOOST_PROTOCOL.md#scoring-uncertainty-and-decision)
for log loss, Brier score, decided-game accuracy and calibration.
Report paired nominal 95% intervals from 10,000 shared circular
three-week blocks within seasons (seed 42), with two- and four-week
log-loss sensitivity. Advancement requires a mean log-loss improvement
of at least 0.005 and a nominal 95% interval wholly favoring the
addition under both policies. Require the primary one-sided 99.5%
bootstrap upper bound below zero across ten registered tests. A06 has
already guided repeated designs. This screen addresses the current
family, and any qualifying result still needs independent confirmation.

**Deferred opponent adjustment.** A separate hypothesis is that
opponent defense or offense explains residual variation in EPA after
game-state adjustment. If a raw EPA group justifies further work,
propose an opponent allowance or production residual estimated at
each source game's own cutoff and compare it with the corresponding
raw EPA arm. Prespecify the shrinkage and primary comparison in a
separate registration. The currently proposed budget includes no
opponent adjustment or feature combination. Margin above expectation
remains in the [candidate register](P01_CANDIDATES.md#retained-candidate-for-combined-feature-research).

## Preflight and records

Before fitting, verify a read-only projection of the pinned field and
state keys. Validate integer play IDs, score event identities, official
ordering, possession and half boundaries, delayed games and complete
terminal evidence with synthetic control cases. Reconcile transitions
and series endpoints on the pinned cache separately from performance.
Verify eligible training games, exclusions, focal sets and boundaries
for both policies and ensure the EP fit reads no observations from
2024–2025. For EPA arms, report eligible state, transition and
terminal coverage by season and family before any game-predictor fit.
For all arms, verify one-to-one rows, common fold membership and sealed
forecasts before scoring. Record source and state rules, provenance,
forecasts, folds, seeds, failures, uncertainty and local MLflow IDs.
Keep raw data and artifacts local and the live workflow independent.

From the repository root, run
`.venv/bin/python -m nfl_prediction_engine.epa_preflight ATTEMPT_ID`
to repeat source and fold preflight in a new ignored attempt directory.
It writes a coverage report and both fit-scope manifests before returning
a blocked result. It opens no game outcomes for performance scoring.

The [reconciliation audit and reduced-cohort proposal](EPA_RECONCILIATION.md)
documents the blocked source records and a separately approvable design.
The original full-cohort preflight remains blocked.

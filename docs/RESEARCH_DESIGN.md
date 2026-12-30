# Can finer football statistics improve next week's forecasts?

**P01 retrospective development protocol · 2026-12-23 UTC.** The owner
approved this methodology at `f3da676` and the local revised-data pipeline
at `0e7c20b`. Both approvals cover retrospective development. NFL seasons
2024–2025 remain sealed. The A06 development results and execution
revisions are in the [experiment log](EXPERIMENT_LOG.md).

The [parser audit](PIPELINE_REVIEW.md#phase-2g-parser-review) checks data
agreement. Games from the same two weeks can share teams and data issues.
Avoid treating these observations as independent random draws. Excluding
failed games could preferentially remove unusual plays and distort the
distribution of features. Keep incomplete windows blocked.

The owner chose [Option B](SOURCE_VERIFICATION.md#decision-for-the-owner).
For the retrospective comparison, give all methods the same revised files
and order the games by week. Even a paired difference in loss can be biased
if a correction disproportionately affects one feature family. For deployment
validation, require documented versions at every relevant cutoff or use
future captures. Report eligibility, coverage and scores separately for the
two studies. Never pool the two or substitute one for a missing week.

The [local pipeline](PIPELINE.md) uses the pinned A06 snapshot for
retrospective development. Its calendar, event fields and prior scores
are revised. Deployment validation needs separate source and label
availability evidence and a separately reviewed protocol.

For replay, the owner accepted [verified completion bounds](PIPELINE.md#replay-completion-rule).
If a trustworthy final game is public by time P and P precedes the cutoff C,
the end time E satisfies E ≤ P < C. This establishes eligibility for the
completion check. It cannot establish E itself or when a separate result
or feature first became available.

The [Phase 2E rehearsal](WEEKLY_BOUNDARIES.md) checked both draft calendars
through 2023. The owner chose [Option C](WEEKLY_BOUNDARIES.md#option-c).
In the retrospective study, use prior weeks through W−1 as primary.
Repeat the same procedure through W−2 for sensitivity. Keep previous
seasons in both. Apply each rule consistently to input history and
eligible fitting results in inner and outer windows. Use the same target
weeks, learners, candidate budgets and scoring rule. Report both contrasts.
Never select the lag based on scores. Replay and live rules remain separate.

## Scope of the first comparison

P01 tests whether situational detail and opponent interactions improve
weekly home-win forecasts over broad team form under one learner. The
primary hypothesis is that the combined procedure lowers paired per-game
log loss. Evaluating the search order itself would require a separately
budgeted flat search over the same features. Alternative learners,
including XGBoost, remain outside this first protocol.

## P01 · 1. Define one forecast

Estimate the probability that the designated home team wins each regular-season
game. Encode a win as 1 and a loss or tie as 0. A forecast of 60% leaves 40%
for the two other outcomes together. Predicting point margin would address
victory size. A three-way classifier would distinguish ties but would need
enough examples to estimate that outcome.

Use one deadline in UTC for the whole week, 24 hours before its earliest
scheduled kickoff on the pinned revised calendar. Key every feature row
and prediction by snapshot, policy, game ID and its own weekly deadline.
Include the arm for predictions and the candidate, penalty and outer
selection season for inner predictions. Later games in the slate share
the same deadline as the opener.

- Include neutral-site games with a flag. Use the designated home team for
  the label. Separate preseason and playoffs from both features and targets.
- Use the pinned regular-season target keys and week assignments. Earlier
  games must also have scheduled kickoffs strictly before the deadline to
  enter history. Retain a single target per game, including when a kickoff
  moves. Report coverage and failure reasons by season.

## P01 · 2. Development calendar

| NFL seasons | Purpose | Boundary |
| --- | --- | --- |
| 2010 | Warm-up | Prior-game inputs only. Fitting target labels start in 2011. |
| 2011–2016 | Initial training and internal selection | The first outer season uses 2014–2016 as inner validation blocks. |
| 2017–2023 | Primary development evaluation | 122 weeks, 1,839 target keys. Report paired results by season. |
| 2022–2023 | Recent-period breakdown | 36 weeks and 543 of the same predictions per arm and policy. Reuse the outer predictions without refitting. |
| 2024–2025 | Sealed | Explicit approval of final methodology, restricted pipeline and holdout access, plus a verified A06 fit freeze, is required before intake. |

The [key audit](WEEKLY_BOUNDARIES.md#phase-2h-calendar-cross-check)
verified these development counts. Season keys govern inclusion, including
regular-season games in January. The original P01 season proposal remains
in the [experiment log](EXPERIMENT_LOG.md#p01--2026-12-20--draft-comparison-for-review).

## P01 · 3. Change the features while holding the model family fixed

Use logistic regression with an L2 penalty. It converts a weighted sum into a
probability. The penalty discourages extreme coefficients when inputs overlap.
A coefficient describes a conditional change in log odds and has no automatic
causal interpretation. A later tree-model comparison could test how much the
result depends on using a linear predictor.

| Arm | Inputs | Question |
| --- | --- | --- |
| B | Baseline summaries | How well does broad team form predict? |
| H | B plus selected narrower statistics | Does situational detail help? |
| M | B plus four fixed opponent interactions | Does one team's strength change the value of its opponent's strength? |
| HM | B plus the exact H selections and M products | Does the combined procedure outperform B? |

Also report a simple reference probability from the training sample's home-win
rate. Keep the same games, definitions and cutoffs across all arms.

### B · Start with team form

For each franchise use the eight most recent eligible regular-season
games under the row's Option C policy. Order by revised scheduled kickoff
and use game ID to break ties. Earlier seasons can supply early weeks.
Use the same eight games for all features for that franchise and policy.

- Compute mean points scored minus points allowed per prior game. Join
  those prior scores by eligible game ID to the separate A06 result file.
  Compute yards per pass and run on offense and allowed on defense by
  pooling yards and qualifying plays across the eight games. A high-volume
  game can have more influence on the yardage rates.
- Use recorded pass and run categories, downs 1–4, with valid yardage. Exclude
  deleted events, no-plays, spikes, kneels and conversion attempts. The
  [Phase 2B draft](DATA_CONTRACTS.md) counts sacks with pass plays and
  scrambles with runs, resolving contradictory flags before aggregation.
  This measures net yards per recorded play in each family. Estimating
  efficiency per designed dropback would require a different definition.
- Include a neutral-site indicator. Rest is outside P01 because the
  revised schedule provides kickoff times and the study has no verified
  game end times. A kickoff-gap proxy would require a separate decision.
- Check the same target coverage for every arm and both policies. Treat
  a missing game, core field or prior score, a zero denominator for a
  baseline rate, or a missing forecast as a coverage failure. Record the
  affected game and reason and pause the affected comparison before
  scoring. Any change to the common target set or missing-data policy needs
  review. A complete feed with sparse subgroup plays uses the rule below.

### H · Let a broad statistic earn a narrower split

Here hierarchy means a predefined tree of feature groups. It does not refer
to a multilevel random-effects model. The algorithm may stop at B.

1. Test two additions to B separately. Use passing or rushing yards per play
   on downs 1–2 **minus the corresponding all-down average**. Each group adds
   four columns, offense and defense for both teams. A hypothetical 7 yards
   per early-down pass and 6 overall gives a feature of +1 yard per play.
2. Require 30 qualifying plays in the narrower group for each team and
   role. Below that count, use the immediate parent average so the extra
   feature is zero. Log fallback rates. This rule applies to sparse
   subgroups in a complete feed.
3. Require lower pooled log loss than B and improvement in at least two of
   the three inner seasons described below. Retain the eligible group with
   lowest pooled loss. If no group qualifies or the best groups tie, stop at B.
4. Only for the retained branch, test first-down average minus early-down
   average against the retained model using the same rule. Keep the parent.
   Stop here. Allow at most three group comparisons and eight extra columns.

This limits the opportunities to fit chance patterns. The consistency rule
guides search and gives no significance guarantee. It can miss a useful split
with a weak parent. Report selections and fallbacks by season, including cases
where H equals B and HM equals M.

### M · Make the opposing team matter

Multiply standardized home passing yards per play by standardized away passing
yards allowed per play. Add its reverse and the two rushing equivalents. Fit
the scaling on training rows. Retain every individual component in B.

For offense A and opposing yards allowed D, the log-odds expression
`b₀ + b₁A + b₂D + b₃AD` gives a change of `b₁ + b₃D` per unit of A.
A simple difference A − D is already expressible using the two main effects.
The product permits the effect to depend on the opponent. Do not search all
pairs or fit separate models for individual teams.

The [candidate register](P01_CANDIDATES.md) documents the allowed feature
sets, coverage, descriptive redundancy checks and baseline rationale for
these definitions.

## P01 · 4. Select annually and fit weekly

The outer loop estimates performance. The inner loop chooses features and
penalties. Both move forward in time. This combines
[rolling forecast evaluation](https://otexts.com/fpp3/tscv.html) with
[nested selection](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html).

1. At the first weekly cutoff of each outer season, replay its three preceding seasons as inner
   validation blocks. Each inner week trains on policy-eligible game
   labels from 2011 onward, stores that week's predictions and joins its
   evaluation labels for annual selection only after the predictions are
   fixed. Require the inner weeks and target kickoffs to precede the annual
   selection cutoff. Use each training example's features at its own
   weekly cutoff and its label eligibility at the later fitting cutoff.
   This eligibility uses revised game keys and scores from A06.
2. Compare the same three inverse L2 strengths `C = 0.01, 0.1, 1` per candidate
   using pooled per-game log loss. Favor stronger regularization on ties.
   For each H comparison use each candidate's best inner setting to calculate
   which seasons improved. Tune M and HM on the same grid without reopening H discovery.
   H and HM share the extra search, so HM versus B evaluates a whole procedure.
3. Freeze the feature list and penalty for each arm and timing policy for
   the outer season. Refit coefficients and scaling each week on its
   eligible earlier rows. Center and scale continuous main effects and
   subgroup contrasts using the training mean and population standard
   deviation. Map features constant in training to zero for that fit.
   Pass the binary neutral-site flag through unchanged. Form the four
   products from the standardized main effects without a second scaling.
4. Run these same selection and fitting steps independently for both
   timing policies with the same grids, target keys and deadlines.
   Check identical scored target membership before comparing policies.
   Differences can reflect both the input lag and the feature or penalty
   choices resulting from applying the same selection procedure.

Treat development results that informed any redesign as exploratory.
An expanding window stabilizes estimates but keeps older tactics. Treat a
shorter rolling training history as a separately planned sensitivity check.
Record the fold manifest, source versions, choices, failures and forecasts
before joining evaluation labels. Before fitting, verify one feature row
and label per eligible game, strict separation from forecast target scores,
the own-week feature cutoff, common target membership and the absence of
reserved season keys. Exercise these boundaries with synthetic cases.

## P01 · 5. Decide what would count as evidence

The primary comparison is **HM minus B** on the same games. For each game,
log loss is the negative natural logarithm of the probability assigned to the
outcome that happened. If the home side loses, a hypothetical 90% home-win
forecast costs 2.303 and a 55% forecast costs 0.799. Both pick the wrong side.
The score distinguishes their confidence.

Average the paired loss differences with equal weight per game. Negative
values favor HM. Use the latest-eligible-week policy for the primary
estimate and repeat the contrast under the lagged policy. For log loss,
clip all scored probabilities to the interval `[1e-15, 1 - 1e-15]` to
keep the calculation finite. Report H minus B, M minus B, HM minus H and
HM minus M as exploratory. A combined gain alone cannot identify which
component helped.
To isolate the value of the search order itself, a later experiment could
compare the hierarchy to a flat search over the same features at equal cost.
Show Brier score (mean squared probability error) and
[calibration](https://scikit-learn.org/stable/modules/calibration.html) in
five equal-width probability bands with counts.

- Estimate an approximate 95% percentile interval from 10,000 resamples with
  seed 42. Draw three-week blocks with replacement inside each season, wrapping
  at season boundaries within that season only. Trim to the original week count,
  keep all paired games in each week and recalculate the game-weighted mean.
  Report two- and four-week sensitivity separately. Keep development and final
  estimates separate.
- This [block bootstrap](https://bashtage.github.io/arch/bootstrap/timeseries-bootstraps.html)
  preserves some short-run dependence. It treats season edges as adjacent,
  assumes stability within seasons and conditions on the forecasts already
  made. Shared teams, changing form and very few blocks in a single season
  limit precision. More bootstrap draws cannot create more football seasons.
- Prespecify a practical threshold of 0.005 fewer natural-log units per game.
  That represents about a 0.5% relative lift in the geometric mean probability
  assigned to observed outcomes. It is a judgment about added complexity,
  unrelated to percentage points of accuracy. Compare development estimates
  with this threshold for context. The proposed adoption rule requires the
  upper endpoint of the primary interval on a separately approved, locked
  final evaluation to be below −0.005. Otherwise keep B pending further
  evidence. An interval spanning meaningful gain and no gain is inconclusive.

Final evaluation scope, source evidence and any within-holdout update
rule require separate approval while 2024–2025 remain sealed. Keep
hypothetical selection and settlement outside model selection.
The owner carried B forward after reviewing `167673d` and deferred the
follow-up comparison. The [draft final protocol](P01_FINAL_EVALUATION.md)
proposes a separate B-versus-reference evaluation.

## Model B engine and follow-up comparisons

The local rehearsal retains the approved primary Option C B training and
scaling procedure on A06. Report winner-pick accuracy on games with a
winner and count ties separately. Pick the designated home team at an
exact 0.5. For probability scores, the binary label still treats ties as
non-home-wins. The lagged P01 sensitivity remains in the experiment log.

Future comparisons need a recorded hypothesis, common chronological
targets, a metric and a stopping rule before outcome-driven work. Choose
the final candidate and approve its evaluation and data pipeline before
opening either reserved season. The [B-only final protocol](P01_FINAL_EVALUATION.md)
and [restricted pipeline plan](P01_RESTRICTED_PIPELINE.md) propose two
fixed A06 fits, one per Option C policy, and a comparison with the matching
training home-win rates. Eligible earlier scores can update form while the
fit and reference stay fixed. The final study and deployment validation
have separate approval scopes.

## Renewed predictive development

The [dynamic scoring protocol](DYNAMIC_SCORING.md) compares a fixed-budget
challenger with frozen Model B on the same A06 slates and cutoffs. Both decay
settings and three logistic penalties are selected on preceding inner
seasons. The 2024–2025 holdout stays sealed. The
[market protocol](MARKET_BENCHMARK.md) defines a separate matched cohort
with prospective time-aligned quotes and paper-only tracking.

The owner reopened Phase 4 on 2026-12-27 UTC and approved the
[XGBoost comparison](XGBOOST_PROTOCOL.md). Model B and dynamic scoring
define two input sets. Each pair shares its features, preprocessing,
eligible game keys and weekly deadlines. The protocol limits selection to
the preceding-season folds and treats all results as development evidence.
The [registered run](EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result)
missed the prespecified log-loss rule on both feature sets and both timing
policies. The 2024–2025 holdout remains sealed. The
[project plan](../PROJECT_PLAN.md#reopened-phase-4-sequence) specifies the
order of future feature studies.

The [schedule study](STRENGTH_OF_SCHEDULE.md) estimates
opponent strength at each source game's own cutoff. It adds five groups
individually to raw B. Logistic regression and XGBoost share the same
inputs and reuse their respective recorded settings. The design compares
feature value within each learner and the learner difference on identical
features. A within-study multiplicity screen supplements the existing
paired advancement rule. All ten pairs missed the rule in the
[completed run](EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result).
The earlier A06 runs still limit independent inference. Legacy feature
groups have separate registration and approval
on the [roadmap](../PROJECT_PLAN.md#priority-2--legacy-feature-registrations).

The [situational study](SITUATIONAL_EFFICIENCY.md) fixes six
increments across the two learners. The first-down and early-down
matchup arms use their own early-down parent as the incremental control.
Both learners use the same matrices and their recorded annual settings.
All twelve tests missed the registered rule in the
[completed run](EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result).
The next roadmap priority is discovering new predictive features.

The [EPA and success-rate proposal](EPA_SUCCESS_RATE.md) keeps vendor
EP-derived fields in the coverage audit. It proposes project-fit EP using
only cutoff-eligible games outside the focal histories. Series conversion
uses observed game events. The two learners share frozen settings,
features and folds for five standalone additions. Full transition and
series checks are a precondition for the affected fits.

The [EPA and series preflight](EXPERIMENT_LOG.md#phase-4--epa-and-success-rate-source-preflight)
blocked all five groups on pinned A06. A cutoff-safe estimator also
requires unambiguous event order and endpoints. The
[reconciliation proposal](EPA_RECONCILIATION.md) would quarantine games
with unresolved inputs while preserving the registered checks and exact
focal histories. The owner approved this reduced cohort at `c8f5d3d`.
The [completed evaluation](EXPERIMENT_LOG.md#phase-4--verified-reduced-cohort-epa-and-success-rate-result)
found a supported reduction in log loss for XGBoost with series
conversion under both timings. The effect fell below the practical
threshold. The matched cohort has selection limitations and any source
repair needs separate review.

The [quarterback protocol](QUARTERBACK_PERFORMANCE.md) separates
player attribution from aggregate passing outcomes. Dated
archives establish partial field availability. The proposed predictor
uses prior games and excludes recorded target starters, which have no
verified announcement timestamps in the pinned schedule. None of the
four comparisons met the registered rule. [Verified result](EXPERIMENT_LOG.md#phase-4--verified-quarterback-performance-result)

The [final registered combination screen](EXPERIMENT_LOG.md#phase-4--verified-final-combined-feature-result)
closed Version 1 exploratory development. The
[final selection and holdout protocol](VERSION_ONE_FINAL_EVALUATION.md)
records the Model B nominee based on the registered A06 decision.
Any reserved access needs separate approval and a verified freeze.
The project concludes after Version 1. The partial
[availability timing audit](PLAYER_AVAILABILITY.md) informs
[Future Research](FUTURE_RESEARCH.md).

The recurring publication workstream preserves the frozen prospective arms
and the same game, cutoff and market-quote requirements. Weeks without
verified same-season lookback or a timely full-slate capture remain gaps.
The dashboard's team context summarizes previously published finals and
has no role in inference, strategy selection or model promotion.

## Preliminary forecasts

Reviewed preliminary slates use frozen coefficients and same-season
history through the latest verified complete week preceding the target
week. Early-week previews may use an older complete week while the
preceding week is still underway. A newly completed week must reconcile
to the received play feed before it can replace the prior forecast.
Kickoff and pregame status are rechecked before publication. Receipt and
generation times are actual UTC instants. The preliminary ledger is
outside the weekly cutoff, model comparison, paper and settlement cohorts.

The frozen fits produce point probabilities. The research bootstrap
estimates uncertainty in matched cohort summaries by resampling week
blocks. No game-specific interval or model-disagreement measure has
been validated. The dashboard signal is
`100 × |home win probability − 0.50|` percentage points. Injuries and
quarterback availability have no validated feature path in either fit.

## Version 1 final evaluation

The [approved final protocol](VERSION_ONE_FINAL_EVALUATION.md) used
fixed Model B and descriptive logistic dynamic scoring on both entire
reserved regular seasons. The [research report](VERSION_ONE_RESEARCH_REPORT.md)
records the sole confirmatory test against the frozen home-win reference.
It documents the revised-data and generalization limitations, and
keeps the pending Week 17 operational record separate.

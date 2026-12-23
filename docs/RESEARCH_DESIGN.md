# Can finer football statistics improve next week's forecasts?

**Phase 1 discussion draft · Updated in Phase 2H.** The owner retained
the 24-hour cutoff and reserved 2024–2025. Both approvals remain pending.
The [source pilot](SOURCE_VERIFICATION.md) tested three deadlines. No
model was fit and there are no predictive results.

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

The [local pipeline](PIPELINE.md) implements the development boundary.
The detailed P01 as-of evidence requirements below apply to deployment
validation. The retrospective calendar and event fields are revised.
Chronological folds and training-only transformations apply to both.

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

## How the two approaches will be compared

**Current planning boundary.** The owner chose 2017–2023 as the primary
retrospective development period under Option C, with a 2022–2023
breakdown using the same predictions and scoring rules within each policy.
The [key audit](WEEKLY_BOUNDARIES.md#phase-2h-calendar-cross-check)
verified 122 weeks and 1,839 targets, of which the breakdown contains
36 weeks and 543 targets. Any future reporting must account for that
overlap. The split rehearsal uses 2010 for warm-up and three preceding
seasons as inner validation blocks. Those fitting details remain part of
the methodology review.

Keep 2024–2025 reserved. The final evaluation design, any use of
earlier released holdout labels during later weekly fits and deployment
validation all require separate decisions. The historical P01 dates
below preserve the original proposal for reference. P01 proposed one
final season in 2025. The master outline proposed a two-season final
evaluation in 2024–2025, giving more final weeks at the cost of fewer
recent seasons for development.

The broader question needs a **flat versus hierarchical** comparison. Give
both procedures the same eligible inputs, forecast dates, model families and
search budget. Let the conventional approach examine a broad candidate pool.
Let the hierarchy investigate components of broad predictors such as scoring
efficiency. Compare parent only, components only, both and matchup features.
Allow a parent to be replaced. A variable with weak marginal correlation can
still help in combination, so preserve candidates and test groups. A gain
when predicting an intermediate statistic must also be tested on game outcomes.

After approvals, use XGBoost in two distinct roles. Within development folds,
explore nonlinear candidates with grouped ablations, permutation importance
and SHAP. Separately fit predictive XGBoost models on both feature sets under
the same tuning limits. Restrict depth and use early stopping inside training
windows. Check stability and training versus validation gaps. Correlated
features complicate attribution. Correct families of exploratory hypothesis
tests for multiple comparisons. Treat all importance measures as predictive.

Consider a frequency baseline, Elo, regularized regression, tree models,
PCA via SVD and alternative history weights only when they answer a defined
question. Use accuracy, ROC-AUC and calibration plots as diagnostics alongside
the probability scores. The smaller P01 study below isolates feature additions
under one learner. It cannot prove that a particular search order is superior.

## P01 · 1. Define one forecast

Estimate the probability that the designated home team wins each regular-season
game. Encode a win as 1 and a loss or tie as 0. A forecast of 60% leaves 40%
for the two other outcomes together. Predicting point margin would address
victory size. A three-way classifier would distinguish ties but would need
enough examples to estimate that outcome.

Freeze the whole week 24 hours before its first scheduled kickoff, using the
schedule known then. Store the schedule version and deadline in UTC. This
keeps Thursday outcomes out of Sunday forecasts. Later games lose more news
than earlier games do. A separate per-game deadline could test that trade-off.

- Include neutral-site games with a flag. Use the designated home team for
  the label. Separate preseason and playoffs from both features and targets.
- Preserve one forecast per game. Keep a postponed game in its original
  forecast group and settle it once. Flag cancellations or games with no
  official result as void. Log any late additions or games already underway
  at the cutoff as unforecastable. Report coverage and reasons by season.
- Reconstruct each historical row from information available at its own
  deadline. Only results released by a fit's deadline may enter that fit.
  Do not rewrite the original features when corrections arrive.

## P01 · 2. Original season proposal

| Candidate NFL seasons | Purpose | Reason |
| --- | --- | --- |
| 2010 | Warm-up only | Seed prior-game statistics for early 2011 |
| 2011–2016 | Initial training and internal selection | Allow multiple earlier seasons before scoring development forecasts |
| 2017–2024 | Weekly forward evaluation during development | Check stability across seasons and changes in the game |
| 2025 | One locked historical replay | Estimate performance after all procedure choices are fixed |
| 2026 | Outside this comparison | Avoid mixing an unfinished season with full seasons |

This balances sample size against changes in team strategy and rules. The NFL
[added a 17th game in 2021](https://www.nfl.com/news/nfl-owners-approve-enhanced-schedule-with-17-regular-season-games-per-team).
Show results by season, including 2020, and summarize development performance
before and after the change. Do not drop difficult years after seeing scores.
The [2025 schedule](https://media.nfl.com/football-information/2025/2025-nfl-schedule-announced)
has 18 weeks. The [2026 schedule](https://media.nfl.com/football-information/2026/news/2026-nfl-schedule-announced)
extends into January 2027. Season labels follow the NFL season, even in January.

**These dates are conditional.** Missing historical versions can invalidate a
replay. Revisit dates or plan a future evaluation before measuring performance
if the [availability audit](DATA_SOURCES.md) fails. Even a clean historical
holdout is weaker evidence than predictions issued and stored before kickoff.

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

For each side use its eight most recent completed regular-season games.
Require evidence that the inputs for all eight were available by the deadline.
Allow the previous season to supply early weeks. Eight games balance
responsiveness against noise. Prior-year form can be stale after roster
changes. Fixing one window avoids selecting a lucky lookback by score.

- Average point margin per game and yards per pass or run, on offense and
  allowed on defense. Pool yards and attempts across the window. This weights
  plays equally and can give a high-volume game more influence.
- Use recorded pass and run categories, downs 1–4, with valid yardage. Exclude
  deleted events, no-plays, spikes, kneels and conversion attempts. The
  [Phase 2B draft](DATA_CONTRACTS.md) counts sacks with pass plays and
  scrambles with runs, resolving contradictory flags before aggregation.
  This measures net yards per recorded play in each family. Estimating
  efficiency per designed dropback would require a different definition.
- Include neutral site and each side's rest days since its previous game,
  capped at 14 to limit offseason influence. Audit missing core games or fields
  across all arms together. Do not substitute future records.

### H · Let a broad statistic earn a narrower split

Here hierarchy means a predefined tree of feature groups. It does not refer
to a multilevel random-effects model. The algorithm may stop at B.

1. Test two additions to B separately. Use passing or rushing yards per play
   on downs 1–2 **minus the corresponding all-down average**. Each group adds
   four columns, offense and defense for both teams. A hypothetical 7 yards
   per early-down pass and 6 overall gives a feature of +1 yard per play.
2. With fewer than 30 qualifying plays per team and role, use the broader
   parent as the estimate, so the extra feature is zero. This avoids repeating
   a baseline column under penalization. This reduces instability but can hide
   real differences. Log fallback rates. A missing feed is a data failure and
   cannot trigger this fallback.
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

## P01 · 4. Rehearse the weekly decision

The outer loop estimates performance. The inner loop chooses features and
penalties. Both move forward in time. This combines
[rolling forecast evaluation](https://otexts.com/fpp3/tscv.html) with
[nested selection](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html).

1. At the first weekly cutoff of each outer season, replay its three preceding seasons as inner
   validation blocks. For 2017 these are 2014, 2015 and 2016. Each inner week
   trains on eligible games from 2011 through its preceding history, scores
   that week and advances. No game in that week contributes to its own fit.
   Only label versions available by the annual selection deadline can count
   toward the inner scores.
2. Compare the same three inverse L2 strengths `C = 0.01, 0.1, 1` per candidate
   using pooled per-game log loss. Favor stronger regularization on ties.
   For each H comparison use each candidate's best inner setting to calculate
   which seasons improved. Tune M and HM on the same grid without reopening H discovery.
   H and HM share the extra search, so HM versus B evaluates a whole procedure.
3. Freeze the feature list and penalty for each arm for the coming season.
   Refit coefficients and scaling weekly using all eligible earlier games.
   Learn any imputation or preprocessing only within each fit. Never use a
   random game split or fit a scaler or PCA on the full archive.
4. The original P01 holdout example would lock the procedure before 2025
   and select using 2022–2024 inner blocks.
   During the replay, earlier 2025 labels may enter subsequent weekly fits
   once released. Do not view 2025 scores, change rules or retune until the
   entire replay ends. A redesign requires another untouched evaluation.

Treat development results that informed any redesign as exploratory.
An expanding window stabilizes estimates but keeps older tactics. Treat a
shorter rolling training history as a separately planned sensitivity check.
Record the fold manifest, source versions, choices, failures and forecasts
before joining evaluation labels. Investigate missing predictions without
silently removing games from a weaker arm.

## P01 · 5. Decide what would count as evidence

The primary comparison is **HM minus B** on the same games. For each game,
log loss is the negative natural logarithm of the probability assigned to the
outcome that happened. If the home side loses, a hypothetical 90% home-win
forecast costs 2.303 and a 55% forecast costs 0.799. Both pick the wrong side.
The score distinguishes their confidence.

Average the paired loss differences with equal weight per game. Negative
values favor HM. Report H minus B, M minus B, HM minus H and HM minus M as
exploratory. A combined gain alone cannot identify which component helped.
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
- Consider a practical threshold of 0.005 fewer natural-log units per game.
  That represents about a 0.5% relative lift in the geometric mean probability
  assigned to observed outcomes. It is a judgment about added complexity,
  unrelated to percentage points of accuracy. Use the combined procedure only
  if the final interval's upper endpoint is below −0.005. Otherwise keep B
  pending further evidence. An interval spanning meaningful gain and no gain
  is inconclusive. It does not establish equivalence.

Record the approved rule in the [experiment log](EXPERIMENT_LOG.md) before
any run. Keep hypothetical selections and their settlement outside model
selection. A better probability score alone says nothing about those returns.

# P01 · Model B final evaluation protocol

**Proposed for owner approval after Phase 4.** The owner selected Model B
after reviewing `4f5afe4`. The final methodology, restricted pipeline and
access to NFL seasons 2024–2025 are pending. The [restricted pipeline
plan](P01_RESTRICTED_PIPELINE.md) defines what each approval permits.

## Question and evidence rule

Does a fixed pre-holdout Model B improve designated home-win probabilities
over the pre-holdout home-win rate on the full 2024–2025 regular seasons?
Use B as the sole model and its policy-specific training home-win rate as
the sole reference. The hypothesis is that B lowers paired mean log loss.

The primary contrast is **B minus reference** under the latest eligible
week policy, with equal weight per game across both seasons. The upper
endpoint of the primary two-sided 95% interval must be strictly below
zero to conclude improvement over this reference. A lower endpoint
strictly above zero favors the reference. Otherwise the direction is
unresolved, including an endpoint equal to zero. Report the estimate and
interval in every case. The earlier 0.005 threshold remains part of the
record for challenger comparisons. This protocol proposes a directional
evidence rule and makes no deployment decision.

## Targets and timing

- Include every regular-season game assigned NFL season key 2024 or 2025,
  including games played in January of the following calendar year and
  neutral-site games. Exclude preseason and playoffs from targets and
  feature histories. Keep one target per game under its pinned week
  assignment. A designated home win is 1. An away win or tie is 0.
- Use the restricted snapshot's pinned schedule. Every game in a
  season-week shares one UTC cutoff, exactly 24 hours before that slate's
  earliest scheduled kickoff. For history, require an earlier assigned
  season-week and a scheduled kickoff strictly before the cutoff.
- Under Option C, the primary policy uses the latest eligible week.
  Sensitivity also excludes the immediately preceding week of the same
  season from play history, prior margins and candidate fitting labels
  wherever labels are eligible in A06. Both policies retain prior-season
  history at Week 1. Score identical target keys and cutoffs under both
  policies. Keep the policy fixed across games, weeks and seasons.

This is an Option B **revised retrospective final evaluation**. The cutoff
orders games on the pinned calendar. Revised schedules, scores and plays can
incorporate later changes. Historical replay needs verified published
versions and completion evidence at each cutoff. Prospective forecasting
also needs timely receipt. Each requires separate approval.

## Freeze on A06 before any reserved access

1. Retain the [Model B inputs](P01_CANDIDATES.md). For each franchise use
   the eight most recent eligible games in descending scheduled kickoff
   order with ascending game ID as the tie break. Use mean prior point
   margin, pooled offense and defense yards per recorded pass and run for
   each team, and the target neutral-site flag. Reuse the audited play
   classifier and P01 exclusions. Require eight distinct games, valid
   scores and plays, and positive denominators for all four rates per
   franchise. No imputation, adaptive lookbacks or B feature changes.
2. Select one inverse L2 strength per policy using only A06. Forecast the
   2021–2023 regular-season inner weeks chronologically for each of
   `C = 0.01, 0.1, 1`. Each weekly inner fit uses policy-eligible A06
   labels from 2011 onward and features generated at each example's own
   weekly cutoff. The 2010 season supplies warm-up history. Fit scaling and
   coefficients anew inside each inner fit. Compare settings by pooled
   per-game log loss on the same inner keys. Break exact ties toward smaller
   C. Use the existing P01 L2 logistic learner with an intercept and its
   pinned solver settings. Freeze the selected C for both holdout seasons.
3. Fit one model per policy on the complete 2011–2023 A06 regular-season
   label set, using each row's own policy-specific weekly feature cutoff.
   This is an end-of-A06 label freeze. At the first 2024 cutoff both
   policies admit prior-season labels under the calendar rule. After
   authorized calendar intake, verify every frozen fitting row's own
   cutoff and kickoff strictly precede the first holdout cutoff, and its
   key is eligible under both policies there. If any check fails, stop
   for owner review. Center and scale continuous columns using the fit
   rows' means and population standard deviations. Map training-constant
   continuous columns to zero and pass the flag through. Freeze the
   ordered feature schema, scaler, coefficients and intercept. For each
   policy set the reference to the fraction of home wins in exactly those
   fitting rows, ties included in the denominator.
4. Seal the selection evidence, fit manifests, model files and references
   before opening any reserved asset. During the evaluation, update only
   the eight-game inputs. Use eligible earlier holdout plays and scores
   through the scoped history interface, including 2024 games when
   eligible for 2025. Target, same-week and future scores and plays are
   excluded from the forecast for that slate. Both seasons are excluded
   from fitting, scaling, tuning, reference estimation and recalibration.

The fixed fit tests how the carried-forward predictor performs using
updated team form. Weekly refitting might better represent a system that
regularly retrains, and would answer a different question. Earlier results
enter here because point margin is one of B's predeclared inputs.

## Scoring and reporting

- Allow one complete evaluation. Seal and verify all four prediction
  sets (B and reference under both policies) across both seasons before
  the evaluation-label join. A coverage failure stops scoring for the
  full sample. Preserve the failed attempt and bring consequential
  changes to the owner. The restricted pipeline defines exact retries.
- Score log loss with natural logarithms and clipping to
  `[1e-15, 1 - 1e-15]`. Report Brier score on the original probabilities
  and five equal-width calibration bands with counts, mean probabilities
  and observed home-win rates. Use left-closed bands and include 1 in the
  last band. For empty bands report the count and leave both means missing.
  For both B and reference, pick the designated home team at probability
  0.5 or greater. Report correct picks and decided games, with ties counted
  separately and included in the probability scores as non-home-wins.
- For each pooled policy contrast, use the P01 percentile bootstrap
  with 10,000 draws and seed 42 per block length. Traverse seasons and
  weeks in order. Draw circular three-week blocks with replacement
  within each season, retain paired games within each sampled week,
  trim to the original week count per season, and recompute the
  game-weighted difference. Use the 2.5th and 97.5th percentiles
  with P01's inclusive interpolation. Repeat with two- and four-week
  blocks as sensitivity checks. Only the three-week primary interval
  governs the proposed decision. The intervals condition on the fitted
  forecasts and the two sampled seasons, which limits generalization.
- Report pooled primary and lagged results and descriptive results for
  2024 and 2025 separately, with coverage, counts, uncertainty and
  deviations documented. Keep the development, final retrospective and
  prospective records distinct. Holdout-informed changes need fresh
  independent evaluation for a confirmatory claim.

## Owner review

Approve the methodology against this revision if the fixed A06 fit,
earlier holdout scores as eligible inputs, B versus the fixed base rate,
two timing policies and directional evidence rule answer the intended
question. The separate pipeline and holdout-access decisions are listed
in the [approval record](../PROJECT_PLAN.md#approval-record).

# P01 final evaluation protocol

**On hold during engine development.** Revisit this draft after selecting the
final candidate on chronological development data. Both seasons remain sealed
pending review and explicit approval of the final methodology and pipeline.

**Draft for owner review · 2026-12-23 UTC.** The owner carried B forward
after reviewing development results at `167673d` and deferred the follow-up
comparison. Both 2024 and 2025 remain sealed. The rules below are proposed
for a single final evaluation and take effect only after explicit approval.

## Question and decision rule

Does the carried-forward B procedure improve designated home-win probabilities
over the pre-holdout home-win rate on the complete 2024–2025 regular seasons?
Score both Option C policies on matched games and cutoffs. The primary estimate
uses the latest eligible week. The prior-week gap is a sensitivity check.
Keep B as the candidate and the training home-win rate as the sole comparator.
The H, M and HM arms and the deferred equal-budget search comparison are
outside this evaluation. [Development protocol](RESEARCH_DESIGN.md)

Propose a paired mean log-loss difference of **B minus reference** as the
primary measure, with equal weight per game. Declare improvement over
the reference if the upper endpoint of the primary 95% interval is below
zero. An interval containing zero leaves improvement unresolved. An
interval entirely above zero favors the reference. Report the estimate
and interval in all cases. The −0.005 adoption threshold remains on
record for the original HM-minus-B design.

## Data and weekly boundaries

- Use both official NFL season keys 2024 and 2025, including regular-season
  games played in January of the following calendar year. Include neutral-site
  games and exclude preseason and playoffs. Use one target per game under
  its pinned week assignment. The label is 1 for a designated home win and
  0 for an away win or a tie.
- Keep A06 as the pre-holdout source and freeze a separate, restricted final
  snapshot. Record the exact schedule and game-data revisions, asset hashes,
  input and result file identities, classifier version and season allowlist.
  Use only the approved pinned schedule and assets. The restricted A06
  manifest and schedule stay unchanged. Record late revisions separately.
- Set one UTC cutoff for each slate, exactly 24 hours before that week's
  earliest scheduled kickoff on the pinned calendar. All games in the
  slate share that deadline. Earlier history requires an earlier assigned
  week and a scheduled kickoff strictly before the deadline.
- Apply Option C identically to features and fitting eligibility before
  the label freeze. The primary view admits previously eligible weeks.
  Sensitivity excludes the preceding in-season week. Both retain previous
  seasons at Week 1. Use identical targets and deadlines for both policies.

This proposal covers a revised-data final evaluation under Option B.
Revised fields can contain later corrections. A deployment claim or
historical replay requires separately approved evidence of published
versions and eligibility at every cutoff. [Data pipeline](PIPELINE.md)

## Freeze the predictor before opening the holdout

1. Retain the approved B feature definitions. Use eight eligible
   regular-season games per franchise for point margin and offense and
   defense pass/run efficiency, and retain the neutral-site flag. Keep the
   audited play filters, ordering and coverage rules. Use the approved
   L2 logistic learner and the training-only population mean and standard
   deviation. Map training-constant continuous columns to zero and pass
   through the flag. [Candidate register](P01_CANDIDATES.md)
2. Select one inverse L2 strength per policy using only pinned A06. Replay
   2021–2023 as chronological inner weeks using training labels from 2011
   onward and the P01 eligibility checks. Compare `C = 0.01, 0.1, 1` by
   pooled per-game log loss. Break ties toward stronger regularization.
   Freeze each selected value for both holdout seasons.
3. Fit one scaler and coefficient set per policy on complete A06 training
   rows from 2011–2023. Each row uses its own weekly cutoff and policy.
   Freeze the training window at the end of A06. At calendar verification,
   confirm the fitted rows precede the first holdout cutoff and meet the
   applicable training eligibility checks. Freeze the fitting-row
   keys, the scaler, coefficients and intercept. Set the policy's reference
   to the mean home-win label over exactly those same fitting rows.
   Store the frozen model and reference before opening any reserved data.
4. Update only the eight-game inputs as the holdout progresses. Permit
   eligible earlier holdout plays and scores in the weekly history view
   for computing team form, including point margin. Expose those earlier
   scores only through a cutoff-scoped input join. Both policies keep all
   2024–2025 labels out of model fitting, scaling, tuning and the reference
   rate, including 2024 labels before forecasting 2025.

The fixed fit isolates performance of the carried-forward pre-holdout
model. Allowing weekly refits on earlier holdout labels could better
represent a frequently updated system, and would change the question.
This draft proposes the fixed fit for both seasons.

## Seal, verify and score

1. Record owner approval of the final methodology and restricted pipeline
   against the reviewed revision. Rehearse holds, membership, cutoff
   filtering, label isolation and retry behavior with synthetic data.
   Finish the A06-only freeze before opening the approved reserved inputs.
2. Verify the full regular-season calendar and source manifest while
   evaluation labels remain isolated. Record coverage separately. Pause
   for missing fixtures, invalid inputs, missing results or mismatched
   target keys. Keep the entire declared sample. Bring any change to
   missing-data rules, source versions, eligible games or deadlines to
   the owner before continuing.
3. Save every B and reference probability, source and fit identity,
   policy, season, game ID and cutoff in immutable run records. Verify
   one prediction per arm per target and exact target and cutoff agreement
   with the pinned calendar across policies. Once both seasons pass,
   close the forecast ledger and join one evaluation label per game.
4. Score log loss with the P01 clipping interval `[1e-15, 1 - 1e-15]`.
   Report the primary pooled result, its sensitivity counterpart, and
   both seasons separately as descriptive breakdowns. Include Brier
   scores and five equal-width calibration bands with counts, average
   forecast and observed home-win rate. Use the approved P01 interval
   procedure with 10,000 draws and seed 42. Resample circular three-week
   blocks within each season, trim to that season's original week count,
   and retain all paired games per week. Report two- and four-week blocks
   as sensitivity checks. The intervals condition on the forecasts, and
   two seasons limit evidence about future years.
5. Record the run status, source and code revisions, fitting and target
   manifests, configuration, environment, seeds, forecasts and MLflow
   run IDs. Preserve failed attempts. An exact retry uses the same frozen
   artifacts and rules. Changes informed by holdout results require owner
   review and fresh independent evaluation before a confirmatory claim.

## Approval requested

Confirm the revised-data final scope, B versus the pre-holdout rate,
the fixed fit and cutoff-scoped use of earlier holdout scores for inputs,
and the proposed evidence rule. No final snapshot, code changes, fitting,
reserved-season inspection or scoring were authorized by drafting this
document.

# Strength of schedule · Phase 4 development protocol

**Approved on 2026-12-29 UTC at `e4cc3cd`.** The owner approved this
methodology and pinned A06 reuse. See the
[verified run](EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result).
The 2024–2025 holdout stays sealed.
The frozen Model B and dynamic scoring forecasts continue under the
existing preliminary and official Week 17 workflow.

## Question and prior evidence

Does the difficulty of teams' recent schedules add predictive information
to raw form? Compare each proposed addition with the same raw Model B
features within logistic regression and within XGBoost. Compare the two
learners on each identical feature set to see whether a feature's value
depends on the learner.

The earlier opponent-adjustment experiment **replaced** B's raw margins
with margins corrected using each opponent's shrunken recent raw margin.
It increased primary log loss by 0.000393 per game, with a paired 95%
interval of [−0.000712, +0.001465]. Dynamic scoring jointly estimated
offense and defense to add two expected scores **for the upcoming game**.
It improved pooled A06 log loss under both policies, while B led in
2022–2023. The proposed groups summarize the opponents already faced
and the performance recorded against them. They use new, fixed rating
definitions and retain B's raw features in every arm. The prior results
provide context for the hypotheses. See the
[opponent-adjustment protocol](OPPONENT_ADJUSTED_STRENGTH.md),
[dynamic scoring protocol](DYNAMIC_SCORING.md), and
[registered results](EXPERIMENT_LOG.md#phase-4--dynamic-scoring-screen).

## Source, calendar and availability

- Reuse the approved [Phase 2H pipeline](PIPELINE_REVIEW.md#phase-2h-pipeline-review)
  at `0e7c20b` and the read-only A06 snapshot
  `a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
  Use only pinned 2010–2023 regular-season fixtures, final scores, and
  classified passing and rushing plays. Keep result reads separate.
  Tag every output `retrospective` and `revised_only`.
- Use each team's **same eight eligible games** as B at the forecast
  row's own weekly cutoff. Use the pinned franchise IDs, revised kickoff
  order and ascending game ID for ties. When adjusting a played game,
  estimate team, opponent and venue effects at **that game's own
  original weekly cutoff** on the A06 calendar. At that earlier cutoff
  and under the same policy, use only eligible games with revised
  kickoffs strictly before the cutoff and within the preceding 365
  elapsed days, including the lower endpoint. The source game, its
  slate and any later games are outside that rating history.
  Read the source game's observed statistics only after that game
  qualifies for the later forecast row's focal history.
- Keep one UTC cutoff per slate, 24 hours before its first scheduled
  kickoff. Primary Option C includes the latest eligible week.
  Sensitivity withholds the preceding in-season week from focal plays
  and scores, each source game's rating histories, and candidate
  training labels. Week 1 retains eligible previous-season games
  subject to the respective lookback rules.
- Use 2010 for warm-up and start eligible training labels in 2011.
  Use the existing three preceding seasons for the frozen annual
  learner settings. Refit weekly on the same expanding P01 training
  membership. Each example's features remain tied to its own
  prediction cutoff. Verify label eligibility at the later fitting
  cutoff. Match all 122 outer slates and 1,839 games in 2017–2023.
  Report the 36 slates and 543 games in 2022–2023 from the same forecasts.

This enforces chronological eligibility on revised A06 data. Later
revisions may change scores, plays or timing relative to what was
published at the original deadline. Historical replay and live use each
require a verified version available at the relevant cutoff.

## Fixed estimates at each source game's cutoff

### Margin-based strength

For each eligible history game use one observation, the designated home
team's final margin. On the 365-day history fit a least-squares margin
model `margin = strength_home − strength_away + venue × home_field`,
where `venue` is 1 at a non-neutral site and 0 at a neutral site.
Minimize the sum of squared game residuals plus 8 times the sum of squared
franchise strengths and squared home-field effect. The zero-centered
penalty shrinks sparse estimates toward league-average strength and
produces zero coefficients when history is empty. Franchise strengths
are on a neutral-field points scale. Use each eligible history game
once. The window and penalty are fixed and receive no tuning.

For a focal team in a played game `g`, let `m` be its actual final
margin, `s_team` and `s_opp` the pregame fitted strengths and `h` the
home-field coefficient. Its signed venue `v` is +1 at home, −1 away and
0 at a neutral site. These three quantities answer different questions.

| Quantity | Calculation | Interpretation |
| --- | --- | --- |
| Opponent strength faced | `s_opp` | Neutral-field strength of the prior opponent in points above league-average strength. |
| Opponent-adjusted margin | `m + s_opp − v × h` | Performance expressed against an average opponent at a neutral site. |
| Margin above expectation | `m − (s_team − s_opp + v × h)` | How much the team exceeded its own pregame matchup expectation. A negative value indicates underperformance. |

Example with a home team rated +4, its opponent rated +7 and home field
worth +2. A loss by three translates to an adjusted margin of +2.
The team was expected to lose by one, so it finished two points below
expectation. Each team feature averages the respective quantity equally
across its eight eligible games.

### Pass and rush efficiency

Fit a separate model for each play family on the very same source-cutoff
history. Use one row per offensive team and game with at least one
qualifying play in the family. Its response is yards per qualifying play,
following the [P01 classifications](P01_CANDIDATES.md#candidate-inputs).
Estimate `rate = intercept + offense_team + defense_allowed_opponent
+ venue × home_field`. Venue is +1 for the offensive side at home, −1
away and 0 at a neutral site. Weight each row by its play count divided
by the mean play count of the fitting rows for that family. Minimize
weighted squared residuals plus 8 times the sum of squared offense,
defense-allowed and home-field coefficients. Leave the intercept
unpenalized. An unknown franchise has zero team effects. If a warm-up
cutoff has no usable family rows, use zero adjustment effects.

- **Offense.** Subtract the opponent's defense-allowed effect and the
  focal offense's venue effect from the actual yards per play.
- **Defense.** Subtract the opponent's offense effect and the opposing
  offense's venue effect from the actual yards allowed per play. A lower
  adjusted rate indicates fewer yards allowed against average offense.

Aggregate by multiplying each adjusted source rate by its qualifying
play count and dividing the sum by the focal eight-game play count.
A verified source side with zero qualifying plays supplies zero weight.
A missing source, invalid score, missing core field, or zero
eight-game denominator blocks the affected comparison. Record short
rating histories, zero-effect fallbacks and zero-play counts
separately from coverage failures. Never impute an unverified game.

## Registered comparisons and budget

Use the 11 raw B columns as the common control. Add exactly one of the
following groups in each arm, with the same values and feature ordering
for the two learners.

| Added group | Columns | Question |
| --- | ---: | --- |
| Explicit schedule strength | 2 | Does each team's mean pregame opponent strength add context to raw form? |
| Adjusted point margin | 2 | Does neutral-field margin against average opponents add useful information? |
| Adjusted passing efficiency | 4 | Do adjusted passing yards gained and allowed help for either side? |
| Adjusted rushing efficiency | 4 | Do adjusted rushing yards gained and allowed help for either side? |
| Margin above expectation | 2 | Is recent performance relative to pregame matchup expectations useful beyond raw form? |

Use the frozen B logistic control from `b-a06-rehearsal-01` for primary
and from the `p01-a06-development-01` ledger for sensitivity. Use the
sealed `XGB_B` control from `xgb-a06-01` for both policies. Verify their
identities, exact fold and target membership and annual settings.
For the augmented models, reuse the corresponding control's annual
regularization or tree settings for that year and policy. Verify their
selection from the preceding three seasons. Freeze the learner and
runtime settings from the prior registered procedures. Fit the scaler
and the two learners each week on the same eligible training rows.
Share the training-only transformation across learners within each feature
set, including the neutral-site and constant-column rules. On a shared
fold, each B column must have the same raw and transformed value in
control and augmented models.

Register five additions × two learners × two policies. This gives
20 new arm-policy series and at most 2,440 new weekly predictive fits,
plus verification of the frozen controls. The relevance of a group's
features is tested with the control's existing settings. Independently
retuning a group could change the result, but is outside this budget.
Use one sealed outer evaluation, no group combinations, no new learner
settings and no searches over rating windows, penalties or corrections.
An execution failure can be retried under the same specification in
a separately logged attempt.

For each policy report three types of paired contrasts on the same games.

1. **Feature value.** Augmented minus raw B within each learner. These
   are the registered advancement contrasts.
2. **Learner comparison.** XGBoost minus logistic regression on raw B
   and on each augmented set. These compare fixed learner procedures.
3. **Feature-by-learner difference.** Subtract the logistic feature
   contrast from the XGBoost feature contrast on the same game. This
   shows whether the gain from a feature changes with the learner.

Treat the last two as descriptive. The schedule rating, adjusted margin
and margin residual share terms. Report their algebraic relationships
and any redundancy in training-fold design diagnostics. Any future
combination needs an approved hypothesis and its own comparison against
the component arms.

## Metrics, advancement and repeated A06 use

Use the existing [XGBoost scoring rules](XGBOOST_PROTOCOL.md#scoring-uncertainty-and-decision).
Report game-weighted log loss and Brier score with ties as non-home-wins,
accuracy on decided games with the designated home pick at 0.5, and
reliability plots with five equal-width bands, mean forecasts, observed
rates and counts. Report pooled, recent and per-season results. For full
and recent paired score differences report nominal 95% percentile
intervals using 10,000 shared circular three-week block draws with seed
42, stratified by season. Keep paired games together. Report two- and
four-week block sensitivity for log loss. Negative loss differences
favor the first arm in each contrast.

For further research consideration, a group–learner pair must improve
full-cohort log loss by at least **0.005 per game** and have a nominal
95% interval wholly below zero **under both timing policies**.
Also require the **one-sided 99.5% primary upper percentile bound**
to be below zero, a Bonferroni screen across the ten prespecified
group–learner pairs. Report every pair and decision, including
failures. This added screen applies only to these ten tests and its
bootstrap tail estimates are approximate. The recent slice is a
diagnostic and overlaps the pooled cohort.

A06 has already informed feature and learner choices. Within-study
multiplicity control does not correct for the full history of A06 reuse.
A pass supports independent confirmation under a separately approved
procedure. A miss closes the registered group at this budget. Both
reserved seasons stay sealed, and the results carry no authority to
change operational models or scheduled forecasts.

## Checks and run records

After approval, first use synthetic results to verify historical joins
and cutoff equality, late or moved games, eligibility in both policies,
home/away sign and neutral-site orientation, sparse histories, zero
qualifying plays, missing data, recovered raw rates at zero adjustment,
scope boundaries, join cardinality and retries. On pinned A06, match the
full calendar and ordered focal histories to the verified B records.
Record each rating's source cutoff and ordered history keys, fit
membership, feature names and hashes, and comparator fingerprints.
Seal all complete outer forecasts before scoring. Pause on missing or
conflicting evidence and preserve the registered game cohort.

Keep outputs in ignored local research storage. Record the approved
revision, executed code, snapshot, runtime, settings, seeds, all
contrasts, limitations, failures and local MLflow run IDs in the
[experiment log](EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result).
Approval of this proposal covers only this schedule study. The legacy
feature studies on the [roadmap](../PROJECT_PLAN.md#reopened-phase-4-sequence)
each need separate registration and approval.

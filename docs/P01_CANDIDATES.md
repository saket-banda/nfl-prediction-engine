# P01 candidate register

The [approved P01 protocol](RESEARCH_DESIGN.md) specifies the search and
evaluation. All candidates use the revised A06 snapshot and the same
regular-season target keys. The primary Option C policy keeps the latest
eligible week. Sensitivity withholds the preceding in-season week from both
play history and fitting labels. Each week has one UTC deadline 24 hours
before the first scheduled kickoff. The outer evaluation covers 2017–2023.
The 2022–2023 breakdown is a filter of those same predictions.

## Candidate inputs

Use the last eight eligible games per franchise, sorted by revised kickoff
from most recent to oldest, breaking ties by ascending game ID. Use the
same eight games for each team component. For both sides, `point_margin`
averages the franchise's prior scoring margins. For each side, family
(`pass` or `run`) and role (`offense` or `defense`), `yp` pools yards over
qualifying plays in the window. Pass includes sacks and run includes
scrambles under the A06 classifications. Defense uses yards allowed.
The `neutral_site` flag applies to the target fixture.

| Group | Columns added | Definition |
| --- | ---: | --- |
| B | 11 | Two margins, eight all-down yardage rates and the neutral-site flag. |
| Passing parent | 4 | `pass_*_early_delta`, downs 1–2 minus all downs, for both sides and roles. |
| Rushing parent | 4 | `run_*_early_delta`, same contrast for runs. |
| Passing child | 4 | `pass_*_first_delta`, down 1 minus downs 1–2, for both sides and roles. |
| Rushing child | 4 | `run_*_first_delta`, same contrast for runs. |
| Matchup products | 4 | Within each family, home offense × away defense and away offense × home defense, using training-standardized B rates. |

Each narrower rate needs at least 30 qualifying plays for the team and
role. Otherwise its contrast is zero and the audit counts a fallback for
that column. Missing required inputs fail coverage. Rest is outside P01.

## Allowed comparisons

| Arm | Eligible feature sets |
| --- | --- |
| B | B only. |
| H | B, B plus either parent, or B plus the retained parent and its own child. |
| M | B plus all four fixed products. |
| HM | The exact features selected for H plus all four fixed products. |

Compare each parent against B. A parent must improve pooled inner log loss
and win in at least two of three inner seasons. Keep the qualifying parent
with the lowest pooled loss or stop at B if no parent qualifies or the
best parents tie. Test only the retained parent's child with the same rule.
The budget is up to three group comparisons. Keep an annual record of each
tested group and penalty, eligibility, rejection reason and final selection.
P01 uses L2 logistic regression with the same grid (`0.01`, `0.1`, `1`) and
prefers stronger regularization on ties. M and HM tune over that grid.
The training home-win-rate reference uses no candidate features.
No candidate has been fitted or selected at this checkpoint.

## Retained candidate for combined-feature research

**Margin above expectation · Retained, 2026-12-29 UTC.** Use the two
features from the [schedule protocol](STRENGTH_OF_SCHEDULE.md#margin-based-strength).
They average each team's actual margin minus its pregame matchup
expectation across its eight eligible games. With logistic regression,
the full-cohort log-loss differences versus B were −0.002423
[−0.004215, −0.000721] primary and −0.002628 [−0.004388, −0.000787]
lagged. The primary adjusted upper bound was −0.000176. Both mean gains
fell below 0.005. XGBoost's intervals included zero in both policies.
Retain the candidate for a separately registered combination with a
complementary mechanism. Compare the combination with each component
and raw B on matched folds and seek independent confirmation for any
qualifying result. See the [schedule result](EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result).

## Coverage and chronological joins

Run `make p01-audit` on the verified A06 cache. The audit materializes B and
both possible H branches in memory. It checks coverage of the four M
products through their B components. The products themselves depend on
training-fold scaling and are deferred to fitting. The audit writes seasonal
coverage counts and per-column fallback counts to the local
`artifacts/p01_feature_coverage.csv`. Its denominator for each fallback
column is the number of complete feature rows for that policy and season.
Required-field failures identify the target, cutoff and reason in
`artifacts/p01_coverage_failures.csv` and pause the comparison.

The label join uses a later fitting cutoff to find eligible game IDs and
looks up each feature row by snapshot, policy, game ID and the game's own
forecast cutoff. The audit compares membership and cardinality against the
independently checked Option C keys. It encodes ties as zero and keeps the
joined values in memory. Fitting links count repeated use of games across
weekly windows. Feature values and labels are excluded from both CSVs.

| Coverage on A06 | Primary | Sensitivity |
| --- | ---: | ---: |
| Complete rows, 2011–2023 | 3,375 / 3,375 | 3,375 / 3,375 |
| Outer target keys, 2017–2023 | 1,839 | 1,839 |
| Recent subset keys, 2022–2023 | 543 | 543 |
| Fitting links checked, 2011–2023 | 376,020 | 372,853 |
| Subgroup fallbacks across all checked rows and columns | 0 | 0 |

The audit uses revised scores for prior margins and verifies fitting label
joins. These counts cover feature availability within A06. Historical
publication remains unverified and predictive performance remains unmeasured.

## Redundancy and baseline rationale

Run `make p01-redundancy` on pinned A06. The diagnostic reused the
chronological feature builder and checked one complete row per target
against the audited calendar. It described the 27 unscaled inputs
(11 B columns and 16 contrasts across both possible H branches) with
distinct-value counts and signed Pearson correlations. Each game
contributed one row per policy. Pooled windows cover 2017–2023 and
its 2022–2023 subset, with individual seasons reported for context.
The local `artifacts/p01_candidate_correlations.csv` and
`artifacts/p01_candidate_distinct.csv` contain the aggregates.
The command reads eligible prior scores for margins. It performs no
target-label join or preprocessing for a model.

| Option C policy | Window | Games | Strongest pair across all columns | Largest absolute correlation involving an H contrast |
| --- | --- | ---: | --- | ---: |
| Primary | 2017–2023 | 1,839 | Home pass offense and home margin (+0.615) | 0.114 |
| Sensitivity | 2017–2023 | 1,839 | Away pass offense and away margin (+0.614) | 0.114 |
| Primary | 2022–2023 | 543 | Home pass offense and home margin (+0.713) | 0.298 |
| Sensitivity | 2022–2023 | 543 | Away pass offense and away margin (+0.701) | 0.306 |

Across both pooled windows and every individual season, each input
varied and no pair met the descriptive flag of absolute correlation
at least 0.90. The largest single-season absolute correlation was
0.739 in 2023 sensitivity, between away passing offense and away
margin. The strongest recent pair involving H matched the early-down
and first-down passing offense contrasts for the same side under each
policy. Shared teams and overlapping eight-game histories limit the
independence of observations. Pairwise correlations summarize linear
overlap. They leave multicolumn and nonlinear dependence, coefficient
stability, and incremental predictive value unresolved.

**B provides a common football baseline.** Prior margin summarizes
scoring across the prior eight games. Passing and rushing rates describe
how each offense gains yards and how each defense allows them. Neutral
site captures whether the designated home team is playing on neutral
ground. Their shared variation is expected because efficient play can
help produce positive margins. L2 regularization restrains large
coefficients when inputs overlap. The common learner, timing policies
and calendar let P01 ask whether situation and matchup additions help
beyond broad form.

**The training home-win rate supplies a second reference.** It is a
constant probability within a given fit, estimated from that fit's
eligible earlier labels with ties coded zero. It can change across
weeks and policies as the eligible training rows change. It answers
whether a matchup model improves on the observed home-win frequency.
A 0.5 reference would ignore base-rate differences. Computing a
single rate over the entire development window would expose future
labels to earlier forecasts. This checkpoint leaves the reference
rate uncomputed.

**Keep the approved feature groups for P01.** The H contrasts
retain situation detail relative to their own parent. Adding B's
all-down rate, the early-down contrast and the first-down contrast
recovers the first-down rate when subgroup coverage is complete.
This shared construction can affect correlations. The approved
regularization operates on contrasts, so swapping to raw situational
rates would change the fitted objective. The four M interactions
reuse B components while permitting each offense's effect to depend on
the opposing defense. Their values depend on weekly training scaling,
so this descriptive audit covers their inputs and leaves those
interactions to the approved fitting procedure.

Dropping a correlated B column could simplify coefficient interpretation,
but it would change the baseline every arm inherits. Pruning H from
these correlations could remove detail with predictive value and
would change the approved search. Both changes would require owner
review before implementation. The redundancy evidence supports leaving
the planned comparison intact. Model usefulness remains an empirical
question for the time-ordered comparison.

The [final registered combination](EXPERIMENT_LOG.md#phase-4--verified-final-combined-feature-result)
tested margin above expectation on top of dynamic scoring and series
conversion. It did not meet the advancement rule. The standalone
finding remains in the record. Version 1 exploration is permanently
closed. [Future Research](FUTURE_RESEARCH.md)

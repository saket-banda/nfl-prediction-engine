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

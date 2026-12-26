# Recency-weighted team form protocol

**Approved · 2026-12-23 UTC.** The owner approved the methodology and
reuse of pinned A06 at `2910c74` for one retrospective comparison against
the frozen Model B forecasts. The 2024–2025 holdout remains sealed
through development and final candidate selection.

## Hypothesis and comparison

Recent games may better reflect a team's current personnel and form.
Giving them more weight could improve home-win probabilities. If older
games still contain useful signal, emphasizing recent games could make
the inputs noisier. Test one change to B's team-form summaries while
retaining its eight-game window, feature columns and L2 logistic learner.

Use the primary Option C forecasts from `b-a06-rehearsal-01` as the
only performance comparator. Match all 122 regular-season slates and
1,839 games in 2017–2023 on pinned A06. Reuse the same 543 predictions
from 2022–2023 for a descriptive recent-period breakdown. Keep the
common UTC cutoff at 24 hours before each week's earliest scheduled
kickoff. Use the existing primary history and fitting-key rules and
the same handling of neutral sites, moved games and missing data.

## Weighting rule

Use the same eight prior regular-season games per franchise as B, in
the same order by revised kickoff and game ID. Set rank $j=0$ for the
newest game and $j=7$ for the oldest. Give rank $j$ the weight
$w_j=2^{-j/h}$, where $h$ is the half-life in team games. At four games
apart with $h=4$, the older game contributes half as much per unit.
Bye weeks and offseasons do not add rank steps. Prior-season games
retain their existing eligibility, including at Week 1.

- **Point margin.** Take the weighted mean of prior game margins,
  $\sum_j w_j m_j / \sum_j w_j$, from that franchise's perspective.
- **Pass and run efficiency.** For each offense and defense rate, use
  $\sum_j w_j Y_j / \sum_j w_j N_j$, where $Y_j$ is qualifying yards
  and $N_j$ is qualifying plays in that prior game. Apply the same
  weight to yards and play counts. This preserves B's play pooling
  and filters while changing the relative influence of each game.
- **Other inputs.** Keep the neutral-site indicator and the existing
  feature definitions. Apply recency only within each feature row.
  Fit the logistic learner on the existing eligible training games
  with equal weight per training example.

Use one half-life for both franchises and all weighted features.
Weighting leaves each row's eligible game IDs and its own source
cutoff intact. The experiment excludes opponent adjustment, additional
features and changes to the training window.

## Tuning and leakage checks

1. Register only half-lives **2 and 4 games**. Cross them with B's
   existing inverse L2 grid **0.01, 0.1 and 1**, for **six candidate
   settings per outer season**. Reuse B's frozen annual choices and
   probabilities as recorded.
2. At each outer season opener, evaluate the six settings on the same
   three preceding inner seasons as B. In every inner fit, build the
   features of each training and forecast game at its own weekly cutoff,
   use only labels eligible at the inner fitting cutoff, and fit the
   scaler and coefficients inside that fold. Save the six sets of inner
   predictions before using their outcomes for selection. Verify that
   the inner target keys and kickoffs are eligible at the outer opener.
3. Choose the lowest pooled inner per-game log loss. On exact ties
   choose the longer half-life, then the smaller inverse L2 strength.
   Freeze that pair for the outer season. Refit scaling and coefficients
   at each outer cutoff on the same eligible rows as B. Reuse the shared
   P01 scaling rules, including handling constants and the site flag.
4. Before outcome-driven work, test on synthetic fixtures that unit
   weights reproduce B's aggregates, game ordering and cutoff
   eligibility are preserved, weighted plays are pooled correctly,
   and missing inputs and conflicting retries fail safely. On pinned
   A06, hash the ordered eight-game histories and compare them with the
   unweighted B history builder. Match fitting-key hashes to B's
   recorded folds. Verify one prediction for every arm and target and
   exact cutoff agreement before joining outer evaluation labels. A
   missing or inconsistent record pauses the comparison.

## Metrics, advancement and stopping

Use paired mean per-game **log loss of recency-weighted B minus Model B**
on the full development calendar. Use the same natural-log clipping
interval as P01, `[1e-15, 1 - 1e-15]`. Report a 95% paired interval
using 10,000 resamples, seed 42, and circular three-week blocks within
each season. Retain all matched games in each resampled week.

Report Brier score, five equal-width calibration bands with counts,
and winner-pick accuracy among decided games. At exactly 0.5 pick the
designated home team. Count ties separately for accuracy and treat them
as non-home-wins in probability scores. Show each year's results and
the recent subset as descriptive checks. Neither changes the decision.

**Advance** the weighted model to final candidate review only if its
pooled log-loss improvement is **at least 0.005 per game** and the
upper endpoint of the 95% paired interval is **below zero**. Otherwise
retain B as the engine candidate and close the recency comparison.

**Stop** after one complete outer run. Retry only to recover a failed
execution under the same protocol. Additional half-lives, feature-specific
weights or alternate windows require a separate hypothesis and approval.
Record the code revision, snapshot, fold and feature-history identities,
inner losses, annual settings, outer forecasts, dependencies, bootstrap
seed, MLflow run ID and failures in the experiment log or linked local
records.

Approval covers the weighting rule, six-setting budget, reuse of the
pinned A06 pipeline and advancement rule. Any result is retrospective
development evidence on revised data. Final evaluation and access to
2024–2025 require separate approvals.

# Opponent-adjusted team strength protocol

**Approved · 2026-12-23 UTC.** The owner approved the methodology and
reuse of pinned A06 at `9c24b18` for one retrospective comparison against
frozen Model B. Both reserved seasons remain sealed.

## Hypothesis and control

A team's recent point margins may be more informative after accounting
for the strength of the opponents it faced. Test a schedule adjustment
to the two team point-margin inputs in Model B. Retain B's pass and run
efficiency inputs, neutral-site indicator, eight-game focal history,
L2 logistic learner and training weights.

Use the primary Option C forecasts from `b-a06-rehearsal-01` as the
only performance comparator. Score the same 122 regular-season slates
and 1,839 games in 2017–2023 on pinned A06. Report the same 543 games in
2022–2023 as a descriptive subset. Keep one UTC cutoff per slate,
24 hours before the earliest scheduled kickoff, and the same A06
history, fitting-label and season-week rules as B.

## Opponent adjustment

For each of a franchise's eight eligible prior games, take the final
point margin from that franchise's perspective. Estimate the opponent's
strength as of the **source game's own weekly cutoff** using its up to
eight latest eligible prior regular-season games at that cutoff.
Use the same primary timing rules, franchise IDs, revised kickoff
ordering and game-ID tie break as Model B. Earlier seasons may supply
history. The source matchup, its slate and all later games are excluded
from this opponent estimate, even when the later forecast cutoff makes
them available for other features.

Define the opponent estimate as its prior margin sum divided by the
number of eligible games plus four. This shrinks toward league-average
strength of zero. An opponent with no eligible history has strength
zero by construction. Use the available 2010 warm-up when a source
game is in that season. A missing score for an eligible game is a
coverage failure under the existing rules.

For a focal game with margin $m$ and opponent strength $s$, use
$m + \lambda s$. Average this quantity across the same eight focal
games as B. A loss by three to an opponent rated at plus seven
contributes plus four at $\lambda=1$. Both sides use the same correction.
Keep raw margins for the opponent estimate and make one pass over the
schedule. The correction leaves the other B columns unchanged. It
may add noise when the opponent estimates are unstable.

## Tuning and leakage checks

1. Register only $\lambda \in \{0.5,1\}$. Cross those values with the
   existing inverse L2 grid $C \in \{0.01,0.1,1\}$ for **six settings
   per outer season**. The opponent lookback, shrinkage and feature
   set are fixed. Frozen B forecasts and annual choices are reused.
2. At each outer season opener, select on the same three preceding
   seasons as B. Require every inner target and its kickoff to be
   eligible at the outer opener. Compute every feature row at its own
   cutoff. Fit scaling and coefficients on eligible earlier labels
   within each fold. Persist all six inner forecasts before joining
   outcomes for selection. Select by pooled per-game log loss, breaking
   exact ties toward the smaller correction, then stronger L2 penalty
   (smaller $C$).
3. Freeze the selected pair for the outer season and refit each week
   on B's same eligible training rows. Keep a separate scope for the
   cutoff of the prior game being adjusted, the example's own forecast
   cutoff and the model fitting cutoff.
4. Before A06 fitting, test on synthetic data that $\lambda=0$
   reproduces B, a strong opponent increases the adjustment, short
   histories shrink toward zero, and source-week and later results
   cannot enter opponent strength. Test moved games, cutoff equality,
   missing scores and retries. On pinned A06, verify focal eight-game
   history and fitting memberships against B. Record the opponent
   histories and their source cutoffs. Require complete, paired outer
   forecasts with matching game IDs and cutoffs before scoring. Pause
   for missing or conflicting inputs or records.

## Metrics and stopping rule

Use paired mean per-game **log loss of opponent-adjusted B minus Model B**
on all development games. Use the P01 natural-log clipping interval
`[1e-15, 1 - 1e-15]`. Compute a 95% paired interval with 10,000 draws,
seed 42 and circular three-week blocks within each season. Keep all
matched games in each resampled week.

Report Brier score, five equal-width calibration bands with counts,
and winner accuracy among decided games. Pick the designated home
team at exactly 0.5. Count ties separately for pick accuracy and
treat them as non-home-wins in probability scores. Per-season and
recent-subset results are descriptive.

**Advance** to final candidate review only if the pooled log-loss
improvement is **at least 0.005 per game** and the upper endpoint of
the 95% paired interval is **below zero**. Otherwise keep B as the
candidate and close this comparison.

**Stop** after one complete outer run. Retry only to recover failed
execution under the same protocol. A different opponent rating,
lookback, correction target or combined challenger requires a new
hypothesis and approval. Retain the snapshot and code revision, history
and fold identities, trial and outer forecasts, selected settings,
bootstrap seed, dependency versions, MLflow run ID and failures.

Approval covers the proposed opponent correction, six-setting budget,
reuse of pinned A06 and advancement rule. Results are retrospective
development evidence on revised data. Final evaluation and access to
2024–2025 require separate approvals.

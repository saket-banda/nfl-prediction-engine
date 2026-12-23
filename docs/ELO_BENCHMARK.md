# Elo benchmark protocol

**Draft for owner approval.** This proposal covers one retrospective
development comparison on pinned A06. It does not authorize fitting,
scoring, changes to Model B, or access to either reserved season.

## Question and controls

Can a results-only Elo model match or improve Model B's win probabilities?
Elo updates team strength in response to the opponent's rating and the
game result. It may capture opponent quality with a simpler input feed.
The proposed comparison evaluates two complete forecast procedures.

Use the existing primary Option C Model B forecasts from
`b-a06-rehearsal-01` and the matching weekly training home-win-rate
forecasts from `p01-a06-development-01`. Keep both comparators frozen.
Score exactly the same 122 regular-season slates and 1,839 games in
2017–2023. Report the same 543 predictions from 2022–2023 as a descriptive
subset and report each outer season separately.

## Data and timing

- Read the approved A06 schedule and separate results on the restricted
  2010–2023 snapshot. Use the pinned franchise IDs, season-week assignments
  and neutral-site flags. Include regular-season games only. Keep 2024
  and 2025 sealed throughout development and candidate selection.
- Use one UTC cutoff per slate, exactly 24 hours before its earliest
  scheduled kickoff. Use the existing primary `timing_history` keys
  for rating updates. An input game must belong to an earlier assigned
  week and have a revised kickoff strictly before the forecast cutoff.
  Never update ratings with results from the slate being forecast.
- For each forecast, rebuild ratings from its eligible history. Visit
  eligible games in season and kickoff order, using game ID to break
  timestamp ties. Apply the offseason rule once at each season transition,
  including before scoring the first slate of a new season. A moved game
  only enters forecasts for which the pinned timing rule makes it eligible.
- Use 2010 for rating warm-up. Use 2011 onward for estimating the tie
  rate and use the same three prior seasons as B for annual selection.
  This protocol uses revised historical records. It establishes neither
  publication at the cutoff nor verified prospective performance.

## Rating and selection

1. Start each franchise at 1,500. At each offseason boundary, carry
   forward two thirds of the rating's deviation from 1,500. Use a fixed
   home advantage of 50 Elo points for regular home sites and zero for
   neutral sites. With home and away ratings $R_h$ and $R_a$, and
   home advantage $H$, calculate the home win chance conditional on
   a decisive result as
   $$
   q = \frac{1}{1 + 10^{-(R_h + H - R_a)/400}}.
   $$
2. For an eligible decided game, add $K(y-q)$ to the home rating
   and subtract it from the away rating, where $y=1$ for a home win
   and $y=0$ for an away win. Leave ratings unchanged after a tie.
   Convert $q$ to the overall designated home-win probability
   $p=(1-r)q$ using a league-wide tie rate $r$. Estimate $r$
   at each season opener from the primary `timing_result_keys` labeled
   games in 2011 onward. Use $(\text{ties}+1)/(\text{eligible games}+2)$
   and hold the rate fixed for that forecast season. This gives a binary
   home-win probability comparable to B's and preserves ties in scoring.
3. Compare only $K\in\{10,20,40\}$. At each outer season opener,
   score the three candidate settings on the three preceding seasons,
   forecasting each inner slate with its own cutoff and that season's
   pre-opener tie rate. Require all inner scored game keys to be eligible
   results at the outer opener. Select the lowest pooled per-game
   log loss. Break exact ties toward the smaller $K$. Freeze the
   selected setting for the outer season while updating ratings from
   each slate's eligible history. Keep the other settings fixed.

This budget varies only how fast the ratings respond. The same three
settings are considered each outer season. The protocol includes no
margin-of-victory adjustment, alternative venue rules, feature
combinations or search over offseason shrinkage.

## Metrics and stopping rule

- **Primary.** Use the paired mean per-game log-loss difference
  **Elo minus B** on the full development calendar. Negative favors Elo.
  Use natural logs and clip probabilities to `[1e-15, 1 - 1e-15]`. Use the P01 paired
  95% interval with 10,000 draws, seed 42 and circular three-week blocks
  within each season. Keep all games in each drawn week together.
- **Secondary.** Report each arm's log loss, Brier score, five
  equal-width calibration bands with counts and observed home-win
  rates, and winner accuracy among decided games. For the team pick,
  use designated home when $p\geq 0.5$, away otherwise. Count ties
  separately for accuracy and score them as non-home-wins for probability
  metrics. Report Elo minus the home-win-rate reference descriptively,
  along with the per-season and recent-subset results.
- **Advance.** Propose Elo for final candidate review only if the pooled
  difference is at most −0.005 log-loss units per game and the upper
  endpoint of its primary 95% interval is below zero. Treat the result
  as development evidence. If either condition fails, keep B as the
  engine candidate and retain Elo as a reported benchmark.
- **Stop.** End the comparison after one complete outer run of the
  registered procedure. Repeat only to recover a failed execution under
  the same rules. No settings or target exclusions in response to outer
  results. Resume Elo research only under a separately approved football
  hypothesis and comparison budget. Missing or conflicting data pause
  the run before outer scoring.

## Verification and approval

Before opening A06 outcomes for this comparison, verify with synthetic
cases that rating updates exclude the target slate, handle postponed
games and cutoff equality, preserve franchise carry-over, use zero
home advantage at neutral sites, and handle ties and retries. In the
A06 run, verify one result per eligible key, identical target keys and
cutoffs across arms, and complete forecast records before outer scoring.
Record the Git revision, snapshot, update keys, annual choices,
predictions, code and dependency versions, bootstrap seed, MLflow
run ID and failures in the experiment log or linked local run evidence.

Approval requested for the Elo procedure and A06 result-key reuse, the
three-setting budget, and the proposed advancement rule. Final evaluation
methodology, pipeline and reserved-season access remain separate approvals.

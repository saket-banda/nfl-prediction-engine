# Research design for review

**Draft.** The methodology and data pipeline each need explicit approval before
training. All choices below are proposals. No experiments have run.

## Prediction question

Can finer measures of team performance and opponent-specific interactions
improve the probability assigned to the actual outcome of a future game?

- Use one row per regular-season game. Predict a win by the designated home
  team. A loss or tie counts as no home win, so the complement includes ties.
  A three-way target would distinguish ties but require estimating a rare class.
- Freeze the weekly slate 24 hours before its first scheduled kickoff, using
  the schedule available at the time. This keeps Thursday results out of Sunday
  forecasts at the cost of missing late news. Record each cutoff in UTC.
- Require evidence that each input version was available by the cutoff.
  A historical game date alone cannot establish when a correction was known.
  Keep outcomes separate. Fit only on labels available by the simulated cutoff.

## Isolate the effect of each feature family

Start with regularized logistic regression in all four arms. Its coefficients
describe changes in estimated log odds, without implying causation. Use the
same games, cutoffs, learner and tuning budget across arms.

| Arm | Proposed inputs |
| --- | --- |
| B | Fixed pregame team summaries, including both individual inputs to each proposed interaction |
| H | B plus hierarchical discovery, testing narrower splits within promising groups, such as early-down efficiency within passing |
| M | B plus prespecified interactions such as a team's passing strength times its opponent's pass defense strength, in both directions |
| HM | B plus both additions |

The primary hypothesis is that HM lowers average log loss relative to B.
Compare H and M separately with B to see which addition helps. A hierarchy
can miss useful subgroups if the parent looks weak. Interactions can fit noise
when few games support a split. Freeze the candidate tree, search limits,
minimum sample sizes and interaction list before comparison. A tree-based
learner could test sensitivity to model choice in a separate comparison.

## Simulate weekly forecasting

1. Reserve the last complete season for a single final evaluation. Choose
   earlier development seasons and a minimum history window before analysis.
2. In development, train on all eligible earlier weeks and predict the next
   NFL week as one block. Expand the training window by one week and repeat.
   Never shuffle games across time.
3. Inside each training window, use earlier-to-later weekly splits for feature
   discovery and tuning. Fit imputation, scaling, selection and any calibration
   on the corresponding training portion only. Refit the chosen procedure on
   the outer training window before scoring its next week.
4. Lock the procedure and weekly update rule before replaying the holdout.
   Earlier outcomes can enter later fits only as the locked rule permits.
   Inspect scores once the full replay ends. Any redesign needs a new holdout.

## Judge the evidence

Log loss penalizes confident mistakes. Compute each game's HM loss minus its
B loss and average the paired differences. Negative favors HM. Also report
Brier score (mean squared probability error) and calibration by probability
band with counts. Treat additional contrasts as exploratory.

Estimate uncertainty by resampling contiguous blocks of weeks, keeping paired
games together. Prespecify block length and interval method. Shared teams and
few independent weeks can make intervals unstable. Report that limitation
even if the observed difference favors HM.

## Decisions before approval

- Confirm target, tie policy, slate timing and handling of rescheduled games.
- Verify source history, publication times, exclusions and missing-data rules
  against the [architecture](ARCHITECTURE.md).
- Set exact seasons, warm-up, feature definitions, search budget, uncertainty
  method and a practically meaningful improvement in the
  [experiment log](EXPERIMENT_LOG.md) before running the comparison.

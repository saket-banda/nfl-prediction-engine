# Dynamic scoring ratings · A06 development protocol

The owner directed renewed model optimization with Model B as the benchmark
at repository revision `bf49967`. This screen reuses the approved pinned
A06 local revised-data pipeline. The 2024–2025 holdout stays sealed.

**Hypothesis.** Shrinking separate offense and defense scoring effects toward
the league mean and pooling past games across opponents can improve weekly
win probabilities over B's eight-game summaries. The previous opponent
adjustment corrected a focal team's margin from eight secondary histories.
This model estimates each team's offense and defense jointly across the
entire eligible league history.

At each feature row's own weekly cutoff, use exactly the primary Option C
history keys. Fit a weighted additive model to both teams' scores in every
eligible game. Predict points from an intercept, the scoring team's offense,
the other team's defense and a shared home-field effect. Use +0.5 for the
home side, −0.5 for the away side and 0 for both at neutral sites. Penalize
each franchise effect with a fixed squared penalty of 8 and leave the two
shared coefficients unpenalized. Weight each historical game by
`2 ** (-days_since_kickoff / half_life)`. Test 120 and 365 days. Previous
seasons remain eligible at Week 1. The kickoff age is a recency weight.
No exact end time is needed. Add the two implied matchup scores to B's
predictors. Scale the full design inside each weekly logistic training fold.

Cross the two half-lives with B's existing three C values. Use B's three
preceding inner seasons and select once at each outer season opener by
pooled inner log loss. Break ties by the shorter half-life and then smaller
C. Refit weekly on B's exact eligible join keys and match B's 122 saved
outer slates, 1,839 targets and UTC cutoffs in 2017–2023. Use the B label and
tie conventions. Persist inner and outer probabilities before their
respective evaluation joins. Report log loss, Brier score, decided-game
winner accuracy, five calibration bands and results by season and for
2022–2023. Use the project’s paired 10,000-draw three-week-block interval.

Run the six settings once. For advancement, require a log-loss improvement
of at least 0.005 and a paired interval wholly below zero. Confirm a
qualifying result under the fixed one-week-lag sensitivity policy before
changing the engine. Keep Model B if the screen misses either criterion
and stop this tuning branch. The previously inspected A06 outer seasons
are development evidence. A qualifying retrospective result would still
need sealed and prospective validation.

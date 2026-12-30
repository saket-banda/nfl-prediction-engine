# Phase 4 · Historical player availability audit

**Version 1 decision.** Record player availability as future research.
Contemporaneous reports exist for individual cases. The screened sources
do not establish a consistent record for both teams at the 24-hour
weekly cutoff. No game outcomes, predictive features or fits were used.

## Bounded sample

The audit screened 2017, 2022 and 2023 regular seasons using three
[nflverse injury files](https://github.com/nflverse/nflverse-data/releases/tag/injuries)
and the pinned A06 slate deadlines. It counted and excluded 17 incoming
rows from Buffalo and Cincinnati in 2022 Week 17 with no A06 target.
No additional seasons or hand-built player history were pursued.

| Season | Games | Joined rows with modification time | Status rows with ID and time | Status rows no later than cutoff | Games with a timely status row on both teams |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2017 | 256 | 4,949 / 4,949 | 2,537 | 488 | 45 |
| 2022 | 271 | 5,433 / 5,433 | 2,671 | 339 | 28 |
| 2023 | 272 | 5,451 / 5,451 | 2,670 | 371 | 31 |
| Total | 799 | 15,833 / 15,833 | 7,878 | 1,198 | 104 |

Only **15.2%** of dated status rows with a player ID passed the
last-modified timestamp screen. Only **13.0%** of games had even one
such row on both teams. Neither count establishes report completeness
or a healthy player when there is no row. No sampled player-week had
multiple distinct dated statuses in these files. The extracts cannot
reconstruct earlier public versions. A last-modified field provides
an ordering hint and is insufficient to prove exactly what was
published by a deadline. Practice and game status are distinct.
[Injury field documentation](https://nflreadr.nflverse.com/articles/dictionary_injuries.html)

## Starter and key-player evidence

- **Starting QB.** Three games had a timely injury status for at least
  one QB on each team. That measures flagged positions, with no starter
  coverage implication. The final schedule's starter has no verified
  announcement timestamp. Older weekly depth charts lack the necessary
  exact public revision, and later participation cannot establish prior
  availability. The Herbert replacement report on December 12 preceded
  the 2023 Week 15 deadline (December 14 01:15 UTC). The Jets' December 22
  Siemian announcement followed the Week 16 deadline (December 21
  01:15 UTC), even though it preceded the Jets' game. [Herbert report](https://www.nfl.com/_amp/los-angeles-chargers-qb-justin-herbert-to-miss-rest-of-2023-season-following-sur)
  · [Siemian report](https://amp.nfl.com/news/jets-qb-trevor-siemian-to-start-vs-commanders-with-zach-wilson-concussion-ruled-)
  · [Depth-chart publication guidance](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)
- **Other key absences.** Sixty-four games had a timely Out entry for
  at least one non-QB on each team. The count lacks a predeclared role
  or prior-usage criterion and does not establish a complete list of
  absences. Kelce's game-day absence for the 2023 opener was reported
  September 7, after the slate cutoff at 00:20 UTC. Earlier evidence
  supported uncertainty. The NFL reports practice, game status, and
  inactive lists on different schedules. [Kelce report](https://www.nfl.com/_amp/chiefs-te-travis-kelce-knee-will-miss-2023-nfl-kickoff-game-vs-lions)
  · [NFL reporting policy](https://operations.nfl.com/media/2683/2017-nfl-injury-report-policy.pdf#page=5)

A follow-up could capture timestamped report versions prospectively
and record explicit coverage for teams with no reported absences. Use a
dated starter or confirmed-uncertain status, validated player IDs and
a prior-usage rule to identify key players before evaluating outcomes.
The project concludes after Version 1. [Future Research](FUTURE_RESEARCH.md)

## Reproduce

Use the three explicit development-year CSVs listed in the audit module
in a temporary or ignored directory. The audit verifies file hashes and
queries A06 fixture and cutoff keys only.

```sh
.venv/bin/python -m nfl_prediction_engine.availability_audit PATH_TO_THREE_CSVS artifacts/version_one/availability-review.json
```

Local report availability-audit-01.json has SHA-256
fed5da82f652211536dc450f5e9009f0d31ef18680ab51663b803874fa25a083.
The 2024–2025 holdout and Week 17 remain outside scope.

# Which NFL information can we use?

**Phase 2D update · 2026-12-22.** The [source pilot](SOURCE_VERIFICATION.md)
matched six public push events for three weeks, compared three raw games
with processed versions and records the limits on broader reuse.
See the [measured audit](NFLVERSE_AUDIT.md)
for 2010–2023 coverage and join discrepancies. The [weekly comparison](HISTORICAL_COVERAGE.md)
checks processed RDS contents, raw JSON filenames and older file revisions.
Keep those evidence levels distinct. A filename alone cannot qualify a
historical snapshot for model inputs.
The original source review below describes the evidence still needed for
the [study design](RESEARCH_DESIGN.md). See the
[approval record](../PROJECT_PLAN.md#approval-record) for the scope of
the local revised-data pipeline approval.

## Start with two feeds

| Candidate | What it contributes | What to verify |
| --- | --- | --- |
| [nflverse schedules and results](https://nflreadr.nflverse.com/reference/load_schedules.html) | Game key, season, week, teams, scheduled kickoff and neutral site. Earlier published results supply prior margins. | Which schedule version was public before the cutoff? Reconstruct rest from prior games. Isolate the current game's score and exclude betting fields. |
| [nflverse play-by-play](https://nflreadr.nflverse.com/reference/load_pbp.html) | Prior games' offense, defense, down, play type and yards. These allow the same definitions for every team. | Deduplicate plays, audit game links, definition changes and corrections. Confirm the version of each game available at that week's deadline. |

The [Python client](https://nflreadpy.nflverse.com/api/load_functions/) is a
convenient route for later development. Its season selectors do not recreate
an old publication date. The play-by-play documentation lists history back to
1999. That describes when games happened. It does not certify historical
snapshots.

## Why the archive date matters

Suppose the first game starts Thursday at 8 p.m. Eastern. The proposed cutoff
is Wednesday at 8 p.m. Eastern. A Monday run revised on Thursday might have a
different yardage total in today's file. A SQL filter on game date would still
accept that revision.

- The [nflverse update guide](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)
  describes corrections through Wednesday and frequent schedule changes.
  Its [publication tooling](https://nflverse.r-universe.dev/nflversedata/doc/manual.html)
  can replace existing files.
- [Dated archives](https://github.com/nflverse/nflverse-data-archives/releases)
  and [schedule repository history](https://github.com/nflverse/nfldata)
  are leads for an audit. The [current archive job](https://github.com/nflverse/nflverse-data/blob/main/.github/workflows/run_archive.yaml)
  is scheduled for Thursdays during the season. That week's Thursday copy
  alone cannot prove Wednesday availability. Past schedules may differ and
  an actual upload can occur later than its scheduled time.
- For each cutoff, require traceable release or capture evidence for the exact
  source version. Keep event time, first verifiable availability, ingestion time,
  immutable snapshot ID, checksum and source reference. A checksum taken today
  identifies today's file. It cannot date the original publication.

## What happens if records are missing?

1. Check terms before acquisition. In Phase 2, inventory version evidence by
   feed, season and week before scoring. Check all games, including warm-up
   histories. Protect final-season outcomes during this review.
2. If a required snapshot is missing, seek an earlier verifiable version that
   still covers the required games. Never substitute the latest corrected file,
   silently skip the newest games or infer a release from a typical update time.
3. If gaps remain, return for review of a narrower common window, a uniform
   longer lag or a forward test with our own timestamped snapshots. A longer
   lag sacrifices recency and still needs version evidence. Under the chosen
   [Option B](PIPELINE.md), revised files have a separate retrospective
   study. They cannot establish historical live forecast performance.
4. Before publication, recheck redistribution terms, credit sources and record
   permitted use. The [client's license summary](https://nflreadpy.nflverse.com/#license)
   distinguishes the software license from data terms. Keep raw data out of Git.

## Why defer richer feeds?

- **EPA and win probability.** Expected points added adjusts for game context.
  Its model can change history. The [nflfastR changelog](https://nflfastr.com/news/index.html)
  describes a revision affecting earlier seasons. Require an appropriate model
  vintage and training horizon before using these estimates.
  The [A06 field audit and proposed EPA protocol](EPA_SUCCESS_RATE.md)
  document the current coverage, provenance gap and proposed cutoff-scoped estimator.
- **Injuries and player participation.** [Injury reports](https://nflreadr.nflverse.com/reference/load_injuries.html)
  need dated report versions. A final inactive list can reveal late decisions.
  The [update guide](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)
  says participation data from 2023 onward arrives after the postseason.
- **Tracking.** [Weekly Next Gen Stats](https://nflreadr.nflverse.com/reference/load_nextgen_stats.html)
  begins in 2016 and omits players below attempt thresholds. Adding it changes
  the study population and creates missingness tied to playing time.
- **Weather and odds.** Require observations of forecasts or prices at the
  deadline. Realized weather and later closing lines answer a different
  question. A market comparison could be a separate study with matched times.

# Phase 2A · nflverse source audit

**2026-12-20 UTC · Local audit only.** The 2010–2023 schedules and plays agree
on game identity after accounting for three franchise aliases. The inspected
archives cannot support a full weekly replay at the proposed deadline.
We have no model results. The pipeline and methodology await review.

## What we checked

- **Schedule.** Use [Lee Sharpe's nfldata revision from January 30, 2024](https://github.com/nflverse/nfldata/blob/f384a5ebc1c6d04aac10262e91e626d854100c0e/data/games.csv).
  It ends with the 2023 NFL season. Select regular-season games by season and
  game type. Check required fields including score presence, then drop scores.
- **Plays.** Use only the 14 development-season Parquet files from the
  [nflverse play-by-play release](https://github.com/nflverse/nflverse-data/releases/tag/pbp).
  All had the same ordered schema of 372 columns. Read 18 fields for the
  audit. Game outcomes, odds and model-derived probabilities were not analyzed.
- **Holdout.** No 2024 or 2025 season files were downloaded or profiled.
  Release listings contain metadata for other seasons. January 2024 games
  belonging to 2023 retain the 2023 season label.
- **Provenance.** The [input manifest](../config/nflverse_audit.json) records
  byte counts and SHA-256 checksums, the schedule commit and play asset IDs
  and update times. All 14 play files matched their published hashes. The
  schedule hash was calculated locally from that commit. The modern play
  files were updated in 2026. A checksum identifies the exact input used
  today but cannot establish what a forecaster saw years earlier.

## Record quality

| Check | Observed | Implication |
| --- | ---: | --- |
| Regular-season game IDs | 3,631 in each feed | Exact match in both directions, unique schedule IDs |
| Regular-season play-by-play rows | 643,377 | No null or duplicate game ID and play ID pairs |
| Week or game-date mismatches | 0 | Both feeds agree on the final recorded dates |
| Games with differing team codes | 350 | Zero unresolved after comparing franchise aliases |
| Missing play type | 18,833 | Keep the full event log separate from the pass/run sample |
| Rows labeled pass or run | 457,361 | Check situational fields within this population |
| Missing down among passes and runs | 1,342 | All were marked two-point attempts |
| Ordinary passes and runs | 456,019 | All had downs 1–4, finite yards and opposing team IDs consistent with the matchup |
| Pass rows also marked as scrambles | 13 | Six rows had both sack and scramble flags. Review before defining dropbacks. |

For 2010–2020 each feed has 256 regular-season games per season. The counts
for 2021, 2022 and 2023 are 272, 271 and 272. The 2022 Week 17 Buffalo and
Cincinnati game is absent from both regular-season sets, consistent with the
[NFL's decision not to resume it](https://www.nfl.com/_amp/week-17-buffalo-cincinnati-game-will-not-be-resumed-neutral-afc-championship-gam).
Do not manufacture a loss, tie or extra observations. Matching IDs between
related sources does not independently prove that every event was captured.

Three code pairs account for the differences across the two feeds.
They are OAK/LV, SD/LAC and STL/LA. Compare using a shared franchise identifier.
Retain the historical abbreviation and actual site for travel and home-field
analysis. No input files were changed.

The ordinary-play diagnostic requires pass or run with conversion, kneel
and spike flags all zero. None of those three flags was missing on these
pass/run records. A blank down on a conversion is structurally different from
an unrecorded down on a normal play. This diagnostic does not finalize the
feature definition. The 13 overlapping classifications remain open for review.

## Can we reconstruct the forecast deadline?

The [dated archive listing](https://github.com/nflverse/nflverse-data-archives/releases?page=14)
begins in May 2022. The 2010–2021 seasons are **outside this archive's observed
coverage**. This says nothing about the existence of other historical sources.

For the two development seasons covered by the archive, screen Weeks 2–18.
Week 1 needs a different cross-season check. Use the [schedule's Eastern
kickoff times](https://github.com/nflverse/nfldata/blob/master/DATASETS.md#games)
with daylight saving and convert to UTC. Each candidate must have a timestamp
after the previous week's last scheduled kickoff. Count it against two upper
bounds using the same final schedule.

| Season | Weeks screened | By 24 hours before first kickoff | Any time strictly before kickoff, including earlier candidates |
| --- | ---: | ---: | ---: |
| 2022 | 17 | 1 | 11 |
| 2023 | 17 | 2 | 15 |
| **Total** | **34** | **3** | **26** |

Only 2022 Week 18 and 2023 Weeks 16 and 18 passed the proposed timing
screen. Another 23 weeks had an archive candidate only after the deadline.
Eight had no candidate in the wider window. Moving the deadline alone
would leave gaps. The wider screen makes no allowance for processing time.

This screen uses kickoff as an optimistic lower bound. The previous game
may still have been in progress. An absent or late backup also does not
prove that live data was unavailable. The
[nflverse update guide](https://nflreadr.nflverse.com/articles/nflverse_data_schedule.html)
describes stat corrections and schedule revisions.

### What changed between versions?

We opened all three qualifying archives. For each, we checked an nfldata
schedule revision dated before the deadline. Each had the same 16 game IDs
and implied the same deadline as the January 2024 reference. Each play
archive contained every expected prior regular-season game that season,
with no extra games, missing play keys or duplicate keys.

| Forecast week | Archive date | Prior games | Play IDs shared with current version within each game | Archived only | Shared rows differing in at least one checked field |
| --- | --- | ---: | ---: | ---: | ---: |
| 2022 W18 | 2023-01-05 | 255 | 44,437 | 637 | 22 |
| 2023 W16 | 2023-12-20 | 224 | 39,223 | 0 | 16 |
| 2023 W18 | 2024-01-04 | 256 | 44,759 | 0 | 19 |

Compare by game and play ID, counting two missing values as equal. The
2022 snapshot differed from the current file on 20 play types, one yardage
value (12 versus 13) and one scramble flag. All 637 archive-only rows had
no play type. In the two 2023 comparisons only play types differed. Neither
down nor sack status differed in any matched pair. No keys appeared only in
the current file within the same windows. The 2023 windows overlap, so
adding their counts would double-count plays.

These differences could arise from corrections or changes in how plays are
processed. The comparison cannot identify the cause, measure any effect on
predictions or prove when every field was public. In particular, a commit
time is only an estimate of schedule availability. All three examples come
from late in the season. Restricting evaluation to these weeks would give
little information about typical weeks or early-season uncertainty.

### Evidence and reproduction

The [archive index](../config/nflverse_archive_index.csv) preserves metadata
for 43 dated releases from May 6, 2022 through January 4, 2024. It was
compiled from the [GitHub tags](https://api.github.com/repos/nflverse/nflverse-data-archives/tags?per_page=100)
and [release listings](https://api.github.com/repos/nflverse/nflverse-data-archives/releases)
by matching dated tags through January 7, 2024. We checked six apparent gaps
against individual release listings. For each season we looked for
`pbp_play_by_play_YEAR.rds`. Blank means the listing lacked that filename.
Use the later of release publication and file update as a timestamp proxy.
An update timestamp may be later than first publication.

From the repository root after [setup](../README.md), use the following commands.

```sh
make audit-fetch
make audit
make check
```

The first command downloads missing development inputs with curl and checks
cached copies. It stops on changed bytes. Do not overwrite a known snapshot to
silence a mismatch. Review a new manifest if the publisher replaces files.
The second runs offline and writes seasonal counts to
`artifacts/nflverse_audit.csv` and the 34 UTC timing windows to
`artifacts/nflverse_windows.csv`. Neither the cache nor these outputs enters Git.
To reproduce the version comparison, install base R with `Rscript` on the
path (tested with R 4.5.2). It reads the RDS files. Python handles the joins.
After the main download, run the first command once and the second offline.

```sh
.venv/bin/python scripts/check_archives.py --fetch
.venv/bin/python scripts/check_archives.py
```

The [candidate manifest](../config/nflverse_candidates.json) pins the dated
play files, nfldata commits, byte counts and locally computed hashes. The
older releases had file sizes but no publisher checksums for these inputs.
The script checks the candidate set against the timing screen and writes
`artifacts/nflverse_candidates.csv`. The automated tests use synthetic inputs.
This audit is descriptive and makes no assessment of predictive performance.

Credit goes to nflverse, nflfastR and Lee Sharpe's nfldata. The
[nflverse release repository](https://github.com/nflverse/nflverse-data/blob/main/LICENSE.md)
lists CC BY 4.0. This report filters, reconciles and aggregates records.
Review source-specific terms again before redistributing any underlying data.

## Next recommendation

The [Phase 2B follow-up](HISTORICAL_COVERAGE.md) now covers the Week 1
and reporting delay checks. The [cleaning review](DATA_CONTRACTS.md)
addresses the overlapping play flags. The original recommendation follows.

Retain the 24-hour deadline for now. Seek other historical versions and
check whether a consistent reporting lag could improve coverage, including
Week 1. Review the 13 ambiguous plays. If reconstruction
fails, keep any analysis of revised records explicitly retrospective and
validate real forecasts using future snapshots captured before the deadline.
Do not treat an archive timestamp as proof that all features were known.

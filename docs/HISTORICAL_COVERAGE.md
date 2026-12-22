# Phase 2B · Could we have built each weekly forecast?

**2026-12-21 UTC · Source audit, no model runs.** Keep the proposed 24-hour
deadline during review. The raw NFL game files are the strongest lead for
recent years. The evidence still falls short of a complete historical replay.

The [Phase 2C follow-up](SOURCE_VERIFICATION.md) checked public events,
schedule revisions and raw play contents for a three-week pilot. The
figures below describe the original metadata and archive screens.

## Results by season

Each cell counts weeks with a candidate out of weeks screened. A dash means
the source was outside that screen. The columns measure different evidence.
They cannot be added together or compared as measures of statistical accuracy.

| Season | Seasonal file commit in window | All required raw JSON filenames | Processed archive with full history | Processed archive with one-week delay |
| --- | ---: | ---: | ---: | ---: |
| 2018 | 9/16 | — | — | — |
| 2019 | 4/16 | — | — | — |
| 2020 | 15/16 | 10/17 | — | — |
| 2021 | 17/17 | 18/18 | — | — |
| 2022 | — | 18/18 | 2/18 | 12/18 |
| 2023 | — | 18/18 | 3/18 | 16/18 |
| **Total** | **45/65** | **64/71** | **5/36** | **28/36** |

The [Phase 2A audit](NFLVERSE_AUDIT.md) found three timely processed files
for 34 weeks **excluding openers**. The two summer archives supplied both
openers, giving five of 36. The 2010–2017 games remain useful for auditing
the revised files. We have no equivalent weekly version evidence for them
from this search. None of the screens used the 2024 or 2025 seasons.

## What each screen checks

Use the [pinned schedule](../config/nflverse_audit.json) to convert Eastern
kickoffs to UTC and subtract 24 hours from each week's first scheduled game.
This final schedule is a reference for the audit. A historical replay still
needs the schedule version available at the time. Where a screen uses the
previous slate's last kickoff as a lower bound, a game could still have
been in progress. A timestamp exactly at the deadline qualifies.

### Processed archive contents

We opened [29 pinned RDS files](../config/nflverse_history.csv) from the
[nflverse archives](https://github.com/nflverse/nflverse-data-archives/releases).
The inventory contains 27 in-season versions through the two Week 18 deadlines
and two previous-season copies from June 15, 2022 and July 15, 2023.
We checked release sizes and calculated local SHA-256 digests. All had the
required columns, unique regular-season play keys and game/week pairs
consistent with the reference. The [draft rules](DATA_CONTRACTS.md) left
zero rows marked for review. The files overlap, so their row counts should
never be pooled as separate observations.

Use the later of release publication and asset update as a timestamp proxy.
For each season take the latest qualifying file after the last required
kickoff and by the deadline. Check for every expected game ID in its
regular-season rows. Require the entire previous regular season for both
rules. This conservative check is stronger than an eight-game lookback
for any single team.

- **Full history** requires all current-season games through week W−1.
- **One-week delay** requires all current-season games through W−2. At
  Week 2 the most recent information would still come from the previous
  season. At Week 1 both screens use the previous season alone. If a file
  also contains more recent games, those must be filtered out before use.

For example, the 2023 Week 2 cutoff was September 14 at 00:15 UTC. The
processed Week 1 archive's timestamp was 16:10:51 UTC that day. The full
screen therefore fails. The delay passes by using only the summer copy
of 2022. A successful coverage check can still mean stale information.

The delay left gaps in 2022 Weeks 3–7 and 9 and 2023 Weeks 13 and 15.
Do not adopt a different lag for missing weeks. That would make the amount
of information depend on archival accidents. Checking game presence alone
also cannot establish whether every play was final.

### Raw game filenames

The [nflfastR raw repository](https://github.com/nflverse/nflfastR-raw) uses
individual game files. We obtained only Git commit and directory metadata
up to [January 7, 2024](https://github.com/nflverse/nflfastR-raw/tree/e7a0ee58540d289ee94093d9164c10e7d8a03cfd).
For each cutoff use the latest first-parent commit by committer time that
is at or before the cutoff and after the last prior kickoff. Require a
`raw/SEASON/GAME_ID.json.gz` path for every prior-season regular game and
every earlier current-season game. Check Week 1 with the prior season alone.
We independently checked the 71 selected trees against exact expected paths.

The filenames cover all 54 weeks of 2021–2023. The gaps in 2020 were Weeks 2,
9 and 11–15. A file can exist while still being incomplete. Commit time
does not prove public push time. No raw JSON contents were retrieved, and
classification fields in the processed releases may require reconstruction.
Raw data terms, public availability, stable field mapping and agreement with
independently dated processed versions need review before adoption.

### Older seasonal file histories

The [legacy inventory](../config/legacy_play_revisions.csv) contains 218
file revision records. We looked for a commit to a season file after the
previous slate's last kickoff and by the deadline for Weeks 2 onward.
Week 1 requires separate evidence. We checked no contents in this screen.

| Seasons | Repository | Path pattern |
| --- | --- | --- |
| 2018–2019 | [nflscrapR-data](https://github.com/ryurko/nflscrapR-data) | `play_by_play_data/regular_season/reg_pbp_YEAR.csv` |
| 2020 | [MargareeMan](https://github.com/MargareeMan/nflfastR-data) and [genevelee8](https://github.com/genevelee8/nflfastR-data) forks | `data/play_by_play_YEAR.csv.gz` |
| 2021 | [Luttrell6048 fork](https://github.com/Luttrell6048/nflfastR-data) | `data/play_by_play_YEAR.csv.gz` |

Use the [GitHub commits API](https://api.github.com/repos/ryurko/nflscrapR-data/commits?path=play_by_play_data/regular_season/reg_pbp_2018.csv&until=2024-01-08T00:00:00Z&per_page=100)
with the repository and path above, `until=2024-01-08T00:00:00Z` and
`per_page=100`. Follow pagination. Keep the season, repository, SHA and UTC
committer time. The same commit can affect multiple seasons. Forks can
inherit dates from another repository. A commit might be a correction,
a partial update or a deletion. The 45 hits are research leads only.

## Reproduce the screens

From the repository root with [Python setup](../README.md#start-locally),
Git with partial fetch support, curl and base R on the path, run the following.

```sh
make audit-fetch
make history-fetch
make history
```

The second command retrieves missing inputs and runs the audit. The last
runs from the local cache. See `artifacts/history_windows.csv` for cutoffs,
revisions and coverage and `artifacts/archive_checks.csv` for per-file
diagnostics. A blank candidate field is outside that screen. Raw payloads,
Git metadata caches and generated diagnostic files stay local.

## Recommendation for review

Keep the proposed deadline and full-history definition. Investigate a
small development-only sample of the raw revisions and independent public
timestamps before expanding the pipeline. Check one early week, one gap
in processed coverage, and one week with a processed comparison file.
Require documented schedule and result availability as separate checks.

If historical evidence remains sparse, the owner can choose a narrower
verified window or authorize a clearly labeled study of revised records
alongside prospective collection. No switch, source adoption or forecast
publication is authorized by this audit. A shorter history would require
revisiting the planned training and validation periods before any fit.

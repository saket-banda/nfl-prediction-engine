# Phase 2D · What the data can support

The owner selected [Option B](SOURCE_VERIFICATION.md#decision-for-the-owner)
on 2026-12-22 UTC. It separates two research questions.

| Question | Permitted evidence | Limitation |
| --- | --- | --- |
| Which method works better on a common revised dataset? | The same pinned 2010–2023 files, earlier games only | Later edits can change the apparent difference between methods. |
| Could we have produced those forecasts at the time? | Verified schedule, completed prior games and source versions available by each deadline, or prospective captures | Missing evidence blocks the batch. A historical replay is distinct from a live forecast. |

Keep the **24 hours before the first kickoff** rule for every game in a
week. Keep NFL seasons **2024–2025 reserved**. Season keys govern inclusion.
Some 2023 regular-season games occurred in January 2024. The final split
and both training approvals remain open in the [plan](../PROJECT_PLAN.md).

## Reproduce the development snapshot

From the repository root, [install the environment and verify the cache](../README.md#reproduce-the-source-audit).
Run `make ingest`, then `make verify-ingest`. Both commands run offline.
The latter requires an existing snapshot. Neither retrieves replacement files.

1. Verify the [schedule and 14 play files](../config/nflverse_audit.json)
   by size and SHA-256. Restrict to regular-season games. Reconcile keys,
   teams, dates, week and game coverage before accepting the data.
2. Apply the [play rules](DATA_CONTRACTS.md) once per event. Retain raw
   identifiers, flags, franchise mappings and exclusions. Block ambiguous
   classifications and any game with zero eligible plays.
3. Build two [SQLite databases](../sql/local/) locally. SQLite lets us run
   real uniqueness constraints, foreign keys and joins without cloud compute.
   Results use a separate file with exactly one matching key per game.
   This reduces accidental leakage. A local file owner can still open both.
4. Verify integrity and recheck source bytes and build identity. Publish the
   completed directory by rename. Files are read-only. On retry, verify the
   original hashes and reuse the receipt. Investigate any mismatch before
   replacing anything. A changed definition gets a separate directory.

Under `data/warehouse/retrospective/<snapshot-id>/`, `manifest.json`
records the source lock, configuration and transformation hashes, Python,
Polars and SQLite versions, actual UTC ingestion time and output checksums.
The ID hashes the build definition. The clock is excluded so a repeat can
find the original. Use the output hashes to verify the actual bytes.
These checks detect accidental changes and assume a trusted local manifest.

| File | Relations and intended use |
| --- | --- |
| `inputs.sqlite3` | `games`, `events` and `snapshot` retain revised inputs. `targets` supplies one fixture per game. `weeks`, `prior_games` and `prior_plays` define the calendar and eligible history. |
| `results.sqlite3` | `results` holds final scores. `snapshot` records the same ID and `revised_only` tag. No label join has been authorized. |

For example, restrict a history query to a single forecast week.

```sql
SELECT source_season, source_week, COUNT(*) AS eligible_plays
FROM prior_plays
WHERE forecast_season = 2023 AND forecast_week = 13
GROUP BY source_season, source_week
ORDER BY source_season, source_week;
```

The view includes all earlier development weeks, across season boundaries.
It sets an upper bound on history. A feature's lookback and any warm-up
period still need a research decision. Do not join unfiltered events to
targets. Grouping by target week first avoids counting a game once for
every later week or letting Thursday results into Sunday's inputs.

The [builder](../src/nfl_prediction_engine/retrospective.py) converts Eastern
schedule times to UTC before subtracting 24 hours. History needs both an
earlier season/week pair and a scheduled kickoff strictly before the cutoff.
**Kickoff cannot prove completion or publication.** The revised schedule can
also reflect postponements unknown at the time. This calendar is suitable
only for the retrospective study.

## A06 · Verification on 2026-12-22 UTC

The build with Python 3.14.6, Polars 2.2.0 and SQLite 3.53.4 produced ID
`a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a`.
A second empty destination produced identical database hashes. The receipt
times are specific to each build.

| Check | Observation |
| --- | ---: |
| Regular-season target keys matched one-to-one with results | 3,631 |
| Distinct weekly deadlines with the correct 24-hour offset | 241 |
| Regular-season events / eligible pass and run plays | 643,377 / 456,018 |
| Unresolved event classifications | 0 |
| Same-week, future or late games in 435,383 week–history links | 0 |

Inspect `artifacts/retrospective_quality.csv` and `artifacts/retrospective_weeks.csv`
locally. Both carry the mode and snapshot ID. These are integrity checks.
No cross-validation fit, prediction or performance measurement has run.

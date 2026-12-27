# What the data can support

The owner selected [Option B](SOURCE_VERIFICATION.md#decision-for-the-owner)
on 2026-12-22 UTC. It separates two research questions.

| Question | Permitted evidence | Limitation |
| --- | --- | --- |
| Which method works better on a common revised dataset? | The same pinned 2010–2023 files, earlier games only | Later edits can change the apparent difference between methods. |
| Could we have produced those forecasts at the time? | Verified schedule, completed prior games and source versions available by each deadline, or prospective captures | Missing evidence blocks the batch. A historical replay is distinct from a live forecast. |

Keep the **24 hours before the first kickoff** rule for every game in a
week. Keep NFL seasons **2024–2025 reserved**. Season keys govern inclusion.
Some 2023 regular-season games occurred in January 2024. The
[plan](../PROJECT_PLAN.md) records both retrospective development approvals.
Final evaluation remains open.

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
| `results.sqlite3` | `results` holds final scores. `snapshot` records the same ID and `revised_only` tag. P01 fitting joins are scoped to the approved retrospective study. |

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

## Forecast validation

For A07, run `make validation-audit` after the [pilot setup](SOURCE_VERIFICATION.md#can-the-earlier-raw-data-reconstruct-the-proposed-statistics).
This offline command requires the existing caches, Git and base R. It checks
the pinned pilot inputs again instead of trusting an editable CSV. The
processed comparison files and revised schedule serve only as audit checks.

The command writes `artifacts/validation_coverage.csv` and records the
reasons for each block in `data/warehouse/validation/evidence.sqlite3`.
The previous season plus games played so far in the current season define
the pilot coverage check. This is a diagnostic window, independent of the
eventual feature lookback.

| Pilot | Prior games in window | Raw games inspected | Unchecked | Exact time on inspected end marker |
| --- | ---: | ---: | ---: | --- |
| 2022 W2 | 288 | 1 | 287 | Absent |
| 2023 W13 | 451 | 1 | 450 | Absent |
| 2023 W16 | 495 | 1 | 494 | Absent |

**All three windows remain blocked.** The [earlier score checks](SOURCE_VERIFICATION.md#schedules-and-outcomes)
covered these prior game keys, while raw play inspections covered one game
per window. Unchecked means we have yet to examine that version's contents.
The windows overlap. Do not add their counts to estimate distinct games
or use this selected sample to estimate an archive success rate.

The [ledger](../src/nfl_prediction_engine/validation_store.py) has separate
tables for blocked evidence, play versions, weekly requests and the version
chosen for each source season. The real local pilot created three blocked
records and **zero** play versions or frozen batches. Retrying the audit
preserved all three timestamps. The positive path below uses synthetic
data in disposable databases.

1. The caller supplies a verified schedule revision, hash, availability
   and fixtures. Derive the deadline from the earliest target kickoff.
   Require every prior game in the supplied window. Exclude the entire
   target week. Unknown or late schedule evidence blocks the request.
2. Verify the checksum of each normalized play payload. Check its exact
   game keys, unique play IDs and allowed fields. Reject labels and revised
   versions. The digest identifies the projection. Upstream verification
   must still connect the original bytes, parser and publication evidence.
3. Select one whole timely version per source season. Archive publication
   can qualify for replay. Live mode requires actual local receipt and a
   timely freeze. A completed event must precede the cutoff strictly. A
   version may arrive exactly at the deadline. A newer incomplete version
   blocks selection instead of mixing rows from different revisions.
4. Freeze the request and selections in one SQLite transaction. Reread by
   the stored references on retry. A changed schedule or conflicting bytes
   under the same key fail. Corrections receive a new key. The application
   connection rejects updates, deletes and replacements.

The tests include a week spanning two source seasons. We reopened the file,
inserted a late correction and a newly discovered earlier publication, then
read the same original values. A later week could use a new complete version.
Missing seasons rolled back the entire write. These tests check storage
behavior, with no estimate of forecasting performance. A real capture job,
independent evidence verification for a complete window, access controls,
training-label timing and cloud publication remain future work.

### Replay completion rule

**A08 · Owner selected Option B on 2026-12-22 UTC after `c4f3180`.**
For historical replay only, allow a documented upper bound on game
completion. The exact-time route remains valid. A07 above describes the
earlier audit and remains in the ledger.

1. Verify the raw bytes and match the exact repository revision to its
   [public push receipt](../config/push_evidence.csv). Check the game ID,
   FINAL status and one non-deleted END_GAME marker last in sequence.
2. Require scheduled kickoff < public push < weekly cutoff. Equality at
   the cutoff cannot establish that the game ended strictly earlier.
   A commit time alone cannot demonstrate publication.
3. Require this evidence for every game when bounding an archived version.
   A confirmed sample cannot certify a whole season. The normalized payload
   must still match its declared games, checksum and schema. The selector
   relies on upstream checks of the public receipt and raw contents.
4. Store the publication bound in `completed_by` with per-game evidence.
   Leave `last_event_at` null. Retain existing exact timestamps during the
   SQLite upgrade. Never infer precise rest, assume the result feed was
   available, or substitute an archive for a timely live receipt.

| Pilot | Final state public by (UTC) | Time until deadline | Other prior games unchecked |
| --- | --- | ---: | ---: |
| 2022 W2 | 2022-09-14 02:11:42 | 22h 03m 18s | 287 |
| 2023 W13 | 2023-11-28 04:24:15 | 44h 50m 45s | 450 |
| 2023 W16 | 2023-12-19 04:36:15 | 44h 38m 45s | 494 |

`make validation-audit` rechecked the pinned files against the stored
public event receipts. All three inspected games passed this specific
test. All three windows remain blocked on incomplete checks. The ledger
retains the three original A07 records alongside the three new A08
assessments. No game was promoted to a forecast batch.

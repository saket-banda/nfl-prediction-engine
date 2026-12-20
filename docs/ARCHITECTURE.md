# Proposed architecture

This is a design for review. No cloud resources, pipelines, model runs, or
prediction records have been created. Training requires explicit approval of
both the research methodology and the data pipeline.

## How a forecast would travel through the system

| Stage | Responsibility | Output |
| --- | --- | --- |
| GitHub and local Python | Version the code, configuration, tests and research decisions. Keep reusable transformations in `src/nfl_prediction_engine/`. | A tested commit and a reproducible environment definition |
| Databricks and SQL | Jobs in `databricks/` ingest versioned source records. SQL in `sql/` standardizes identifiers, checks quality and assembles historical snapshots. | One feature row per game and forecast cutoff, with source lineage |
| Python and MLflow | After approval, fit transformations and models on past training data only. Track the code revision, environment, configuration, snapshot, split boundaries, seed, artifacts and measured scores for each run. | A traceable model version and its evaluation record |
| Python scoring job | Apply a frozen model and its fitted transformations to the eligible snapshot. Record each forecast before its game and apply a versioned hypothetical selection rule. | Timestamped predictions and selection decisions in Supabase |
| Settlement job and Streamlit | When verified results arrive, append outcomes and evaluate prior decisions. The dashboard in `dashboard/` reads restricted views. | Reproducible histories of forecasts, decisions and results |

Databricks keeps repeatable batch processing separate from the small, frequent
reads served by Supabase. A single warehouse would simplify synchronization.
Using two stores adds a reconciliation step, so each publish should compare
record IDs and counts against the source run. Keep raw data in the warehouse.
Keep notebooks thin so the same Python logic can be tested locally.

## What was knowable at the cutoff?

Use UTC throughout. Each source version needs a stable key, event time,
evidence of when it became available, ingestion time, and a snapshot ID.
Preserve the original payload or a durable reference and checksum. Append
corrections as new versions.

- Store the schedule version and cutoff used for each forecast. All games
  in a weekly forecast share one cutoff, even if a game later moves.
  Select the latest eligible version of each input available by that cutoff.
  For live runs, it must also have arrived by then. Historical replays require
  documented availability evidence and must remain distinguishable from live runs.
- A Monday statistic corrected on Thursday keeps its original value in a
  Wednesday replay. If only the corrected value survives, exclude that input
  from the replay until its history can be established.
- Compute rolling team statistics from earlier completed games with available
  results. Store target outcomes separately. Join them for training only when
  known by the training boundary, and for evaluation only after forecasts are frozen.
- Check source schemas, required fields, team and game IDs, join cardinality,
  uniqueness per game and cutoff, and timestamp ordering. Quarantine ambiguous
  records. Block publication on failed checks and record the reason. Test that
  adding a later correction leaves earlier feature rows unchanged.

## Supabase history and access

These are candidate record types. The target, cutoff, selection rule and
settlement conventions still need review.

| Record | Fields needed to reconstruct a decision |
| --- | --- |
| Prediction | ID, game, target, live or replay mode, cutoff, scheduled kickoff, generation time, snapshot ID, MLflow run and model version, predicted value |
| Hypothetical selection | ID, prediction ID, decision time, rule version, inputs as observed and their timestamps, choice or explicit pass |
| Outcome | ID, game, source revision, observed time, verified result |
| Settlement | Selection ID, outcome ID, scoring rule version, settlement time, computed result |

Record the database insertion time separately from each event time. Reject late
live forecasts and decisions. Replays retain their actual generation times.
Use foreign keys and stable unique keys per logical write so a retry cannot
duplicate a decision. Flag conflicting retries. Corrections append a revision
linked to its predecessor and trigger a new settlement without changing the
original decision.

Allow jobs to insert only the records they own. Deny updates and deletes to
application roles. Give Streamlit read-only views that separate live forecasts
from replays and expose pending results explicitly. Keep credentials in local
or managed secret storage, outside Git, browser code, and experiment logs.

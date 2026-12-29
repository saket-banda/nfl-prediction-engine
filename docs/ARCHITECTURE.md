# System architecture

The [Phase 9 reproducibility draft](REPRODUCIBILITY_REPORT.md) connects
the source locks, run ledgers and publication checks to the recorded results.

**Phase 2 runs locally.** The package verifies a pinned schedule and 14
development play files, then writes aggregate quality and weekly timing
reports with Polars. An optional Python script calls base R to read dated
RDS files for version comparisons. The [history check](HISTORICAL_COVERAGE.md)
reads Git trees without retrieving raw game files. The [Phase 2C pilot](SOURCE_VERIFICATION.md)
separately verified six public pushes and examined three raw games.
Neither check establishes complete season coverage. GitHub Actions runs
offline checks using synthetic fixtures. Raw data stays in the ignored local
cache. The existing Supabase project hosts the private market schema.
The [local SQLite pipeline](PIPELINE.md) stores the revised development
snapshot in an input file and a separate result file. Both share the same
snapshot ID. Forecast validation has a separate storage boundary.
Training requires explicit approval of both the
[research methodology and data pipeline](../PROJECT_PLAN.md).

The [Phase 2E checks](WEEKLY_BOUNDARIES.md) read revised fixture and result
IDs to rehearse splits. A separate check verifies the historical score
file and matching raw completion evidence in memory. Only counts and
source references leave the check. No training set is written.

Phase 2F adds [temporary SQLite views](../sql/local/timing.sql) on the
read-only development files. Always scope queries by policy, forecast
season and week. Link a training game's history to that game's own
forecast week. The later fit decides when that result can enter training.
The views leave the original A06 snapshot and replay ledger unchanged.

The [expanded audit](PIPELINE_REVIEW.md) verifies each selected Git object
and writes diagnostic CSVs locally. Only aggregate blocked assessments
enter the evidence ledger. No comparison data enters a forecast batch.

The [Phase 2H review](PIPELINE_REVIEW.md#phase-2h-pipeline-review)
checks the selected outer calendar and its recent-period breakdown
against the Option C timing views.
The fold and timing exports use the same revised snapshot ID and
compare game IDs via hashes. Result keys establish join coverage.
Replay qualification requires separate publication evidence.

Phase 3A builds [P01 candidate inputs](P01_CANDIDATES.md) locally over the
verified A06 snapshot. It groups eligible plays by game, role, family and
down, selects the eight most recent eligible games per franchise, and uses
the separate result file for prior margins. Fitting joins use the later
week for result eligibility and the source game's own deadline for the
keyed feature row. Only coverage counts and errors leave the audit.

The Phase 3 redundancy check reuses the chronological P01 feature builder.
It compares unscaled inputs in the paired development windows and writes
only aggregate correlations and distinct-value counts to the local
artifact directory. The diagnostic has no target-label join or role in
feature selection.

Phase 4A reuses the Option C views and own-week feature keys. The
selection code freezes one set of choices per outer season and policy.
Each weekly fit builds its scaling and interaction products from the
eligible training rows, then produces predictions on the common slate.
Phase 4B verifies that flow using the actual L2 logistic learner and
local SQLite run records on synthetic fixtures.

### P01 run records

`P01Run` takes a dedicated SQLite connection, a run ID and full Git
revision, and a candidate snapshot with own-week features. Keep the
database under ignored `artifacts/`. It stores the snapshot identity,
runtime, dependency versions, grid and solver settings. The A06 snapshot
identity resolves to the pinned source manifest.

| Record | Scope and contents |
| --- | --- |
| Fold | Policy, season and week. Contains the common cutoff and targets, eligible fitting game IDs with their own feature cutoffs, and target subgroup fallbacks. |
| Inner predictions | Policy, outer selection season, candidate and C. Stores all three inner seasons' predictions before joining evaluation scores for that trial. |
| Annual selection | Policy and outer season. Stores the opener cutoff, chosen arm settings and every tested trial's pooled and seasonal losses. |
| Outer predictions | Policy, outer season and week. Stores all four arms and the training-rate reference in one transaction. Arm predictions carry game ID and cutoff. |
| Failures | Timestamped attempts with the failing operation, scope and error. |

After reopening the database, weekly forecasting reads the recorded
annual selection. An identical retry keeps the first timestamp. A
different payload for an existing key fails, and the two policies must
agree on the targets and cutoff for any week recorded by both. Inner
evaluation labels stay in the source result store. See the
[local schema](../sql/local/p01_runs.sql).

The development runner loads verified A06 and reads outer predictions
back from the ledger. It checks each arm and policy against the audited
target keys and cutoffs, stores the verification manifest, then reads
evaluation labels. The local MLflow database records one run per policy
and arm, with the paired result summaries, annual choices and provenance
as artifacts. The fold and prediction ledger stays next to the tracking
database under the same ignored run directory.

## How data would move through the system

Keep reusable Python in `src/nfl_prediction_engine/`. Test locally with small,
synthetic cases. Use thin Databricks tasks to call that package and run
versioned SQL or PySpark against Delta Lake. Verify that local and distributed
transformations agree on the same examples before scaling up.

| Proposed Delta layer | What it preserves | Check before proceeding |
| --- | --- | --- |
| Bronze | Source versions from [nflverse and other reviewed feeds](DATA_SOURCES.md), with retrieval metadata | Confirm identity, checksum and availability evidence. |
| Silver | Standardized games, teams and plays, retaining revisions and separate outcomes | Validate identifiers, timestamps, duplicates, missingness and join counts. |
| Gold | Pregame features keyed by game and UTC cutoff within a versioned snapshot | Require one row per key and trace each input to a version available in time. |

After approval, fit learned transformations and models inside training folds.
Link each MLflow run to the code revision, environment, configuration, snapshot,
fold boundaries, seeds, model artifacts and measured scores. Use the same
eligible game snapshots for competing approaches.

For future scheduled forecasts, freeze the eligible snapshot after quality
checks, score with the recorded model and publish forecasts to Supabase.
Run paper selections separately and settle them only after verified results
arrive. A second store keeps dashboard reads independent of batch processing,
but requires reconciliation. Compare published IDs and counts with the source
run before showing a completed batch. Keep raw data in Delta Lake.

## What was knowable at the cutoff?

The [Phase 2B table design](DATA_CONTRACTS.md) specifies snapshot keys,
cleaning precedence and how live capture differs from documented replay.
The [Phase 2D implementation](PIPELINE.md) uses a separate SQLite ledger.
A transaction saves the weekly schedule request and selected play versions
across seasons. The pilot writes only to the blocked evidence table.
A successful freeze has been demonstrated with synthetic data only.

### Proposed ingestion and storage

1. Capture the schedule revision used to set the deadline, plus each
   source version, hash, publication evidence and UTC receipt in an
   append-only manifest. For raw game files, pin the repository revision
   and record each game path and object ID under that revision.
2. Check required game coverage and play keys before accepting a version.
   Store the parser revision and exclusion reason with each cleaned row.
   Keep scores isolated. The [replay rule](PIPELINE.md#replay-completion-rule)
   allows a verified public final state to establish completion by a bound.
   Store the original file digest, public event and time for each game.
   `completed_by` gates eligibility and `last_event_at` remains null for
   bounded records. Live capture still requires exact event evidence.
3. For a replay, join on feed, season, version and game. Use the same
   eligible games for all arms. Keep late comparison data outside feature
   joins. Under Option B, keep retrospective snapshots and
   results under a distinct mode that cannot substitute for replay or live
   data. Block missing inputs and record the reason.
4. Rebuild a frozen batch after adding a later correction. Check that its
   source IDs and values remain identical. Repeating a capture of the same
   bytes must preserve the original receipt. Conflicting bytes under an
   immutable ID must fail. Test these properties in local storage before
   implementing Delta tables or publishing anything to Supabase.

The local tests cover the storage and retry behavior above. The broader
capture, parser and evidence checks remain proposed for full production
feeds. SQLite assumes a trusted local user. Production roles, permissions
and a tested capture clock remain necessary.

### Time rules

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

These are candidate PostgreSQL records. The target, cutoff, selection rule
and settlement conventions still need review.

| Record | Fields needed to reconstruct a decision |
| --- | --- |
| Team and game | Stable team IDs, game ID, season, week, opponents and schedule revision |
| Prediction | ID, game, target, live or replay mode, cutoff, scheduled kickoff, generation time, snapshot ID, MLflow run and model version, predicted value |
| Market snapshot | ID, game, source, market, side, line if applicable, price, observation and availability times |
| Hypothetical selection | ID, prediction ID, market snapshot ID if available, decision time, rule version, rank, choice or explicit pass |
| Outcome | ID, game, source revision, observed time, verified result |
| Settlement | Selection ID, outcome ID, scoring rule version, settlement time, computed result |

Record the database insertion time separately from each event time. Reject late
live forecasts and decisions. Replays retain their actual generation times.
Use foreign keys and stable unique keys per logical write so a retry cannot
duplicate a decision. Flag conflicting retries. Corrections append a revision
linked to its predecessor and trigger a new settlement without changing the
original decision.

Each paper selection needs a quote available by the decision cutoff. A later
price cannot replace that quote. Rank up to three qualifying selections per
week. Allow none when evidence is insufficient. Evaluate selections separately
from forecast accuracy and calibration. No real wagers are placed.

Allow jobs to insert only the records they own. Deny updates and deletes to
application roles. Give the Streamlit and Plotly dashboard read-only views
that separate live forecasts from replays and expose pending results explicitly.
Keep credentials in local or managed secret storage, outside Git, browser
code and experiment logs.

### Model B local slate workflow

The baseline uses the same chronological A06 feature and result joins and
annual B penalty selection as P01. Each week exports a JSON model with
feature order, training-only scaler, coefficients, intercept, code and
snapshot identifiers, selection evidence, and eligible training-key hash.
The scorer reloads the artifact and requires an exact match to its pinned
weekly slate and cutoff. JSON avoids loading executable model state.

The forecast record contains game IDs, teams, scheduled kickoffs,
home-win probabilities and picks, with one model version, historical
cutoff and actual UTC generation time for the batch. Each complete record
is published atomically, and an exact retry preserves the original record.
Artifacts sit under ignored local storage. The entry point covers revised
A06 development slates. A separate verified input adapter and prospective
capture workflow are required before recording a live forecast.

### Restricted final evaluation

The final workflow uses separate A06 fit, restricted intake, forecast and
scoring stages. The fixed fit is sealed before restricted intake. The
forecast adapter reads one policy and slate's eligible history and verifies
the pinned target calendar independently of the fit. Scoring can read
evaluation labels after both seasons and policies have a complete sealed
forecast ledger. The [restricted pipeline plan](P01_RESTRICTED_PIPELINE.md)
defines the local stores, provenance, gates and retry rules.
The A06 freeze runner and synthetic control checks are local. Restricted
source intake, forecast orchestration and outcome scoring are later stages.

### Elo benchmark records

The retrospective runner rebuilds weekly Elo ratings using the approved
A06 timing history and the separate result store. It saves eligible
game IDs, season-opening tie-rate inputs, inner forecasts and annual
selections under ignored local storage. It persists matched outer
forecasts before the evaluation join. Frozen Model B and P01 reference
records are read-only comparators. MLflow links the paired summary to
the snapshot and execution revision.

### Recency-weighted team form records

The recency runner uses the B history builder and grouped A06 plays.
It changes only the weight assigned to each of the eight eligible games
when aggregating point margin, yards and play counts. It saves ordered
history hashes for both half-lives alongside the unweighted hash and
matches each fitting fold to the frozen B keys and own-week cutoffs.
Inner predictions, annual selections and paired outer forecasts are
separate local records. Elo and recency use the same frozen comparator
verification and paired score calculation.

### Opponent-adjusted team form records

The opponent-adjustment runner reuses B's focal histories and verifies
each secondary history at the prior matchup's own weekly cutoff.
Source game IDs, opponent franchise IDs, ordered history keys and
shrunken strengths are saved separately from the outer predictions.
The recency and opponent-adjustment runners share the chronological L2
fold verification, annual selection and paired scoring workflow.

### Dynamic scoring

The challenger derives expected team scores at each feature row's own
cutoff from time-weighted league scoring history. Weekly logistic fitting
uses the same audited join as B and selects rating decay and logistic
regularization using prior seasons only. The primary and lagged paired
runs store separate provenance and forecast evidence. The existing Model B
artifact and slate scorer remain the operational baseline.

### XGBoost development run

The [protocol](XGBOOST_PROTOCOL.md) reuses the verified read-only A06
snapshot, the chronological P01 fold manifests and the frozen
retrospective comparator records. Both matched feature sets use the
existing training-only preprocessing. The runner stores inner
forecasts, annual settings and sealed outer forecasts in a separate
ignored local run directory with local MLflow provenance. The run has
no connection to the live adapters, database writers or scheduled jobs.

The [schedule study](STRENGTH_OF_SCHEDULE.md) reuses the
read-only A06 and fold-verification paths. It records each rating
by policy and source-game cutoff, together with the ordered eligible
history keys. The later forecast row joins only its own eight eligible
games to those records. Both learners use the same fold-local
feature matrix per group, with results and MLflow tracking kept local.

The [situational proposal](SITUATIONAL_EFFICIENCY.md) would reuse the A06
feature and control checks. Matchup products would be derived from
training-standardized early-down contrasts. Parent forecasts would serve
as controls for both first-down and matchup increments.

### Market benchmark

A read-only Kalshi adapter records exact receipts and reviewed contract
identity, with minute bars for historical analysis and order books for
prospective use. Supabase stores immutable forecasts, game and contract
keys, snapshots, paper decisions and revisioned settlements in the
private `nfl_market` schema. The paired and paper-result views supply
the dashboard's read path. The Week 17 GitHub-hosted runner reconciles season-scoped score and
play receipts, runs the two frozen models, captures books and archives
the exact private payload before publishing with an expiring scoped role.
The local Streamlit dashboard uses a different TLS login and can read
the prospective dashboard views in the market schema. The official
views restrict the season range and model families. The dashboard
combines results at identical game and cutoff keys and keeps paper
decisions grouped by strategy and model version.
See the [prospective run record](PROSPECTIVE_SLATE.md) and
[dashboard guide](../dashboard/README.md).


### Dashboard release and recurring publication

Streamlit reads the dashboard views through the dedicated TLS
reader. Its A06 summary comes from the verified development report.
Team context groups earlier published finals by game and filters visible
result receipts strictly before the selected cutoff. It shows point margin
with sample sizes from the visible cohort. The model reads a larger
completion-verified history and its prognoses retain their own evidence.

The recurring candidate keeps the same paper-only model identities and
market tables. A reviewed plan digest binds one regular-season slate,
its fixture revision, cutoff and winner-strike identities. A separate
publisher archives the sealed batch, exact source receipts and quote or
settlement evidence before publishing the tables. Exact retries restore
the archive and conflicting retries stop. The [activation procedure](../ops/README.md)
keeps the default-branch schedule disabled through verified Week 17
closeout and documents early-season coverage and credential isolation.

### Preliminary publication

A separate local publisher verifies a digest-pinned fixture map, exact
season-scoped receipts and the two frozen model fingerprints. It checks
pregame status twice and appends both predictions, available Kalshi
quotes, timestamps and selected feature values. PostgreSQL also checks
the actual insertion time against kickoff. A second private table
records final score revisions for games in the preliminary ledger.
The read-only projection displays the latest revision and the change
from its predecessor. Official snapshots and paper decisions continue
to use their existing views and writer. See the
[preliminary operations guide](../ops/README.md#preliminary-refresh-on-the-mac).

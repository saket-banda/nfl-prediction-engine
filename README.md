# NFL prediction engine

Do more specific team statistics and opponent interactions improve predictions
on future NFL games? This project will compare those features against a common
baseline on the same games, with the same information cutoff.

## Version 1 results

The [research report](docs/VERSION_ONE_RESEARCH_REPORT.md) contains the
completed, single 2024–2025 holdout evaluation. On 544 games, fixed
Model B reduced primary log loss from 0.691538 to 0.632042 against the
frozen home-win reference. The paired 95% interval for the loss
difference was [−0.092243, −0.023271]. Dynamic scoring remains a
descriptive comparison. Phase 4 exploration is closed.

The [Week 17 results section](docs/VERSION_ONE_RESEARCH_REPORT.md#week-17-prospective-results--pending)
is pending the existing automated capture and settlement. January 9,
2027 remains the target for the final Version 1 release.
[Future Research](docs/FUTURE_RESEARCH.md) documents unimplemented topics.

## Development record

**P01 development run complete.** On pinned A06, HM increased mean
log loss by 0.002916 per game relative to B under the primary Option C
policy. Both policies used the same 1,839 development targets. See the
[experiment log](docs/EXPERIMENT_LOG.md) for the uncertainty intervals,
recent subset and local MLflow run IDs.

**Dynamic scoring challenger.** A bounded A06 test of recency-weighted,
opponent-adjusted offense and defense scoring ratings lowered log loss from
0.646564 to 0.640074 across the same 1,839 development games. The result
also passed the lag sensitivity screen. The 2022–2023 subset favored B
on log loss. Model B remains the current engine and the challenger moves
to prospective shadow comparison. Both reserved seasons are sealed.

**XGBoost development comparison complete.** Boosted trees picked more
winners in the pooled A06 comparison, but all four matched log-loss tests
missed the advancement rule. See the
[verified results](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result).

**Strength-of-schedule comparison complete.** Margin above expectation
gave logistic regression the largest log-loss improvement, 0.002423 in
primary and 0.002628 under the one-week lag, below the 0.005 advancement
threshold. See the [verified results](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result).
The [situational efficiency study](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result)
is complete. All twelve feature–learner comparisons missed the
advancement rule. The [reduced-cohort EPA and success-rate study](docs/EXPERIMENT_LOG.md#phase-4--verified-reduced-cohort-epa-and-success-rate-result)
tested five standalone additions on 1,496 matched games. None advanced.
XGBoost with series conversion led the comparisons but fell below the
practical gain threshold under both timing policies. The [quarterback performance comparison](docs/EXPERIMENT_LOG.md#phase-4--verified-quarterback-performance-result)
also completed on the matched reduced cohort. None of its four tests
advanced. The [Version 1 closeout roadmap](PROJECT_PLAN.md#version-1-completion-targets)
targets January 9, 2027. The project concludes after Version 1.
The [final combined-feature evaluation](docs/EXPERIMENT_LOG.md#phase-4--verified-final-combined-feature-result)
closed Phase 4 exploration. None of 18 contrasts advanced. Logistic
Model B is nominated for the [final holdout protocol](docs/VERSION_ONE_FINAL_EVALUATION.md),
which was approved, frozen and evaluated once. The
[availability audit](docs/PLAYER_AVAILABILITY.md) and
[Future Research](docs/FUTURE_RESEARCH.md) document open questions and
data requirements.

The [market benchmark](docs/MARKET_BENCHMARK.md) has an official Kalshi data
reader, a verified hosted Supabase schema and matched evaluation code.
The first prospective Week 17 run is armed on free GitHub-hosted runners
for December 30 at 8:15 p.m. Eastern, subject to verified Week 16 history
and a timely market capture. The existing Supabase project receives the
batch even when the Mac is asleep.
The [local read-only dashboard](dashboard/README.md) shows expandable NFL
matchup cards for both models and separates preliminary from official
forecasts. On December 27 both models and current Kalshi quotes were
published for the ten Week 16 games still scheduled, and for the
16 Week 17 matchups. The preliminary refresh runs on the existing Mac
and stays outside paper results and weekly evaluation. The dashboard
also includes earlier published team form and a separate A06 summary.
The [recurring workflow candidate](ops/README.md) is staged for use after a
verified Week 17 closeout, with separate credentials and a reviewed slate plan.
See the [prospective run record](docs/PROSPECTIVE_SLATE.md).

At the original Phase 4 closeout, the owner selected Model B for final
evaluation preparation. The [B-only final evaluation protocol](docs/P01_FINAL_EVALUATION.md)
and [restricted pipeline plan](docs/P01_RESTRICTED_PIPELINE.md) were approved
at `a5befb8`, along with 2024–2025 access for this evaluation. The approved
sequence uses fixed A06 fits, updated eligible team form and a fixed
home-win-rate reference. Both A06 fits are frozen and independently
verified. Intake is paused and the 2024–2025 seasons remain unopened. See the
[pre-intake record](docs/EXPERIMENT_LOG.md#phase-6--verified-a06-final-fit-freeze).

The [first audit](docs/NFLVERSE_AUDIT.md)
reconciled 2010–2023 game IDs. The [coverage review](docs/HISTORICAL_COVERAGE.md)
found raw game filenames for all 54 weekly deadlines in 2021–2023. The
[source pilot](docs/SOURCE_VERIFICATION.md) verified public pushes for three
development weeks and matched 353 eligible plays in three prior games.
No full season has been verified for replay. The 2024 and 2025 seasons remain reserved.
The owner approved the local revised-data pipeline at `0e7c20b` and the
[P01 development protocol](docs/RESEARCH_DESIGN.md) at `f3da676`.
The [P01 candidate register](docs/P01_CANDIDATES.md) records A06 feature
coverage, chronological joins, candidate redundancy and the baseline
rationale. Run `make p01-audit` and `make p01-redundancy` on the pinned cache
to reproduce the local diagnostics. The [handoff](PROJECT_PLAN.md#current-handoff)
records the current checkpoint.
Run `make test` to verify annual P01 selection, weekly L2 logistic fits
and the durable SQLite run records on synthetic fixtures.
The [Phase 2H review](docs/PIPELINE_REVIEW.md#phase-2h-pipeline-review)
verifies the chosen 2017–2023 retrospective development calendar under
Option C, with a 2022–2023 breakdown. It records the revised pipeline's
scope and the replay gaps carried forward.

## Start locally

Use Git, Make and Python 3.14.6 for the reference environment. The package uses
Python 3.11+ standard library features. From the repository root on macOS or
Linux, check `python3.14 --version` against [.python-version](.python-version).
If you have multiple installations, use the full path to the matching
interpreter in the first command. Skip that command when the correct
environment already exists.

```sh
python3.14 -m venv .venv
make install
git config --local core.hooksPath .githooks
make doctor
make check
```

Review the hooks before enabling them in a new clone. If you have custom hooks,
skip the Git configuration command and integrate the two checks into those hooks.
`make doctor` verifies the exact reference Python, the editable package and
the standard hook paths. Verify custom hooks separately.

`make install` installs the editable package, the pinned Polars audit reader,
the scikit-learn P01 learner and development tools.
The [constraints](requirements/dev-constraints.txt) pin indirect dependencies
for the reference environment. The package uses the standard library for
configuration. Audits and local ingestion require Polars.

`make check` audits Git history, checks dependencies, runs Ruff, validates
[the draft](config/project.toml) and runs pytest. After installation, these
checks run offline. The push tests use disposable local repositories. No NFL
data, credentials or cloud services are required. GitHub Actions uses the same
command on pushes and pull requests.

```sh
.venv/bin/python -m nfl_prediction_engine   # Describe and validate the draft
make test                                 # Run the test suite
make privacy                              # Audit the index and local refs
```

## Reproduce the source audit

```sh
make audit-fetch   # curl downloads missing development files, about 301 MB
make audit         # Offline reconciliation and archive timing reports
make play-review   # Offline event classification and exceptions
```

The fetcher checks the draft boundary and verifies file sizes and hashes.
The schedule is pinned to a revision before the reserved seasons. Only
2010–2023 play files are allowed. Keep the verified copies under `data/audit/`.
Find per-season checks in `artifacts/nflverse_audit.csv` and weekly timing
evidence in `artifacts/nflverse_windows.csv`. Read the
[interpretation and limitations](docs/NFLVERSE_AUDIT.md) before using the data.
The [optional version comparison](docs/NFLVERSE_AUDIT.md#evidence-and-reproduction)
uses base R to read historical RDS files and writes `artifacts/nflverse_candidates.csv`.

Read the [draft cleaning rules and versioned pipeline](docs/DATA_CONTRACTS.md).
The play review writes per-season counts to `artifacts/nflverse_play_review.csv`
and a limited exception list to `artifacts/nflverse_play_exceptions.csv`.
Successful forecast input freezes have only been exercised with synthetic data.

For [history and reporting delays](docs/HISTORICAL_COVERAGE.md), use
`make history-fetch` after `make audit-fetch`. This checks 29 processed
archives (about 242 MB), raw repository filenames and older commit histories.
It requires base R and Git with partial fetch support. Repeat offline with
`make history`. Find the reports in `artifacts/archive_checks.csv` and
`artifacts/history_windows.csv`.

For the three-week pilot run `make slate-fetch` after `make audit-fetch`,
then `make slate-review` offline. The [optional public push rescan](docs/SOURCE_VERIFICATION.md#reproduce-the-publication-and-fixture-checks)
uses `make verify-pushes` and retrieves about 467 MB of temporary logs.

To reproduce the raw play comparison, run `make pilot-fetch` after
`make audit-fetch`, then `make pilot` offline. This requires Git and
base R. See `artifacts/raw_pilot.csv` for the differences and timestamps.
Two comparison files arrived after their deadlines. Keep all three
comparisons outside the forecast inputs.

## Build the retrospective dataset

After verifying the development cache with `make audit`, run these offline.

```sh
make ingest           # Build once or verify the existing version
make verify-ingest    # Require that version and regenerate the two reports
```

[Option B](docs/PIPELINE.md) separates the revised 2010–2023 methods study
from deployment validation. The local SQLite files isolate game results from
fixtures and plays. A weekly view includes earlier games only. Revisions can
still contain information published later. Keep the files out of replay and
live runs.

## Check forecast evidence

After the three-game pilot setup, run `make validation-audit` offline. Inspect
`artifacts/validation_coverage.csv` for each blocked week. The [validation ledger](docs/PIPELINE.md#forecast-validation)
records blocked evidence separately. Under the [replay rule](docs/PIPELINE.md#replay-completion-rule)
all three sampled games have a verified upper bound on completion. Their
exact end times remain unknown. All three windows still need additional
prior-game checks. No historical forecast batch has been frozen. Run `make check` to exercise
successful freezes and late corrections using synthetic data.

## Rehearse chronological splits

Run `make fold-audit` after `make ingest`. The [weekly audit](docs/WEEKLY_BOUNDARIES.md)
compares the SQL history with a Python expanding window and checks the
two draft development calendars without reading score columns. Inspect
`artifacts/weekly_boundaries.csv` and `artifacts/draft_folds.csv`. The
separate `make validation-audit` command also writes
`artifacts/replay_result_coverage.csv`. The audit preserves both original
calendar examples. Use 2017–2023 for the primary comparison and summarize
the same predictions for 2022–2023 as a recent-period breakdown.

After `make ingest`, run `make timing-audit` to enforce [Option C](docs/WEEKLY_BOUNDARIES.md#option-c).
The two policies share every target and weekly deadline. The sensitivity
analysis withholds the preceding in-season week from play history and
candidate fitting results. See `artifacts/retrospective_timing.csv` for
counts and membership hashes. No model is trained.

## Rehearse P01 fitting and run records

```sh
.venv/bin/python -m pytest -q tests/test_p01_logistic.py tests/test_p01_selection.py
```

The tests use in-memory fixtures and disposable SQLite run files. They
exercise the same `P01Run.select` and `P01Run.forecast` methods that commit
records for a caller-supplied snapshot, run ID and full Git revision.
Keep local run databases under ignored `artifacts/`. The
[record layout](docs/ARCHITECTURE.md#p01-run-records) explains how to
trace a prediction to its fold and annual choice.

To run the approved development comparison from a committed revision,
install the optional MLflow dependency and choose a new local run ID.

```sh
.venv/bin/python -m pip install -c requirements/dev-constraints.txt -e '.[tracking]'
.venv/bin/python -m nfl_prediction_engine.p01_development p01-a06-example
```

The command verifies pinned A06 and writes its SQLite prediction ledger,
MLflow database and aggregate reports under `artifacts/p01/<run-id>/`.
It checks all persisted outer predictions against the pinned calendar
before joining evaluation scores. Each attempt uses a new directory so
failed attempts and their MLflow run IDs remain available.

## Fit and score a Model B development slate

From a clean committed checkout with the verified A06 cache, run the
two commands separately to save a weekly fit and reload it for scoring.

```sh
.venv/bin/python -m nfl_prediction_engine.baseline fit b-example 2023 18
.venv/bin/python -m nfl_prediction_engine.baseline score b-example 2023 18
```

Read `model.json` and `predictions.json` under
`artifacts/baseline/b-example/2023-W18/`. Each prediction includes the
designated home-win probability and a team pick. The forecast records
its model version, slate cutoff and actual UTC generation time. Exact
score retries preserve the original file. The model artifact is bound to
its A06 development week and the output is labeled revised retrospective.

With the optional MLflow dependency installed, run the chronological
rehearsal under a new run ID.

```sh
.venv/bin/python -m nfl_prediction_engine.baseline rehearse b-a06-rehearsal
```

The rehearsal saves 122 weekly fits and slates before joining evaluation
labels. Its results include accuracy on decided games, log loss, Brier
score and calibration. Exact 0.5 picks go to the designated home team.
Ties are counted separately and remain non-home-wins for probability scores.
The verified run recorded 62.34% winner accuracy across 1,832 decided
games, log loss 0.646564 and Brier score 0.227360 across all 1,839 targets.
See the [run record](docs/EXPERIMENT_LOG.md#model-b--verified-development-engine-rehearsal).

## Run the approved Elo benchmark

From a clean committed checkout, use the pinned A06 cache, the two frozen
comparator runs named in the [protocol](docs/ELO_BENCHMARK.md), and the
optional MLflow dependency.

```sh
.venv/bin/python -m nfl_prediction_engine.elo_benchmark elo-a06-new-run
```

Use a new run ID only for an approved comparison or to recover a failed
attempt under the same protocol. The local run folder under
`artifacts/elo/` holds the ratings input keys, annual selections,
persisted forecasts and paired summary. The runner covers revised
development slates through 2023. The completed `elo-a06-02` comparison
missed its advancement rule, so B remains the engine candidate.
[Benchmark results](docs/EXPERIMENT_LOG.md#elo-benchmark--verified-a06-result)

## Run the approved recency-weighted comparison

From a clean committed checkout with verified A06, the frozen B and P01
run records, and the optional MLflow dependency, use the registered runner.

```sh
.venv/bin/python -m nfl_prediction_engine.recency recency-a06-01
```

The [protocol](docs/RECENCY_WEIGHTED_FORM.md) allows one complete outer
comparison. The ignored run folder under `artifacts/recency/` preserves
ordered history and fitting hashes, inner forecasts, selected settings,
outer forecasts, and the paired result. The completed `recency-a06-01`
comparison missed both advancement criteria.
[Benchmark results](docs/EXPERIMENT_LOG.md#recency-weighted-team-form--verified-a06-result)

## Run the approved opponent-adjusted comparison

From a clean committed checkout with verified A06, the frozen B and P01
records, and optional MLflow, run the registered comparison.

```sh
.venv/bin/python -m nfl_prediction_engine.opponent_adjusted opponent-a06-01
```

The [protocol](docs/OPPONENT_ADJUSTED_STRENGTH.md) allows one complete outer
run. The local run folder under `artifacts/opponent_adjusted/` records
the source cutoffs and ordered opponent histories alongside the fitting
keys, annual selections and paired results. The completed
`opponent-a06-01` comparison missed both advancement criteria.
[Benchmark results](docs/EXPERIMENT_LOG.md#opponent-adjusted-team-strength--verified-a06-result)

## Run the registered XGBoost comparison

The owner approved the [A06 protocol](docs/XGBOOST_PROTOCOL.md) at
`8621666`. Use a clean committed checkout, the pinned A06 cache, and the
named frozen B, P01 and dynamic scoring development runs. Set up a separate
local environment using the project's reference Python.

```sh
python3.14 -m venv artifacts/xgboost-env/venv
artifacts/xgboost-env/venv/bin/python -m pip install -c requirements/dev-constraints.txt -e '.[dev,audit,model,tracking,boost]'
artifacts/xgboost-env/venv/bin/python -m pytest -q tests/test_xgboost_comparison.py
```

The run command is
`artifacts/xgboost-env/venv/bin/python -m nfl_prediction_engine.xgboost_comparison RUN_ID`.
Use a fresh run ID for an approved execution or a retry before the registered
outer result exists. The local run directory under `artifacts/xgboost/`
keeps fold and feature hashes, trial predictions, annual settings, the
sealed outer forecasts, the result and reliability plots. The
[experiment log](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result)
records the approval and run history.

## Review the registered strength-of-schedule comparison

The owner approved the [schedule protocol](docs/STRENGTH_OF_SCHEDULE.md)
at `e4cc3cd`. The experiment reused the local XGBoost environment and
the completed P01, B and XGBoost control records. From a clean checkout,
the registered runner is
`artifacts/xgboost-env/venv/bin/python -m nfl_prediction_engine.schedule_comparison RUN_ID`.
The runner checks for an existing outer result before opening A06.
The completed run's `results.json` and two calibration plots are under
ignored `artifacts/strength_of_schedule/schedule-a06-01/`. The
[experiment log](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result)
records the decision and the provenance for inspecting that run.

## Review the registered situational comparison

The [situational protocol](docs/SITUATIONAL_EFFICIENCY.md) was approved at
`80a812f`. It reused the local XGBoost environment, frozen controls and
verified schedule focal-history records. The registered command is
`artifacts/xgboost-env/venv/bin/python -m nfl_prediction_engine.situational_comparison RUN_ID`
from a clean checkout. The runner checks for an existing outer result
before opening A06. The [experiment log](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result)
describes the completed run under ignored
`artifacts/situational_efficiency/situational-a06-02/`.

## Reproduce the expanded coverage check

After the three-game pilot setup, run `make coverage-fetch` to retrieve the
45 preselected raw games and `make coverage-audit` to repeat the local audit.
The [pipeline review](docs/PIPELINE_REVIEW.md) records 19 complete matches,
five play-key disagreements and 21 games that stopped earlier. All three
forecast windows remain blocked.

For Phase 2G, run `make parser-fetch` once after the coverage setup and
`make parser-review` offline. The [revised parser](docs/PIPELINE_REVIEW.md#phase-2g-parser-review)
matched 24 of 29 new games. Keep the diagnostic CSV local.

## Review the study

The [Phase 9 reproducibility draft](docs/REPRODUCIBILITY_REPORT.md) traces
verified results to their pinned data, execution revisions and local
records. It includes rerun commands and the pending Week 17 evidence.

1. [Project plan](PROJECT_PLAN.md) opens with the current handoff and [phase deliverables](PROJECT_PLAN.md#roadmap).
2. [Research design](docs/RESEARCH_DESIGN.md) proposes a weekly home-win
   forecast, four feature sets and an out-of-sample comparison.
3. [Source review](docs/DATA_SOURCES.md) explains how to check which data
   versions were available before each deadline.
4. [Architecture](docs/ARCHITECTURE.md) traces a forecast from source versions
   to a timestamped prediction, hypothetical selection and settlement.
5. [Experiment log](docs/EXPERIMENT_LOG.md) preserves the plan for each
   comparison, execution details, evidence and failures.

## Repository map

| Location | Responsibility |
| --- | --- |
| [src/nfl_prediction_engine](src/nfl_prediction_engine/) | Python configuration, audits, reconciliation and local snapshots |
| [config](config/) and [pyproject.toml](pyproject.toml) | Draft study choices, Python packaging and development tool pins |
| [tests](tests/) | Offline tests of source boundaries, schemas, joins, time windows, configuration and Git safeguards |
| [sql](sql/) and [supabase](supabase/) | Local SQLite schemas and hosted market database SQL |
| [databricks](databricks/) | Reserved for future job integration |
| [dashboard](dashboard/) | Read-only Streamlit application and release instructions |
| [ops](ops/) | Post-pilot recurring publication workflow and activation procedure |
| [scripts](scripts/) and [.githooks](.githooks/) | Environment diagnostics and local Git safeguards |
| [docs](docs/) | Study proposals, sources, architecture and experiment history |
| [AGENTS.md](AGENTS.md) | Working agreements and milestone checklist |

Keep credentials out of code and logs. [.env.example](.env.example) reserves
names for later integrations. Tests require blank placeholders. The dashboard connects through a scoped server-side PostgreSQL service.
Keep database credentials in ignored local files or a managed secret store.
Scheduled publisher credentials stay separate from the dashboard reader.
Keep datasets in ignored `data/` and generated output in `artifacts/` locally.

## Private study material

`private_notes/` stays local. The hooks reject that path, the three reserved
note filenames and byte-for-byte copies of existing notes in the index or
proposed history. Hooks can be bypassed. They cannot detect edited excerpts
or a renamed copy once the local original is gone.
Review staged changes before each commit and keep these files out of artifacts,
cloud sync and experiment tracking.

# NFL prediction engine

Do more specific team statistics and opponent interactions improve predictions
on future NFL games? This project will compare those features against a common
baseline on the same games, with the same information cutoff.

**Phase 1 · Research design under review.** Both methodology and data pipeline
approval are pending. The candidate season window depends on a historical
availability audit. No NFL data has been ingested, no model has been trained
and no predictive results are available.

## Start locally

Use Git, Make and Python 3.14.6 for the reference environment. The package uses
Python 3.11+ standard library features. From the repository root on macOS or
Linux, run the following commands. Skip the first command if the environment
already exists with the intended Python version.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
git config --local core.hooksPath .githooks
make check
```

Review the hooks before enabling them in a new clone. If you have custom hooks,
integrate the two checks into those hooks instead of replacing your setup.

`make check` audits Git history, checks dependencies, runs Ruff, validates
[the draft](config/project.toml) and runs the tests. After installation, these
checks run offline. The push tests use disposable local repositories. No NFL
data, credentials or cloud services are required. GitHub Actions uses the same
command on pushes and pull requests.

```sh
.venv/bin/python -m nfl_prediction_engine   # Describe and validate the draft
make test                                 # Run the test suite
make privacy                              # Audit the index and local refs
```

## Review the study

1. [Project plan](PROJECT_PLAN.md) records milestones, decisions and approvals.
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
| [src/nfl_prediction_engine](src/nfl_prediction_engine/) | Python package and local configuration check |
| [config](config/) and [pyproject.toml](pyproject.toml) | Draft study choices, Python packaging and development tool pins |
| [tests](tests/) | Configuration checks and isolated Git hook tests |
| [databricks](databricks/) and [sql](sql/) | Planned jobs, data checks, warehouse SQL and Supabase migrations |
| [dashboard](dashboard/) | Planned read-only Streamlit application |
| [scripts](scripts/) and [.githooks](.githooks/) | Local Git safeguards |
| [AGENTS.md](AGENTS.md) | Working agreements and milestone checklist |

Keep credentials out of code and logs. [.env.example](.env.example) reserves
names for later integrations. Nothing reads it during setup. Keep datasets in
ignored `data/` and generated output in `artifacts/` locally.

## Private study material

`private_notes/` stays local. The hooks reject that path, the three reserved
note filenames and byte-for-byte copies of existing notes in the index or
proposed history. Hooks can be bypassed. They cannot detect edited excerpts
or a renamed copy once the local original is gone.
Review staged changes before each commit and keep these files out of artifacts,
cloud sync and experiment tracking.

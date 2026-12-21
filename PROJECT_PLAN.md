# NFL prediction engine · Project plan

**Phase 2C in progress · Public event and fixture pilot verified.** The
[2010–2023 audit](docs/NFLVERSE_AUDIT.md) reconciled schedules and plays.
The available archive evidence is insufficient for the proposed historical
forecast replay. No modeling, calibration or performance evaluation has run.

## Research objective

Estimate calibrated win probabilities, report predicted winners and study how
opposing teams' strengths interact. Compare conventional machine learning
against recursive feature discovery on the same games. A simpler model remains
a valid outcome. Predictive importance alone cannot establish causation.

## Approval record

| Decision | Status | Evidence required for review |
| --- | --- | --- |
| Research methodology | **Pending** | Target and tie policy, cutoff, features, selection budget, splits, metrics and practical decision rule |
| Data pipeline | **Pending** | Permitted uses, source versions, availability times, reproducible snapshots, quality checks and leakage tests |

Record explicit owner decisions here with the UTC date, revision and scope.
A passing test or configuration change grants no approval. Revisit affected
decisions after material changes. **No fitting, learned preprocessing,
outcome-driven feature discovery or tuning until both approvals are recorded.**

## Roadmap

| Phase | Work | Exit evidence |
| --- | --- | --- |
| 1 · Setup | Inspect existing work, configure local Python, tests, GitHub Actions, privacy and cloud templates | Verified install, automated checks, architecture and review documents |
| 2 · Historical data | Check terms and versions first. Collect approved sources, profile, clean and store reproducible snapshots | Source inventory, missingness and reconciliation reports, replay and leakage tests, pipeline review |
| 3 · Exploration | Examine eligible development data and compare broad predictors after approvals | Candidate register, availability evidence, redundancy analysis and baseline rationale |
| 4 · Feature discovery | Compare broad, component, combined and opponent-specific inputs. Investigate nonlinear relationships with XGBoost | Time-ordered ablations, recorded search budgets, stability across seasons and rejected candidates |
| 5 · Predictive modeling | Train conventional and hierarchical feature sets under comparable model families and tuning budgets | Reproducible MLflow runs, parameters, seeds, dependencies and out-of-fold predictions |
| 6 · Evaluation | Assess calibration, probability loss, classification, uncertainty and leakage. Lock the procedure before final replay | Paired comparisons, sensitivity checks, untouched evaluation and justified model choice |
| 7 · Publication | Add Supabase migrations, scheduled forecasts and separate hypothetical selection tracking | Access tests, timestamped immutable records, safe retries, reconciled settlements and prospective history |
| 8 · Dashboard | Build and deploy a read-only Streamlit and Plotly interface | Weekly forecasts, team rankings, matchup factors, trends and paper results traceable to stored records |
| 9 · Report and audit | Explain the question, sources, exploration, methods, findings, failures, limitations and next research | Final report, reproducibility audit, updated documentation and personal interview notes |

## Phase 2 · Historical data review

The [cleaning and version review](docs/DATA_CONTRACTS.md) accounts for the
13 overlapping flags, preserves historical team codes and excludes one
deleted pass. Synthetic tests exercise whole-version selection. The
[coverage audit](docs/HISTORICAL_COVERAGE.md) checked 29 processed versions,
71 raw file listings and older seasonal revision dates.

## Phase 2C · Verify the raw source before adoption

1. [Public push and schedule pilot](docs/SOURCE_VERIFICATION.md) completed
   for three development weeks. Keep the 24-hour deadline unchanged.
   Check wider reuse terms before adopting sources.
2. If appropriate, inspect a small development-only sample of raw games.
   Test completeness and the mapping to the proposed cleaning fields.
   Keep revised data separate from replay evidence.
3. Review whether to narrow the replay or use a separately labeled
   retrospective study plus prospective collection. Confirm before changing
   the forecast deadline or treating revised data as study inputs.
4. After review, test storage and joins against the draft versioned table
   design, including invariance under late corrections. Obtain both approvals
   before training.

Expand to team and player statistics, injuries, travel, forecast weather and
timestamped odds only where coverage and timing support the intended use.

**Protect 2024 and 2025 from exploration until the split is settled.** The
audit fetcher allows only 2010–2023 play files and a pre-holdout schedule.
Use pre-holdout revisions for any raw inspection. Keep game payloads local.
The two alternatives are recorded in the [research design](docs/RESEARCH_DESIGN.md).
Use coverage metadata for reserved periods without exposing their outcomes.
If exact source histories cannot be recovered, discuss a shorter common window,
a longer uniform lag or prospective capture before changing the study.

Keep work local until there is a concrete reason to use the existing Databricks
workspace. Confirm the runtime and costs before starting compute. Keep market
benchmarking separate from the winner model. Allow zero to three hypothetical
selections each week with no real wagering.

## Decision record

| Date (UTC) | Decision | Reason and trade-off |
| --- | --- | --- |
| 2026-12-20 | Reuse Python 3.14.6 locally and keep the core package dependency-free | Fast offline checks. Verify Databricks runtime compatibility separately. |
| 2026-12-20 | Separate portable Python from Databricks jobs, SQL and the dashboard | Local checks can exercise shared logic. Cross-system contracts will need reconciliation. |
| 2026-12-20 | Keep settings in TOML, decisions here and experiment evidence in the log | An editable draft stays distinct from approved choices and measured results. |
| 2026-12-20 | Add pytest alongside existing unittest cases and constrain development dependencies | Keep regression coverage while enabling fixtures and parameterized cases. Recheck pins when updating Python. |
| 2026-12-20 | Provisionally reserve both candidate final seasons | Preserves both study designs at the cost of less development data until review. |
| 2026-12-20 | Audit individual nflverse assets locally with Polars, a pinned schedule and verified hashes | Avoid loading reserved seasons or starting cloud compute. A modern historical file cannot by itself prove availability at the time of a game. |
| 2026-12-20 | Keep the 24-hour deadline under review | Even the wider pre-kickoff archive screen missed 8 of 34 weeks. Changing timing alone leaves gaps. |
| 2026-12-21 | Draft one disposition per play and select whole source versions | Avoid double-counting overlapping flags or mixing corrections from different releases. Strict checks can leave a week unavailable. |
| 2026-12-21 | Keep the 24-hour deadline and latest week in the draft | Holding the latest week back still leaves 8 of 36 processed windows uncovered. Check the raw repository before accepting older information. |
| 2026-12-21 | Owner retained the 24-hour deadline and reserved 2024–2025 for Phase 2C | Match publication evidence independently. An earlier supported revision can be checked without moving the deadline. |

Record the context, alternatives, evidence and superseded choice for future
changes. See the [architecture](docs/ARCHITECTURE.md) and
[experiment log](docs/EXPERIMENT_LOG.md) for linked decisions.

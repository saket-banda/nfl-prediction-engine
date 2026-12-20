# NFL prediction engine · Project plan

**Phase 1 complete · Local setup and architecture.** Phase 2 has not started.
The current nine-phase roadmap folds the earlier Phase 0 foundation and
Phase 1 discussion draft into setup. The draft remains available for review.
No data was collected and there are no model runs or performance findings.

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

## Next decision before Phase 2

Start with a local audit of nflverse schedules and play-by-play for the
candidate 2010–2025 window. Verify usage terms, historical versions and cutoff
evidence before bulk collection. Check the [source review](docs/DATA_SOURCES.md)
for the possible gap between a Wednesday forecast and a Thursday archive.
Expand to team and player statistics, injuries, travel, forecast weather and
timestamped odds only where coverage and timing support the intended use.

**Protect 2024 and 2025 from exploration until the split is settled.** This is
a planning boundary. No data store exists in this checkout to enforce it yet.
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

Record the context, alternatives, evidence and superseded choice for future
changes. See the [architecture](docs/ARCHITECTURE.md) and
[experiment log](docs/EXPERIMENT_LOG.md) for linked decisions.

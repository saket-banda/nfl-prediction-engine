# Project plan

## Research objective

Measure whether hierarchical feature discovery and matchup interactions
improve out-of-sample NFL probabilities over conventional team summaries.
Keep the learner and evaluation schedule fixed for the primary comparison.
A simpler model remains a valid outcome if the evidence favors it.

## Approval record

| Decision | Status | Evidence required for review |
| --- | --- | --- |
| Research methodology | **Pending** | Target, population, timing, feature families, splits, tuning limits, metrics and uncertainty plan |
| Data pipeline | **Pending** | Approved sources and usage, as-of reconstruction, schemas, reproducible snapshots, data quality and leakage test evidence |

Record explicit owner decisions here with the UTC date, reviewed revision and
scope. A passing test or a change to TOML grants no approval. Revisit affected
decisions after material changes. **No model fitting, learned preprocessing,
outcome-driven feature discovery or tuning until both approvals are recorded.**

## Milestones

| Phase | Scope | Exit evidence |
| --- | --- | --- |
| 0 · Foundation | Repository, development setup, architecture, configuration and study draft | Local checks pass, privacy audit is clean and review documents are available |
| 1 · Protocol | Resolve the questions below and document the primary comparison before observing scores | Reviewed [design](docs/RESEARCH_DESIGN.md), frozen choices in the [log](docs/EXPERIMENT_LOG.md) and methodology approval |
| 2 · Data pipeline | Confirm sources before acquisition. Implement versioned ingestion, SQL contracts and cutoff-safe game snapshots | Rebuild the same snapshot, reconcile counts and demonstrate that future records cannot change the past. Obtain pipeline approval |
| 3 · Evaluation harness and baseline | After both approvals, test expanding weekly splits, establish the baseline and track development runs in MLflow | Reproducible fold manifest, training-only transformations, out-of-fold predictions and leakage tests |
| 4 · Feature comparisons | Compare baseline, hierarchy, matchup interactions and both additions on identical development folds | Prespecified search budgets, paired differences, calibration, uncertainty and a locked evaluation procedure |
| 5 · Final evaluation and prediction history | Replay the reserved season once. Publish versioned predictions, hypothetical decisions and results to Supabase | Reconciled history, replay/live separation, retry safety and immutable original decisions |
| 6 · Communication | Build the Streamlit dashboard and final research report | Read-only views, verified numbers traceable to runs, limitations and instructions to reproduce |

**Current position — Phase 1 is open for discussion.** The foundation is
complete. The [study proposal](docs/RESEARCH_DESIGN.md) and
[source review](docs/DATA_SOURCES.md) describe one candidate procedure.
No protocol has been frozen. Both approvals remain pending. The source
review used public documentation only.

## Decisions to resolve in Phase 1

- Should the target be regular-season home wins with ties counted as no win?
  Would predicting point margin better answer the intended question?
- Should forecasts freeze 24 hours before each week's first scheduled kickoff?
  Specify how postponements, neutral sites and cancellations enter the sample.
- Which historical seasons and sources have credible availability timestamps
  and revisions? What must be excluded when evidence is missing?
- How much history should be required, which season stays untouched, and what
  improvement in log loss would justify additional complexity?
- Which hierarchy, interaction list, search limits and selection rules should
  be frozen? Keep hypothetical selection evaluation separate from model choice.

### Review checkpoint · 2026-12-20

The proposed 2010–2025 window is conditional. The current nflverse archive
schedule can fall after the weekly deadline. Resolve the fallback policy
before the Phase 2 audit. If usable coverage differs from the approved design,
return for review before running any comparison. The
[draft log entry](docs/EXPERIMENT_LOG.md) records the candidate rules.

## Decision record

| Date (UTC) | Scope and decision | Rationale and cost |
| --- | --- | --- |
| 2026-12-20 | Reuse Python 3.14.6 locally. Pin the build backend and Ruff. Use standard library TOML and unittest. | Reproduce the small setup without cloud dependencies. Verify the eventual Databricks runtime separately and lock its dependencies before runs. |
| 2026-12-20 | Keep reusable Python under `src/`, job orchestration, SQL and the UI in separate directories. | Local tests can exercise the same logic jobs will call. Cross-system contracts and reconciliation need explicit tests. |
| 2026-12-20 | Keep study settings in a checked draft, approvals in this document and comparisons in the experiment log. | Reviewers can distinguish editable parameters, human decisions and measured evidence. Update linked documents together. |

For later decisions, append the context, alternatives, trade-offs, evidence
and superseded choice. The [architecture](docs/ARCHITECTURE.md) and
[research design](docs/RESEARCH_DESIGN.md) explain the proposed choices.

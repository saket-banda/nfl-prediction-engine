# Research experiment log

**No experiments have run.** The [research design](RESEARCH_DESIGN.md) is a
proposal. Environment checks and synthetic tests provide no evidence about
predictive performance.

## How to record a comparison

Copy the template below for each planned comparison. Commit the plan before
running it. Link each MLflow run to the comparison ID and record its actual
code commit at execution. Append results, failures and dated corrections.
Preserve the original hypothesis and include inconclusive or abandoned runs.
Keep confidential data and credentials out of this log.

### Template

**Plan**

- Comparison ID, UTC date, owner and question
- Methodology and pipeline approval references
- Hypothesis, primary contrast, direction and minimum meaningful improvement
- Target, population, cutoff, source snapshots and data exclusions
- Development window, fold boundaries, final holdout and weekly update rule
- Feature definitions, learner, controls, search space, budget and seeds
- Primary and secondary scores, uncertainty method and decision rule

**Execution**

- Start and end times in UTC, status and MLflow run IDs by arm
- Git commit, environment lock or runtime, command and resolved configuration
- Data and feature versions, fold manifest, quality and leakage checks
- Deviations, failures, missing predictions and artifact references

**Evidence and decision**

- Game counts, per-fold and aggregate scores, paired contrasts and intervals
- Holdout access date and results, if authorized and evaluated
- Interpretation, limitations, alternative explanations and next decision

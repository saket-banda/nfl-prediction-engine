# Working agreements

## Scope and approvals

- Start with PROJECT_PLAN.md, README.md, docs/RESEARCH_DESIGN.md and
  docs/EXPERIMENT_LOG.md. Work on the current milestone incrementally.
- Use the nine phases in PROJECT_PLAN.md. Phase 2 currently covers the
  local nflverse audit, source verification and snapshot storage. Inspect
  existing platform projects before changes and obtain permission before
  incurring costs.
- Keep both 2024 and 2025 out of development until the holdout is resolved.
  Keep coverage audits separate from final outcomes and performance.
  Preserve the restricted manifest and pinned schedule. Do not use a current
  all-season schedule or silently refresh changed assets. Run `make audit`
  against the verified cache when changing the audit.
- Keep the 24-hour weekly cutoff. A commit date alone cannot establish
  public availability. Verify the exact published revision and keep later
  comparison files separate. Leave consequential research choices with
  competing trade-offs to the owner before changing the design.
- Do not train, fit preprocessing, search features against outcomes or tune
  until the owner explicitly approves both methodology and data pipeline.
  Record each approval against the reviewed revision in PROJECT_PLAN.md.
- Describe proposed work as proposed. Never invent metrics, run IDs, approvals
  or findings. Preserve failures, uncertainty and deviations alongside successes.

## Research and engineering

- Keep reusable logic in src/nfl_prediction_engine. Keep cloud jobs thin, SQL
  specific to its database and dashboard reads separate from writes.
- Option B separates the revised 2010–2023 methods comparison from deployment
  validation. Tag outputs by study. Never fill a replay gap with revised data.
  Use UTC and one deadline per week. Require a verified version at each
  cutoff for replay or live use. Keep outcomes separate and check availability
  at each training boundary. Run `make ingest` and `make verify-ingest` after
  changing local ingestion or SQL, using the pinned cache. Run
  `make validation-audit` for changes to the pilot or validation ledger.
  Keep blocked rows out of input joins. For historical replay only, a verified
  publication strictly before the cutoff can bound completion. Require a
  final state, one consistent terminal marker and exact revision evidence
  for every game. Keep exact end times unknown when only bounds are available.
  Never use a bound for precise rest or as a live receipt.
- Preserve the A11 sample and frozen parser. Run `make coverage-audit`
  against its pinned cache on audit changes. Version future parser repairs
  separately and evaluate them on new games before claiming generalization.
- Option C applies only to the retrospective study. Keep the latest eligible
  week in the primary analysis. Drop the previous in-season week from both
  play history and candidate labels for the sensitivity analysis. Never pick
  the lag by week, arm or observed performance. Match targets and deadlines.
- Run `make fold-audit` and `make timing-audit` on split changes. Compare keys only
  on the revised calendar. Retain the previous season at Week 1 in both lag
  checks. Keep incomplete replay joins out of training. Continue using
  synthetic outcomes for join tests until both approvals are granted.
- Test chronological splits, join cardinality, later corrections, missing data
  and retry behavior as those pieces are implemented. Fit every learned step
  inside its training fold. Preserve a final holdout until the procedure is locked.
- Record hypotheses, controls, split boundaries, tuning limits and success
  criteria before experiments. Link MLflow runs, Git revisions, snapshots,
  configuration, dependencies and seeds to docs/EXPERIMENT_LOG.md.
- Preserve timestamped predictions, selection decisions and settlements.
  Append corrections. Separate historical replay from live publication.
- Keep an auditable candidate pool. Compare feature approaches within the
  same model family. Distinguish exploratory boosting from predictive models.
- Never stage credentials, raw data, model artifacts or local study material.

## Close each meaningful milestone

1. Run `make doctor` on local setup changes, then `make check` and relevant
   integration checks. Report failures honestly.
2. Update the plan, README, architecture, design and experiment log where
   applicable. Record major choices, alternatives, evidence and limitations.
3. In the owner's local workspace, maintain `private_notes/PROJECT_UNDERSTANDING.md`,
   `private_notes/INTERVIEW_PREP.md` and `private_notes/DECISION_LOG.md`.
   Keep them concise and suitable for an undergraduate. Connect the work to
   coursework, explain trade-offs, distinguish hypotheses from observations
   and add project-specific interview questions. Keep them out of shared logs.
4. Confirm `git check-ignore -v private_notes/*.md` covers all three files and
   `git ls-files -- private_notes/` is empty. Stage only intended public paths.
   Run `git diff --cached --check`, review the staged diff and run `make privacy`.
   Keep both hooks enabled locally. Never bypass them for project work.
5. Commit each verified milestone descriptively. Audit outgoing history,
   push each milestone to its GitHub branch and verify the remote commit
   before proceeding. Open a pull request for each completed, tested
   milestone and merge it into `main` with a regular merge commit after
   checks pass. Preserve active scheduled workflows and start subsequent
   milestones on separate branches from the updated `main`. Avoid
   rewriting shared history.
6. Summarize what changed, why it matters, what to understand and which
   decisions need the owner's input.

## Chat handoff

Keep a current handoff above the roadmap in PROJECT_PLAN.md. At each checkpoint
record completed work, findings, decisions, unresolved issues and next requirements.
Distinguish a finished subphase from a finished major phase. After verifying tests,
notes, commits and the GitHub revision for a completed major phase, explicitly
tell the owner to start a new chat and give a restart prompt. Keep debugging in
the current chat when practical. A new chat never grants research approval.

For Phase 2G preserve the A12 sample and v2 rules. Repeat `make parser-review`
on parser audit changes. Both A11 and A13 are now familiar examples.

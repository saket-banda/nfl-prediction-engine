# P01 · Restricted Model B final evaluation pipeline

**Proposed for owner approval.** This plan supports the [B-only final
protocol](P01_FINAL_EVALUATION.md). It describes an implementation and
run sequence. There has been no restricted source discovery, intake,
coverage check or final fit for this draft.

## Gates and sequence

| Stage | Required evidence before proceeding | Authorized operation under the proposed plan |
| --- | --- | --- |
| Development rehearsal | Synthetic fixtures and the verified A06 cache within the existing development scope | Rehearse gate checks, source handling, history isolation, manifest matching and retry behavior with synthetic outcomes. |
| Pre-holdout freeze | Explicit owner approval of final methodology and restricted pipeline at the reviewed revision. Record the execution revision, configuration and passing checks. | Use verified A06 only for the registered penalty selection and one frozen fit per policy. Seal both fit artifacts and references and verify them independently. |
| Restricted intake and coverage | Explicit owner approval of 2024–2025 access scoped to this evaluation, both earlier approvals, and a verified A06 freeze | Resolve the allowed source identities, pin the restricted manifest, prepare read-only stores and check both seasons' coverage. The intake process alone handles raw results. |
| Forecast seal | Complete coverage, verified source lock and independent match of the frozen fit membership to the first holdout cutoff | Generate matched B and reference forecasts under both policies using only their eligible history views. Seal and verify the complete ledger for both seasons. |
| Evaluation | Verified complete forecast seal and matching restricted snapshot | Open the evaluation result store in the scoring process. Join once on verified target keys, calculate the predeclared summaries and verify them independently. |

Record each approval with its UTC date, reviewed Git revision and scope
in the [project plan](../PROJECT_PLAN.md#approval-record). Require all
three and the verified fit seal before any 2024–2025 lookup, download,
local read or coverage check. Material changes to the approved scope
return to the owner. The plan uses a local workspace and local MLflow.

## Input lock and snapshot

- Preserve the existing A06 cache, audit manifest, pinned schedule and
  snapshot. The development audit continues to allow only 2010–2023.
  Use A06 read-only for training and pre-2024 history. Link the final
  snapshot to the verified A06 identity and do not let later schedule
  or play revisions replace A06 rows.
- The proposed restricted sources are a pinned nflverse/nfldata fixture
  and final-score extract for 2024–2025 and two season-specific nflverse
  processed play-by-play assets. The fixture extract must trace to an
  exact source revision. Accept only the seasons, fields and source
  families authorized in the access decision. Use a season-scoped
  delivery or derive the extract in isolated intake from an explicitly
  approved immutable archive revision. A current all-season schedule,
  moving branch, latest-release lookup as a data input, and fallback
  source substitutions are out of scope. Exact restricted asset identities
  have yet to be verified. If approved source criteria fail to identify
  an unambiguous usable revision, stop for owner review.
- Record the season allowlist, exact schedule commit or archive version,
  origin and extraction procedure, season asset IDs and revisions,
  byte sizes, SHA-256 digests, retrieval UTC, source terms and
  attribution, allowed schema, and the code, classifier, franchise
  mapping and timing rule identities. Verify provenance against the
  source revision and verify staged bytes against the lock before
  promoting them. For an authorized initial capture without a publisher
  digest, record source metadata and the retrieved digest, then freeze
  that identity for all later reads. A digest identifies the captured
  bytes. It supplies no evidence of availability at a historical cutoff.
- Create a new immutable snapshot under ignored local data storage.
  Derive its ID from a canonical manifest linking A06, all restricted
  sources, transform versions and the resulting file fingerprints.
  Record and quarantine changed bytes, unresolved identifiers and later
  corrections. Retain the original source and snapshot files. Changing
  a source lock requires owner review before continuing.

## Read boundaries

Use independent local processes and read-only or narrowly scoped file
access. Intake separates results from fixture fields and removes
outcome-bearing play fields from the forecast interface. The adapters
check stage, study identity, snapshot and allowed file or view roles
before opening stores. Keep the raw intake and evaluation result stores
outside the forecast process's access. A scoped SQLite view provides
the join rule. Intake materializes the allowed rows before the forecast
process opens them. Scoring receives the separate evaluation result file
after the seal.

| Process | Allowed inputs | Evidence produced |
| --- | --- | --- |
| Fit | Verified A06 features and A06 labels in their training folds. No restricted store access. | Inner fold keys and predictions, trial losses and selections, ordered fit keys with own-week cutoffs, sealed model and reference fingerprints. |
| Intake and coverage | Approved staged assets and A06 read-only. Isolate raw scores in this process. | Target manifest and coverage counts, key digests and failure reasons without score values or performance. |
| Forecast | Frozen models and references, pinned target fixtures and policy-and-slate-scoped history rows. | Complete B and reference probabilities with ordered history digests, fit and source identities, cutoff and actual generation UTC. |
| Score | Read-only sealed forecast and target manifests and one matching restricted evaluation result set. | Predeclared aggregate report and independent verification, linked to the forecast seal and result set fingerprints. |

Build the history materialization from the eligible fixture keys before
joining classified play aggregates or prior scores. Verify one prior
score per selected game and the role and franchise mapping for each play.
Forecasting reads only the materialization for its requested policy and
slate, with no general game-ID score lookup. A score can enter form only
for a later eligible slate. Keep the evaluation result store unopened by
the fit and forecast processes. Only intake can check its completeness
before the forecast seal. These are controls on the local study workflow.
Revised values remain subject to the availability limits in the protocol.

## Required verification and failure handling

1. **Reconcile inputs and coverage.** Independently derive the complete
   target calendar from pinned fixtures using the approved season,
   game-type and week fields. Reconcile fixture, play and result keys by
   season and week. Check unique game and eligible play identities,
   valid timestamps and orientations, one valid final score per target,
   expected cross-season history and the required B denominators.
   Recompute UTC cutoffs independently of feature SQL. Verify 2024 and
   2025 target membership across policies, including late-calendar
   regular-season games, and verify the frozen A06 rows against the
   2024 opener. Log coverage separately from evaluation.
2. **Rehearse isolation.** With synthetic outcomes, test denial at each
   missing approval or seal, source and fit fingerprint mismatches,
   missing and duplicate fixtures, plays and scores, score orientation,
   cutoff equality, Week 1 history and the in-season lag. Assert that
   changing a same-week or future score or play leaves earlier forecasts
   invariant and changing eligible history can affect inputs without
   changing either fit or reference. Test later revision rejection,
   tampering, interrupted writes, exact and conflicting retries, and
   refusal to score a partial or altered ledger.
3. **Seal forecasts.** Verify exactly one finite probability in `[0, 1]`
   per run, policy, arm and target game on the pinned target calendar,
   with exact cutoff and fit identity for each row and the constant
   policy-specific reference throughout. Commit weekly records atomically.
   Close the ledger only after both seasons and both policies pass.
   Bind the sealed ledger's fingerprint to the target and coverage
   manifests and the approved code, configuration, snapshot and fit IDs.
4. **Verify scoring and preserve history.** Join one evaluation label
   per target only after rechecking the seal. Independently reproduce
   counts, scores, calibration and intervals from the persisted files.
   Keep source and target manifests, environment and dependency versions,
   seeds, fit and forecast fingerprints, actual UTC timestamps, scorer
   revision, verification and local MLflow run IDs under ignored
   `data/` or `artifacts/`. Tag this study `revised_retrospective_final`.
   Keep restricted inputs, row-level outputs and private notes out of Git
   and shared tracking.
5. **Stop on a failed check.** Retain failure evidence with the stage,
   reason, affected scope and first timestamp. Publish no partial
   evaluation. An exact retry requires identical approved code, rules,
   config, source bytes and sealed upstream artifacts. Preserve the
   original committed records and their timestamps. Conflicting writes
   fail. Changes to source, sample, eligibility, metric or modeling
   rules require owner review. Preserve all scored attempts if an error
   is discovered after scoring, including any access to results, before
   deciding whether the sample can still support a confirmatory claim.

## Implementation and acceptance

Reuse the existing B feature, scaling and inference logic and P01
scoring functions where their contracts fit. The current development
runner binds its model to an A06 slate. Add a dedicated final adapter
with separate checks for the fixed A06 fit identity and the requested
restricted slate, without broadening the development runner's
season allowlist. Put reusable logic in `src/nfl_prediction_engine/`
and local SQLite rules in `sql/local/`. Keep the existing replay ledger
and prospective publication separate.

Before opening either season, require the synthetic checks above,
`make check`, and `make fold-audit` and `make timing-audit` on pinned A06
for split changes. For ingestion or local SQL changes run `make ingest`
and `make verify-ingest` with the pinned cache. The restricted run has its
own independently verified manifests and coverage gate. A06 and synthetic
checks establish development behavior only. Actual restricted coverage,
asset compatibility and evaluation results remain unknown.

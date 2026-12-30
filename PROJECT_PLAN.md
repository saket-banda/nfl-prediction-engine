# NFL prediction engine · Project plan

**Model B local slate workflow verified.** On pinned A06, B picked
1,142 of 1,832 decided games correctly (62.34%) and had log loss 0.646564
across 1,839 games. The 2024–2025 holdout remains sealed. No complete
season is verified for historical replay.

## Current handoff

**Version 1 · Final combined-feature experiment approved, 2026-12-30 UTC.**
The owner approved the [registered protocol](docs/FINAL_COMBINED_FEATURES.md)
and scoped pinned A06 reuse at `6bfceab`. Complete preflight and the
single evaluation, then permanently close Phase 4 exploration for
Version 1. The project concludes after Version 1. Future research
directions are documentation only. The sealed holdout and Week 17
operations remain outside this approval.

**Version 1 · Closeout roadmap proposed, 2026-12-30 UTC.**
Target January 9, 2027 for the Version 1 package. The
[player-availability audit](docs/PLAYER_AVAILABILITY.md) found inadequate
cutoff evidence for a historical experiment and defers this work to
Version 2. The next approval is the
[final combined-feature protocol](docs/FINAL_COMBINED_FEATURES.md) and scoped
pinned A06 reuse. Close Phase 4 after the single registered run regardless of
advancement. The [final selection and holdout proposal](docs/VERSION_ONE_FINAL_EVALUATION.md)
requires a separate approval and verified freeze. Keep 2024–2025 sealed and
Week 17 and all dashboard functionality independent.

**Phase 4 · Quarterback performance comparison complete, 2026-12-29 UTC.**
Run `qb-a06-01` verified preflight and evaluated 1,496 matched games.
None of four comparisons advanced. Lead-passer attribution increased
mean log loss relative to matched team rates in both learners and
both policies. See the [verified result](docs/EXPERIMENT_LOG.md#phase-4--verified-quarterback-performance-result).
The next workstream is a separately reviewed player-availability
audit and protocol. The holdout and Week 17 remain outside scope.

**Phase 4 · Quarterback performance execution approved, 2026-12-29 UTC.**
The owner approved the [quarterback protocol and scoped A06 reuse](docs/QUARTERBACK_PERFORMANCE.md)
at `d09b7b5`. Verify source integrity, frozen histories, matched
training and target keys and both label classes before fitting.
The 2024–2025 holdout and Week 17 operations stay outside scope.

**Phase 4 · Quarterback coverage audit complete and protocol proposed, 2026-12-29 UTC.**
The [quarterback audit and protocol](docs/QUARTERBACK_PERFORMANCE.md)
verified passer identity and event flags on 250,232 qualifying pass
attempts. Historical publication evidence is partial, so the proposed
test uses the revised A06 reduced cohort and a prior-game lead-passer
proxy. Holdout and Week 17 operations remain outside scope.

**Phase 4 · Reduced-cohort EPA and success-rate comparison complete, 2026-12-29 UTC.**
Run `epa-a06-reduced-01` passed preflight and evaluated 1,496 matched
games under both policies. None of ten comparisons advanced. XGBoost
series conversion lowered log loss by 0.004503 primary and 0.004367
lagged, below 0.005 despite passing the uncertainty checks. See the
[verified results](docs/EXPERIMENT_LOG.md#phase-4--verified-reduced-cohort-epa-and-success-rate-result).
Continue with a separately reviewed quarterback-performance source
audit and protocol. Keep margin above expectation in the candidate
register, the 2024–2025 holdout sealed and Week 17 independent.

**Phase 4 · Reduced-cohort EPA execution approved, 2026-12-29 UTC.**
The owner approved the [reduced-cohort methodology and pinned A06 scope](docs/EPA_RECONCILIATION.md)
at `c8f5d3d`. Complete the source, denominator and matched fold preflight
before fitting. Week 17 operations and the sealed 2024–2025 holdout stay
outside this work.

**Phase 4 · EPA reconciliation audit complete, 2026-12-29 UTC.**
The [source review and reduced-cohort proposal](docs/EPA_RECONCILIATION.md)
document 39 flagged games and distinguish upstream duplicates, vendor series
conflicts and local handling of special events. Quarantining those games
leaves 1,496 of 1,839 matched outer targets across all 122 weeks with
the frozen eight-game histories and both Option C policies. A06 remains
pinned. The 2024–2025 holdout stays sealed and Week 17
continues independently.

**Phase 4 · EPA and success-rate preflight blocked, 2026-12-29 UTC.**
The owner approved the [protocol](docs/EPA_SUCCESS_RATE.md) at `19957d6`.
The [preflight](docs/EXPERIMENT_LOG.md#phase-4--epa-and-success-rate-source-preflight)
found event-order, scoring and series-endpoint conflicts. All 1,839
outer EP training scopes per policy contained unresolved games.
Series source issues blocked 132 primary and 130 lagged outer rows.
All five groups stopped before fitting or performance evaluation.
A reviewed source repair would be required to run this original full-cohort design. The holdout stays sealed and
Week 17 evaluation proceeds independently.

**Phase 4 · Situational efficiency comparison complete, 2026-12-29 UTC.**
Run `situational-a06-02` completed 2,928 registered fits. All twelve
feature–learner comparisons missed the advancement rule. XGBoost's
early-down rushing matchup products reduced primary log loss by 0.000504
and increased lagged log loss by 0.000989. See the
[verified results](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result).
Margin above expectation stays in the candidate register. The next
priority is discovering new EPA and success-rate features, with separate
protocol review. Both reserved seasons stay sealed and live forecasting
continues independently.

**Phase 4 · Strength-of-schedule comparison complete, 2026-12-29 UTC.**
Run `schedule-a06-01` tested five groups with both learners under both
timing policies. Margin above expectation gave logistic regression the
largest mean log-loss reduction, 0.002423 primary and 0.002628 lagged.
Both gains fell below the 0.005 threshold and none of the ten
group–learner pairs advanced. See the [verified result](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result).
The 2024–2025 holdout stays sealed and Week 17 remains
an independent workflow.

**Phase 4 · XGBoost comparison complete, 2026-12-27 UTC.**
Run `xgb-a06-01` matched both incumbents on pinned A06. Full-cohort
primary log loss changed by −0.002180 versus B and +0.001190 versus
dynamic scoring. All four registered log-loss comparisons missed the
advancement rule, so the XGBoost search is complete. The
[run record](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result)
has the paired intervals and the opposite 2022–2023 directions under
the two timing policies. The 2024–2025 holdout stays sealed. The live
Week 17 evaluation continues independently.

**Repository integration · 2026-12-27 UTC.** The owner directed that
completed, tested milestones be merged into `main` through pull
requests with regular merge commits. GitHub attributes all 44
development commits in the integration to `saket-banda`. The integration
preserves the exact default-branch Week 17 scheduler, its pinned runner
and the development branch's dashboard checks. The full local suite
passed 303 tests with 15 subtests, including the disposable PostgreSQL
rehearsals. See [pull request #1](https://github.com/saket-banda/nfl-prediction-engine/pull/1).
Continue the official Week 17 capture and settlement under the existing plan.

**Phase 8 workstream · Live matchup cards and preliminary publication, 2026-12-27 UTC.**
The owner authorized a one-time Week 16 late start for preliminary forecasts.
Both frozen models and current Kalshi books were published for all ten
reviewed games still scheduled. Week 17 also has 16 preliminary forecasts
through verified Week 15 inputs. The existing Mac refreshes the separate
ledger every 30 minutes for reviewed slates. The local dashboard has model
selection, expandable matchup cards and separate Preliminary and Official
views. Forecast confidence reports distance from 50% in percentage
points. The work adds no new
fits and both reserved seasons remain sealed. The official Week 17 capture
and settlement remain due under the existing workflow. See the
[run record](docs/EXPERIMENT_LOG.md#preliminary-week-16-and-matchup-dashboard--2026-12-27-utc)
and [operations guide](ops/README.md#preliminary-refresh-on-the-mac).

**Phase 8 workstream · Dashboard release candidate, 2026-12-26 UTC.**
The candidate adds model-to-market gaps, return on settled cost, a separate
A06 results tab and matchup form and team rankings from earlier published
finals. The [dashboard guide](dashboard/README.md) documents synthetic
acceptance, local deployment and low-cost hosted choices. Verified the
existing hosted read-only role and a synthetic PostgreSQL-to-Streamlit
capture and settlement. Real-slate acceptance remains part of the Week 17
closeout. Hosting requires a deployment target and a viewer access decision.

**Phase 7 follow-up · Recurring forecasts required.** The
[recurring workflow](ops/README.md) is staged for activation after the
verified Week 17 closeout. It uses the frozen models, a reviewed plan for
each slate, timed paper-only capture and a separate scoped receipts archive.
The candidate and archive SQL were exercised locally. The hosted role,
next approved slate, schedule installation and cloud rehearsal are pending.
Full-season coverage still requires a decision on early weeks when the
same-season models lack eight eligible games per team. Keep the reserve
sealed and preserve the historical and prospective study separation.

**Phase 9 workstream · Reproducibility report drafted, 2026-12-25 UTC.**
The [draft report](docs/REPRODUCIBILITY_REPORT.md) lists the pinned inputs,
execution revisions and commands for the verified development runs.
The A06 checks were repeated and the saved B and dynamic forecasts were
rescored. Live Week 17 evidence remains pending and 2024–2025 remains sealed.

**Phase 4 follow-up · Dynamic scoring challenger verified, 2026-12-24 UTC.**
Dynamic scoring beat B on both fixed A06 timing policies. Primary log loss fell
from 0.646564 to 0.640074 on 1,839 games, a paired reduction of 0.006491
with a 95% interval of 0.001257–0.011653. The 2022–2023 subset favored B
on log loss under both policies. Keep B as the functioning benchmark and
advance dynamic scoring to a prospective shadow comparison. Pause further
A06 tuning around this result. Both reserved seasons remain sealed and the
earlier B-only reserved intake is paused. See the
[run and decision record](docs/EXPERIMENT_LOG.md#phase-4--dynamic-scoring-screen).

**Phase 7 workstream · Week 17 cloud capture armed, 2026-12-25 UTC.**
The default-branch scheduler at `a3677b0` runs the pinned paper-only runner
at `f9967c8` on free standard GitHub Linux runners. The owner authorized
encrypted transfer of only the frozen models, Week 17 match evidence
and the expiring publisher credential. The hosted rehearsal scored all
16 targets and passed the private archive check with zero retained rows.
The cloud watch is active. The duplicate Mac jobs and device watch are
paused. The cutoff remains 2026-12-31 01:15 UTC. Week 16 input verification,
cutoff forecasts and settlements are pending. Both reserved seasons
remain sealed. See the [run record](docs/PROSPECTIVE_SLATE.md).
The read-only [settlement audit](supabase/queries/week17_closeout.sql)
checks the exact 16 targets for each frozen model and withholds totals
until all 16 games pass for that model.

**Phase transition.** Move to Phase 8 after an actual verified Week 17
capture and completed paper settlement, with a verified GitHub closeout.
A failed capture or incomplete settlement needs a Phase 7 status update.
Use the [restart prompt](docs/PROSPECTIVE_SLATE.md#restart-prompt-after-phase-7)
when the checkpoint is complete.

**Phase 8 workstream · Local read-only dashboard running, 2026-12-24 UTC.**
The dashboard shows the 16 Week 17 matchups and is connected to private
Supabase views for both models, Kalshi, and paper results. Verified the
dedicated TLS reader and a rollback test for populated views. Before capture
it displays the verified fixtures and awaits odds. The local login service
serves it at [localhost](http://127.0.0.1:8501). See the
[dashboard guide](dashboard/README.md).
The Market performance tab also supports cumulative log loss, Brier score
and accuracy on the common decided-game cohort. Synthetic multiweek tests
passed while the dashboard awaits settled games.

**Phase 7 workstream · Hosted market schema verified, 2026-12-24 UTC.**
Migration `20261224052952` is deployed to the existing NFL Supabase project.
Verified the private schema, seven append-only tables, three read views and
hosted synthetic pairing and fee-adjusted settlement checks in a rolled-back
transaction. The next Phase 7 checkpoint requires a verified prospective
slate and cutoff-eligible engine inputs and market captures. See the
[market protocol](docs/MARKET_BENCHMARK.md).

**Phase 6 · Pre-intake checkpoint verified, 2026-12-24 UTC.** The owner
approved the final methodology, restricted pipeline and 2024–2025 access
at `a5befb8`. The synthetic rehearsal passed. Run
`b-a06-final-freeze-01` at `ea030d3` froze and independently verified both
A06 fits on 3,375 games per policy. Each selected `C = 0.01`. The
approval and fit-seal gate passed. See the
[freeze record](docs/EXPERIMENT_LOG.md#phase-6--verified-a06-final-fit-freeze).

Both reserved seasons remain unopened. When the final procedure is locked,
recheck the scope before resuming the [approved restricted intake](docs/P01_RESTRICTED_PIPELINE.md), verify
the exact source lock and full coverage, and reconcile the frozen A06
membership to the first 2024 cutoff. The real source and forecast
adapters, final evaluation and prospective validation remain open.

**Original Phase 4 closeout · 2026-12-24 UTC.** The owner selected Model B for
final-evaluation preparation after reviewing `4f5afe4` and deferred both
starting-QB coverage and the bounded XGBoost comparison. The verified
local Model B workflow and Phase 6 development rehearsal are ready for
the final evaluation review. Both 2024 and 2025 stay sealed. See the
[closeout record](docs/EXPERIMENT_LOG.md#phase-4--owner-decision-and-closeout).

**Opponent-adjusted comparison complete.** On 122 matched A06 development
slates, opponent-adjusted B minus frozen B was +0.000393 log-loss units
per game, with a 95% paired interval of [−0.000712, +0.001465]. Both
advancement criteria were missed. Keep B as the engine candidate and
close the registered comparison. Both reserved seasons remain sealed.
See the [experiment log](docs/EXPERIMENT_LOG.md#opponent-adjusted-team-strength--verified-a06-result).

**Recency-weighted comparison complete.** On the same 122 A06 development
slates, recency minus B was +0.000728 log-loss units per game with paired
95% interval [−0.002567, +0.004013]. The challenger missed both advancement
criteria. Keep B as the engine candidate and close this comparison.
The [opponent-adjusted team strength protocol](docs/OPPONENT_ADJUSTED_STRENGTH.md)
was approved at `9c24b18` for one A06 development comparison. The
2024–2025 holdout remains sealed.
See the [experiment log](docs/EXPERIMENT_LOG.md#recency-weighted-team-form--verified-a06-result).

**Elo benchmark complete.** On the 122 matched A06 development slates,
Elo minus B was −0.000690 log-loss units per game, with a 95% paired
interval of [−0.012114, +0.010450]. Elo missed both advancement criteria.
Keep B as the engine candidate and retain Elo as a benchmark. The
[recency-weighted team form protocol](docs/RECENCY_WEIGHTED_FORM.md) was
approved at `2910c74` for one A06 development comparison.
See the [experiment log](docs/EXPERIMENT_LOG.md#elo-benchmark--verified-a06-result).

**Model B local workflow checkpoint.** Implementation at `6252580`
exports training-only scaling, coefficients, fit identity and separate
weekly predictions. The rehearsal reproduced all 122 primary P01 slates
and 1,839 probabilities within 2.23e-16. A separate 16-game slate scored
successfully after model reload. See the [experiment log](docs/EXPERIMENT_LOG.md).
Both reserved seasons stay sealed through final methodology and pipeline
review. Start prospective shadow forecasts when
verified pregame inputs support a complete slate and the live pipeline and
methodology are approved. Keep the 24-hour weekly cutoff. The
[Elo benchmark](docs/ELO_BENCHMARK.md) was approved at `5f064be` for one
bounded comparison on the same primary slates. Verified
prospective operation remains open.

**Phase 3A · Coverage and join checks.** The GitHub handoff was verified
at `93c6ea0`. The [candidate register](docs/P01_CANDIDATES.md) and join
checks landed at `79a7a4c`. Pinned A06 provided all 3,375 feature rows
per Option C policy, with zero subgroup fallbacks. The fitting joins
matched the audited keys and used each example's own forecast cutoff.

**Phase 3B · Redundancy and baseline rationale.** All 27 unscaled inputs
varied in each diagnostic window. The strongest pooled overlap was
between passing efficiency and point margin. The review documents why P01
uses broad form as its shared comparator and a weekly training home-win
rate as its reference. No pruning, fitting or protocol revision followed
the checks. See the [candidate register](docs/P01_CANDIDATES.md#redundancy-and-baseline-rationale)
and [experiment log](docs/EXPERIMENT_LOG.md).

**Phase 4A · Synthetic selection and fitting.** Verified the Phase 3
GitHub tip at `03c92b9`. The first P01 implementation checks annual H
selection, weekly refits, fold-local scaling, the four fixed M products
and both Option C label windows with a deterministic test learner.
The pinned calendar audits still match 1,839 outer targets and 543
recent-period targets. The [experiment log](docs/EXPERIMENT_LOG.md)
records the test coverage and the implementation limits.

**Phase 4B · Learner and run records.** Verified Phase 4A at `57c11b9`.
Ran the approved L2 logistic learner with both policies on synthetic
fixtures. The SQLite ledger freezes fold membership, trial predictions
before scoring, annual selections and complete weekly forecasts. A
reopened run uses the recorded selection. Failed attempts and conflicting
retries leave prior evidence intact. See the [experiment log](docs/EXPERIMENT_LOG.md).

**Phase 4C · A06 development execution.** Ran P01 at `e5e9913` on the
pinned snapshot. Verified matching game keys and 24-hour UTC cutoffs
for 122 outer weeks under both Option C policies before scoring.
The sensitivity estimate was +0.002881 log-loss units per game for HM
relative to B. The 2022–2023 subset also favored B under both policies.
Verified 10 finished local MLflow runs and the fitting keys and cutoffs
in 346 persisted folds. The [experiment log](docs/EXPERIMENT_LOG.md)
records the intervals, selections, run IDs and local evidence.

**Owner decision · Carry B forward.** The owner reviewed `167673d`,
selected B for final-evaluation planning and deferred the follow-up
comparison. The [draft final protocol](docs/P01_FINAL_EVALUATION.md)
proposes B versus the pre-holdout home-win rate with a fixed A06 fit.
Final methodology, pipeline and reserved-season access await explicit
approval. Both seasons remain sealed and all three replay windows remain
blocked.

## Research objective

Build a reliable weekly engine that estimates calibrated home-win probabilities
and reports predicted winners. Use experiments to improve its forecasts.
Retain the study of opposing strengths and selective hierarchical discovery
where a football hypothesis warrants testing. Predictive importance alone
cannot establish causation.

## Approval record

| Decision | Status | Reviewed revision and scope |
| --- | --- | --- |
| Research methodology | **Approved · 2026-12-23 UTC** | Owner explicitly approved the [P01 retrospective development methodology](docs/RESEARCH_DESIGN.md) at `f3da676`. Final evaluation and deployment validation require separate decisions. |
| Data pipeline | **Approved · 2026-12-23 UTC** | Owner explicitly approved `0e7c20b` for local revised-data development, using the pinned 2010–2023 A06 snapshot and the [Phase 2H scope](docs/PIPELINE_REVIEW.md#phase-2h-pipeline-review). |
| Week 17 prospective shadow methodology and source scope | **Approved · 2026-12-24 UTC** | At preflight revision `30c01f9`, the owner directed a separately versioned challenger with ratings initialized from 2026 only and a paper-only Week 17 run. Use fixed A06 fits and the 2026-only live receipt pipeline described in [the prospective plan](docs/PROSPECTIVE_SLATE.md). The holdout remains sealed. |
| Renewed development methodology and pipeline scope | **Owner direction · 2026-12-24 UTC** | Owner authorized independent predictive optimization with B as benchmark at `bf49967`, using chronological development and a sealed holdout. The first protocol reuses the A06 pipeline approved at `0e7c20b`. New source intake follows its own availability and verification gates. |
| Phase 4 reopening | **Owner direction · 2026-12-27 UTC** | Owner directed XGBoost protocol preparation from the integrated baseline `a7dcd49`, with a sealed holdout and separate live evaluation. |
| XGBoost methodology and A06 pipeline reuse | **Approved · 2026-12-27 UTC** | Owner explicitly approved the [bounded protocol](docs/XGBOOST_PROTOCOL.md) at `8621666` for implementation, fitting and evaluation on the existing local A06 snapshot approved at `0e7c20b`. Both reserved seasons stay sealed. The live evaluation has its own scope. |
| Phase 4 schedule and legacy-feature work | **Owner direction · 2026-12-27 UTC** | Owner requested a new strength-of-schedule protocol first, then separately registered nonlinear reevaluations of earlier features. |
| Strength-of-schedule methodology and A06 reuse | **Approved · 2026-12-29 UTC** | The owner explicitly approved the [registered schedule protocol](docs/STRENGTH_OF_SCHEDULE.md) at `e4cc3cd` for implementation, fitting and evaluation on pinned local A06. The 2024–2025 holdout stays sealed and live forecasts have an independent scope. |
| Situational efficiency methodology and A06 reuse | **Approved · 2026-12-29 UTC** | The owner approved the [situational protocol](docs/SITUATIONAL_EFFICIENCY.md) at `80a812f` for implementation, fitting and evaluation on pinned A06. The holdout stays sealed and live forecasting remains separate. |
| Quarterback performance methodology and scoped A06 field reuse | **Approved · 2026-12-29 UTC** | The owner approved methodology and scoped A06 field reuse at `d09b7b5`. The [protocol](docs/QUARTERBACK_PERFORMANCE.md) uses the frozen reduced cohort and a prior-game lead-passer proxy. |
| EPA reduced cohort and quarantined source scope | **Approved · 2026-12-29 UTC** | Owner approved methodology and scoped pipeline reuse at `c8f5d3d`. [Reconciliation proposal](docs/EPA_RECONCILIATION.md) retains 1,496 matched outer games under both timing policies. |
| EPA and success-rate methodology and A06 field reuse | **Approved · 2026-12-29 UTC** | Owner approved the [protocol](docs/EPA_SUCCESS_RATE.md) and scoped pinned A06 reuse at `19957d6`, with preflight before fitting, sealed holdout and separate Week 17 operations. |
| Elo methodology and pipeline scope | **Approved · 2026-12-23 UTC** | Owner explicitly approved the [Elo protocol](docs/ELO_BENCHMARK.md) and reuse of the pinned A06 pipeline at `5f064be`. The approval covers the registered development comparison and advancement rule. |
| Recency-weighted methodology and pipeline scope | **Approved · 2026-12-23 UTC** | Owner explicitly approved the [protocol](docs/RECENCY_WEIGHTED_FORM.md) and reuse of the pinned A06 pipeline at `2910c74` for the registered comparison and advancement rule. |
| Opponent-adjusted methodology and pipeline scope | **Approved · 2026-12-23 UTC** | Owner explicitly approved the [protocol](docs/OPPONENT_ADJUSTED_STRENGTH.md) and reuse of the pinned A06 pipeline at `9c24b18` for the registered comparison and advancement rule. |
| Phase 4 candidate and deferrals | **Decided · 2026-12-24 UTC** | The owner selected B and deferred starting-QB coverage and XGBoost after reviewing `4f5afe4`. |
| Version 1 combined-feature methodology and scoped A06 reuse | **Approved · 2026-12-30 UTC** | Owner approved at `6bfceab` after reviewing the proposal. [One final A06 screen](docs/FINAL_COMBINED_FEATURES.md). No holdout access. |
| Version 1 final methodology, restricted pipeline and access | **Pending separate owner review** | [Expanded proposal](docs/VERSION_ONE_FINAL_EVALUATION.md) requires the A06 decision and a verified freeze. |
| Final evaluation methodology | **Approved · 2026-12-24 UTC** | Owner approved the [B-only protocol](docs/P01_FINAL_EVALUATION.md) at `a5befb8`, including fixed A06 fits, eligible weekly history, the base-rate reference and the paired evidence rule. |
| Final restricted pipeline | **Approved · 2026-12-24 UTC** | Owner approved the [restricted pipeline plan](docs/P01_RESTRICTED_PIPELINE.md) at `a5befb8`, including source locking, isolation, coverage, forecast sealing and retries. |
| 2024–2025 holdout access | **Approved · 2026-12-24 UTC** | Owner approved access at `a5befb8` for the restricted final evaluation. Intake requires the verified A06 freeze and the approved source scope. |

Record explicit owner decisions here with the UTC date, revision and scope.
A passing test or configuration change grants no approval. Revisit affected
decisions after material changes. **No fitting, learned preprocessing,
outcome-driven feature discovery or tuning until both approvals are recorded.**

## Roadmap

### Version 1 completion targets

These dates are targets against the January 9, 2027 deadline. Model
fitting and reserved access are gated by separate owner decisions.

| Target date | Milestone | Exit evidence |
| --- | --- | --- |
| Dec 30 | Audit availability and present the final A06 experiment | Document Version 2 deferral, verified common game keys and proposed controls |
| Jan 2 | Complete the one combined-feature screen after approval | Verify preflight and sealed results, record advancement decisions and close exploratory Phase 4 |
| Jan 5 | Select the final A06 procedure and verify its freeze | Review and approve the exact nominee, pipeline, restricted source scope and access. Rehearse adapters with synthetic fixtures and verify the A06-only fit seal. |
| Jan 8 | Run the single final evaluation if all gates pass | Verify the restricted input lock, full cohort coverage and sealed forecasts before scoring |
| Jan 9 | Close the Version 1 package | Publish verified results or the exact blocking gate and access status. Summarize design, limitations, and Version 2 priorities. |

Week 17 capture, settlement and dashboard operations follow their
existing plans and do not gate the research work.

The nine phases remain the project structure. Deliver the local Model B
workflow first (Phase 5), rehearse and verify it on development data
(Phase 6), and prepare for prospective shadow forecasting (Phase 7).
The remaining Phase 4 experiment closes Version 1 exploratory development.

| Phase | Work | Deliverables and exit evidence |
| --- | --- | --- |
| 1 · Setup | Inspect existing work, configure local Python, tests, GitHub Actions, privacy and cloud templates | Verified install, automated checks, architecture and review documents |
| 2 · Historical data | Check terms and versions first. Collect approved sources, profile, clean and store reproducible snapshots | Source inventory, missingness and reconciliation reports, replay and leakage tests, pipeline review |
| 3 · Exploration | Examine eligible development data and compare broad predictors after approvals | Candidate register, availability evidence, redundancy analysis and baseline rationale |
| 4 · Focused improvement | Finish the one registered combination of dynamic scoring, margin above expectation and series conversion. Close Version 1 exploration after the decision. | Registered chronological comparisons with matching features and folds, decision criteria, results and limitations |
| 5 · Predictive modeling | Package B first as a reusable fit and complete weekly slate scorer | Versioned model, timestamped game forecasts, run provenance and safe retries |
| 6 · Evaluation | Rehearse on A06 and compare challengers on matched development slates. Approve and freeze the final candidate, methodology and pipeline before reserved access | Accuracy, log loss, Brier score, calibration, uncertainty and an untouched final test |
| 7 · Publication | Add Supabase migrations, scheduled forecasts and separate hypothetical selection tracking | Access tests, timestamped immutable records, safe retries, reconciled settlements and prospective history |
| 8 · Dashboard | Build and deploy a read-only Streamlit and Plotly interface | Weekly forecasts, team rankings, matchup factors, trends and paper results traceable to stored records |
| 9 · Report and audit | Explain the question, sources, exploration, methods, findings, failures, limitations and next research | Final report, reproducibility audit, updated documentation and personal interview notes |

### Focused experiment sequence

Use the same chronological development targets and cutoff per comparison.
Before fitting, record the expected gain, comparator, metric, budget and a
stopping rule. Use paired log loss as the proposed primary metric and report
winner accuracy, Brier score and calibration alongside it. Record the minimum
useful gain and advancement criteria before each protocol runs.
End the registered comparison once its budget is used. Carry null and
negative results forward before considering further variants.

| Priority | Proposed question and limit |
| --- | --- |
| Elo | Can a simple sequential rating provide a stronger benchmark? Compare a small prespecified rating grid with B and the home-win-rate reference. |
| Recency and opponent adjustment | Does weighting recent games or accounting for opponent quality improve B? Test each change in isolation with a fixed small budget. |
| Dynamic scoring | Passed both A06 screens. Carry the fixed challenger into prospective shadow comparison and inspect recent-period stability. |

### Reopened Phase 4 sequence

The initial [XGBoost learner comparison](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-xgboost-result)
is complete. Compare feature additions against the raw control within
each learner and compare learners on identical inputs. Each study
needs its own hypothesis, budget, advancement rule and approval.
Verify exact cutoff availability, source coverage and joins before
introducing additional inputs. The workstream runs independently of
live evaluation and keeps 2024–2025 sealed.

| Order | Proposed work and boundary |
| --- | --- |
| 1 | **Strength of schedule · Complete.** The five standalone additions missed the registered rule in both learner families. [Verified result](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-strength-of-schedule-result) |
| 2 | **Situational efficiency · Complete.** All twelve comparisons missed the advancement rule. [Verified results](docs/EXPERIMENT_LOG.md#phase-4--verified-a06-situational-efficiency-result) |
| 3 | **EPA and success rate · Complete on the reduced cohort.** None of the ten tests advanced. The original full cohort remains blocked pending a reviewed source repair. [Verified result](docs/EXPERIMENT_LOG.md#phase-4--verified-reduced-cohort-epa-and-success-rate-result) |
| 4 | **Quarterback performance · Complete.** All four comparisons missed the rule on the matched reduced cohort. [Verified result](docs/EXPERIMENT_LOG.md#phase-4--verified-quarterback-performance-result) |
| 5 | **Player availability · Deferred to Version 2.** [Audit](docs/PLAYER_AVAILABILITY.md) found inadequate cutoff evidence for the historical experiment. |
| 6 | **Final combined features · Pending approval.** One matched experiment, then close Version 1 exploratory development. [Proposed protocol](docs/FINAL_COMBINED_FEATURES.md) |
| 7 | **Coaching tendencies · Version 2.** Verify coaching tenure and role attribution, then prespecify minimum histories and a tendency group. |
| 8 | **Player-level matchup analysis · Version 2.** Register an offense–defense mechanism and verify player roles, exposure and opponent joins at the cutoff before testing interactions. |

#### Priority 2 · Legacy-feature registrations

Use the original definitions as the starting candidate register and
publish a distinct hypothesis, controls, search budget, cutoff tests and
paired decision rule for each study before fitting. Record the full A06
testing history. A prior null result stays in that history.

| Study | Proposed comparison |
| --- | --- |
| Situational passing and rushing | The completed fixed panel tested each first-down increment against its own early-down parent and preserved the 30-play fallback. |
| Offense–defense interactions | The completed situational study tested early-down products within each family. A revisit needs a new hypothesis and protocol. Keep the P01 all-down products as historical evidence. |
| Recency weighting and original opponent adjustment · Deferred | Keep their completed records. Prioritize new predictive features after the situational study. A future nonlinear revisit requires a separate hypothesis and registration. |

Keep [margin above expectation](docs/P01_CANDIDATES.md#retained-candidate-for-combined-feature-research)
as a candidate for a separately registered combined-feature experiment.
Require a football hypothesis and compare any combination with its
component arms.

Pause broad historical parser reconstruction and unrestricted searches
over feature combinations or hyperparameters.
Retain the audit history and keep replay gaps separate from revised results.
Supabase publication, its database contracts, a read-only dashboard, the
final report and private learning notes remain deliverables.

## Phase 2 · Historical data review

The [cleaning and version review](docs/DATA_CONTRACTS.md) accounts for the
13 overlapping flags, preserves historical team codes and excludes one
deleted pass. Synthetic tests exercise whole-version selection. The
[coverage audit](docs/HISTORICAL_COVERAGE.md) checked 29 processed versions,
71 raw file listings and older seasonal revision dates.

## Phase 2C · Source verification

Six public pushes preceded the 24-hour deadlines. All 353 eligible plays
matched on the audited fields across three games. Two processed comparison
files arrived after the deadline and served only as checks. The
[pilot report](docs/SOURCE_VERIFICATION.md) distinguishes publication,
game completion and local receipt.

## Phase 2D · Two separate studies

**Owner scope decision, 2026-12-22 UTC, reviewing `397d51f`.** Adopt
[Option B](docs/SOURCE_VERIFICATION.md#decision-for-the-owner). Use revised
2010–2023 data for the retrospective methods comparison after approval.
Restrict deployment validation to documented versions or prospective
captures. Keep the 24-hour weekly deadline and reserve 2024–2025. This
decision leaves the final split and both approval gates open.

The revised snapshot reconciles games, results and classified play records.
Its SQL views restrict history to earlier weeks. A separate validation
ledger passed synthetic tests for late corrections, conflicting retries
and incomplete batches. All three real pilot windows remain blocked.
See [A06 and A07](docs/PIPELINE.md) for verification and limits.

## Phase 2E · Replay evidence and weekly boundaries

**Owner decision, 2026-12-22 UTC, reviewing `c4f3180`.** Adopt Option B for
[historical replay](docs/PIPELINE.md#replay-completion-rule). A verified
final game in a public revision strictly before the cutoff can establish
an upper bound. Leave the exact end time unknown. This leaves the live
capture requirement, 24-hour deadline, 2024–2025 reservation, final split
and both approval gates unchanged.

The three inspected prior games passed the completion rule. The three
windows remain blocked on unchecked prior games. No real batch was frozen.

The [weekly boundary audit](docs/WEEKLY_BOUNDARIES.md) verified 241
development weeks independently of SQL. Both draft calendars and two
prior-game timing rules were rehearsed using game keys. The full replay
result join was tested on synthetic data only.

## Phase 2F · Paired timing and historical coverage

**Owner timing decision, 2026-12-22 UTC, reviewing `856a7c1`.** Adopt
[Option C](docs/WEEKLY_BOUNDARIES.md#option-c) for the retrospective study.
Use the latest eligible week as primary. Withhold the preceding in-season
week in a separate sensitivity analysis. Apply the same rule to history
and candidate fitting results across all arms. Use identical targets and
deadlines. Keep historical replay and live capture rules unchanged.

The paired audit checked all 241 weeks. The [expanded coverage audit](docs/PIPELINE_REVIEW.md)
found evidence of completion for 39 of 45 additional games. Only 19 matched
all audited play fields. All three pilot windows remain blocked.

## Phase 2G · Parser review

Freeze commit `c055eb1` preceded retrieval. A13 repeated A11 unchanged,
then checked revised rules on both samples. See the [experiment log](docs/EXPERIMENT_LOG.md).
The checks establish no prediction performance.

## Phase 2H · Calendar and pipeline review

**Owner direction, 2026-12-23 UTC, reviewing `0103799`.** Apply Option C
to development evaluation. Retain the 24-hour cutoff and keep 2024–2025
reserved. Use 2017–2023 (122 weeks, 1,839 games) for primary development
evaluation and report 2022–2023 (36 weeks, 543 of those same games)
separately to examine more recent conditions. Use the same weekly
predictions in the breakdown. Defer broader raw collection and carry
the replay gaps forward.

The revised-data snapshot, quality and reconciliation reports, split
checks, replay guards and [pipeline review](docs/PIPELINE_REVIEW.md#phase-2h-pipeline-review)
fulfill the Phase 2 deliverables for the selected scope.

## Work after Phase 2

Review data scope, sources and the procedure separately before approving
the pipeline and methodology. Keep both 2024 and 2025 reserved while the
final evaluation design remains open.

Before scaling raw collection, review permitted uses and unresolved cases.
Freeze any further repairs before testing on additional unseen games.
Record gaps by season and weekly deadline.

Expand to team and player statistics, injuries, travel, forecast weather and
timestamped odds only where coverage and timing support the intended use.

**Protect 2024 and 2025 until the owner approves a locked final evaluation.** The
audit fetcher allows only 2010–2023 play files and a pre-holdout schedule.
Use pre-holdout revisions for any raw inspection. Keep game payloads local.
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
| 2026-12-22 | Retain primary offensive stats in the raw pilot and keep late comparisons separate | The event-level yardage differed on 13 plays. The pilot cannot establish correctness for unseen games or approve a production parser. |
| 2026-12-22 | Owner selected Option B at the Phase 2C review | A longer retrospective history helps compare methods. Later revisions can affect the comparison, so deployment claims require independent evidence. |
| 2026-12-22 | Use local SQLite files for inputs and outcomes with one shared snapshot ID | Test constraints and joins offline without cloud spend. File separation reduces accidental joins but cannot enforce production access policy. |
| 2026-12-22 | Store validation references separately and freeze all required seasons together | Re-selecting the latest known version on retry can rewrite earlier inputs. Missing evidence blocks a batch and can reduce coverage. |
| 2026-12-22 | Owner accepted verified upper bounds for historical replay at `c4f3180` | A trustworthy public final state establishes that a game ended by publication. Its timestamp cannot measure exact playing time or rest. |
| 2026-12-22 | Rehearse candidate splits using IDs and require complete result joins | Compare coverage before viewing performance. An incomplete or misdated result feed must not silently change the study population. |
| 2026-12-22 | Owner chose Option C after `856a7c1` | Preserve recency and measure dependence on the latest week. The sensitivity analysis requires a second run under the same design and cannot replace missing replay evidence. |
| 2026-12-22 | Keep the frozen 45-game audit separate from future parser revisions | Repairs informed by these games require new independent examples. Completion and play agreement are different checks. |
| 2026-12-22 | Keep A13 diagnostic only and retain all unsupported games | Dropping difficult cases would inflate agreement. The two new weeks share source revisions with the regression sample. |
| 2026-12-23 | Owner confirmed Option C and chose 2017–2023 primary development with a 2022–2023 breakdown, reviewing `0103799` | Seven seasons give more weekly comparisons. The recent breakdown reuses a subset and provides descriptive evidence about that period. |
| 2026-12-23 | Owner deferred broader raw collection during Phase 2H | Close the revised-data milestone with the replay gaps documented. A new parser audit needs another freeze and unseen sample, and alone would leave other required games unchecked. |
| 2026-12-23 | Owner selected P01 first and requested its revised methodology for review | Hold the learner fixed for the feature comparison. Keep the equal-budget search comparison and final evaluation outside this protocol. |
| 2026-12-23 | Owner carried B forward and deferred the follow-up comparison after reviewing `167673d` | B led on pooled log loss and Brier score under both policies. Draft a separate locked final evaluation for review and keep 2024–2025 sealed. |
| 2026-12-27 | Owner reopened Phase 4, starting with a bounded XGBoost proposal | Matching each incumbent's feature set isolates the learner change. The proposed experiment reuses A06 development seasons and leaves final and live evidence separate. |
| 2026-12-27 | Owner prioritized schedule strength, then separately registered legacy-feature comparisons | The proposed schedule study adds one group at a time to raw B, reuses each learner's recorded settings and accounts for multiple A06 comparisons within the study. Approval is pending. |
| 2026-12-29 | Close the registered schedule comparison under the approved stopping rule | Margin above expectation improved logistic log loss under both timing policies by less than the minimum useful gain. All ten pairs missed the rule. The next proposed work requires its own registration. |

Record the context, alternatives, evidence and superseded choice for future
changes. See the [architecture](docs/ARCHITECTURE.md) and
[experiment log](docs/EXPERIMENT_LOG.md) for linked decisions.

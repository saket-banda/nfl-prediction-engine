# EPA source reconciliation and proposed matched-cohort experiment

The original [EPA preflight](EXPERIMENT_LOG.md#phase-4--epa-and-success-rate-source-preflight)
remains blocked. The audit reproduced its game and season counts from
pinned A06. It identified 39 games with source or reconstruction flags:
31 with EPA issues, 18 with series issues and 10 with both. No source
records were changed and no EP or game predictors were fit.

## Confirmed cases

| Game | Pinned records and evidence | Attribution |
| --- | --- | --- |
| Detroit at New Orleans, 2011 Week 13 | At Q2 9:47, ids 1390 and 1292 describe the same three-yard Morris rush. At 9:10, ids 1428 and 1313 disagree on the intended receiver. Ids 1462 and 1335 repeat the punt at 9:02 and 9:01. The gamebook records a single sequence and supports the Scheffler target and the 9:02 punt. | A raw-source duplicate problem is documented upstream. The imported `order_sequence` also ties many records at 1161, and the derived series disagree. The exact raw bytes feeding A06 were not recovered from the legacy archive, so the origin of the order tie itself remains unverified. [Official gamebook, p. 8](https://static.www.nfl.com/image/upload/v1677630594/gamecenter/10012011-1204-0624-926c-bd13922150d0.pdf#page=8), [upstream duplicate report](https://github.com/nflverse/nflfastR/issues/648), [upstream raw fixes](https://github.com/nflverse/nflfastR/releases). |
| Chicago at Tennessee, 2012 Week 9 | In Q1, the transition after Chicago pass 702 is blocked by 747, a `no_play` with a credited Tennessee safety and a two-point increase on the running scoreboard. Free kick 783 follows. The pinned pre-snap clock at 747 is 5:03 and the scoring summary gives 4:51. | The scoring event is present. Our parser excludes the accepted-penalty row from the next pre-snap state and blocks the prior transition. Both independent records confirm that the penalty produced a safety. [Titans contemporaneous account](https://www.tennesseetitans.com/news/notebook-titans-turnovers-tilt-scales-8746621), [Pro Football Reference scoring and play-by-play](https://www.pro-football-reference.com/boxscores/201211040oti.htm). |
| San Francisco at St. Louis, 2013 Week 4 | Id 2162 is classified as a field goal with no down. The official record identifies the 71-yard miss after a fair catch with four seconds left in the half. | Valid special-teams event. Our state validator assumes this type is always a scrimmage snap. [Official gamebook, p. 12](https://static.www.nfl.com/gamecenter/10012013-0926-002e-3437-239c684209e7.pdf#page=12), [CBS Sports](https://www.cbssports.com/nfl/news/49ers-attempt-free-kick-after-punt-fair-catch-miss-71-yard-field-goal/). |
| Cleveland at Buffalo, 2016 Week 15 | Id 971 is Gillislee's Buffalo touchdown at Q1 0:03 despite series 13 carrying `series_success=0`. Cleveland's next scrimmage play (1077) reuses series 13. | Derived series boundary and label conflict with the observed touchdown and change of possession. [NFL gamebook mirror, pp. 9–11](https://www.huddle.org/wp-content/uploads/2016/12/GB_2016_15_buf.pdf#page=9). |
| Tampa Bay at Carolina, 2019 Week 2 | At Q1 8:40, id 386 is a fourth-down Newton rush for no gain. The replay ruling stood and Tampa Bay took possession (id 442). The pinned feed uses series 6 for both teams and marks Carolina's series successful. | Derived series boundary and label conflict with the observed failed conversion. [Official gamebook, p. 8](https://static.www.nfl.com/image/upload/v1677629170/gamecenter/10012019-0912-0063-b235-6ed245fc41ed.pdf#page=8). |
| Carolina at Tampa Bay, 2019 Week 6 | Id 2022 is a no-down field goal. Joey Slye missed from 60 yards following a fair catch as the first half expired. | Same missing special-teams event type in our state validator as the 2013 case. [Official gamebook, p. 12](https://static.www.nfl.com/image/upload/v1677629197/gamecenter/10012019-1013-00d3-8370-55ee7e9487d2.pdf#page=12). |

NFL gamebooks are the primary reference for play order, replay rulings,
possession and scoring. Team reports and public play-by-play independently
corroborate specific facts outside the A06 pipeline. They may share an
NFL feed and current copies establish revised historical evidence only.
The later nflfastR fixes establish upstream recognition of the Detroit
duplicates. The six pairs enumerated in issue 648 are a different
portion of the game than the 9:47–9:02 sequence above, so those fixes
alone cannot establish a complete A06 repair. The exact archived
`raw/2011/2011120406.json.gz` path returned HTTP 404.

All 17 unresolved eligible transitions had an intervening scoring
`no_play` row: 16 safeties and one touchdown (Green Bay at Minnesota,
2012 Week 17, ids 3098 and 3122). This is a candidate rule class.
External evidence resolves a specific fact or endpoint in 6 of 39
flagged games (15.38%). No flagged game has been certified for reentry.
Seven games had tied event sequences, five had scoring flags that
disagreed with a running-score change, and the two invalid scrimmage
states were the fair-catch kicks. Four series endpoints disagreed with
vendor labels, three first-down endpoints lacked evidence of a new
same-offense series, and seven series terminals were unresolved. Some
issues overlap within a game.

## Vendor EPA is unsuitable for this experiment

The pinned EPA and EPA-positive fields each cover 456,016 of 456,018
A06-eligible plays. Coverage does not establish that an EP model used only
eligible training games. The documented older EP calibration left one
season out and trained on the other seasons, including later seasons for
earlier evaluation years. The newer training recipe starts in 2001 and
extends through the most recent season. Its release also changed the
historical EPA and derived success values. The precise fitted artifact and
training membership for every pinned A06 value could not be established.
A future proposal using vendor EP would need exact immutable estimator and
scoring revisions, dated availability, and evidence excluding future,
focal and reserved games for each use. Keep vendor values as audit
comparators. [Older EP methodology](https://opensourcefootball.com/posts/2020-09-28-nflfastr-ep-wp-and-cp-models/#ep-model-calibration-results),
[rebuilt EP training code](https://github.com/nflverse/nflfastR/blob/master/data-raw/ep_model.R),
[nflfastR release notes](https://github.com/nflverse/nflfastR/releases).

## Bounded repair option

1. Limit review to these 39 games and the enumerated plays, competing
   records and adjacent possession or half boundaries. Match game,
   period, clock, offense, down, distance, spot, ruling and scoring
   changes. A public reference can adjudicate a fact without becoming
   a bulk replacement feed. Stop after one review of each game and
   adjudicate unresolved disagreements only with additional evidence.
2. Propose a versioned retrospective overlay keyed by game and source
   play IDs. Record the original hash, exact event changes and cited
   evidence. For accepted scoring penalties or reversals, separately
   establish the official starting state, the score and the ruling.
   Keep the penalty-only event outside the A06 eligible pass/rush
   denominator. Handle verified fair-catch kicks without inventing a
   down. Reconstruct series using possession, conversion and the
   terminal event. Request review if a repair changes any A06-eligible
   play identity, raw B values, or the registered EP definition.
3. Require full-game reentry checks for uniqueness, score deltas,
   consecutive possession and half boundaries and every relevant series
   endpoint. Test candidate rules on synthetic scoring, replay and
   fair-catch examples, and verify exact output equality on previously
   clean games. Record separate recovered counts for games, eligible
   plays, series, fitting scopes and matched targets. Any unresolved
   game remains quarantined. Full-cohort recovery is unverified.

## Reduced-cohort protocol

The owner approved this protocol and pinned A06 scope at `c8f5d3d` on
2026-12-29 UTC. Run one reduced-cohort retrospective experiment under the original
five feature groups and the original thresholds. The audit selected
the cohort solely from frozen schedule keys and input integrity flags.
The original read-only A06 snapshot and source hashes are preserved.

1. Freeze the union of 39 issue games before reading game-predictor
   labels. Remove them from the EP fitting pool and from game-predictor
   label membership. Keep the exact eight-game focal histories from the
   prior study. Exclude a target from all arms and both policies if it
   is quarantined or if a required history under either policy touches
   quarantine or fails a preflight gate. Match both learners and all
   controls and additions on the same target and training game keys.
   No earlier backfill replaces a focal game.
2. Fit the registered EP estimator separately for each distinct
   policy-specific eligible history after excluding both focal histories.
   Preserve the 24-hour UTC cutoff, prior-season Week 1 context,
   Option C lag, 2010 warm-up, predictor label timing and expanding
   annual/weekly boundaries. Reverify class and denominator coverage and
   confirm every target/label key, ordered feature matrix and cutoff at
   execution. Stop on a mismatch before fitting.
3. Refit raw B controls for both learners on the reduced training
   membership using frozen annual settings. Compare each registered
   addition against its matched control with zero tuning trials and the
   original fit caps. Report accuracy, log loss, Brier score and
   calibration. Preserve the paired 10,000 circular three-week bootstrap
   with seed 42, two- and four-week sensitivity, the 0.005 rule in both
   policies, the nominal 95% intervals in both policies and the primary
   one-sided 99.5% limit for the ten tests. Cross-learner comparisons
   remain descriptive.
4. Report year and team coverage and the selected-cohort estimand
   alongside the original A06 denominator. Selection is concentrated
   by year and affected teams. The retained schedule cannot establish
   full-cohort performance or historical point-in-time availability.
   A06 has informed repeated designs, so any qualifying result needs
   independent confirmation. Freeze this cohort before scoring. Any
   later overlay experiment requires separate registration and review.
   Margin above expectation stays in the candidate register.

| Coverage checkpoint | Retained / original | Retained |
| --- | ---: | ---: |
| Historical source games outside quarantine | 3,592 / 3,631 | 98.93% |
| Regulation eligible plays outside quarantine | 448,006 / 452,864 | 98.93% |
| Non-kneel series outside quarantine | 197,914 / 200,094 | 98.91% |
| Forecast and predictor-history rows clearing both policies | 2,743 / 3,375 | 81.27% |
| Outer evaluation games, 2017–2023 | 1,496 / 1,839 | 81.35% |
| Recent diagnostic games, 2022–2023 | 478 / 543 | 88.03% |
| Outer evaluation weeks with retained games | 122 / 122 | 100.00% |

| Evaluation season | Retained / original |
| --- | ---: |
| 2017 | 179 / 256 |
| 2018 | 201 / 256 |
| 2019 | 211 / 256 |
| 2020 | 228 / 256 |
| 2021 | 199 / 272 |
| 2022 | 246 / 271 |
| 2023 | 232 / 272 |

The original parser classified 452,847 of 452,864 individual eligible
regulation transitions (99.996%) and reconciled 200,080 of 200,094
non-kneel series (99.993%). The clean-cohort fractions account for
whole-game exclusions, and the outer coverage accounts for downstream
team-history exclusions. Remaining outer predictor folds each have
1,247–2,715 common training rows. This was a keys-only verification of
fold membership and source coverage. Predictor outcome values and class
counts were outside this audit.

## Reproduction and game inventory

From the repository root, with the pinned cache, P01 folds and the
original `preflight-02` local receipts available:

```sh
.venv/bin/python -m nfl_prediction_engine.epa_reconciliation artifacts/epa_success_rate/reconciliation-review
```

The output contains the original receipt hashes, issue and play IDs,
state and series evidence, retained targets, policy-specific EP scope
hashes and common predictor-fold membership. Evidence and manifests
stay in the ignored local artifacts directory. The sealed 2024–2025
holdout and operational forecasts, including Week 17, are outside study
scope. No live-validation claims follow from this audit.

| A06 game ID | Blockers |
| --- | --- |
| `2010_03_TEN_NYG` | EPA |
| `2011_09_BAL_PIT` | EPA and series |
| `2011_13_DET_NO` | EPA and series |
| `2012_06_CIN_CLE` | EPA and series |
| `2012_09_CHI_TEN` | EPA |
| `2012_11_JAX_HOU` | EPA and series |
| `2012_12_NE_NYJ` | EPA and series |
| `2012_17_GB_MIN` | EPA and series |
| `2013_02_SF_SEA` | EPA |
| `2013_04_SF_STL` | EPA |
| `2013_06_TEN_SEA` | series |
| `2013_10_JAX_TEN` | EPA |
| `2014_03_TEN_CIN` | EPA |
| `2014_10_DAL_JAX` | EPA |
| `2014_17_CAR_ATL` | series |
| `2015_11_OAK_DET` | EPA |
| `2015_16_CLE_KC` | series |
| `2016_12_SEA_TB` | EPA |
| `2016_13_NYG_PIT` | EPA |
| `2016_15_CLE_BUF` | series |
| `2016_15_JAX_HOU` | EPA |
| `2017_08_LAC_NE` | EPA |
| `2017_11_TEN_PIT` | series |
| `2017_13_DEN_MIA` | EPA |
| `2018_02_NE_JAX` | EPA and series |
| `2018_08_CLE_PIT` | EPA and series |
| `2018_14_JAX_TEN` | EPA |
| `2019_02_TB_CAR` | series |
| `2019_06_CAR_TB` | EPA |
| `2019_13_NYJ_CIN` | EPA |
| `2020_11_ARI_SEA` | EPA |
| `2020_15_KC_NO` | EPA |
| `2020_17_ARI_LA` | EPA |
| `2021_08_NE_LAC` | EPA and series |
| `2021_08_WAS_DEN` | EPA and series |
| `2021_17_ATL_BUF` | EPA |
| `2022_14_MIN_DET` | series |
| `2023_04_KC_NYJ` | EPA |
| `2023_12_PIT_CIN` | series |

The approved reduced-cohort experiment is complete. See the
[verified evaluation](EXPERIMENT_LOG.md#phase-4--verified-reduced-cohort-epa-and-success-rate-result)
for measured results, limitations and the decision on all ten comparisons.

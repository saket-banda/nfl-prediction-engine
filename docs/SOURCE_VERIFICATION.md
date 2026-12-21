# Phase 2C · When could we have seen these files?

**Development pilot, 2026-12-21 UTC.** We found independently archived public
push events for all six selected revisions. These are three examples. No
season has yet passed end-to-end replay verification.

## Selection and timing

We chose three weeks by coverage condition before comparing play values.
The 2022 opener tests the early-season gap, 2023 Week 13 lacks even a
one-week delayed processed archive, and 2023 Week 16 has a timely processed
comparison. Each deadline is 24 hours before that week's first scheduled
kickoff. The schedule is interpreted in Eastern time, including daylight
saving, and converted to UTC. The sample does not use 2024 or 2025 data.

| Forecast | Deadline (UTC) | Raw repository push (UTC) | Schedule and results push (UTC) | Target fixtures | Previous season + current season to date |
| --- | --- | --- | --- | ---: | ---: |
| 2022 W2 | Sep 15 00:15 | Sep 14 02:11:42 | Sep 15 00:05:13 | 16 | 272 + 16 |
| 2023 W13 | Nov 30 01:15 | Nov 28 04:24:15 | Nov 30 00:55:12 | 13 | 271 + 180 |
| 2023 W16 | Dec 21 01:15 | Dec 19 04:36:15 | Dec 21 01:05:12 | 16 | 271 + 224 |

[GH Archive](https://www.gharchive.org/) records public GitHub events by
hour. We matched the exact event ID, public flag, repository, master branch,
head commit and creation time of each PushEvent. The [receipts](../config/push_evidence.csv)
include checksums and byte counts of the corresponding hourly files.
The public event provides evidence of publication by that instant. It does
not measure download latency, first possible access or our own ingestion.

For 2023 Week 13 the 01:05:09 UTC schedule revision beginning `4d83d1d`
had no matching push head in the 01 UTC file. The 01:15:12 push was already
12 seconds late. We used the 00:55:12 public push. It gave identical
audited fixture and score checks. The absence of an event cannot prove the
newer file was unavailable. We cannot guarantee the version was the last
public revision. No deadline was moved.

## Schedules and outcomes

We fetched the [three nfldata schedule versions](../config/slate_review.json)
by commit. Each gave the same deadline as the January 2024 reference ending
in the 2023 NFL season. Compare IDs, season, week, home and away teams,
location category, date and kickoff. All 45 forecast fixtures matched, and
the historical versions contained no score for any of them. Drop those
target labels from the reference before comparison. Use the reference for
auditing only.

Every required previous-season and season-to-date regular game had both
scores present and equal to the reference. The 1,234 game-version checks
cover 767 distinct prior games because the windows overlap. They do not
show that each result was available at its own earlier training boundary.
A scheduled kickoff alone cannot establish completion. Do not promote a
later score or a current reference file into any historical forecast.

## Source terms and data handling

- Credit nflverse, nflfastR and Lee Sharpe's [nfldata](https://github.com/nflverse/nfldata).
  The [nflverse licensing guidance](https://github.com/nflverse#licensing)
  and [release license](https://github.com/nflverse/nflverse-data/blob/main/LICENSE.md)
  indicate [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for
  the standard processed releases in scope. We filter records, reconcile
  keys and compare aggregate diagnostics. We use no FTN data.
- [nflfastR documents local raw game downloads](https://nflfastr.com/reference/save_raw_pbp.html).
  The [raw repository](https://github.com/nflverse/nflfastR-raw) and direct
  historical nfldata revisions do not establish a separate blanket reuse
  license for upstream contents. This pilot limits use to local factual
  checks. Confirm scope before bulk adoption or redistribution.
- Keep payloads, descriptions, scores and full event logs out of Git.
  Keep only publication evidence, reviewed source references, code and
  audit findings in the shared project. The archive scan extracts no
  account information or commit messages.

## Reproduce the publication and fixture checks

After [local setup](../README.md#start-locally), run the following commands.

```sh
make audit-fetch
make slate-fetch
make slate-review
make verify-pushes
```

The slate commands retrieve missing pinned CSVs, then check the receipts
and schedules offline. See `artifacts/slate_review.csv`. The optional last
command downloads the six exact GH Archive hours (about 467 MB compressed)
to temporary storage, verifies hashes and rechecks the events. To recheck
existing logs offline, run `.venv/bin/python -m nfl_prediction_engine.push_evidence --directory PATH`.
The ordinary automated tests use synthetic events and fixtures.

"""Audit weekly expanding splits on revised development keys only. Never read scores."""

import csv
import hashlib
import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Iterator
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from .audit_inputs import YEARS
from .audit_timing import _utc
from .retrospective import build, readonly

WARMUP = 2010  # P01 planning example only. No fit or final split is authorized.
DRAFT_STARTS = {"p01_through_2023": 2017, "two_season_proposal": 2022}


@dataclass(frozen=True)
class Fixture:
    game_id: str
    season: int
    week: int
    kickoff: datetime


@dataclass(frozen=True)
class Fold:
    season: int
    week: int
    cutoff: datetime
    prior: frozenset[str]
    targets: frozenset[str]


def expanding_weeks(fixtures: Iterable[Fixture]) -> Iterator[Fold]:
    """Group whole weeks before splitting. Include empty history for the first week."""
    groups = defaultdict(list)
    seen = set()
    for game in fixtures:
        if (
            game.season not in YEARS
            or game.week not in range(1, 19)
            or not game.game_id.strip()
            or game.game_id in seen
        ):
            raise ValueError("Invalid or duplicate development fixture.")
        _utc(game.kickoff)
        groups[game.season, game.week].append(game)
        seen.add(game.game_id)
    if not groups:
        raise ValueError("Empty calendar.")
    prior = []
    previous = None
    for (season, week), batch in sorted(groups.items()):
        cutoff = min(_utc(g.kickoff) for g in batch) - timedelta(hours=24)
        if previous is not None and cutoff <= previous:
            raise ValueError("Weekly deadlines must advance.")
        # A postponed earlier game can remain ineligible for several weeks.
        yield Fold(
            season,
            week,
            cutoff,
            frozenset(g.game_id for g in prior if g.kickoff < cutoff),
            frozenset(g.game_id for g in batch),
        )
        prior.extend(batch)
        previous = cutoff


def key_hash(keys: frozenset[str]) -> str:
    return hashlib.sha256(json.dumps(sorted(keys), separators=(",", ":")).encode()).hexdigest()


def weekly_report(
    inputs: sqlite3.Connection, results: sqlite3.Connection, version: str
) -> list[dict]:
    """Verify the SQL joins independently of the scheduling logic. Inspect result IDs only."""
    for db in (inputs, results):
        if db.execute("SELECT * FROM snapshot").fetchall() != [
            (version, "retrospective", "revised_only")
        ]:
            raise ValueError("Mismatched study or snapshot ID.")
    games = [
        Fixture(key, s, w, datetime.fromisoformat(t))
        for key, s, w, t in inputs.execute("SELECT game_id,season,week,kickoff_utc FROM games")
    ]
    result_ids = [r[0] for r in results.execute("SELECT game_id FROM results")]
    if len(result_ids) != len(games) or set(result_ids) != {g.game_id for g in games}:
        raise ValueError("Mismatched or repeated result keys.")
    warmup = {g.game_id for g in games if g.season == WARMUP}
    starts = {g.game_id: _utc(g.kickoff) for g in games}
    # Materialize only keys. The source and target rows cannot contain scores here.
    sql_prior = defaultdict(list)
    for year, week, key in inputs.execute(
        "SELECT forecast_season,forecast_week,game_id FROM prior_games"
    ):
        sql_prior[year, week].append(key)
    targets = defaultdict(list)
    for year, week, key, cutoff in inputs.execute(
        "SELECT season,week,game_id,cutoff_utc FROM targets"
    ):
        targets[year, week].append((key, datetime.fromisoformat(cutoff)))
    rows = []
    preceding = None
    for fold in expanding_weeks(games):
        key = fold.season, fold.week
        current = targets.pop(key, [])
        history = sql_prior.pop(key, [])
        if (
            len(history) != len(fold.prior)
            or set(history) != fold.prior
            or len(current) != len(fold.targets)
            or set(current) != {(g, fold.cutoff) for g in fold.targets}
            or fold.prior & fold.targets
        ):
            raise ValueError("SQL and chronological boundaries disagree.")
        candidates = fold.prior - warmup
        # Match the earlier availability screen. A new season starts without a gap.
        delayed = candidates
        if preceding and (preceding.season, preceding.week + 1) == key:
            delayed = candidates - preceding.targets
        rows.append(
            dict(
                mode="retrospective",
                snapshot=version,
                season=fold.season,
                week=fold.week,
                cutoff_utc=fold.cutoff.isoformat(),
                latest_target_kickoff_utc=max(starts[g] for g in fold.targets).isoformat(),
                targets=len(fold.targets),
                prior_games=len(fold.prior),
                post_warmup_candidates=len(candidates),
                one_week_gap_candidates=len(delayed),
                target_keys_sha256=key_hash(fold.targets),
                candidate_keys_sha256=key_hash(candidates),
                gap_keys_sha256=key_hash(delayed),
            )
        )
        preceding = fold
    if targets or sql_prior:
        raise ValueError("Unexpected SQL forecast weeks.")
    return rows


def nested_report(rows: list[dict]) -> list[dict]:
    """Rehearse the two draft calendars without committing to an evaluation split."""
    blocks = defaultdict(list)
    for row in rows:
        if row["snapshot"] != rows[0]["snapshot"] or row["mode"] != "retrospective":
            raise ValueError("Do not mix studies or snapshots in a draft calendar.")
        blocks[row["season"]].append(row)
    if set(blocks) != set(YEARS):
        raise ValueError("Need complete development seasons.")
    for season, weeks in blocks.items():
        expected_weeks = 17 if season < 2021 else 18
        if [w["week"] for w in weeks] != list(range(1, expected_weeks + 1)):
            raise ValueError("Incomplete or unordered NFL season.")
    report = []
    for proposal, first in DRAFT_STARTS.items():
        for year in range(first, YEARS.stop):
            outer = blocks[year]
            selection = _utc(datetime.fromisoformat(outer[0]["cutoff_utc"]))
            inner = [w for s in range(year - 3, year) for w in blocks[s]]
            if any(
                r["season"] >= year
                or _utc(datetime.fromisoformat(r["cutoff_utc"])) >= selection
                or _utc(datetime.fromisoformat(r["latest_target_kickoff_utc"])) >= selection
                or not r["post_warmup_candidates"]
                for r in inner
            ):
                raise ValueError("Invalid inner validation history.")
            report.append(
                dict(
                    proposal=proposal,
                    mode="retrospective",
                    snapshot=outer[0]["snapshot"],
                    selection_utc=selection.isoformat(),
                    inner_first=year - 3,
                    inner_last=year - 1,
                    inner_weeks=len(inner),
                    outer_season=year,
                    outer_weeks=len(outer),
                    outer_targets=sum(r["targets"] for r in outer),
                )
            )
    return report


def main() -> None:
    folder = build(verify_only=True)
    with (
        closing(readonly(folder / "inputs.sqlite3")) as inputs,
        closing(readonly(folder / "results.sqlite3")) as results,
    ):
        rows = weekly_report(inputs, results, folder.name)
    proposals = nested_report(rows)
    out = Path("artifacts")
    out.mkdir(exist_ok=True)
    for name, table in (("weekly_boundaries", rows), ("draft_folds", proposals)):
        with (out / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=table[0])
            writer.writeheader()
            writer.writerows(table)
    print(len(rows), "weekly boundaries verified. Key counts only.")
    for field in (
        "targets",
        "prior_games",
        "post_warmup_candidates",
        "one_week_gap_candidates",
    ):
        print(field, sum(row[field] for row in rows))
    for name in DRAFT_STARTS:
        group = [r for r in proposals if r["proposal"] == name]
        print(
            name,
            sum(r["outer_weeks"] for r in group),
            "weeks",
            sum(r["outer_targets"] for r in group),
            "targets",
        )
    print("No scores read, final split chosen or model fitted.")


if __name__ == "__main__":
    main()

"""Materialize the approved final forecast histories without exposing evaluation labels."""

import argparse
import csv
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

from .audit import FRANCHISES
from .baseline import write_record
from .final_combined import REDUCED
from .final_controls import (
    SEASONS,
    Fixture,
    Play,
    Score,
    check_source_rows,
    eligible_games,
    fixtures_by_game,
    slate_cutoff,
)
from .p01 import CandidateInputs, CoverageError, verified_a06
from .play_review import FAMILIES, REVIEW_FIELDS, TEAMS, _disposition
from .retrospective import fingerprint, readonly, snapshot_id
from .timing import POLICIES
from .version_one_freeze import FOLDER as FREEZE
from .version_one_freeze import verify_gate
from .xgboost_controls import read_json

ROOT = Path("artifacts/version_one/final-evaluation-01")
SCHEDULE_REVISION = "79fe552fea78ae59ba10c1035a08caca97c8540b"
SCHEDULE_DIGEST = "3548096d65fc43a36b2eb67173be795892e019dc034ed13eb49fd17ce9917062"
ASSETS = {
    2024: {
        "id": 896858931,
        "updated_at": "2026-12-17T17:03:47Z",
        "bytes": 22221637,
        "sha256": "21965d501d33380e2f20a0b3330be18317c0111eb22e0b58e06f58c8dbc628d9",
    },
    2025: {
        "id": 896856943,
        "updated_at": "2026-12-17T17:03:18Z",
        "bytes": 22156343,
        "sha256": "2630195f81ef6ddbcc163fd9167eff2ea7a6a0a2bfc38fefbaaa59e7f5897321",
    },
}


def read_schedule(path):
    games, scores, venues = [], [], {}
    with path.open(newline="") as file:
        for raw in csv.DictReader(file):
            season = int(raw["season"])
            if season not in SEASONS or raw["game_type"] != "REG":
                continue
            game, week = raw["game_id"], int(raw["week"])
            kickoff = (
                datetime.fromisoformat(f"{raw['gameday']}T{raw['gametime']}")
                .replace(tzinfo=ZoneInfo("America/New_York"))
                .astimezone(UTC)
            )
            home, away = (
                FRANCHISES.get(raw[f"{side}_team"], raw[f"{side}_team"])
                for side in ("home", "away")
            )
            if raw["location"] not in ("Home", "Neutral"):
                raise CoverageError(f"Invalid venue for {game}.")
            games.append(Fixture(game, season, week, kickoff, home, away))
            scores.append(
                Score(game, home, away, int(raw["home_score"]), int(raw["away_score"]))
            )
            venues[game] = raw["location"]
    fixtures = fixtures_by_game(games)
    for season in SEASONS:
        current = [g for g in games if g.season == season]
        teams = defaultdict(int)
        for item in current:
            teams[item.home] += 1
            teams[item.away] += 1
        if (
            len(teams) != 32
            or set(teams.values()) != {17}
            or {g.week for g in current} != set(range(1, 19))
        ):
            raise CoverageError(
                f"Missing full regular-season schedule or unexpected keys in {season}."
            )
    return fixtures, scores, venues


def read_plays(directory, fixtures):
    for season, description in ASSETS.items():
        path = directory / f"play_by_play_{season}.parquet"
        if fingerprint(path) != {k: description[k] for k in ("bytes", "sha256")}:
            raise CoverageError(f"The pinned {season} play asset differs.")
        raw = pl.read_parquet(path, columns=REVIEW_FIELDS)
        if set(raw["season"]) != {season} or raw["season_type"].null_count():
            raise CoverageError(
                f"Unexpected play source season or missing season type in {season}."
            )
        events = raw.filter(pl.col("season_type") == "REG")
        if events.select("game_id", "play_id").n_unique() != events.height:
            raise CoverageError("Duplicate play key in the restricted source.")
        events = (
            events.with_columns(
                pl.col(team).cast(pl.String).replace(FRANCHISES).alias(f"{role}_franchise")
                for team, role in TEAMS.items()
            )
            .with_columns(_disposition().alias("disposition"))
            .with_columns(
                pl.col("disposition")
                .replace_strict(FAMILIES, default=None)
                .alias("play_family")
            )
        )
        local = {game: row for game, row in fixtures.items() if row.season == season}
        observed = set(
            events.select("game_id", "week", "home_franchise", "away_franchise").iter_rows()
        )
        if observed != {(g.game, g.week, g.home, g.away) for g in local.values()}:
            raise CoverageError(f"Fixture, week or orientation mismatch in {season}.")
        failures = events.filter(pl.col("disposition") == "review")
        if failures.height:
            raise CoverageError(
                f"Frozen classifier leaves {failures.height} unresolved plays in {season}."
            )
        for game, play, off, defense, family, down, yards in (
            events.filter(pl.col("play_family").is_not_null())
            .select(
                "game_id",
                "play_id",
                "offense_franchise",
                "defense_franchise",
                "play_family",
                "down",
                "yards_gained",
            )
            .iter_rows()
        ):
            if play <= 0 or int(play) != play:
                raise CoverageError("Restricted source includes a malformed play ID.")
            yield Play(game, int(play), off, defense, family, int(down), yards)


def grouped(plays):
    totals = defaultdict(lambda: [0, 0.0])
    for row in plays:
        key = row.offense, row.defense, row.family, row.down
        totals[key][0] += 1
        totals[key][1] += row.yards
    return [list(key) + value for key, value in sorted(totals.items())]


def materialize(fixtures, scores, plays, venues, targets, quarantine, output):
    by_week = defaultdict(list)
    for game in targets:
        row = fixtures[game]
        by_week[row.season, row.week].append(row)
    all_rows = tuple(g for key, g in fixtures.items() if key not in quarantine)
    manifest, calendar = {}, {}
    for slate, batch in sorted(by_week.items()):
        stamp = slate_cutoff(batch)
        y, w = slate
        calendar[f"{y}-W{w:02}"] = {item.game: stamp.isoformat() for item in batch}
        for policy in POLICIES:
            chosen = eligible_games(all_rows, policy, y, w, stamp)
            ordered = sorted(chosen)
            recent = defaultdict(list)
            for game in sorted(chosen, key=lambda g: (-fixtures[g].kickoff.timestamp(), g)):
                for team in (fixtures[game].home, fixtures[game].away):
                    if len(recent[team]) < 8:
                        recent[team].append(game)
            focal = {team: recent[team] for row in batch for team in (row.home, row.away)}
            if any(len(keys) != 8 for keys in focal.values()) or chosen & {
                r.game for r in batch
            }:
                raise CoverageError(f"Missing eight earlier games for {policy} {slate}.")
            payload = {
                "policy": policy,
                "cutoff": stamp.isoformat(),
                "season": y,
                "week": w,
                "targets": [
                    [g.game, g.home, g.away, venues[g.game]]
                    for g in sorted(batch, key=lambda r: r.game)
                ],
                "history": [
                    [
                        g,
                        fixtures[g].season,
                        fixtures[g].week,
                        fixtures[g].kickoff.isoformat(),
                        fixtures[g].home,
                        fixtures[g].away,
                        venues[g],
                        *scores(g),
                    ]
                    for g in ordered
                ],
                "focal": focal,
                "plays": {g: plays[g] for keys in focal.values() for g in keys},
            }
            name = f"{policy}-{y}-W{w:02}.json"
            path = output / "history" / name
            write_record(path, payload)
            manifest[name] = fingerprint(path)
    return manifest, calendar


def intake(directory, output=ROOT):
    verify_gate()
    output.mkdir(mode=0o700, exist_ok=False)
    sources = {
        "schedule_commit": SCHEDULE_REVISION,
        "schedule_capture": fingerprint(directory / "schedule-input.csv"),
        "asset_scope": ASSETS,
    }
    if sources["schedule_capture"]["sha256"] != SCHEDULE_DIGEST:
        raise CoverageError("The immutable fixture capture differs.")
    write_record(output / "source_lock.json", sources)
    targets, raw_scores, venues = read_schedule(directory / "schedule-input.csv")
    scores, plays = check_source_rows(targets, raw_scores, read_plays(directory, targets))
    target_scores = {g: [r.home_points, r.away_points] for g, r in scores.items()}
    plays = {g: grouped(rows) for g, rows in plays.items()}
    snapshot = verified_a06()
    quarantine = set(read_json(REDUCED / "summary.json")["quarantined_games"])
    with (
        closing(readonly(snapshot / "inputs.sqlite3")) as inputs,
        closing(readonly(snapshot / "results.sqlite3")) as historical,
    ):
        cand = CandidateInputs(inputs, historical, snapshot.name)
        history = {}
        for g, y, w, kick, h, a, site in inputs.execute(
            "SELECT game_id,season,week,kickoff_utc,home_franchise,away_franchise,location FROM games"
        ):
            history[g] = Fixture(g, y, w, datetime.fromisoformat(kick), h, a)
            venues[g] = site
        if history.keys() & targets.keys():
            raise CoverageError("Reserved fixtures overlap A06.")
        first = [g for g in targets.values() if (g.season, g.week) == (2024, 1)]
        for policy in POLICIES:
            fitted = read_json(FREEZE / f"{policy}.json")["training"]
            eligible = eligible_games(history.values(), policy, 2024, 1, slate_cutoff(first))
            if any(
                g not in eligible
                or g in quarantine
                or datetime.fromisoformat(stamp) >= slate_cutoff(first)
                for g, stamp in fitted
            ):
                raise CoverageError(
                    "Frozen A06 rows are ineligible at the first reserved cutoff."
                )
        all_fixtures = history | targets

        def score(game):
            return cand.score(game) if game in history else target_scores[game]

        receipts, calendar = materialize(
            all_fixtures, score, cand.plays | plays, venues, targets, quarantine, output
        )
    label_path = output / "restricted-labels" / "scores.json"
    write_record(label_path, target_scores)
    coverage = {
        "status": "verified",
        "source_lock": fingerprint(output / "source_lock.json"),
        "fit_seal": fingerprint(FREEZE / "fit_seal.json"),
        "calendar": calendar,
        "history": receipts,
        "labels": fingerprint(label_path),
        "games": len(targets),
        "weeks": len(calendar),
    }
    write_record(output / "coverage.json", coverage | {"snapshot": snapshot_id(coverage)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        intake(args.directory)
    except Exception as exc:
        if ROOT.is_dir():
            write_record(
                ROOT / "intake_failure.json",
                {
                    "status": "blocked",
                    "reason": str(exc),
                    "recorded_at_utc": datetime.now(UTC).isoformat(),
                },
            )
        raise


if __name__ == "__main__":
    main()

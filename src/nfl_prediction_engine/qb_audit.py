"""Audit quarterback attribution and dated archive coverage without game labels."""

import argparse
import csv
import re
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

import polars as pl

from .audit_inputs import CACHE, YEARS, cache_file
from .baseline import write_record
from .history import HISTORY, sources
from .p01 import A06, CoverageError, verified_a06
from .play_review import REVIEW_FIELDS, classify_plays
from .rds import read_regular_plays
from .retrospective import fingerprint, readonly
from .timing import POLICIES, install
from .xgboost_controls import read_json

FIELDS = ["passer_player_id", "passer_id", "rusher_player_id", "complete_pass", "interception"]
IDENTITY = re.compile(r"00-\d{7}")
RECONCILIATION = Path("artifacts/epa_success_rate/reconciliation-02")


def valid_attempt(passer, complete, intercepted):
    return bool(
        passer
        and IDENTITY.fullmatch(passer)
        and complete in (0, 1)
        and intercepted in (0, 1)
        and complete + intercepted <= 1
    )


def pinned_plays(inputs):
    all_attempts, seasons = defaultdict(dict), {}
    for year in sorted(YEARS):
        expected = {
            (game, play): (family, team)
            for game, play, family, team in inputs.execute(
                """SELECT game_id,play_id,disposition,offense_franchise FROM events
                   JOIN games USING(game_id) WHERE season=? AND play_family IS NOT NULL""",
                (year,),
            )
        }
        counts = Counter()
        projected = (
            pl.scan_parquet(CACHE / f"play_by_play_{year}.parquet")
            .filter((pl.col("season") == year) & (pl.col("season_type") == "REG"))
            .select("game_id", "play_id", *FIELDS)
            .collect()
        )
        for game, play, passer, parsed, rusher, complete, intercepted in projected.iter_rows():
            item = expected.pop((game, play), None)
            if item is None:
                continue
            disposition, team = item
            counts[disposition] += 1
            if disposition == "pass":
                eligible = valid_attempt(passer, complete, intercepted)
                counts["valid_attempt"] += eligible
                counts["passer_id_present"] += bool(passer and IDENTITY.fullmatch(passer))
                counts["parsed_passer_disagreement"] += bool(
                    parsed and passer and parsed != passer
                )
                counts["completion_interception_valid"] += int(
                    complete in (0, 1) and intercepted in (0, 1) and complete + intercepted <= 1
                )
                all_attempts[game][int(play)] = (
                    team,
                    passer if eligible else None,
                    complete,
                    intercepted,
                )
            if disposition == "sack":
                counts["sack_passer_id_present"] += bool(passer and IDENTITY.fullmatch(passer))
            if disposition == "scramble":
                counts["scramble_rusher_id_present"] += bool(
                    rusher and IDENTITY.fullmatch(rusher)
                )
        if expected:
            raise CoverageError(f"Missing pinned QB play keys in {year}.")
        seasons[str(year)] = dict(counts)
    return all_attempts, seasons


def archives(attempts, fixtures):
    with HISTORY.open() as handle:
        definitions = sources(list(csv.DictReader(handle)))
    vintages, receipts = defaultdict(list), {}
    fields = list(dict.fromkeys([*REVIEW_FIELDS, *FIELDS]))
    for path, url, meta in definitions:
        cache_file(path, url, meta, fetch=False)
        year = int(meta["season"])
        stamp = max(datetime.fromisoformat(meta[k]) for k in ("published_at", "updated_at"))
        raw = read_regular_plays(path, fields)
        if set(raw["season"]) != {year}:
            raise CoverageError(f"Unexpected archive season in {path.name}.")
        shape = (
            classify_plays(raw)
            .select("game_id", "play_id", "disposition", "offense_franchise")
            .join(
                raw.select("game_id", "play_id", *FIELDS),
                on=["game_id", "play_id"],
                validate="1:1",
            )
        )
        copies = defaultdict(dict)
        for game, play, _, team, passer, _, _, complete, intercepted in shape.filter(
            pl.col("disposition") == "pass"
        ).iter_rows():
            if game not in fixtures or fixtures[game][0] != year:
                raise CoverageError(f"Unexpected archived QB game in {path.name}.")
            copies[game][int(play)] = (team, passer, complete, intercepted)
        usable = {
            game
            for game, plays in copies.items()
            if {item[0] for item in plays.values()} == set(fixtures[game][3:5])
            and all(valid_attempt(*item[1:]) for item in plays.values())
            and fixtures[game][2] < stamp
        }
        exact = {game for game in usable if copies[game] == attempts[game]}
        vintages[year].append((stamp, usable, exact))
        receipts[path.stem] = {
            "season": year,
            "timestamp_utc": stamp.isoformat(),
            "two_team_usable_games": len(usable),
            "exact_games": len(exact),
        }
    return vintages, receipts


def proxies(attempts):
    by_team, bad = defaultdict(Counter), Counter()
    for game, plays in attempts.items():
        for team, passer, _, _ in plays.values():
            if passer is None:
                bad[game, team] += 1
            else:
                by_team[game, team][passer] += 1
    return by_team, bad


def previous_leader(counts, invalid):
    if not counts:
        return None
    passer, observed = counts.most_common(1)[0]
    return passer if observed * 2 > counts.total() + invalid else None


def forecast_coverage(inputs, fixtures, attempts, vintages):
    install(inputs, A06)
    by_team, invalid = proxies(attempts)
    with (CACHE / "schedule.csv").open() as handle:
        starter = {
            (row["game_id"], side): row[f"{side}_qb_id"]
            for row in csv.DictReader(handle)
            if row["game_id"] in fixtures
            for side in ("home", "away")
        }
    reference = read_json(RECONCILIATION / "reduced_rows.json")
    counts = defaultdict(Counter)
    for policy in POLICIES:
        for year, week, stamp in inputs.execute(
            """SELECT DISTINCT season,week,cutoff_utc FROM timing_targets
               WHERE policy=? AND season>2010 ORDER BY season,week""",
            (policy,),
        ):
            cutoff = datetime.fromisoformat(stamp)
            histories = defaultdict(list)
            for (game,) in inputs.execute(
                """SELECT h.game_id FROM timing_history h JOIN games g USING(game_id)
                   WHERE h.policy=? AND h.forecast_season=? AND h.forecast_week=?
                   ORDER BY g.kickoff_utc DESC,h.game_id""",
                (policy, year, week),
            ):
                game_year, game_week, kickoff, home, away = fixtures[game]
                if (game_year, game_week) >= (year, week) or kickoff >= cutoff:
                    raise CoverageError("A future game entered the QB history audit.")
                for team in (home, away):
                    if len(histories[team]) < 8:
                        histories[team].append(game)
            available, exact = set(), set()
            for copies in vintages.values():
                latest = max(
                    (v for v in copies if v[0] <= cutoff), default=None, key=lambda row: row[0]
                )
                if latest:
                    available.update(latest[1])
                    exact.update(latest[2])
            slate = defaultdict(list)
            for (game,) in inputs.execute(
                "SELECT game_id FROM timing_targets WHERE policy=? AND season=? AND week=?",
                (policy, year, week),
            ):
                strata = [(policy, "full", str(year))]
                if game in reference:
                    strata.append((policy, "reduced", str(year)))
                home, away = fixtures[game][3:5]
                focal = set(histories[home] + histories[away])
                if any(len(histories[team]) != 8 for team in (home, away)):
                    raise CoverageError("Incomplete frozen QB focal history.")
                if game in reference and reference[game]["ep_scopes"][policy]["focal"] != {
                    "home": histories[home],
                    "away": histories[away],
                }:
                    raise CoverageError("QB histories disagree with the matched EPA cohort.")
                combined = Counter(
                    targets=1,
                    archive_targets=focal <= available,
                    exact_archive_targets=focal <= exact,
                )
                for side, team in (("home", home), ("away", away)):
                    history = histories[team]
                    latest = history[0], team
                    leader = previous_leader(by_team[latest], invalid[latest])
                    enough = (
                        leader is not None
                        and sum(by_team[g, team][leader] for g in history) >= 30
                    )
                    compared = bool(leader and IDENTITY.fullmatch(starter[game, side]))
                    combined.update(
                        {
                            "sides": 1,
                            "sides_with_leader": leader is not None,
                            "sides_with_30_attempts": enough,
                            "sides_with_incomplete_attribution": any(
                                invalid[g, team] for g in history
                            ),
                            "sides_without_valid_rate_denominator": not any(
                                by_team[g, team].total() for g in history
                            ),
                            "reference_sides": compared,
                            "reference_agreements": compared and leader == starter[game, side],
                        }
                    )
                for key in strata:
                    counts[key].update(combined)
                    slate[key].append(combined["archive_targets"])
            for key, flags in slate.items():
                counts[key].update({"weeks": 1, "archive_complete_weeks": all(flags)})
    schedule_ids = {
        "sides": len(starter),
        "gsis_starter_ids": sum(bool(IDENTITY.fullmatch(value)) for value in starter.values()),
    }
    return {" ".join(key): value for key, value in sorted(counts.items())}, schedule_ids


def audit():
    snapshot = verified_a06()
    with closing(readonly(snapshot / "inputs.sqlite3")) as inputs:
        fixtures = {
            game: (year, week, datetime.fromisoformat(kickoff), home, away)
            for game, year, week, kickoff, home, away in inputs.execute(
                "SELECT game_id,season,week,kickoff_utc,home_franchise,away_franchise FROM games"
            )
        }
        if {fixture[0] for fixture in fixtures.values()} != set(YEARS):
            raise CoverageError("Unexpected season in QB source audit.")
        attempts, seasons = pinned_plays(inputs)
        vintages, receipts = archives(attempts, fixtures)
        coverage, starters = forecast_coverage(inputs, fixtures, attempts, vintages)
    return {
        "snapshot": A06,
        "manifest": fingerprint(snapshot / "manifest.json"),
        "reduced_cohort": fingerprint(RECONCILIATION / "reduced_rows.json"),
        "read_game_labels": False,
        "fits": 0,
        "source_seasons": seasons,
        "archive_receipts": receipts,
        "forecast_coverage": coverage,
        "schedule_starters": starters,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    write_record(parser.parse_args().output, audit())


if __name__ == "__main__":
    main()

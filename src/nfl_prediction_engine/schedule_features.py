"""Build and audit prior-opponent features on the pinned retrospective calendar."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from functools import cache
from math import isfinite
from pathlib import Path
from statistics import mean

import numpy as np

from .baseline import write_record
from .dynamic_scoring import scoring_design
from .fold_audit import key_hash
from .p01 import FAMILIES, LOOKBACK, ROLES, CandidateInputs, CoverageError, checked_feature_week
from .p01_scoring import Week
from .timing import POLICIES

WINDOW = timedelta(days=365)
PENALTY = 8
SIDES = ("home", "away")
GROUPS = {
    "schedule_strength": tuple(f"{side}_opponent_strength" for side in SIDES),
    "adjusted_margin": tuple(f"{side}_adjusted_margin" for side in SIDES),
    "adjusted_passing": tuple(
        f"{side}_adjusted_pass_{role}" for side in SIDES for role in ROLES
    ),
    "adjusted_rushing": tuple(
        f"{side}_adjusted_run_{role}" for side in SIDES for role in ROLES
    ),
    "margin_above_expectation": tuple(f"{side}_margin_above_expectation" for side in SIDES),
}


@dataclass(frozen=True)
class Fixture:
    season: int
    week: int
    kickoff: datetime
    cutoff: str
    home: str
    away: str
    location: str

    @property
    def slate(self) -> Week:
        return self.season, self.week

    @property
    def venue(self) -> int:
        if self.location not in ("Home", "Neutral") or self.home == self.away:
            raise CoverageError("Invalid rating fixture orientation.")
        return int(self.location == "Home")


def history_keys(fixtures: dict[str, Fixture], slate: Week, cutoff: datetime, policy: str):
    lag = POLICIES[policy]
    year, week = slate
    return sorted(
        (
            game
            for game, row in fixtures.items()
            if row.kickoff < cutoff
            and (row.season < year or (row.season == year and row.week < week - lag))
        ),
        key=lambda game: (-fixtures[game].kickoff.timestamp(), game),
    )


def rating_window(keys: list[str], fixtures: dict[str, Fixture], cutoff: datetime) -> list[str]:
    return [game for game in keys if cutoff - WINDOW <= fixtures[game].kickoff < cutoff]


def ridge(design: np.ndarray, outcomes: np.ndarray, weights: np.ndarray, penalty: np.ndarray):
    weighted = design.T * weights
    return np.linalg.solve(weighted @ design + np.diag(penalty), weighted @ outcomes)


@dataclass(frozen=True)
class Efficiency:
    offense: dict[str, float]
    defense: dict[str, float]
    venue: float
    rows: int


@dataclass(frozen=True)
class Ratings:
    strength: dict[str, float]
    venue: float
    efficiency: dict[str, Efficiency]


def read_plays(fixture: Fixture, grouped: list) -> dict:
    if not grouped:
        raise CoverageError("Source game is missing verified classified plays.")
    counts = Counter()
    yards = defaultdict(float)
    for offense, defense, family, down, count, gain in grouped:
        if (
            {offense, defense} != {fixture.home, fixture.away}
            or family not in FAMILIES
            or down not in (1, 2, 3, 4)
            or count <= 0
            or gain is None
            or not isfinite(gain)
        ):
            raise CoverageError("Invalid source game play group.")
        counts[offense, family] += count
        yards[offense, family] += gain
    return {key: (count, yards[key]) for key, count in counts.items()}


def margin_ratings(games: list[Fixture], scores: list):
    teams = sorted({team for row in games for team in (row.home, row.away)})
    if not games:
        return {}, 0.0
    index = {team: position for position, team in enumerate(teams)}
    n = len(teams)
    design = np.zeros((len(games), n + 1))
    for i, row in enumerate(games):
        design[i, index[row.home]] = 1
        design[i, index[row.away]] = -1
        design[i, n] = row.venue
    margins = np.array([home - away for home, away in scores])
    ratings = ridge(design, margins, np.ones(len(games)), np.full(n + 1, PENALTY))
    return dict(zip(teams, ratings[:n], strict=True)), float(ratings[n])


def fit_ratings(games: list[Fixture], scores: list, plays: list[dict]) -> Ratings:
    strength, venue = margin_ratings(games, scores)
    if not games:
        return Ratings(
            strength, venue, {family: Efficiency({}, {}, 0.0, 0) for family in FAMILIES}
        )
    teams = sorted(strength)
    n = len(teams)
    side_design = scoring_design([(row.home, row.away, row.location) for row in games], teams)
    side_design[:, 1] *= 2  # The schedule protocol uses +1 and -1 for offensive venue.
    penalty = np.full(2 * n + 2, PENALTY)
    penalty[0] = 0
    efficiencies = {}
    for family in FAMILIES:
        played = np.array(
            [
                counts.get((team, family), (0, 0.0))
                for row, counts in zip(games, plays, strict=True)
                for team in (row.home, row.away)
            ]
        )
        populated = played[:, 0] > 0
        if not populated.any():
            efficiencies[family] = Efficiency({}, {}, 0.0, 0)
            continue
        counts, yards = played[populated].T
        fit = ridge(side_design[populated], yards / counts, counts / counts.mean(), penalty)
        efficiencies[family] = Efficiency(
            dict(zip(teams, fit[2 : 2 + n], strict=True)),
            dict(zip(teams, fit[2 + n :], strict=True)),
            float(fit[1]),
            len(counts),
        )
    return Ratings(strength, venue, efficiencies)


def adjusted_game(
    fixture: Fixture, focal: str, scores: tuple[int, int], plays: dict, ratings: Ratings
):
    if focal not in (fixture.home, fixture.away):
        raise CoverageError("Focal franchise did not play this source game.")
    home = focal == fixture.home
    opponent = fixture.away if home else fixture.home
    v = fixture.venue if home else -fixture.venue
    margin = (scores[0] - scores[1]) * (1 if home else -1)
    strength = ratings.strength.get(opponent, 0.0)
    adjusted = margin + strength - v * ratings.venue
    values = {
        "opponent_strength": strength,
        "adjusted_margin": adjusted,
        "margin_above_expectation": adjusted - ratings.strength.get(focal, 0.0),
    }
    rates = {}
    for family, estimates in ratings.efficiency.items():
        count, yards = plays.get((focal, family), (0, 0.0))
        rates[family, "offense"] = (
            count,
            yards - count * (estimates.defense.get(opponent, 0.0) + v * estimates.venue),
        )
        count, yards = plays.get((opponent, family), (0, 0.0))
        rates[family, "defense"] = (
            count,
            yards - count * (estimates.offense.get(opponent, 0.0) - v * estimates.venue),
        )
    return values, rates


def aggregate(games: list) -> dict:
    if len(games) != LOOKBACK:
        raise CoverageError("Require eight distinct focal source games.")
    combined = {key: mean(values[key] for values, _ in games) for key in games[0][0]}
    for family in FAMILIES:
        for role in ROLES:
            counts, yards = zip(*(rates[family, role] for _, rates in games), strict=True)
            if not sum(counts):
                raise CoverageError(f"Zero eight-game denominator for {family} {role}.")
            combined[f"adjusted_{family}_{role}"] = sum(yards) / sum(counts)
    if not all(isfinite(value) for value in combined.values()):
        raise CoverageError("Nonfinite schedule feature.")
    return combined


def prepare_features(candidate: CandidateInputs, timing: list[dict], folder: Path, policy: str):
    fixtures = {
        game: Fixture(
            season, week, datetime.fromisoformat(kickoff), cutoff, home, away, location
        )
        for game, season, week, kickoff, cutoff, home, away, location in candidate.inputs.execute(
            """SELECT game_id,season,week,kickoff_utc,cutoff_utc,home_franchise,away_franchise,location
               FROM targets"""
        )
    }

    @cache
    def plays(game):
        return read_plays(fixtures[game], candidate.plays.get(game))

    evidence = {(row["season"], row["week"]): row for row in timing if row["policy"] == policy}

    @cache
    def eligible(slate):
        row = evidence[slate]
        cutoff = datetime.fromisoformat(row["cutoff_utc"])
        keys = history_keys(fixtures, slate, cutoff, policy)
        if key_hash(frozenset(keys)) != row["history_keys_sha256"]:
            raise CoverageError(f"Independent source history differs for {policy} {slate}.")
        return keys

    checks = Counter()

    @cache
    def rating(slate):
        cutoff = evidence[slate]["cutoff_utc"]
        keys = rating_window(eligible(slate), fixtures, datetime.fromisoformat(cutoff))
        estimates = fit_ratings(
            [fixtures[game] for game in keys],
            [candidate.score(game) for game in keys],
            [plays(game) for game in keys],
        )
        family_rows = {family: value.rows for family, value in estimates.efficiency.items()}
        team_games = Counter(
            team for game in keys for team in (fixtures[game].home, fixtures[game].away)
        )
        if slate[0] > 2010 and (not keys or not all(family_rows.values())):
            raise CoverageError(f"Missing non-warm-up rating history for {policy} {slate}.")
        checks["rating_cutoffs"] += 1
        checks["rating_cutoffs_under_eight_games"] += len(keys) < LOOKBACK
        checks["empty_margin_histories"] += not keys
        for family, count in family_rows.items():
            checks[f"empty_{family}_ratings"] += not count
        write_record(
            folder / "ratings" / f"{slate[0]}-W{slate[1]:02}.json",
            {
                "policy": policy,
                "cutoff_utc": cutoff,
                "history_keys": keys,
                "window_games": len(keys),
                "family_rows": family_rows,
                "team_games": dict(team_games),
            },
        )
        return estimates

    @cache
    def contribution(game, team):
        source = fixtures[game]
        estimated = rating(source.slate)
        values, rates = adjusted_game(
            source, team, candidate.score(game), plays(game), estimated
        )
        opponent = source.away if team == source.home else source.home
        checks["source_team_games"] += 1
        checks["unseen_focal_strength"] += team not in estimated.strength
        checks["unseen_opponent_strength"] += opponent not in estimated.strength
        for (family, role), (count, _) in rates.items():
            effects = estimated.efficiency[family]
            known = effects.defense if role == "offense" else effects.offense
            checks[f"zero_play_{family}_{role}"] += not count
            checks[f"unseen_opponent_{family}_{role}"] += opponent not in known
        return values, rates

    features = {}
    for slate, row in evidence.items():
        if slate[0] <= 2010:
            continue
        expected = defaultdict(list)
        for game in eligible(slate):
            fixture = fixtures[game]
            for team in (fixture.home, fixture.away):
                if len(expected[team]) < LOOKBACK:
                    expected[team].append((game, fixture.home, fixture.away))
        if dict(expected) != candidate.history(policy, *slate):
            raise CoverageError(f"Focal histories differ from B for {policy} {slate}.")
        histories = {}
        rows, failures = checked_feature_week(candidate, row, histories=histories)
        if failures:
            raise CoverageError(
                f"Baseline coverage failed for {policy} {slate}: {failures[:3]}"
            )
        for key, base in rows.items():
            target = fixtures[key.game_id]
            if key.cutoff_utc != target.cutoff:
                raise CoverageError(f"Focal cutoff differs for {key.game_id}.")
            additions = {}
            for side, team in zip(SIDES, (target.home, target.away), strict=True):
                source_keys = [game for game, _, _ in expected[team]]
                if (
                    histories[key.game_id][side] != source_keys
                    or len(set(source_keys)) != LOOKBACK
                ):
                    raise CoverageError(f"Unexpected ordered focal history for {key.game_id}.")
                values = aggregate([contribution(game, team) for game in source_keys])
                additions.update({f"{side}_{name}": value for name, value in values.items()})
            features[key] = replace(base, values=base.values | additions)
        write_record(
            folder / "focal_histories" / f"{slate[0]}-W{slate[1]:02}.json",
            {
                "policy": policy,
                "cutoff_utc": row["cutoff_utc"],
                "games": histories,
            },
        )
    write_record(folder / "coverage.json", dict(checks))
    return features

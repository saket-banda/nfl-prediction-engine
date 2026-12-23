"""Build unscaled P01 candidates and audit chronological joins on revised A06 data."""

import csv
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
from functools import cache
from math import isfinite
from pathlib import Path

from .fold_audit import WARMUP, key_hash
from .retrospective import build, readonly
from .timing import POLICIES, paired_report

A06 = "a38bed5bb004d0366260aa0ecc1b97b68450199506ad6d625a807ffe6a4beb2a"
OUTER_START = 2017
RECENT_START = 2022
LOOKBACK = 8
SUBGROUP_MIN = 30
FAMILIES = ("pass", "run")
ROLES = ("offense", "defense")


@dataclass(frozen=True)
class FeatureKey:
    snapshot: str
    policy: str
    game_id: str
    cutoff_utc: str


@dataclass(frozen=True)
class FeatureRow:
    key: FeatureKey
    values: Mapping[str, float]
    fallbacks: tuple[str, ...]


class CoverageError(ValueError):
    """Required feature or join data are missing or invalid."""


def result_score(results: sqlite3.Connection, game_id: str) -> tuple[int, int]:
    rows = results.execute(
        "SELECT home_score, away_score FROM results WHERE game_id=?", (game_id,)
    ).fetchall()
    if len(rows) != 1 or any(type(x) is not int or x < 0 for x in rows[0]):
        raise CoverageError(f"Missing, duplicate or invalid score for {game_id}.")
    return rows[0]


class CandidateInputs:
    """Read eligible historical scores and pool eligible plays by game and role."""

    def __init__(self, inputs: sqlite3.Connection, results: sqlite3.Connection, version: str):
        for db in (inputs, results):
            if db.execute("SELECT * FROM snapshot").fetchall() != [
                (version, "retrospective", "revised_only")
            ]:
                raise ValueError("Require matching retrospective snapshots.")
        self.inputs = inputs
        self.version = version

        @cache
        def score(game_id: str) -> tuple[int, int]:
            return result_score(results, game_id)

        self.score = score
        self.team_form = cache(self._team_form)
        self.plays = defaultdict(list)
        for game, off, defense, family, down, count, yards in inputs.execute(
            """SELECT game_id, offense_franchise, defense_franchise, play_family, down,
                      COUNT(*), SUM(yards_gained)
               FROM events WHERE play_family IS NOT NULL
               GROUP BY game_id, offense_franchise, defense_franchise, play_family, down"""
        ):
            self.plays[game].append((off, defense, family, down, count, yards))

    def history(self, policy: str, season: int, week: int) -> dict:
        by_team = defaultdict(list)
        for game, home, away in self.inputs.execute(
            """SELECT h.game_id, g.home_franchise, g.away_franchise
               FROM timing_history h JOIN games g USING (game_id)
               WHERE h.policy=? AND h.forecast_season=? AND h.forecast_week=?
               ORDER BY g.kickoff_utc DESC, h.game_id""",
            (policy, season, week),
        ):
            for team in (home, away):
                if len(by_team[team]) < LOOKBACK:
                    by_team[team].append((game, home, away))
        return by_team

    def _team_form(
        self, team: str, history: tuple, weights: tuple[float, ...] | None = None
    ) -> tuple[dict[str, float], tuple[str, ...]]:
        if len(history) != LOOKBACK or len({game for game, _, _ in history}) != LOOKBACK:
            raise CoverageError(f"Require {LOOKBACK} distinct games for {team}.")
        margin = 0
        totals = defaultdict(float)
        counts = Counter()
        game_weights = (1,) * LOOKBACK if weights is None else weights
        for (game, home, away), weight in zip(history, game_weights, strict=True):
            home_score, away_score = self.score(game)
            margin += weight * (
                home_score - away_score if team == home else away_score - home_score
            )
            if game not in self.plays:
                raise CoverageError(f"Missing eligible plays for {game}.")
            for offense, defense, family, down, count, yards in self.plays[game]:
                if {offense, defense} != {home, away} or yards is None or not isfinite(yards):
                    raise CoverageError(f"Invalid eligible play group for {game}.")
                role = "offense" if team == offense else "defense"
                key = (family, role, down)
                counts[key] += weight * count
                totals[key] += weight * yards

        values = {"point_margin": margin / sum(game_weights)}
        fallbacks = []
        for family in FAMILIES:
            for role in ROLES:
                name = f"{family}_{role}"
                by_down = [
                    (counts[family, role, d], totals[family, role, d]) for d in range(1, 5)
                ]
                count = sum(n for n, _ in by_down)
                if not count:
                    raise CoverageError(f"Zero qualifying {name} plays for {team}.")
                parent = values[f"{name}_yp"] = sum(y for _, y in by_down) / count
                if weights is not None:
                    continue
                for subgroup, downs in (("early", by_down[:2]), ("first", by_down[:1])):
                    column = f"{name}_{subgroup}_delta"
                    count = sum(n for n, _ in downs)
                    if count < SUBGROUP_MIN:
                        fallbacks.append(column)
                        average = parent
                    else:
                        average = sum(y for _, y in downs) / count
                    values[column] = average - parent
                    parent = average
        if not all(isfinite(value) for value in values.values()):
            raise CoverageError(f"Non-finite feature value for {team}.")
        return values, tuple(fallbacks)

    def features(
        self,
        policy: str,
        season: int,
        week: int,
        *,
        weights: tuple[float, ...] | None = None,
        histories: dict | None = None,
    ):
        history = self.history(policy, season, week)
        for game, cutoff, home, away, location in self.inputs.execute(
            """SELECT game_id, cutoff_utc, home_franchise, away_franchise, location
               FROM timing_targets WHERE policy=? AND season=? AND week=? ORDER BY game_id""",
            (policy, season, week),
        ):
            key = FeatureKey(self.version, policy, game, cutoff)
            try:
                if season <= WARMUP or location not in ("Home", "Neutral"):
                    raise CoverageError("Invalid P01 target season or location.")
                values = {"neutral_site": int(location == "Neutral")}
                applied = []
                selected = {}
                for side, team in (("home", home), ("away", away)):
                    team_history = tuple(history[team])
                    selected[side] = [game for game, _, _ in team_history]
                    form, fallbacks = self.team_form(team, team_history, weights)
                    values.update({f"{side}_{name}": value for name, value in form.items()})
                    applied.extend(f"{side}_{name}" for name in fallbacks)
                if histories is not None:
                    histories[game] = selected
                yield key, FeatureRow(key, values, tuple(applied)), None
            except CoverageError as error:
                yield key, None, str(error)

    def training_rows(
        self, policy: str, season: int, week: int, features: Mapping[FeatureKey, FeatureRow]
    ):
        """Use the fit week for label eligibility and the source week for feature lookup."""
        seen = set()
        for game, fit_cutoff, own_cutoff in self.inputs.execute(
            """SELECT h.game_id, h.cutoff_utc, t.cutoff_utc
               FROM timing_result_keys h
               LEFT JOIN timing_targets t ON t.policy=h.policy AND t.game_id=h.game_id
                   AND (t.season,t.week)=(h.source_season,h.source_week)
               WHERE h.policy=? AND h.forecast_season=? AND h.forecast_week=?
               ORDER BY h.game_id""",
            (policy, season, week),
        ):
            if game in seen or own_cutoff is None or own_cutoff >= fit_cutoff:
                raise CoverageError(f"Invalid fitting boundary or duplicate key for {game}.")
            seen.add(game)
            key = FeatureKey(self.version, policy, game, own_cutoff)
            row = features.get(key)
            if row is None or row.key != key:
                raise CoverageError(f"Missing own-week feature row for {key}.")
            home, away = self.score(game)
            yield row, int(home > away)


def checked_feature_week(
    candidate: CandidateInputs,
    week: dict,
    *,
    weights: tuple[float, ...] | None = None,
    histories: dict | None = None,
):
    policy, season, number = (week[k] for k in ("policy", "season", "week"))
    rows = {}
    failures = []
    keys = set()
    for key, row, error in candidate.features(
        policy, season, number, weights=weights, histories=histories
    ):
        if key.game_id in keys:
            raise CoverageError(f"Duplicate feature key {key}.")
        keys.add(key.game_id)
        if error:
            failures.append((policy, season, number, key.game_id, key.cutoff_utc, error))
        else:
            rows[key] = row
    if key_hash(frozenset(keys)) != week["target_keys_sha256"]:
        raise CoverageError("Feature target keys differ from the audited timing calendar.")
    return rows, failures


def audit(inputs: sqlite3.Connection, results: sqlite3.Connection, version: str):
    weeks = [r for r in paired_report(inputs, results, version) if r["season"] > WARMUP]
    candidate = CandidateInputs(inputs, results, version)
    features = {}
    season_totals = defaultdict(Counter)
    failures = []
    for week in weeks:
        totals = season_totals[week["policy"], week["season"]]
        totals["weeks"] += 1
        totals["targets"] += week["targets"]
        rows, errors = checked_feature_week(candidate, week)
        if features.keys() & rows.keys():
            raise CoverageError("Feature key repeated across weeks.")
        features.update(rows)
        failures.extend(errors)
        totals["complete"] += len(rows)
        for row in rows.values():
            totals.update(row.fallbacks)

    if not failures:
        for week in weeks:
            policy, season, number = (week[k] for k in ("policy", "season", "week"))
            keys = frozenset(
                row.key.game_id
                for row, _ in candidate.training_rows(policy, season, number, features)
            )
            if (
                len(keys) != week["fitting_candidates"]
                or key_hash(keys) != week["fitting_keys_sha256"]
            ):
                raise CoverageError("Training join differs from the audited fitting keys.")
            season_totals[policy, season]["fitting_links"] += len(keys)
    return season_totals, failures


def verified_a06() -> Path:
    folder = build(verify_only=True)
    if folder.name != A06:
        raise ValueError("P01 requires the approved A06 snapshot.")
    return folder


def main() -> None:
    folder = verified_a06()
    with (
        closing(readonly(folder / "inputs.sqlite3")) as inputs,
        closing(readonly(folder / "results.sqlite3")) as results,
    ):
        totals, failures = audit(inputs, results, folder.name)
    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    columns = [
        f"{side}_{family}_{role}_{subgroup}_delta"
        for side in ("home", "away")
        for family in FAMILIES
        for role in ROLES
        for subgroup in ("early", "first")
    ]
    with (output / "p01_feature_coverage.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        fields = ["weeks", "targets", "complete", "fitting_links", *columns]
        writer.writerow(["study", "snapshot", "policy", "season", *fields])
        for (policy, season), counts in sorted(totals.items()):
            data = [counts[k] if k != "fitting_links" or not failures else "" for k in fields]
            writer.writerow(["retrospective", A06, policy, season, *data])
    with (output / "p01_coverage_failures.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            ["study", "snapshot", "policy", "season", "week", "game_id", "cutoff_utc", "reason"]
        )
        writer.writerows(("retrospective", A06, *row) for row in failures)
    if failures:
        raise CoverageError(f"P01 paused on {len(failures)} incomplete feature rows.")
    for policy in POLICIES:
        rows = {s: c for (p, s), c in totals.items() if p == policy}
        print(
            policy,
            f"complete={sum(c['complete'] for c in rows.values())}",
            f"outer={sum(c['complete'] for s, c in rows.items() if s >= OUTER_START)}",
            f"recent_subset={sum(c['complete'] for s, c in rows.items() if s >= RECENT_START)}",
            f"fitting_links={sum(c['fitting_links'] for c in rows.values())}",
            f"fallbacks={sum(c[k] for c in rows.values() for k in columns)}",
        )


if __name__ == "__main__":
    main()

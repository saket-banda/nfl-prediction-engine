"""Screen dynamic offense and defense scoring ratings against Model B on A06."""

from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path

import numpy as np

from .baseline import POLICY, write_record
from .fold_audit import key_hash
from .p01 import A06, OUTER_START, CandidateInputs, CoverageError, checked_feature_week
from .p01_logistic import fit_logistic
from .p01_selection import Groups, P01Study
from .team_form_comparison import run_cli, run_team_form
from .timing import paired_report

ARM = "DynamicScoring"
OUTPUT = Path("artifacts/dynamic_scoring")
HALF_LIVES = (120, 365)
TEAM_PENALTY = 8
NEW_COLUMNS = ("home_rating_points", "away_rating_points")


def scoring_design(games, teams):
    """One row per scoring side, in home then away order within each game."""
    team_index = {team: i for i, team in enumerate(teams)}
    n = len(teams)
    design = np.zeros((2 * len(games), 2 + 2 * n))
    design[:, 0] = 1
    for i, (home, away, location) in enumerate(games):
        if location not in ("Home", "Neutral") or home == away:
            raise CoverageError("Invalid game orientation in scoring rating.")
        for j, (offense, defense) in enumerate(((home, away), (away, home))):
            row = 2 * i + j
            design[row, 1] = (0.5 - j) if location == "Home" else 0
            if offense in team_index:
                design[row, 2 + team_index[offense]] = 1
            if defense in team_index:
                design[row, 2 + n + team_index[defense]] = 1
    return design


def expected_points(history, scores, age_days, targets, half_life):
    if len(history) != len(scores) or len(history) != len(age_days) or min(age_days) <= 0:
        raise CoverageError("Scoring ratings require aligned, strictly earlier games.")
    teams = sorted({team for game in history for team in game[:2]})
    design = scoring_design(history, teams)
    if not np.any(design[:, 1]):
        raise CoverageError("Scoring ratings require a non-neutral history game.")
    weights = np.repeat(np.exp2(-np.asarray(age_days) / half_life), 2)
    weighted = design.T * weights
    normal = weighted @ design
    diagonal = np.arange(2, normal.shape[0])
    normal[diagonal, diagonal] += TEAM_PENALTY
    coefficients = np.linalg.solve(normal, weighted @ np.asarray(scores).reshape(-1))
    return (scoring_design(targets, teams) @ coefficients).reshape(-1, 2)


class RatingGroups(Groups):
    @property
    def columns(self):
        return super().columns + NEW_COLUMNS


class RatingStudy(P01Study):
    def predict_fold(self, targets, training, labels, groups, penalty):
        return super().predict_fold(targets, training, labels, RatingGroups(), penalty)


def prepare_studies(inputs, results, folder, *, policy):
    timing = paired_report(inputs, results, A06)
    candidate = CandidateInputs(inputs, results, A06)
    features = {half_life: {} for half_life in HALF_LIVES}
    calendar = {}
    for slate in timing:
        season, week = slate["season"], slate["week"]
        if slate["policy"] != policy or season <= 2010:
            continue
        rows, failures = checked_feature_week(candidate, slate)
        if failures:
            raise CoverageError(f"Missing baseline features: {failures[:5]}")
        prior = inputs.execute(
            """SELECT g.game_id, g.home_franchise, g.away_franchise, g.location, g.kickoff_utc
               FROM timing_history h JOIN games g USING (game_id)
               WHERE h.policy=? AND h.forecast_season=? AND h.forecast_week=?
               ORDER BY g.game_id""",
            (policy, season, week),
        ).fetchall()
        history_keys = frozenset(game for game, *_ in prior)
        cutoff = datetime.fromisoformat(slate["cutoff_utc"])
        if (
            len(history_keys) != len(prior)
            or key_hash(history_keys) != slate["history_keys_sha256"]
        ):
            raise CoverageError(f"Scoring rating history differs for {season} W{week}.")
        ages = [
            (cutoff - datetime.fromisoformat(kickoff)).total_seconds() / 86_400
            for *_, kickoff in prior
        ]
        if not ages or min(ages) <= 0:
            raise CoverageError(f"Ineligible scoring rating history for {season} W{week}.")
        history = [game[1:4] for game in prior]
        scores = [candidate.score(game) for game, *_ in prior]
        target_games = {
            game: (home, away, location)
            for game, home, away, location in inputs.execute(
                """SELECT game_id, home_franchise, away_franchise, location
                   FROM timing_targets WHERE policy=? AND season=? AND week=?""",
                (policy, season, week),
            )
        }
        target_keys = {key.game_id: key.cutoff_utc for key in rows}
        if target_games.keys() != target_keys.keys() or history_keys & target_keys.keys():
            raise CoverageError(f"Invalid scoring rating targets for {season} W{week}.")
        targets = [target_games[key.game_id] for key in rows]
        for half_life, values in features.items():
            predictions = expected_points(history, scores, ages, targets, half_life)
            for (key, row), probabilities in zip(rows.items(), predictions, strict=True):
                values[key] = replace(
                    row, values=row.values | dict(zip(NEW_COLUMNS, probabilities, strict=True))
                )
        write_record(
            folder / "rating_histories" / f"{season}-W{week:02}.json",
            {
                "cutoff_utc": slate["cutoff_utc"],
                "games": len(prior),
                "history_keys_sha256": key_hash(history_keys),
            },
        )
        if season >= OUTER_START - 3:
            calendar[season, week] = target_keys
    return {
        half_life: RatingStudy(candidate, rows, policy, fit_logistic)
        for half_life, rows in features.items()
    }, calendar


def run_dynamic_scoring(run_id, revision, folder, *, policy=POLICY):
    run_team_form(
        run_id,
        revision,
        folder,
        arm=ARM,
        approval="Owner renewed model optimization on pinned A06 at bf49967",
        prepare=partial(prepare_studies, policy=policy),
        policy=policy,
        setting_name="half_life_days",
        setting_params={
            "half_lives_days": ",".join(map(str, HALF_LIVES)),
            "team_penalty": TEAM_PENALTY,
        },
    )


if __name__ == "__main__":
    run_cli(run_dynamic_scoring, OUTPUT, __doc__, allow_policy=True)

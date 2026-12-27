"""Freeze the season-reset challenger on A06 and score an eligible live slate."""

import json
import subprocess
from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from threadpoolctl import threadpool_limits

from .baseline import POLICY, _model_version, _probability, write_record
from .dynamic_scoring import NEW_COLUMNS, RatingGroups, expected_points
from .final_controls import verify_files
from .final_freeze import VERIFIED_FILES
from .p01 import A06, LOOKBACK, CoverageError, FeatureKey, FeatureRow, team_form, verified_a06
from .p01_development import prepare
from .p01_logistic import fit_estimator
from .p01_selection import fit_scaling, transform
from .retrospective import fingerprint, readonly

B_FOLDER = Path("artifacts/p01-final/b-a06-final-freeze-01")
SHADOW_NAME = "dynamic-season-reset"
HALF_LIFE = 120
PENALTY = 0.01
B_CLOUD_SHA256 = "8d89d92820005379f4fc6876573299ea330f9653c9ec0ebd68adc29ef260ee25"


def load_baseline(*, cloud=False):
    payload = (B_FOLDER / "primary-model.json").read_bytes()
    if cloud:
        if sha256(payload).hexdigest() != B_CLOUD_SHA256:
            raise CoverageError("Cloud Model B bytes differ from the verified freeze.")
    else:
        seal = json.loads((B_FOLDER / "fit_seal.json").read_text())
        if seal["status"] != "verified" or seal["snapshot"] != A06:
            raise CoverageError("Require the independently verified A06 Model B fit.")
        verify_files(B_FOLDER, seal["files"], VERIFIED_FILES)
    model = json.loads(payload)
    if model["model_version"] != _model_version(
        {k: v for k, v in model.items() if k != "model_version"}
    ):
        raise CoverageError("Sealed Model B identity does not match its coefficients.")
    return model


def rating_features(history, targets, cutoff):
    if not history:
        raise CoverageError("Season-reset ratings need verified games in the same season.")
    ages = [(cutoff - game["kickoff"]).total_seconds() / 86_400 for game in history]
    layout = [(game["home"], game["away"], game["location"]) for game in history]
    scores = [(game["home_score"], game["away_score"]) for game in history]
    points = expected_points(layout, scores, ages, targets, HALF_LIFE)
    return [dict(zip(NEW_COLUMNS, row.tolist(), strict=True)) for row in points]


def freeze_challenger(path):
    """Fit fixed settings on development-only own-week, own-season rating inputs."""
    folder = verified_a06()
    groups = RatingGroups()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    with (
        closing(readonly(folder / "inputs.sqlite3")) as inputs,
        closing(readonly(folder / "results.sqlite3")) as results,
        threadpool_limits(limits=1, user_api="blas"),
    ):
        candidate, base_features, _ = prepare(inputs, results, A06)
        training = []
        labels = []
        slates = inputs.execute(
            """SELECT DISTINCT season,week,cutoff_utc FROM timing_targets
               WHERE policy=? AND season>2010 AND week>1 ORDER BY season,week""",
            (POLICY,),
        ).fetchall()
        for season, week, cutoff in slates:
            history = []
            for game, home, away, loc, kickoff in inputs.execute(
                """SELECT g.game_id, g.home_franchise, g.away_franchise, g.location, g.kickoff_utc
                   FROM timing_history h JOIN games g USING (game_id)
                   WHERE h.policy=? AND h.forecast_season=? AND h.forecast_week=?
                     AND h.source_season=h.forecast_season ORDER BY g.game_id""",
                (POLICY, season, week),
            ):
                hs, aws = candidate.score(game)
                history.append(
                    dict(
                        home=home,
                        away=away,
                        location=loc,
                        kickoff=datetime.fromisoformat(kickoff),
                        home_score=hs,
                        away_score=aws,
                    )
                )
            targets = inputs.execute(
                """SELECT game_id,home_franchise,away_franchise,location
                   FROM timing_targets WHERE policy=? AND season=? AND week=? ORDER BY game_id""",
                (POLICY, season, week),
            ).fetchall()
            ratings = rating_features(
                history, [row[1:] for row in targets], datetime.fromisoformat(cutoff)
            )
            for (game, *_), rating in zip(targets, ratings, strict=True):
                row = base_features[FeatureKey(A06, POLICY, game, cutoff)]
                training.append(replace(row, values=row.values | rating))
                hs, aws = candidate.score(game)
                labels.append(int(hs > aws))
        if not training:
            raise CoverageError("Season-reset model has no training rows.")
        scaling = fit_scaling(tuple(training), groups.columns)
        model = fit_estimator(
            tuple(transform(row, groups, scaling) for row in training), tuple(labels), PENALTY
        )
    spec = {
        "arm": SHADOW_NAME,
        "snapshot": A06,
        "git_revision": revision,
        "C": PENALTY,
        "half_life_days": HALF_LIFE,
        "training_games": len(training),
        "training_seasons": sorted({int(row.key.game_id[:4]) for row in training}),
        "source_manifest": fingerprint(folder / "manifest.json"),
        "columns": list(groups.columns),
        "scaling": scaling,
        "intercept": float(model.intercept_[0]),
        "coefficients": model.coef_[0].tolist(),
    }
    version = SHADOW_NAME + "-" + _model_version(spec)[2:]
    write_record(path, spec | {"model_version": version})
    return version


def live_forecasts(history, plays, targets, cutoff, baseline, shadow):
    """Predict from the same verified season history using two frozen coefficients."""
    return {
        game: probabilities
        for game, (probabilities, _) in live_forecast_details(
            history, plays, targets, cutoff, baseline, shadow
        ).items()
    }


def live_forecast_details(history, plays, targets, cutoff, baseline, shadow):
    """Return the frozen inference probabilities and the inputs used to obtain them."""
    groups = RatingGroups()
    if (
        shadow["snapshot"] != A06
        or shadow["columns"] != list(groups.columns)
        or shadow["model_version"]
        != SHADOW_NAME
        + "-"
        + _model_version({k: v for k, v in shadow.items() if k != "model_version"})[2:]
    ):
        raise CoverageError("Invalid season-reset model artifact.")
    ordered = sorted(history, key=lambda g: (g["kickoff"], g["game_id"]), reverse=True)
    if {g["game_id"][:4] for g in ordered} != {str(targets[0]["season"])}:
        raise CoverageError(
            "Require a verified same-season history for the prospective models."
        )
    by_team = defaultdict(list)
    result = {}
    for game in ordered:
        row = game["game_id"], game["home"], game["away"]
        result[game["game_id"]] = game["home_score"], game["away_score"]
        for team in row[1:]:
            if len(by_team[team]) < LOOKBACK:
                by_team[team].append(row)
    layout = [(game["home"], game["away"], game["location"]) for game in targets]
    ratings = rating_features(ordered, layout, cutoff)
    rows = {}
    for target, rating in zip(targets, ratings, strict=True):
        values = {"neutral_site": int(target["location"] == "Neutral")}
        for side in ("home", "away"):
            team = target[side]
            form, _ = team_form(team, tuple(by_team[team]), plays, result.__getitem__)
            values.update({f"{side}_{name}": value for name, value in form.items()})
        row = FeatureRow(
            FeatureKey(A06, POLICY, target["game_id"], cutoff.isoformat()), values, ()
        )
        probabilities = {
            baseline["model_version"]: _probability(baseline, row),
            shadow["model_version"]: _probability(
                shadow, replace(row, values=values | rating), groups
            ),
        }
        rows[target["game_id"]] = probabilities, values | rating
    return rows

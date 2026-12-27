"""Verify the frozen A06 control forecasts and reconstruct their design matrices."""

import json
from collections.abc import Callable
from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path
from statistics import mean

import numpy as np

from .baseline import POLICY, write_record
from .development_comparison import BASELINE, P01, P01_RUN, check_probabilities, frozen_controls
from .dynamic_scoring import HALF_LIVES, TEAM_PENALTY, RatingGroups, prepare_studies
from .fold_audit import key_hash
from .p01 import A06, LOOKBACK, OUTER_START, RECENT_START, CoverageError
from .p01_logistic import SETTINGS, fit_estimator
from .p01_scoring import Calendar, Week
from .p01_selection import PENALTIES, Groups, _log_loss, fit_scaling, transform
from .retrospective import fingerprint, readonly
from .team_form_comparison import frozen_b_folds, verify_fold

DYNAMIC_RUNS = {"primary": "dynamic-a06-01", "sensitivity": "dynamic-a06-lag-01"}
MATCHES = {"XGB_B": "B", "XGB_Dynamic": "DynamicScoring"}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text())


def check_scope(inputs, results) -> None:
    keys = {game for (game,) in inputs.execute("SELECT game_id FROM games")}
    result_keys = {game for (game,) in results.execute("SELECT game_id FROM results")}
    invalid = inputs.execute("SELECT 1 FROM games WHERE season NOT BETWEEN 2010 AND 2023")
    if not keys or keys != result_keys or invalid.fetchone() is not None:
        raise CoverageError("Require matching A06 game and result keys from 2010–2023 only.")


def annual_inner(calendar: Calendar, folds: dict, season: int) -> list[Week]:
    opener = folds[season, 1]
    years = set(range(season - 3, season))
    slates = [slate for slate in sorted(calendar) if slate[0] in years]
    eligible = {game for game, _ in opener["training"]}
    if {year for year, _ in slates} != years or any(
        folds[slate]["cutoff_utc"] >= opener["cutoff_utc"]
        or not calendar[slate].keys() <= eligible
        for slate in slates
    ):
        raise CoverageError(f"Inner targets exceed eligible history at the {season} opener.")
    return slates


def check_inner_slates(rows: list[dict], expected: list[Week], calendar: Calendar) -> None:
    if [(row["season"], row["week"]) for row in rows] != expected:
        raise CoverageError("Inner trial has missing, reordered or repeated slates.")
    for row, slate in zip(rows, expected, strict=True):
        if {row["cutoff_utc"]} != set(calendar[slate].values()):
            raise CoverageError(f"Incorrect inner cutoff for {slate}.")
        check_probabilities(row["probabilities"], calendar[slate])


def dynamic_selection(folder: Path, season: int, calendar: Calendar, folds: dict, score):
    inner_path = folder / "inner_predictions" / f"{season}.json"
    selection_path = folder / "annual_selections" / f"{season}.json"
    trials = read_json(inner_path)["trials"]
    saved = read_json(selection_path)
    slates = annual_inner(calendar, folds, season)
    settings = [(trial["half_life_days"], trial["C"]) for trial in trials]
    if settings != list(product(HALF_LIVES, PENALTIES)):
        raise CoverageError(f"Unexpected dynamic selection grid for {season}.")
    for trial in trials:
        check_inner_slates(trial["slates"], slates, calendar)
    losses = [
        {
            "half_life_days": trial["half_life_days"],
            "C": trial["C"],
            "log_loss": mean(
                _log_loss(p, int(home > away))
                for slate in trial["slates"]
                for game, p in slate["probabilities"].items()
                for home, away in (score(game),)
            ),
        }
        for trial in trials
    ]
    selected = min(losses, key=lambda row: (row["log_loss"], row["half_life_days"], row["C"]))
    if saved != {
        "cutoff_utc": folds[season, 1]["cutoff_utc"],
        "selected": selected,
        "trials": losses,
    }:
        raise CoverageError(f"Frozen dynamic selection does not reproduce for {season}.")
    return selected, {
        "selection": fingerprint(selection_path),
        "trials": fingerprint(inner_path),
    }


def baseline_selections(policy: str, folds: dict, years: set[int]) -> dict:
    with closing(readonly(P01 / "predictions.sqlite3")) as db:
        rows = db.execute(
            """SELECT season,payload_json FROM p01_records
               WHERE run_id=? AND policy=? AND kind='selection' ORDER BY season""",
            (P01_RUN, policy),
        ).fetchall()
    if {season for season, _ in rows} != years or len(rows) != len(years):
        raise CoverageError("Frozen B annual selections do not match the outer calendar.")
    penalties = {}
    for season, raw in rows:
        row = json.loads(raw)
        baseline = dict(row["arms"])["B"]
        if (
            (row["snapshot"], row["policy"], row["season"], row["cutoff_utc"])
            != (A06, policy, season, folds[season, 1]["cutoff_utc"])
            or baseline["groups"] != asdict(Groups())
            or baseline["penalty"] not in PENALTIES
        ):
            raise CoverageError(f"Invalid frozen B selection for {season}.")
        penalties[season] = baseline["penalty"]
    return penalties


@dataclass(frozen=True)
class Design:
    games: tuple[str, ...]
    training: np.ndarray
    targets: np.ndarray
    labels: tuple[int, ...]


def design(fold, groups: Groups) -> tuple[Design, dict]:
    targets, training, labels = fold
    scaling = fit_scaling(training, groups.columns)
    train = np.array([transform(row, groups, scaling) for row in training], dtype="<f8")
    test = np.array([transform(row, groups, scaling) for row in targets], dtype="<f8")
    return Design(tuple(row.key.game_id for row in targets), train, test, labels), {
        "columns": list(groups.columns),
        "scaling": {name: list(pair) for name, pair in scaling.items()},
        "training_values_sha256": sha256(train.tobytes()).hexdigest(),
        "target_values_sha256": sha256(test.tobytes()).hexdigest(),
        "training_labels_sha256": sha256(bytes(labels)).hexdigest(),
    }


def verify_logistic(matrix: Design, penalty: float, control: dict, slate: Week) -> None:
    model = fit_estimator(matrix.training, matrix.labels, penalty)
    expected = np.array([control[game] for game in matrix.games])
    error = np.max(np.abs(model.predict_proba(matrix.targets)[:, 1] - expected))
    if not np.isfinite(error) or error > 1e-12:
        raise CoverageError(f"Matched logistic design failed to reproduce {slate}: {error}.")


def load_dynamic_forecasts(source, target, policy, calendar, controls, settings):
    manifests = {}
    for slate, keys in calendar.items():
        season, week = slate
        name = f"{season}-W{week:02}.json"
        path = source / "outer_predictions" / name
        row = read_json(path)
        selection = settings[season]
        if (
            (row["season"], row["week"]) != slate
            or {row["cutoff_utc"]} != set(keys.values())
            or any(row[key] != selection[key] for key in ("half_life_days", "C"))
            or set(row["arms"]) != {"B", "DynamicScoring"}
            or row["arms"]["B"] != controls[slate]["B"]
        ):
            raise CoverageError(f"Frozen dynamic comparator differs for {policy} {slate}.")
        check_probabilities(row["arms"]["DynamicScoring"], keys)
        controls[slate]["DynamicScoring"] = row["arms"]["DynamicScoring"]
        manifests[name] = fingerprint(path)
    for path in sorted((target / "rating_histories").glob("*.json")):
        if fingerprint(path) != fingerprint(source / "rating_histories" / path.name):
            raise CoverageError(f"Frozen rating-history keys differ for {policy} {path.stem}.")
    return manifests


@dataclass
class PolicyInputs:
    all_slates: Calendar
    outer: Calendar
    folds: dict
    designs: dict[tuple[int | None, Week], Design]
    controls: dict
    half_lives: dict[int, int]
    score: Callable[[str], tuple[int, int]]
    fingerprints: dict


def prepare_policy(inputs, results, manifest: dict, target: Path, policy: str) -> PolicyInputs:
    check_scope(inputs, results)
    rating_studies, all_slates = prepare_studies(inputs, results, target, policy=policy)
    candidate = rating_studies[HALF_LIVES[0]].candidate
    folds = frozen_b_folds(policy)
    outer = {slate: keys for slate, keys in all_slates.items() if slate[0] >= OUTER_START}
    recent = {slate: keys for slate, keys in outer.items() if slate[0] >= RECENT_START}
    if (
        all_slates.keys() != folds.keys()
        or (len(outer), sum(map(len, outer.values()))) != (122, 1839)
        or (len(recent), sum(map(len, recent.values()))) != (36, 543)
    ):
        raise CoverageError(f"Unexpected frozen A06 calendar for {policy}.")
    controls, sources = frozen_controls(outer, include_reference=False, policy=policy)
    source = Path("artifacts/dynamic_scoring") / DYNAMIC_RUNS[policy]
    provenance_path = source / "provenance.json"
    provenance = read_json(provenance_path)
    if (
        read_json(source / "status.json")["status"] != "finished"
        or provenance["run_id"] != source.name
        or provenance.get("policy", POLICY) != policy
        or provenance["snapshot"] != A06
        or provenance["source_manifest"] != manifest
        or any(provenance["comparator"][key] != value for key, value in sources.items())
        or any(provenance["parameters"].get(key) != value for key, value in SETTINGS.items())
        or provenance["parameters"]["team_penalty"] != TEAM_PENALTY
        or provenance["parameters"]["history_games"] != LOOKBACK
    ):
        raise CoverageError(f"Frozen dynamic provenance differs for {policy}.")
    years = {season for season, _ in outer}
    baseline = baseline_selections(policy, folds, years)
    selections, dynamic_fingerprints = {}, {}
    required = {slate: set() for slate in all_slates}
    for year in sorted(years):
        selection, files = dynamic_selection(source, year, all_slates, folds, candidate.score)
        selections[year] = selection
        dynamic_fingerprints[str(year)] = files
        for slate in annual_inner(all_slates, folds, year) + [s for s in outer if s[0] == year]:
            required[slate].add(selection["half_life_days"])
    forecasts = load_dynamic_forecasts(source, target, policy, outer, controls, selections)
    designs = {}
    model_fingerprints = {}
    for slate, settings in required.items():
        season, week = slate
        name = f"{season}-W{week:02}"
        saved = folds[slate]
        fold = rating_studies[HALF_LIVES[0]].fold(*slate)
        digest = verify_fold(fold, saved, all_slates[slate], slate)
        record = {
            "cutoff_utc": saved["cutoff_utc"],
            "training_games": len(fold[1]),
            "training_keys_sha256": digest,
            "target_keys_sha256": key_hash(frozenset(all_slates[slate])),
        }
        if read_json(source / "folds" / f"{name}.json") != record:
            raise CoverageError(
                f"Frozen dynamic fitting evidence differs for {policy} {slate}."
            )
        base, base_record = design(fold, Groups())
        designs[None, slate] = base
        matrices = {"B": base_record}
        for half_life in sorted(settings):
            rating_fold = rating_studies[half_life].fold(*slate)
            verify_fold(rating_fold, saved, all_slates[slate], slate)
            rating, rating_record = design(rating_fold, RatingGroups())
            if (
                rating.games != base.games
                or rating.labels != base.labels
                or not np.array_equal(
                    rating.training[:, : base.training.shape[1]], base.training
                )
                or not np.array_equal(rating.targets[:, : base.targets.shape[1]], base.targets)
            ):
                raise CoverageError(f"Shared columns differ for {policy} {slate}.")
            designs[half_life, slate] = rating
            matrices[f"rating_{half_life}"] = rating_record
        if slate in outer:
            verify_logistic(base, baseline[season], controls[slate]["B"], slate)
            current = selections[season]
            verify_logistic(
                designs[current["half_life_days"], slate],
                current["C"],
                controls[slate]["DynamicScoring"],
                slate,
            )
            if policy == POLICY:
                model_path = BASELINE / name / "model.json"
                model = read_json(model_path)
                if (
                    model["snapshot"] != A06
                    or model["cutoff_utc"] != saved["cutoff_utc"]
                    or model["columns"] != base_record["columns"]
                    or model["scaling"] != base_record["scaling"]
                    or model["training_keys_sha256"] != digest
                    or dict(model["annual_selection"]["arms"])["B"]["penalty"]
                    != baseline[season]
                ):
                    raise CoverageError(f"Frozen B preprocessing differs for {slate}.")
                model_fingerprints[name] = fingerprint(model_path)
        write_record(target / "designs" / f"{name}.json", record | {"matrices": matrices})
    return PolicyInputs(
        all_slates,
        outer,
        folds,
        designs,
        controls,
        {year: row["half_life_days"] for year, row in selections.items()},
        candidate.score,
        sources
        | {
            "B_models": model_fingerprints,
            "dynamic_run": source.name,
            "dynamic_provenance": fingerprint(provenance_path),
            "dynamic_selections": dynamic_fingerprints,
            "dynamic_forecasts": forecasts,
        },
    )

"""Validate the draft study contract without data, secrets or network access."""

import tomllib
from pathlib import Path


def load_draft(path: Path) -> dict:
    with path.open("rb") as stream:
        settings = tomllib.load(stream)
    validate_draft(settings)
    return settings


def validate_draft(settings: dict) -> None:
    if settings.get("status") != "draft":
        raise ValueError("Training and publication are outside this draft.")
    if settings.get("study") != "separate_retrospective_and_validation":
        raise ValueError("Keep retrospective study data separate from forecast validation.")
    forecast = settings.get("forecast")
    evaluation = settings.get("evaluation")
    if not isinstance(forecast, dict) or not isinstance(evaluation, dict):
        raise ValueError("Both forecast and evaluation tables are required.")

    # A changed target, label or metric needs a matching research design.
    fixed = {
        "forecast": {
            "population": "regular_season",
            "target": "home_win",
            "ties": "no_home_win",
            "timezone": "UTC",
        },
        "evaluation": {"split": "expanding_weekly", "primary_metric": "log_loss"},
    }
    for section, fields in fixed.items():
        for name, expected in fields.items():
            if settings[section].get(name) != expected:
                raise ValueError(f"{section}.{name} must be {expected!r} for this draft.")

    for table, name, minimum in (
        (forecast, "hours_before_week_opener", 1),
        (evaluation, "first_season", 1),
        (evaluation, "last_season", 1),
        (evaluation, "holdout_seasons", 1),
        (evaluation, "seed", 0),
    ):
        value = table.get(name)
        # TOML booleans must not pass as integers.
        if type(value) is not int or value < minimum:
            raise ValueError(f"{name} must be an integer of at least {minimum}.")

    if not 1000 <= evaluation["first_season"] <= evaluation["last_season"] <= 9999:
        raise ValueError("Use four-digit season years in chronological order.")
    if evaluation["last_season"] - evaluation["first_season"] < evaluation["holdout_seasons"]:
        raise ValueError("The reserved seasons must leave at least one earlier season.")
    if (
        evaluation["first_season"],
        evaluation["last_season"],
        evaluation["holdout_seasons"],
    ) != (2010, 2025, 2):
        raise ValueError("Preserve the development seasons and both 2024–2025 reservations.")
    if forecast["hours_before_week_opener"] != 24:
        raise ValueError("Preserve the 24-hour weekly deadline.")

    years_and_seed = {"first_season", "last_season", "holdout_seasons", "seed"}
    if (
        settings.keys() != {"status", "study", "forecast", "evaluation"}
        or forecast.keys() != fixed["forecast"].keys() | {"hours_before_week_opener"}
        or evaluation.keys() != fixed["evaluation"].keys() | years_and_seed
    ):
        raise ValueError("Unexpected setting. Review the study contract before adding fields.")

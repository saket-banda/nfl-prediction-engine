"""Offline checks for the public template, local files and draft review boundary."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

from nfl_prediction_engine.config import load_draft, validate_draft

ROOT = Path(__file__).resolve().parents[1]


def test_environment_template_has_empty_placeholders():
    names = set()
    for line in (ROOT / ".env.example").read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*=", line):
            pytest.fail("Keep .env.example values empty.")
        name = line[:-1]
        assert name not in names
        names.add(name)
    assert {"DATABRICKS_HOST", "MLFLOW_TRACKING_URI", "SUPABASE_URL"} <= names


def test_local_files_are_excluded():
    paths = {
        ".env",
        ".env.local",
        ".streamlit/secrets.toml",
        ".databrickscfg",
        "config/local.toml",
        "data/example.parquet",
        "artifacts/run.json",
        "mlruns/experiment",
        "mlflow.db",
        "spark-warehouse/example",
    }
    ignored = subprocess.check_output(
        ["git", "check-ignore", "--no-index", "--", *paths, ".env.example"], cwd=ROOT, text=True
    )
    assert set(ignored.splitlines()) == paths


@pytest.mark.parametrize("first,last,reserved", [(2025, 2024, 1), (2024, 2025, 2), (10, 25, 1)])
def test_invalid_season_window(first, last, reserved):
    draft = load_draft(ROOT / "config/project.toml")
    draft["evaluation"].update(first_season=first, last_season=last, holdout_seasons=reserved)
    with pytest.raises(ValueError, match="season"):
        validate_draft(draft)


def test_cli_discloses_provisional_holdout():
    output = subprocess.check_output(
        [sys.executable, "-m", "nfl_prediction_engine"], cwd=ROOT, text=True
    )
    assert "Provisionally reserved seasons: 2024, 2025" in output
    assert "Training requires methodology and pipeline approval" in output

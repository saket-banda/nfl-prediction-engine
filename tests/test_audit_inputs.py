"""Exercise the audit boundary with synthetic files and a mocked downloader."""

import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from nfl_prediction_engine import audit_inputs

REVISION = "f384a5ebc1c6d04aac10262e91e626d854100c0e"
LOCK = Path("config/nflverse_audit.json")


@pytest.fixture
def audit(tmp_path, monkeypatch):
    settings = audit_inputs.load_draft(Path("config/project.toml"))
    metadata = {"bytes": 4, "sha256": hashlib.sha256(b"good").hexdigest()}
    lock = {
        "schedule": {"commit": REVISION, **metadata},
        "play_by_play": {str(year): metadata for year in range(2010, 2024)},
    }
    monkeypatch.chdir(tmp_path)
    LOCK.parent.mkdir()
    LOCK.write_text(json.dumps(lock))
    monkeypatch.setattr(audit_inputs, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(audit_inputs, "load_draft", lambda _: settings)
    download = Mock(side_effect=AssertionError("Unexpected network request"))
    monkeypatch.setattr(audit_inputs.subprocess, "run", download)
    return settings, lock, download


def test_only_pinned_schedule_and_development_urls(audit):
    settings, lock, _ = audit
    sources = audit_inputs.audit_sources(settings, lock)
    prefix = "https://github.com/nflverse/nflverse-data/releases/download/pbp/"
    expected = {f"play_by_play_{year}.parquet" for year in range(2010, 2024)}
    assert set(sources) == expected | {"schedule.csv"}
    assert sources["schedule.csv"][0] == (
        f"https://raw.githubusercontent.com/nflverse/nfldata/{REVISION}/data/games.csv"
    )
    for name in expected:
        assert sources[name][0] == prefix + name


@pytest.mark.parametrize("change", ["2024", "2025", "revision", "holdout", "cutoff"])
def test_reject_scope_change_before_fetch(audit, change):
    settings, lock, download = audit
    if change == "revision":
        lock["schedule"]["commit"] = "main"
    elif change == "holdout":
        settings["evaluation"]["holdout_seasons"] = 1
    elif change == "cutoff":
        settings["forecast"]["hours_before_week_opener"] = 12
    else:
        lock["play_by_play"][change] = lock["play_by_play"]["2023"]
    LOCK.write_text(json.dumps(lock))
    with pytest.raises(ValueError):
        audit_inputs.prepare_inputs(fetch=True)
    download.assert_not_called()


def test_missing_cache_is_offline_by_default(audit):
    with pytest.raises(FileNotFoundError, match="schedule.csv"):
        audit_inputs.prepare_inputs()
    assert not audit_inputs.CACHE.exists()


def test_same_size_corrupt_cache_is_preserved(audit):
    audit_inputs.CACHE.mkdir()
    target = audit_inputs.CACHE / "schedule.csv"
    target.write_bytes(b"oops")
    with pytest.raises(ValueError, match="schedule.csv"):
        audit_inputs.prepare_inputs(fetch=True)
    assert target.read_bytes() == b"oops"


def test_corrupt_download_never_enters_cache(audit):
    _, _, download = audit

    def corrupt(args, **kwargs):
        Path(args[args.index("-o") + 1]).write_bytes(b"oops")

    download.side_effect = corrupt
    with pytest.raises(ValueError, match="schedule.csv"):
        audit_inputs.prepare_inputs(fetch=True)
    assert not (audit_inputs.CACHE / "schedule.csv").exists()

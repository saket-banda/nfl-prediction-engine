"""Fetch or verify only the frozen development files for the nflverse audit."""

import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .config import load_draft

YEARS = range(2010, 2024)
SCHEDULE_COMMIT = "f384a5ebc1c6d04aac10262e91e626d854100c0e"
CACHE = Path("data/audit")


def audit_sources(settings: dict, lock: dict) -> dict[str, tuple[str, dict]]:
    """Reject a changed study boundary before constructing any download request."""
    bounds = settings["evaluation"]
    first_reserved = bounds["last_season"] - bounds["holdout_seasons"] + 1
    if (
        bounds["first_season"] != YEARS.start
        or first_reserved != YEARS.stop
        or bounds["last_season"] != 2025
        or settings["forecast"]["hours_before_week_opener"] != 24
    ):
        raise ValueError("Review the audit scope before changing seasons or forecast time.")
    if set(lock["play_by_play"]) != {str(year) for year in YEARS}:
        raise ValueError("Only the 2010–2023 development assets are allowed.")
    if lock["schedule"]["commit"] != SCHEDULE_COMMIT:
        raise ValueError("Only the reviewed pre-holdout schedule revision is allowed.")
    sources = {
        "schedule.csv": (
            f"https://raw.githubusercontent.com/nflverse/nfldata/{SCHEDULE_COMMIT}/data/games.csv",
            lock["schedule"],
        )
    }
    for year in YEARS:
        name = f"play_by_play_{year}.parquet"
        sources[name] = (
            f"https://github.com/nflverse/nflverse-data/releases/download/pbp/{name}",
            lock["play_by_play"][str(year)],
        )
    return sources


def verify(path: Path, metadata: dict) -> None:
    with path.open("rb") as data:
        digest = hashlib.file_digest(data, "sha256").hexdigest()
    if path.stat().st_size != metadata["bytes"] or digest != metadata["sha256"]:
        raise ValueError(f"Source changed or incomplete: {path.name}. Review before replacing.")


def cache_file(target: Path, url: str, metadata: dict, *, fetch: bool) -> None:
    if not target.exists():
        if not fetch:
            command = {
                "candidates": ".venv/bin/python scripts/check_archives.py --fetch",
                "history": "make history-fetch",
                "pilot": "make pilot-fetch",
            }.get(target.parent.name, "make audit-fetch")
            raise FileNotFoundError(f"Missing {target.name}. Run {command} first.")
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as tmp:
            staged = Path(tmp) / target.name
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--max-time",
                    "180",
                    "--retry",
                    "2",
                    "-o",
                    str(staged),
                    url,
                ],
                check=True,
            )
            verify(staged, metadata)
            staged.rename(target)
    verify(target, metadata)


def prepare_inputs(*, fetch: bool = False) -> None:
    lock = json.loads(Path("config/nflverse_audit.json").read_text())
    settings = load_draft(Path("config/project.toml"))
    sources = audit_sources(settings, lock)
    for name, (url, metadata) in sources.items():
        target = CACHE / name
        cache_file(target, url, metadata, fetch=fetch)
        print(f"Verified {name}", flush=True)


if __name__ == "__main__":
    prepare_inputs(fetch=True)

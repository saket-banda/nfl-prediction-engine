"""Retrieve only the 45 preselected NFL development files and verify pinned Git objects."""

import csv
import hashlib
import io
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from . import play_review, raw_compare, raw_pilot, slate_review
from .audit_inputs import CACHE, verify
from .config import load_draft
from .push_evidence import load_evidence

MANIFEST = Path("config/coverage_sample.csv")
SAMPLE_HASH = "2dd71f5476829ed10691cdca8da246ac5e4637543f3f503e6b03326bba369939"
FROZEN = {
    Path(
        raw_compare.__file__
    ): "947c51ca15bf70e6aa00583d75fc8f536baec25a08c8a05d7e8ef9d3e9b01776",
    Path(
        play_review.__file__
    ): "1e562e928fc42fef7d437f9065864eb04e5f3d2f675edf0daadab8d2c3735111",
}
STORE = CACHE / "coverage"


def sample() -> list[dict]:
    load_draft(Path("config/project.toml"))
    data = MANIFEST.read_bytes()
    if hashlib.sha256(data).hexdigest() != SAMPLE_HASH:
        raise ValueError("The preselected game list changed. Review the sampling plan.")
    for file, expected in FROZEN.items():
        if hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError("The frozen parser or play rules changed.")
    rows = list(csv.DictReader(io.StringIO(data.decode())))
    evidence = load_evidence()
    originals = {r["game_id"] for r in json.loads(raw_pilot.SAMPLE.read_text())}
    for row in rows:
        y, w = int(row["season"]), int(row["week"])
        if (
            (y, w) not in raw_pilot.COMPARISONS
            or row["revision"] != evidence[y, w, "raw"]["revision"]
            or row["game_id"] in originals
            or not row["game_id"].startswith(f"{y}_{w - 1:02d}_")
        ):
            raise ValueError("Unexpected game, revision or pilot overlap.")
        row.update(season=y, week=w)
    return rows


def check_slate(rows: list[dict], schedule: dict) -> None:
    year, week = schedule["season"], schedule["week"]
    if schedule["schedule_commit"] != slate_review.REVISIONS.get((year, week)):
        raise ValueError("Unexpected schedule.")
    path = CACHE / "slates" / f"{schedule['schedule_commit']}.csv"
    verify(path, schedule)
    fixtures, _ = slate_review.read_window(path, year, week, reference=False)
    all_games = {key for key, (s, w, _, _) in fixtures.items() if (s, w) == (year, week - 1)}
    original = {
        r["game_id"]
        for r in json.loads(raw_pilot.SAMPLE.read_text())
        if (r["season"], r["week"]) == (year, week)
    }
    new = [r["game_id"] for r in rows if (r["season"], r["week"]) == (year, week)]
    if (
        len(original) != 1
        or not original <= all_games
        or len(new) != 15
        or set(new) != all_games - original
    ):
        raise ValueError("The expansion must cover the remaining previous-week games exactly.")


def check_blob(path: Path, expected: str) -> None:
    actual = subprocess.check_output(
        ["git", "hash-object", "--no-filters", str(path)], text=True
    ).strip()
    if actual != expected:
        raise ValueError(f"Raw bytes do not match the selected Git object for {path.name}.")


def get_file(row: dict, *, fetch: bool) -> Path:
    """Require an exact reviewed manifest row, even when invoked outside the CLI."""
    if row not in sample():
        raise ValueError("Only the frozen development sample may be retrieved.")
    return _verified_file(row, fetch=fetch)


def _verified_file(row: dict, *, fetch: bool) -> Path:
    if fetch and row not in sample():
        from .parser_review import samples

        if row not in samples()[1]:
            raise ValueError("Unreviewed game download.")
    path = STORE / f"{row['game_id']}.json.gz"
    if path.exists():
        check_blob(path, row["git_blob"])
        return path
    if not fetch:
        raise FileNotFoundError(
            f"Missing {path.name}. Run make coverage-fetch for A11 or make parser-fetch for A13."
        )
    url = (
        f"https://raw.githubusercontent.com/nflverse/nflfastR-raw/{row['revision']}"
        f"/raw/{row['season']}/{path.name}"
    )
    STORE.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=STORE) as tmp:
        staged = Path(tmp) / path.name
        subprocess.run(
            [
                "curl",
                "-fsSL",
                "--proto",
                "=https",
                "--max-time",
                "30",
                "--retry",
                "2",
                "--max-filesize",
                "1000000",
                "-o",
                str(staged),
                url,
            ],
            check=True,
        )
        check_blob(staged, row["git_blob"])
        staged.rename(path)
    return path


def main() -> None:
    rows = sample()
    for schedule in json.loads(slate_review.MANIFEST.read_text()):
        check_slate(rows, schedule)
    failures = []
    for row in rows:
        try:
            path = get_file(row, fetch=True)
        except subprocess.CalledProcessError as exc:
            if exc.cmd[0] != "curl":
                raise
            failures.append(row["game_id"])
            print("Could not retrieve", row["game_id"], flush=True)
            continue
        print("Verified", path.name, flush=True)
    if failures:
        raise SystemExit(f"{len(failures)} missing files. Rerun to retry missing files only.")


if __name__ == "__main__":
    main()

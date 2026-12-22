"""Build a sealed, local retrospective dataset from the pinned audit inputs."""

import argparse
import hashlib
import json
import platform
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import polars as pl

from .audit import FRANCHISES, profile_season, read_schedule
from .audit_inputs import CACHE, YEARS, prepare_inputs, verify
from .play_review import REVIEW_FIELDS, classify_plays

ROOT = Path("data/warehouse/retrospective")
SQL = Path("sql/local")
FILES = {"inputs.sqlite3": "retrospective.sql", "results.sqlite3": "results.sql"}
EVENT_FIELDS = (
    "game_id play_id home_team away_team posteam defteam offense_franchise defense_franchise "
    "play_type play_type_nfl down yards_gained qb_spike qb_kneel two_point_attempt sack "
    "qb_scramble play_deleted qb_dropback pass_attempt rush_attempt "
    "pass_scramble_overlap disposition play_family"
).split()
EASTERN = ZoneInfo("America/New_York")


def fingerprint(path: Path) -> dict:
    with path.open("rb") as file:
        return {
            "bytes": path.stat().st_size,
            "sha256": hashlib.file_digest(file, "sha256").hexdigest(),
        }


def identity() -> dict:
    """Fingerprint the pinned versions and transformation logic, independent of run time."""
    package = Path(__file__).parent
    modules = ["config.py", "audit_inputs.py", "audit.py", "play_review.py", "retrospective.py"]
    files = [package / name for name in modules] + [SQL / name for name in FILES.values()]
    return {
        "mode": "retrospective",
        "evidence": "revised_only",
        "sources": json.loads(Path("config/nflverse_audit.json").read_text()),
        "configuration": fingerprint(Path("config/project.toml")),
        "builder": {p.name: fingerprint(p)["sha256"] for p in files},
        "runtime": {
            "python": platform.python_version(),
            "polars": pl.__version__,
            "sqlite": sqlite3.sqlite_version,
        },
    }


def snapshot_id(spec: dict) -> str:
    return hashlib.sha256(
        json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _initialize(db: sqlite3.Connection, file: str, version: str) -> None:
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript((SQL / FILES[file]).read_text())
    db.execute("INSERT INTO snapshot VALUES (?, 'retrospective', 'revised_only')", (version,))


def write_schedule(
    inputs: sqlite3.Connection,
    results: sqlite3.Connection,
    games: pl.DataFrame,
    scores: pl.DataFrame,
) -> None:
    """Store the schedule and results independently, after a bidirectional key check."""
    if (
        games.height == 0
        or games.height != scores.height
        or games["game_id"].n_unique() != games.height
        or set(games["game_id"]) != set(scores["game_id"])
    ):
        raise ValueError("Schedule and outcome keys must match one-to-one.")
    if not set(games["season"]) <= set(YEARS) or set(games["game_type"]) != {"REG"}:
        raise ValueError("Only development regular-season fixtures are allowed.")
    columns = "game_id season week gameday gametime home_team away_team location".split()
    for game, year, week, day, time, home, away, site in (
        games.select(columns).sort("game_id").iter_rows()
    ):
        start = datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M").replace(tzinfo=EASTERN)
        utc = start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        inputs.execute(
            "INSERT INTO games VALUES (?,?,?,?,?,?,?,?,?)",
            (
                game,
                year,
                week,
                utc,
                home,
                away,
                FRANCHISES.get(home, home),
                FRANCHISES.get(away, away),
                site,
            ),
        )
    for game, home, away in (
        scores.select("game_id", "home_score", "away_score").sort("game_id").iter_rows()
    ):
        if not (str(home).isdigit() and str(away).isdigit()):
            raise ValueError("Missing or invalid result.")
        results.execute("INSERT INTO results VALUES (?,?,?)", (game, int(home), int(away)))


def write_events(
    db: sqlite3.Connection, year: int, schedule: pl.DataFrame, plays: pl.DataFrame
) -> None:
    metrics = profile_season(year, schedule, plays)
    for check in (
        "unresolved_teams",
        "week_or_date_differences",
        "missing_flags",
        "invalid_ordinary",
    ):
        if metrics[check]:
            raise ValueError(f"{year}: {check} failed.")
    events = classify_plays(plays)
    eligible = events.filter(pl.col("play_family").is_not_null())
    if "review" in events["disposition"] or set(eligible["game_id"]) != set(
        schedule["game_id"]
    ):
        raise ValueError(f"{year}: unresolved classification or game without eligible events.")
    if events.filter(~pl.col("play_id").is_finite() | (pl.col("play_id") % 1 != 0)).height:
        raise ValueError("Invalid play ID.")
    fields = ", ".join(EVENT_FIELDS)
    parameters = ", ".join("?" for _ in EVENT_FIELDS)
    ordered = events.select(EVENT_FIELDS).sort("game_id", "play_id")
    db.executemany(f"INSERT INTO events ({fields}) VALUES ({parameters})", ordered.iter_rows())


def check_calendar(inputs: sqlite3.Connection, results: sqlite3.Connection) -> None:
    """Cross-check the SQL views with the stored schedule and an independent UTC clock."""
    targets = inputs.execute(
        "SELECT game_id, season, week, kickoff_utc, cutoff_utc FROM targets"
    ).fetchall()
    games = {game for (game,) in inputs.execute("SELECT game_id FROM games")}
    labels = {game for (game,) in results.execute("SELECT game_id FROM results")}
    if (
        not games
        or len(targets) != len(games)
        or games != {t[0] for t in targets}
        or games != labels
    ):
        raise ValueError("Missing or duplicated targets or results.")
    openers = {}
    for _, season, week, kickoff, _ in targets:
        key = (season, week)
        openers[key] = min(openers.get(key, kickoff), kickoff)
    for _, season, week, _, cutoff in targets:
        opener = datetime.fromisoformat(openers[season, week])
        if datetime.fromisoformat(cutoff) != opener - timedelta(hours=24):
            raise ValueError("Weekly deadline drift.")
    if inputs.execute(
        """SELECT 1 FROM prior_games
           WHERE (season,week) >= (forecast_season,forecast_week)
              OR kickoff_utc >= cutoff_utc LIMIT 1"""
    ).fetchone():
        raise ValueError("History contains a same-week or late game.")


def _write(folder: Path, version: str) -> None:
    schedule = CACHE / "schedule.csv"
    games = read_schedule(schedule)
    scores = pl.read_csv(
        schedule, columns=["game_id", "home_score", "away_score"], infer_schema=False
    ).join(games.select("game_id"), on="game_id", how="semi")
    with (
        closing(sqlite3.connect(folder / "inputs.sqlite3")) as inputs,
        closing(sqlite3.connect(folder / "results.sqlite3")) as results,
        inputs,
        results,
    ):
        _initialize(inputs, "inputs.sqlite3", version)
        _initialize(results, "results.sqlite3", version)
        write_schedule(inputs, results, games, scores)
        check_calendar(inputs, results)
        for year in YEARS:
            plays = pl.read_parquet(
                CACHE / f"play_by_play_{year}.parquet", columns=REVIEW_FIELDS
            )
            write_events(inputs, year, games.filter(pl.col("season") == year), plays)
        for db in (inputs, results):
            if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute(
                "PRAGMA integrity_check"
            ).fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity check failed.")


def readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def _check(folder: Path, spec: dict) -> None:
    manifest = json.loads((folder / "manifest.json").read_text())
    if manifest["identity"] != spec or set(manifest["files"]) != set(FILES):
        raise ValueError("Unexpected snapshot identity or files.")
    for name in FILES:
        path = folder / name
        verify(path, manifest["files"][name])
        with closing(readonly(path)) as db:
            if db.execute("SELECT * FROM snapshot").fetchall() != [
                (snapshot_id(spec), "retrospective", "revised_only")
            ]:
                raise ValueError("Mismatched stored snapshot.")


def build(*, verify_only: bool = False) -> Path:
    """Publish complete directories only. An identical retry verifies the original receipt."""
    prepare_inputs()
    spec = identity()
    version = snapshot_id(spec)
    target = ROOT / version
    if target.exists() or verify_only:
        _check(target, spec)
        return target
    ROOT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp) / "snapshot"
        stage.mkdir()
        _write(stage, version)
        # Never publish data that changed under the reader.
        prepare_inputs()
        if identity() != spec:
            raise ValueError("Build definition changed during ingestion.")
        manifest = {
            "identity": spec,
            "ingested_at": datetime.now(UTC).isoformat(),
            "files": {name: fingerprint(stage / name) for name in FILES},
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, sort_keys=True, indent=2) + "\n"
        )
        _check(stage, spec)
        for path in stage.iterdir():
            path.chmod(0o444)
        stage.rename(target)
    return target


def reports(folder: Path) -> None:
    with closing(readonly(folder / "inputs.sqlite3")) as db:
        counts = pl.read_database(
            """
            SELECT g.season, COUNT(DISTINCT g.game_id) games, COUNT(*) events,
                   COUNT(e.play_family) eligible_plays,
                   SUM(e.disposition = 'review') unresolved
            FROM games g JOIN events e USING(game_id)
            GROUP BY g.season ORDER BY g.season""",
            db,
        )
        weeks = pl.read_database(
            """
            SELECT w.season,w.week,w.opener_utc,w.cutoff_utc,w.games,COUNT(p.game_id) prior_games
            FROM weeks w LEFT JOIN prior_games p
              ON w.season=p.forecast_season AND w.week=p.forecast_week
            GROUP BY w.season,w.week ORDER BY w.season,w.week""",
            db,
        )
    out = Path("artifacts")
    out.mkdir(exist_ok=True)
    for frame, name in ((counts, "quality"), (weeks, "weeks")):
        frame.with_columns(
            mode=pl.lit("retrospective"), snapshot=pl.lit(folder.name)
        ).write_csv(out / f"retrospective_{name}.csv")
    print("Retrospective snapshot", folder)
    print(counts.drop("season").sum().row(0, named=True), "weeks", weeks.height)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-only", action="store_true", help="Require an existing matching snapshot"
    )
    args = parser.parse_args()
    reports(build(verify_only=args.verify_only))


if __name__ == "__main__":
    main()

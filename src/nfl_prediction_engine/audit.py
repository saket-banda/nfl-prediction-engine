"""Reconcile development-only nflverse records. No prediction or feature fitting."""

import csv
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

from .audit_inputs import CACHE, YEARS, prepare_inputs
from .audit_timing import weekly_windows

PLAY_FIELDS = (
    "season season_type game_id play_id week game_date home_team away_team posteam defteam "
    "play_type down yards_gained qb_spike qb_kneel two_point_attempt sack qb_scramble"
).split()
SCHEDULE_FIELDS = (
    "season game_type game_id week gameday gametime home_team away_team location "
    "home_score away_score"
).split()
# For comparison only. Preserve venue-era codes in the source snapshot.
FRANCHISES = {"OAK": "LV", "SD": "LAC", "STL": "LA"}
# The first dated release in the inventory is from May 2022.
ARCHIVE_SEASONS = (2022, 2023)
COMPARE_FIELDS = ["play_type", "down", "yards_gained", "qb_scramble", "sack"]


def compare_versions(archive: pl.DataFrame, modern: pl.DataFrame) -> dict[str, int]:
    """Compare only shared play keys. Report unmatched records separately."""
    keys = ["game_id", "play_id"]

    def normalize(frame: pl.DataFrame) -> pl.DataFrame:
        if sum(frame.select(keys).null_count().row(0)):
            raise ValueError("Missing play key in version comparison.")
        return frame.select(keys + COMPARE_FIELDS).with_columns(
            pl.exclude("game_id", "play_type").cast(pl.Float64)
        )

    old, new = normalize(archive), normalize(modern)
    shared = old.join(new, on=keys, how="inner", suffix="_new", validate="1:1")
    changes = shared.select(
        pl.col(field).ne_missing(pl.col(f"{field}_new")).alias(field)
        for field in COMPARE_FIELDS
    )
    return {
        "archived_only": archive.height - shared.height,
        "archived_only_null_type": old["play_type"].null_count()
        - shared["play_type"].null_count(),
        "modern_only": modern.height - shared.height,
        "shared_plays": shared.height,
        "any_difference": changes.select(pl.any_horizontal(pl.all()).sum()).item(),
        **{f"different_{field}": changes[field].sum() for field in COMPARE_FIELDS},
    }


def read_schedule(path: Path) -> pl.DataFrame:
    schedule = pl.read_csv(path, columns=SCHEDULE_FIELDS, infer_schema=False).with_columns(
        pl.col("season", "week").cast(pl.Int32)
    )
    if schedule["season"].null_count() or schedule["season"].max() >= YEARS.stop:
        raise ValueError("Unrecognized or reserved season in schedule.")
    games = schedule.filter((pl.col("game_type") == "REG") & (pl.col("season") >= YEARS.start))
    if set(games["season"]) != set(YEARS):
        raise ValueError("Incomplete schedule history.")
    if games["game_id"].n_unique() != games.height:
        raise ValueError("Duplicate schedule game ID.")
    if sum(games.null_count().row(0)):
        raise ValueError("Missing required schedule fields.")
    # Audit score completeness, then discard labels before any joins.
    return games.drop("home_score", "away_score")


def reconcile(schedule: pl.DataFrame, plays: pl.DataFrame) -> dict[str, int]:
    """Match game identity in both directions and isolate franchise aliases."""
    fields = ["game_id", "home_team", "away_team", "week", "game_date"]
    games = plays.select(fields).unique()
    if games["game_id"].n_unique() != games.height:
        raise ValueError("Inconsistent game metadata across play rows.")
    paired = games.join(schedule, on="game_id", how="inner", suffix="_s", validate="1:1")
    if paired.height != games.height or paired.height != schedule.height:
        raise ValueError("Game IDs differ between sources.")

    def differs(team: str, normalize: bool) -> pl.Expr:
        a, b = pl.col(team), pl.col(f"{team}_s")
        if normalize:
            a, b = a.replace(FRANCHISES), b.replace(FRANCHISES)
        return (a != b).fill_null(True)

    def mismatch(normalize: bool) -> pl.Expr:
        return differs("home_team", normalize) | differs("away_team", normalize)

    return {
        "games": paired.height,
        "team_code_differences": paired.filter(mismatch(False)).height,
        "unresolved_teams": paired.filter(mismatch(True)).height,
        "week_or_date_differences": paired.filter(
            (
                (pl.col("week") != pl.col("week_s"))
                | (pl.col("game_date") != pl.col("gameday"))
            ).fill_null(True)
        ).height,
    }


def profile_season(year: int, schedule: pl.DataFrame, data: pl.DataFrame) -> dict[str, int]:
    if year not in YEARS or set(data["season"]) != {year} or set(schedule["season"]) != {year}:
        raise ValueError("Unexpected season in audit input.")
    if data["season_type"].null_count():
        raise ValueError("Play rows with unknown season type.")
    reg = data.filter(pl.col("season_type") == "REG")
    key = reg.select("game_id", "play_id")
    if sum(key.null_count().row(0)) or key.n_unique() != reg.height:
        raise ValueError("Missing or duplicate play key.")

    passes_runs = reg.filter(pl.col("play_type").is_in(["pass", "run"]))
    flags = ["two_point_attempt", "qb_kneel", "qb_spike"]
    is_ordinary = pl.all_horizontal(pl.col(flags) == 0).fill_null(False)
    ordinary = passes_runs.filter(is_ordinary)
    valid_teams = (
        (pl.col("posteam") == pl.col("home_team")) & (pl.col("defteam") == pl.col("away_team"))
    ) | (
        (pl.col("posteam") == pl.col("away_team")) & (pl.col("defteam") == pl.col("home_team"))
    )
    valid = (
        valid_teams
        & pl.col("down").cast(pl.Float64).is_in([1.0, 2.0, 3.0, 4.0])
        & pl.col("yards_gained").is_finite()
    )
    return {
        "season": year,
        **reconcile(schedule, reg),
        "pbp_rows": reg.height,
        "null_play_type": reg["play_type"].null_count(),
        "pass_run": passes_runs.height,
        "missing_down": passes_runs["down"].null_count(),
        "missing_down_on_conversion": passes_runs.filter(
            pl.col("down").is_null() & (pl.col("two_point_attempt") == 1)
        ).height,
        "missing_flags": passes_runs.filter(pl.any_horizontal(pl.col(flags).is_null())).height,
        "ordinary_pass_run": ordinary.height,
        "invalid_ordinary": ordinary.filter(~valid.fill_null(False)).height,
        "pass_marked_scramble": ordinary.filter(
            (pl.col("play_type") == "pass") & (pl.col("qb_scramble") == 1)
        ).height,
        "scramble_also_sack": ordinary.filter(
            (pl.col("qb_scramble") == 1) & (pl.col("sack") == 1)
        ).height,
    }


def timing(schedule: pl.DataFrame, index: Path) -> list[dict]:
    slates = defaultdict(list)
    eastern = ZoneInfo("America/New_York")
    for season, week, day, time in schedule.select(
        "season", "week", "gameday", "gametime"
    ).rows():
        if season not in ARCHIVE_SEASONS:
            continue
        kickoff = datetime.strptime(f"{day} {time}", "%Y-%m-%d %H:%M").replace(tzinfo=eastern)
        slates[season, week].append(kickoff)
    assets = defaultdict(list)
    with index.open() as source:
        for row in csv.DictReader(source):
            published = datetime.fromisoformat(row["published_at"])
            for year in ARCHIVE_SEASONS:
                if stamp := row[f"pbp_{year}_updated_at"]:
                    assets[year].append(max(published, datetime.fromisoformat(stamp)))
    return weekly_windows(slates, assets)


def main() -> None:
    prepare_inputs()
    schedule = read_schedule(CACHE / "schedule.csv")
    windows = timing(schedule, Path("config/nflverse_archive_index.csv"))
    total = Counter(row["season"] for row in windows)
    timely = Counter(row["season"] for row in windows if row["by_cutoff"])
    before = Counter(row["season"] for row in windows if row["first_archive_before_opener"])
    rows = []
    schemas = set()
    for year in YEARS:
        path = CACHE / f"play_by_play_{year}.parquet"
        schemas.add(
            tuple((key, str(dtype)) for key, dtype in pl.read_parquet_schema(path).items())
        )
        plays = pl.read_parquet(path, columns=PLAY_FIELDS)
        metrics = profile_season(year, schedule.filter(pl.col("season") == year), plays)
        rows.append(
            {
                **metrics,
                "windows": total.get(year),
                "candidate_windows": timely[year] if year in total else None,
                "before_kickoff": before[year] if year in total else None,
            }
        )
    report = pl.DataFrame(rows)
    output = Path("artifacts/nflverse_audit.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    report.write_csv(output)
    pl.DataFrame(windows, infer_schema_length=None).write_csv(
        output.with_name("nflverse_windows.csv")
    )
    totals = report.drop("season").sum().row(0, named=True)
    print(f"Wrote {output}")
    print(f"Distinct ordered play-by-play schemas = {len(schemas)}")
    for name, value in totals.items():
        print(f"{name} = {value}")
    print("Descriptive audit only. Historical forecast availability remains unverified.")


if __name__ == "__main__":
    main()

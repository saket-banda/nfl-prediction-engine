"""Audit draft play definitions on the pinned development files, without fitting."""

from pathlib import Path

import polars as pl

from .audit import FRANCHISES, PLAY_FIELDS
from .audit_inputs import CACHE, YEARS, prepare_inputs

REVIEW_FIELDS = PLAY_FIELDS + [
    "play_type_nfl",
    "play_deleted",
    "qb_dropback",
    "pass_attempt",
    "rush_attempt",
]
TEAMS = {"home_team": "home", "away_team": "away", "posteam": "offense", "defteam": "defense"}
FAMILIES = {"pass": "pass", "sack": "pass", "run": "run", "scramble": "run"}
EXCLUSIONS = [
    "deleted",
    "no_play",
    "missing_type",
    "two_point",
    "kneel",
    "spike",
    "kick",
    "review",
]


def _disposition() -> pl.Expr:
    """Apply exclusions first. Require compatible flags before assigning a play."""
    kind, source = pl.col("play_type"), pl.col("play_type_nfl")
    home, away = pl.col("home_franchise"), pl.col("away_franchise")
    offense, defense = pl.col("offense_franchise"), pl.col("defense_franchise")
    valid = (
        pl.all_horizontal(
            pl.col("play_deleted", "two_point_attempt", "qb_kneel", "qb_spike") == 0
        )
        & pl.col("down").cast(pl.Float64).is_in([1.0, 2.0, 3.0, 4.0])
        & pl.col("yards_gained").is_finite()
        & (home != away)
        & (((offense == home) & (defense == away)) | ((offense == away) & (defense == home)))
    )
    scramble, sack = pl.col("qb_scramble"), pl.col("sack")
    passing = (
        valid
        & (kind == "pass")
        & (pl.col("pass_attempt") == 1)
        & (pl.col("rush_attempt") == 0)
        & (pl.col("qb_dropback") == 1)
        & ((scramble == 0) | (scramble == 1))
    )
    # A conflicting scramble flag needs an explicit PASS or SACK in the NFL field.
    pass_evidence = (source == "PASS") | (
        (scramble == 0)
        & source.is_in(["INTERCEPTION", "FUMBLE_RECOVERED_BY_OPPONENT", "UNSPECIFIED"])
    )
    running = (
        valid
        & (kind == "run")
        & (pl.col("pass_attempt") == 0)
        & (pl.col("rush_attempt") == 1)
        & (sack == 0)
        & (pl.col("qb_dropback") == scramble)
        & source.is_in(["RUSH", "UNSPECIFIED"])
    )
    return (
        pl.when(pl.col("play_deleted") == 1)
        .then(pl.lit("deleted"))
        .when(kind == "no_play")
        .then(pl.lit("no_play"))
        .when(kind.is_null())
        .then(pl.lit("missing_type"))
        .when(pl.col("two_point_attempt") == 1)
        .then(pl.lit("two_point"))
        .when((kind == "qb_kneel") | (pl.col("qb_kneel") == 1))
        .then(pl.lit("kneel"))
        .when((kind == "qb_spike") | (pl.col("qb_spike") == 1))
        .then(pl.lit("spike"))
        .when(kind.is_in(["punt", "kickoff", "field_goal", "extra_point"]))
        .then(pl.lit("kick"))
        .when(passing & (sack == 1) & (source == "SACK"))
        .then(pl.lit("sack"))
        .when(passing & (sack == 0) & pass_evidence)
        .then(pl.lit("pass"))
        .when(running & (scramble == 1))
        .then(pl.lit("scramble"))
        .when(running & (scramble == 0))
        .then(pl.lit("run"))
        .otherwise(pl.lit("review"))
    )


def classify_plays(plays: pl.DataFrame) -> pl.DataFrame:
    """Return one disposition per regular-season event. Keep the source fields intact."""
    if not set(plays["season"]).issubset(YEARS) or plays["season_type"].null_count():
        raise ValueError("Unknown or reserved season or missing season type.")
    events = plays.select(REVIEW_FIELDS).filter(pl.col("season_type") == "REG")
    keys = events.select("game_id", "play_id")
    if sum(keys.null_count().row(0)) or keys.n_unique() != events.height:
        raise ValueError("Missing or duplicate play key.")
    events = events.with_columns(
        pl.col(team).cast(pl.String).replace(FRANCHISES).alias(f"{role}_franchise")
        for team, role in TEAMS.items()
    )
    overlap = (pl.col("play_type") == "pass") & (pl.col("qb_scramble") == 1)
    return events.with_columns(
        _disposition().alias("disposition"),
        overlap.fill_null(False).alias("pass_scramble_overlap"),
    ).with_columns(
        pl.col("disposition").replace_strict(FAMILIES, default=None).alias("play_family")
    )


def main() -> None:
    prepare_inputs()
    summaries, exceptions = [], []
    for year in YEARS:
        batch = pl.read_parquet(CACHE / f"play_by_play_{year}.parquet", columns=REVIEW_FIELDS)
        if set(batch["season"]) != {year}:
            raise ValueError("Unexpected season in play file.")
        events = classify_plays(batch)
        counts = events.select(
            pl.len().alias("events"),
            *(
                (pl.col("disposition") == label).sum().alias(label)
                for label in [*FAMILIES, *EXCLUSIONS]
            ),
            pl.col("play_family").is_not_null().sum().alias("retained"),
            pl.col("pass_scramble_overlap").sum(),
        )
        summaries.append({"season": year, **counts.row(0, named=True)})
        exceptions.append(
            events.filter(
                pl.col("pass_scramble_overlap")
                | pl.col("disposition").is_in(["deleted", "review"])
            ).select(
                "season",
                "week",
                "game_id",
                "play_id",
                "play_type",
                "play_type_nfl",
                "play_deleted",
                "qb_scramble",
                "sack",
                "pass_attempt",
                "rush_attempt",
                "qb_dropback",
                "disposition",
            )
        )
    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    report = pl.DataFrame(summaries)
    report.write_csv(output / "nflverse_play_review.csv")
    pl.concat(exceptions).sort("game_id", "play_id").write_csv(
        output / "nflverse_play_exceptions.csv"
    )
    print(report.drop("season").sum().row(0, named=True))


if __name__ == "__main__":
    main()

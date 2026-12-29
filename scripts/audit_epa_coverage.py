"""Read-only coverage audit of derived efficiency fields on pinned A06 play keys."""

import json
from contextlib import closing
from pathlib import Path

import polars as pl

from nfl_prediction_engine.audit_inputs import CACHE, YEARS
from nfl_prediction_engine.p01 import verified_a06
from nfl_prediction_engine.retrospective import readonly

KEYS = ["game_id", "play_id"]
DERIVED = ("ep", "epa", "success", "series", "series_success")
STATE = (
    "qtr",
    "posteam",
    "defteam",
    "down",
    "ydstogo",
    "yardline_100",
    "half_seconds_remaining",
    "game_half",
    "drive",
    "play_type",
    "touchdown",
    "td_team",
    "field_goal_result",
    "safety",
)
OUTPUT = Path("artifacts/epa_coverage.json")


def audit(snapshot: Path) -> list[dict]:
    reports = []
    with closing(readonly(snapshot / "inputs.sqlite3")) as db:
        for year in YEARS:
            path = CACHE / f"play_by_play_{year}.parquet"
            source = pl.scan_parquet(path)
            schema = source.collect_schema()
            absent = sorted(set((*DERIVED, *STATE)) - set(schema))
            fields = [name for name in (*DERIVED, *STATE) if name in schema]
            source = (
                source.filter(pl.col("season_type") == "REG")
                .select(*KEYS, *fields)
                .with_columns(pl.col("play_id").cast(pl.Int64, strict=True), found=pl.lit(True))
                .collect()
            )
            if source.n_unique(subset=KEYS) != len(source):
                raise ValueError(f"Duplicate regular-season source play keys for {year}.")
            audited = pl.read_database(
                """SELECT e.game_id,e.play_id,e.play_family FROM events e
                   JOIN games g USING(game_id) WHERE g.season=? AND e.play_family IS NOT NULL""",
                db,
                execute_options={"parameters": (year,)},
            )
            joined = audited.join(source, on=KEYS, how="left", validate="1:1")
            if len(joined) != len(audited) or joined["found"].null_count():
                raise ValueError(f"Missing pinned regular-season play keys for {year}.")
            metrics = {
                "season": year,
                "assets_missing_columns": absent,
                "games": audited["game_id"].n_unique(),
                "plays": len(joined),
                "pass": len(joined.filter(pl.col("play_family") == "pass")),
                "run": len(joined.filter(pl.col("play_family") == "run")),
                "nulls": {field: joined[field].null_count() for field in fields},
            }
            if set(DERIVED[:3]) <= set(fields):
                finite = joined.filter(pl.col("epa").is_finite() & pl.col("ep").is_finite())
                metrics |= {
                    "finite_ep": joined["ep"].is_finite().sum(),
                    "finite_epa": joined["epa"].is_finite().sum(),
                    "binary_success": (
                        (joined["success"] == 0) | (joined["success"] == 1)
                    ).sum(),
                    "success_agreement_checked": finite["success"].is_not_null().sum(),
                    "success_epa_sign_disagreements": finite.filter(
                        (pl.col("epa") > 0).cast(pl.Int8) != pl.col("success")
                    ).height,
                    "finite_epa_by_family": {
                        family: joined.filter(
                            (pl.col("play_family") == family) & pl.col("epa").is_finite()
                        ).height
                        for family in ("pass", "run")
                    },
                }
            if "series_success" in fields:
                metrics["binary_series_success"] = (
                    (joined["series_success"] == 0) | (joined["series_success"] == 1)
                ).sum()
            if {"series", "series_success", "posteam"} <= set(fields):
                series = joined.group_by("game_id", "posteam", "series").agg(
                    labels=pl.col("series_success").n_unique()
                )
                metrics["eligible_series"] = len(series)
                metrics["series_label_conflicts"] = series.filter(pl.col("labels") != 1).height
            if "qtr" in fields:
                metrics["overtime"] = joined.filter(pl.col("qtr") > 4).height
            reports.append(metrics)
    return reports


def main() -> None:
    snapshot = verified_a06()
    rows = audit(snapshot)
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps({"snapshot": snapshot.name, "seasons": rows}, indent=2) + "\n")
    print(OUTPUT)


if __name__ == "__main__":
    main()

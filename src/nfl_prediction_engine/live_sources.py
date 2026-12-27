"""Receive and reconcile season-scoped prospective regular-season sources."""

import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

import polars as pl

from .audit import FRANCHISES
from .baseline import write_record
from .p01 import CoverageError
from .play_review import FAMILIES, REVIEW_FIELDS, TEAMS, _disposition

SEASON = 2026
SCORES = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
PLAYS = (
    "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_2026.parquet"
)
TEAM_CODES = {"LA": "LAR", "JAC": "JAX", "WSH": "WAS"}


def now():
    return datetime.now(UTC)


def canonical(team):
    return TEAM_CODES.get(team, team)


def receive(url, directory, name, suffix):
    started = now()
    with urlopen(url, timeout=45) as response:
        payload = response.read()
        updated = response.headers.get("Last-Modified")
    received = now()
    digest = sha256(payload).hexdigest()
    path = directory / f"{name}-{digest}.{suffix}"
    directory.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as stream:
            stream.write(payload)
    except FileExistsError:
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise CoverageError(f"Corrupt source receipt {name}.") from None
    receipt = dict(
        url=url,
        sha256=digest,
        bytes=len(payload),
        source_last_modified=updated,
        started_at=started.isoformat(),
        received_at=received.isoformat(),
        file=path.name,
    )
    write_record(
        directory / f"{name}-receipt-{received.strftime('%Y%m%dT%H%M%S%f')}.json", receipt
    )
    return path, receipt


def scoreboard(directory, week, *, season=SEASON):
    if season < SEASON:
        raise ValueError("Require an eligible prospective season.")
    if not 1 <= week <= 18:
        raise ValueError(f"Require one {season} regular-season week.")
    path, receipt = receive(
        f"{SCORES}?dates={season}&seasontype=2&week={week}&limit=100",
        directory,
        f"scores-w{week:02}",
        "json",
    )
    raw = json.loads(path.read_bytes())
    if raw["season"] != {"year": season, "type": 2} or raw["week"]["number"] != week:
        raise CoverageError("Scoreboard returned a different season or week.")
    games = {}
    for event in raw["events"]:
        if event["season"]["year"] != season or event["season"]["type"] != 2:
            raise CoverageError("Unexpected event season.")
        (competition,) = event["competitions"]
        sides = {side["homeAway"]: side for side in competition["competitors"]}
        home = canonical(sides["home"]["team"]["abbreviation"])
        away = canonical(sides["away"]["team"]["abbreviation"])
        game_id = f"{season}_{week:02}_{away}_{home}"
        status = competition["status"]["type"]
        if game_id in games or home == away:
            raise CoverageError("Duplicate or invalid scoreboard fixture.")
        game = dict(
            season=season,
            week=week,
            game_id=game_id,
            home=home,
            away=away,
            kickoff=datetime.fromisoformat(event["date"]),
            location="Neutral" if competition["neutralSite"] else "Home",
            pregame=status["name"] == "STATUS_SCHEDULED" and status["state"] == "pre",
            final=status["name"] == "STATUS_FINAL" and status["completed"] is True,
        )
        if game["final"]:
            game.update(
                home_score=int(sides["home"]["score"]), away_score=int(sides["away"]["score"])
            )
        games[game_id] = game
    if not games:
        raise CoverageError("Empty scoreboard.")
    return games, receipt


def reconcile(path, fixtures, last_week, *, season=SEASON):
    """Match the final score and one terminal play for each scheduled prior game."""
    if season < SEASON:
        raise ValueError("Require an eligible prospective season.")
    fields = REVIEW_FIELDS + ["desc", "total_home_score", "total_away_score"]
    plays = pl.read_parquet(path, columns=fields)
    if set(plays["season"]) != {season} or plays["season_type"].null_count():
        raise CoverageError("Play source is outside the requested season scope.")
    plays = plays.filter((pl.col("season_type") == "REG") & (pl.col("week") <= last_week))
    # Preserve source keys in the receipt. Canonicalize the Rams' code in the projection.
    plays = plays.with_columns(
        pl.col("game_id").str.replace(r"_LA_", "_LAR_").str.replace(r"_LA$", "_LAR"),
        pl.col("home_team", "away_team", "posteam", "defteam").replace(TEAM_CODES),
    )
    if set(plays["game_id"]) != fixtures.keys():
        missing = sorted(fixtures.keys() - set(plays["game_id"]))
        extra = sorted(set(plays["game_id"]) - fixtures.keys())
        raise CoverageError(
            f"Play/schedule validation failed. Missing {missing}; extra {extra}."
        )
    terminals = (
        plays.sort("play_id")
        .group_by("game_id")
        .agg(
            pl.col("play_id").last(),
            pl.col("desc").eq("END GAME").sum().alias("markers"),
            pl.col(
                "desc",
                "play_deleted",
                "home_team",
                "away_team",
                "week",
                "total_home_score",
                "total_away_score",
            ).last(),
        )
    )
    for row in terminals.iter_rows(named=True):
        game = fixtures[row["game_id"]]
        if (
            not game["final"]
            or row["markers"] != 1
            or row["desc"] != "END GAME"
            or row["play_deleted"] != 0
            or (row["home_team"], row["away_team"], row["week"])
            != (game["home"], game["away"], game["week"])
            or (row["total_home_score"], row["total_away_score"])
            != (game["home_score"], game["away_score"])
        ):
            raise CoverageError(
                f"No consistent FINAL and terminal score for {game['game_id']}."
            )
    keys = plays.select("game_id", "play_id")
    if sum(keys.null_count().row(0)) or keys.n_unique() != plays.height:
        raise CoverageError("Missing or duplicate play identity.")
    events = plays.with_columns(
        pl.col(team).cast(pl.String).replace(FRANCHISES).alias(f"{role}_franchise")
        for team, role in TEAMS.items()
    ).with_columns(_disposition().alias("disposition"))
    events = events.with_columns(
        pl.col("disposition").replace_strict(FAMILIES, default=None).alias("play_family")
    )
    unresolved = events.filter(pl.col("disposition") == "review")
    if unresolved.height:
        raise CoverageError(
            f"Frozen play rules require review for {unresolved.height} plays across "
            f"{unresolved['game_id'].n_unique()} games."
        )
    sums = (
        events.filter(pl.col("play_family").is_not_null())
        .group_by("game_id", "offense_franchise", "defense_franchise", "play_family", "down")
        .agg(pl.len().alias("count"), pl.col("yards_gained").sum())
        .sort("game_id", "offense_franchise", "defense_franchise", "play_family", "down")
    )
    groups = defaultdict(list)
    for game, *bucket in sums.iter_rows():
        groups[game].append(tuple(bucket))
    if groups.keys() != fixtures.keys():
        raise CoverageError("One or more completed games has no eligible plays.")
    return groups


def history(directory: Path, cutoff, last_week, *, season=SEASON):
    if season < SEASON or not 1 <= last_week < 18:
        raise ValueError("Require regular-season history within the prospective scope.")
    url = PLAYS.replace("play_by_play_2026", f"play_by_play_{season}")
    with ThreadPoolExecutor(max_workers=5) as pool:
        board = pool.map(
            lambda week: scoreboard(directory, week, season=season), range(1, last_week + 1)
        )
        pending = pool.submit(receive, url, directory, f"plays-{season}", "parquet")
        fixtures = {}
        receipts = []
        for games, receipt in board:
            if fixtures.keys() & games.keys():
                raise CoverageError("Game repeats across weeks.")
            fixtures.update(games)
            receipts.append(receipt)
        path, receipt = pending.result()
        receipts.append(receipt)
    if any(datetime.fromisoformat(row["received_at"]) > cutoff for row in receipts):
        raise CoverageError("A source arrived after the forecast cutoff.")
    if any(g["kickoff"] >= cutoff or not g["final"] for g in fixtures.values()):
        raise CoverageError("A required prior game has not reached a verified final state.")
    return (
        list(fixtures.values()),
        reconcile(path, fixtures, last_week, season=season),
        receipts,
    )

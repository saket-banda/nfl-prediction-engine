"""Access gates and immutable record checks for the revised final study."""

import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from math import isfinite
from pathlib import Path

from .baseline import write_record
from .p01 import CoverageError
from .retrospective import fingerprint
from .timing import POLICIES

STUDY = "revised_retrospective_final"
SEASONS = (2024, 2025)
ARMS = ("B", "reference")
FIT_APPROVALS = ("methodology", "pipeline")
INTAKE_APPROVALS = (*FIT_APPROVALS, "holdout_access")
REVIEWED_REVISION = "a5befb82c893544b70107c4b22a04937496fe835"


def require_approvals(config: dict, *, access: bool = False) -> None:
    if (
        config.get("study") != STUDY
        or config.get("holdout_seasons") != list(SEASONS)
        or config.get("reviewed_revision") != REVIEWED_REVISION
    ):
        raise CoverageError(
            "Unexpected final study, holdout season scope or reviewed revision."
        )
    approvals = config.get("approvals", {})
    for name in INTAKE_APPROVALS if access else FIT_APPROVALS:
        stamp = approvals.get(name)
        try:
            valid = isinstance(stamp, str) and date.fromisoformat(stamp).isoformat() == stamp
        except ValueError:
            valid = False
        if not valid:
            raise CoverageError(f"Missing dated owner approval: {name}.")


def verify_files(folder: Path, recorded: dict, required: set[str]) -> None:
    """Verify exactly the expected filenames and content fingerprints."""
    if recorded.keys() != required:
        raise CoverageError("Incomplete or unexpected sealed files.")
    for name in required:
        if Path(name).name != name or fingerprint(folder / name) != recorded[name]:
            raise CoverageError(f"Sealed file changed: {name}.")


def require_intake(
    config: dict, folder: Path, seal: dict, expected_files: set[str], snapshot: str
) -> None:
    require_approvals(config, access=True)
    if (
        seal.get("study") != STUDY
        or seal.get("status") != "verified"
        or seal.get("snapshot") != snapshot
        or seal.get("reviewed_revision") != config["reviewed_revision"]
        or seal.get("policies") != list(POLICIES)
    ):
        raise CoverageError("Require the independently verified A06 fit seal.")
    verify_files(folder, seal.get("files", {}), expected_files)


@dataclass(frozen=True)
class Fixture:
    game: str
    season: int
    week: int
    kickoff: datetime
    home: str
    away: str


def fixtures_by_game(fixtures: Iterable[Fixture]) -> dict[str, Fixture]:
    games = {}
    for fixture in fixtures:
        if (
            fixture.game in games
            or not fixture.game
            or not 1 <= fixture.week <= 18
            or fixture.kickoff.utcoffset() != timedelta(0)
            or not fixture.home
            or not fixture.away
            or fixture.home == fixture.away
        ):
            raise CoverageError(f"Invalid or duplicate fixture: {fixture.game}.")
        games[fixture.game] = fixture
    return games


def slate_cutoff(slate: Iterable[Fixture]) -> datetime:
    openings = [fixture.kickoff for fixture in slate]
    if not openings:
        raise CoverageError("Missing target slate.")
    return min(openings) - timedelta(hours=24)


def eligible_games(
    fixtures: Iterable[Fixture], policy: str, season: int, week: int, cutoff: datetime
) -> set[str]:
    lag = POLICIES[policy]
    return {
        g.game
        for g in fixtures
        if g.kickoff < cutoff and (g.season, g.week) < (season, week - lag)
    }


@dataclass(frozen=True)
class Score:
    game: str
    home: str
    away: str
    home_points: int
    away_points: int


@dataclass(frozen=True)
class Play:
    game: str
    play_id: int
    offense: str
    defense: str
    family: str
    down: int
    yards: float


def check_source_rows(
    games: Mapping[str, Fixture], scores: Iterable[Score], plays: Iterable[Play]
) -> tuple[dict[str, Score], dict[str, list[Play]]]:
    """Run within intake. Keep target score values out of coverage evidence."""
    score_rows = {}
    play_keys = set()
    play_rows: dict[str, list[Play]] = {}
    for score in scores:
        fixture = games.get(score.game)
        if (
            fixture is None
            or score.game in score_rows
            or (score.home, score.away) != (fixture.home, fixture.away)
            or any(type(p) is not int or p < 0 for p in (score.home_points, score.away_points))
        ):
            raise CoverageError(f"Unexpected, invalid or duplicate result: {score.game}.")
        score_rows[score.game] = score
    for play in plays:
        fixture = games.get(play.game)
        key = play.game, play.play_id
        if (
            fixture is None
            or key in play_keys
            or play.play_id <= 0
            or {play.offense, play.defense} != {fixture.home, fixture.away}
            or play.family not in ("pass", "run")
            or not 1 <= play.down <= 4
            or not isfinite(play.yards)
        ):
            raise CoverageError(f"Unexpected, invalid or duplicate eligible play: {key}.")
        play_keys.add(key)
        play_rows.setdefault(play.game, []).append(play)
    if score_rows.keys() != games.keys() or play_rows.keys() != games.keys():
        raise CoverageError("Missing fixture results or eligible plays.")
    return score_rows, play_rows


def scoped_history(
    games: Mapping[str, Fixture],
    scores: Mapping[str, Score],
    plays: Mapping[str, list[Play]],
    policy: str,
    season: int,
    week: int,
) -> tuple[dict[str, Score], dict[str, list[Play]]]:
    """Materialize only eligible rows for this policy and slate within intake."""
    slate = [
        fixture
        for fixture in games.values()
        if (fixture.season, fixture.week) == (season, week)
    ]
    keys = eligible_games(games.values(), policy, season, week, slate_cutoff(slate))
    return {game: scores[game] for game in sorted(keys)}, {
        game: plays[game] for game in sorted(keys)
    }


def seal_forecasts(
    folder: Path,
    targets: Mapping[str, str],
    coverage: dict,
    fits: dict[str, dict],
    batch_files: set[str],
) -> dict:
    """Verify persisted slate records before permitting the evaluation result open."""
    if not targets or set(fits) != set(POLICIES) or coverage.get("status") != "verified":
        raise CoverageError("Require coverage and both fitted policies.")
    if not coverage.get("snapshot"):
        raise CoverageError("Missing coverage snapshot.")
    seen = set()
    for name in sorted(batch_files):
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.json", name):
            raise CoverageError("Invalid forecast batch name.")
        record = json.loads((folder / name).read_text())
        policy = record.get("policy")
        if (
            policy not in fits
            or record.get("snapshot") != coverage["snapshot"]
            or record.get("model_version") != fits[policy]["model_version"]
            or set(record.get("arms", {})) != set(ARMS)
            or not record.get("cutoff_utc")
        ):
            raise CoverageError(f"Unexpected forecast batch identity: {name}.")
        slate = {game for game, cutoff in targets.items() if cutoff == record["cutoff_utc"]}
        for arm, rows in record["arms"].items():
            games = set()
            for row in rows:
                game, p = row["game_id"], row["probability"]
                key = policy, arm, game
                if (
                    game not in slate
                    or key in seen
                    or type(p) not in (float, int)
                    or not isfinite(p)
                    or not 0 <= p <= 1
                    or (arm == "reference" and p != fits[policy]["reference_probability"])
                ):
                    raise CoverageError(f"Unexpected forecast for {key}.")
                seen.add(key)
                games.add(game)
            if not slate or games != slate:
                raise CoverageError(f"Incomplete forecast slate: {name}, {arm}.")
    if seen != {(p, arm, game) for p in POLICIES for arm in ARMS for game in targets}:
        raise CoverageError("Incomplete forecast ledger.")
    seal = {
        "study": STUDY,
        "status": "verified",
        "coverage": coverage,
        "targets": dict(targets),
        "fits": fits,
        "files": {name: fingerprint(folder / name) for name in sorted(batch_files)},
        "generated_at_utc": datetime.now(UTC).isoformat(),
    }
    write_record(folder / "forecast_seal.json", seal)
    return json.loads((folder / "forecast_seal.json").read_text())


def open_evaluation(folder, targets, coverage, fits, batch_files, open_results):
    """Open results only when a matching seal and unchanged complete ledger exist."""
    path = folder / "forecast_seal.json"
    if not path.is_file():
        raise CoverageError("Require a sealed forecast ledger.")
    seal = json.loads(path.read_text())
    verify_files(folder, seal.get("files", {}), batch_files)
    seal_forecasts(folder, targets, coverage, fits, batch_files)
    return open_results()

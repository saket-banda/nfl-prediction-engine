"""Read the hosted dashboard projection and align the two frozen forecasts."""

import json
import os
import subprocess
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / ".supabase/dashboard/pg_service.conf"
PREVIEW = (
    ROOT
    / "artifacts/prospective/week-17-preflight"
    / ("preflight-d729266b479da7066a5d9e8bb044d1cd90a82e951392ad3c589aa26d4d3799da.json")
)
WEEK17 = (2026, 17)
WEEK16 = (2026, 16)
CUTOFF = "2026-12-31T01:15:00+00:00"
LABELS = {"independent": "Model B", "shadow": "Season-reset challenger", "kalshi": "Kalshi"}
PREFIX = {"independent": "B-", "shadow": "dynamic-season-reset-"}
QUERY = """
begin read only;
set local statement_timeout = '5s';
select json_build_object(
  'role', current_user,
  'odds', coalesce((select json_agg(v order by season, week, kickoff_at, game_id, model_version)
                   from nfl_market.dashboard_odds v), '[]'::json),
  'paper', coalesce((select json_agg(v order by season, week, game_id, model_version)
                    from nfl_market.dashboard_paper v), '[]'::json),
  'preliminary', coalesce((select json_agg(v order by season, week, kickoff_at, game_id)
                          from nfl_market.dashboard_preliminary v), '[]'::json)
);
commit;
"""


def now_utc():
    return datetime.now(UTC)


def read_dashboard():
    service = Path(os.environ.get("NFL_DASHBOARD_SERVICE_FILE", SERVICE))
    env = os.environ | {"PGSERVICEFILE": str(service)}
    result = subprocess.run(
        ["psql", "-X", "-w", "-qAt", "-v", "ON_ERROR_STOP=1", "service=nfl-dashboard"],
        input=QUERY,
        capture_output=True,
        text=True,
        check=True,
        timeout=18,
        env=env,
    )
    payload = json.loads(result.stdout)
    if payload["role"] != "nfl_dashboard_reader":
        raise ValueError("The dashboard must use its dedicated reader role.")
    if any(
        row["season"] < 2026 or row["study"] != "prospective"
        for table in ("odds", "paper")
        for row in payload[table]
    ):
        raise ValueError("The dashboard received a row outside its prospective scope.")
    if any(row["season"] < 2026 for row in payload["preliminary"]):
        raise ValueError("The dashboard received an ineligible preliminary row.")
    return payload


def preview_fixtures():
    """Read only schedule metadata from the pre-capture Week 17 proof."""
    path = Path(os.environ.get("NFL_DASHBOARD_PREVIEW_FILE", PREVIEW))
    if not path.is_file():
        return []
    data = path.read_bytes()
    if sha256(data).hexdigest() != path.stem.removeprefix("preflight-"):
        raise ValueError("Week 17 schedule preview failed its fingerprint check.")
    payload = json.loads(data)
    if payload["cutoff_at"] != CUTOFF or payload["blocked"] or len(payload["matches"]) != 16:
        raise ValueError("Invalid Week 17 schedule preview.")
    return [
        {name: game[name] for name in ("game_id", "home_team", "away_team", "kickoff_at")}
        | {"cutoff_at": CUTOFF}
        for game in payload["matches"]
    ]


def versions_for(rows, arm):
    ordered = sorted(
        rows, key=lambda row: datetime.fromisoformat(row["generated_at"]), reverse=True
    )
    return list(
        dict.fromkeys(
            row["model_version"]
            for row in ordered
            if row["model_version"].startswith(PREFIX[arm])
        )
    )


def slate_games(fixtures, odds, versions):
    """Join at game and cutoff and verify both arms see the same quote and score."""
    games = {}
    for row in fixtures:
        key = row["game_id"], datetime.fromisoformat(row["cutoff_at"])
        if key in games:
            raise ValueError("The dashboard schedule has a duplicate game and cutoff.")
        games[key] = row | {"probabilities": {}, "forecast_type": "pending"}
    shared = (
        "home_team",
        "away_team",
        "kickoff_at",
        "market_ticker",
        "observed_at",
        "yes_bid",
        "yes_ask",
        "market_probability",
        "home_score",
        "away_score",
        "outcome_revision",
    )
    by_version = {version: arm for arm, version in versions.items()}
    for row in odds:
        arm = by_version.get(row["model_version"])
        if arm is None:
            continue
        key = row["game_id"], datetime.fromisoformat(row["cutoff_at"])
        game = games.setdefault(key, {"game_id": row["game_id"], "probabilities": {}})
        if arm in game["probabilities"] or any(
            name in game
            and (
                datetime.fromisoformat(game[name]) != datetime.fromisoformat(row[name])
                if name in ("kickoff_at", "observed_at")
                else game[name] != row[name]
            )
            for name in shared
        ):
            raise ValueError("The two forecasts disagree on the game, quote, or outcome.")
        game.update({name: row[name] for name in shared})
        game["cutoff_at"] = row["cutoff_at"]
        game["forecast_type"] = "official"
        game["probabilities"][arm] = row["model_probability"]
        game.setdefault("timestamps", {})[arm] = row["generated_at"]
        game.setdefault("model_versions", {})[arm] = row["model_version"]
    return sorted(
        games.values(),
        key=lambda game: (datetime.fromisoformat(game["kickoff_at"]), game["game_id"]),
    )


def preliminary_games(rows):
    """Map the current preliminary projection to cards without joining any official rows."""
    return [
        row
        | {
            "forecast_type": "preliminary",
            "probabilities": {
                "independent": row["model_b_probability"],
                "shadow": row["challenger_probability"],
            },
            "changes": {
                "independent": row["model_b_change"],
                "shadow": row["challenger_change"],
            },
            "timestamps": dict.fromkeys(PREFIX, row["generated_at"]),
            "model_versions": {
                "independent": row["model_b_version"],
                "shadow": row["challenger_version"],
            },
            "observed_at": row["market_observed_at"],
        }
        for row in rows
    ]

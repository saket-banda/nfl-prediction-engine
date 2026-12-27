"""Summarize score history visible in the prospective dashboard projection."""

from collections import defaultdict
from datetime import datetime

from nfl_prediction_engine.forecast_contract import LOOKBACK


def team_context(odds, season, week, cutoff):
    """Use distinct games and the latest visible result received before the cutoff."""
    cutoff = datetime.fromisoformat(cutoff)
    results = {}
    for row in odds:
        if row["season"] != season or row["week"] >= week or row["home_score"] is None:
            continue
        revision = datetime.fromisoformat(row["outcome_revision"])
        key = row["game_id"]
        if revision >= cutoff or (key in results and revision <= results[key][0]):
            continue
        results[key] = revision, row

    by_team = defaultdict(list)
    for _, row in sorted(
        results.values(),
        key=lambda item: datetime.fromisoformat(item[1]["kickoff_at"]),
        reverse=True,
    ):
        home, away = row["home_team"], row["away_team"]
        hs, aws = row["home_score"], row["away_score"]
        by_team[home].append(hs - aws)
        by_team[away].append(aws - hs)

    rows = []
    for team, margins in by_team.items():
        recent = margins[:LOOKBACK]
        rows.append(
            {
                "Team": team,
                "Games": len(margins),
                "Wins": sum(margin > 0 for margin in margins),
                "Losses": sum(margin < 0 for margin in margins),
                "Ties": margins.count(0),
                "Recent games": len(recent),
                "Recent point margin per game": sum(recent) / len(recent),
            }
        )
    return sorted(rows, key=lambda row: (-row["Recent point margin per game"], row["Team"]))

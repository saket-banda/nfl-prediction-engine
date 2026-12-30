"""Check that dated availability screening respects the common slate cutoff."""

from nfl_prediction_engine.availability_audit import season_coverage


def test_availability_timestamp_and_missing_team_week_counts():
    def row(team, stamp, *, week="1", status="Out"):
        return {
            "season": "2023",
            "game_type": "REG",
            "team": team,
            "week": week,
            "gsis_id": "00-0039999",
            "position": "QB",
            "report_status": status,
            "date_modified": stamp,
        }

    cutoff = "2023-09-07T00:20:00+00:00"
    report = season_coverage(
        [
            row("KC", cutoff, status="Questionable"),
            row("KC", "2023-09-07T00:21:00Z"),
            row("DET", "2023-09-06T15:00:00-04:00"),
            row("BUF", "2023-09-06T15:00:00-04:00"),
        ],
        2023,
        [(1, cutoff, "KC", "DET")],
    )
    assert report["row_counts"]["before_cutoff_status_with_id"] == 2
    assert report["row_counts"]["player_weeks_with_multiple_timed_statuses"] == 1
    assert report["qb_status"]["both_teams_games"] == 1
    assert report["unmatched_team_week_rows"] == {"W01 BUF": 1}

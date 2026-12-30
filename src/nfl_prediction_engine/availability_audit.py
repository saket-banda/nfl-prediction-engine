"""Screen dated injury report coverage on three development seasons without outcomes."""

import argparse
import csv
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .audit import FRANCHISES
from .baseline import write_record
from .p01 import A06, CoverageError, verified_a06
from .retrospective import fingerprint, readonly

SOURCE = {
    2017: "0d5139fbf41b0866517bd2bd5fd85bb20dbd4dd9bc36a706fed030a88731de6f",
    2022: "5f0d60324e597edd1a2ced8540b04e40b51dd440591dd1df11b8d96343387c9e",
    2023: "16b04e21da5aa3944cfa9c22cafcc84ed7e6d9866eaddf0344e9b8cbf2f63afe",
}
EMPTY = {"", "NA"}


def season_coverage(rows, season, games):
    """A source's last-modified field is a screen, not version publication evidence."""
    deadlines, seen = {}, defaultdict(set)
    for week, cutoff, home, away in games:
        for team in (home, away):
            deadlines[week, team] = datetime.fromisoformat(cutoff)
    counts = Counter()
    team_sets = defaultdict(set)
    unmatched = Counter()
    for row in rows:
        if int(row["season"]) != season:
            raise CoverageError(f"Unexpected season in the {season} injury asset.")
        if row["game_type"] != "REG":
            continue
        team = FRANCHISES.get(row["team"], row["team"])
        side = int(row["week"]), team
        if side not in deadlines:
            unmatched[f"W{side[0]:02} {side[1]}"] += 1
            continue
        counts["rows"] += 1
        status = row["report_status"]
        position = row["position"]
        has_id = row["gsis_id"] not in EMPTY
        date = row["date_modified"]
        is_status = status not in EMPTY
        counts["player_id"] += has_id
        counts["game_status"] += is_status
        if date in EMPTY:
            continue
        stamp = datetime.fromisoformat(date)
        if stamp.tzinfo is None:
            raise CoverageError("Injury modification time must include a time zone.")
        counts["timestamp"] += 1
        before = stamp <= deadlines[side]
        counts["before_cutoff_rows"] += before
        if has_id and is_status:
            seen[*side, row["gsis_id"]].add((stamp, status))
            counts["timed_status_with_id"] += 1
            counts["before_cutoff_status_with_id"] += before
            if before:
                team_sets["status"].add(side)
                if position == "QB":
                    team_sets["qb_status"].add(side)
                if position != "QB" and status == "Out":
                    team_sets["non_qb_out"].add(side)
    counts["player_weeks_with_multiple_timed_statuses"] = sum(
        len({status for _, status in versions}) > 1 for versions in seen.values()
    )
    result = {
        "row_counts": counts,
        "team_weeks": len(deadlines),
        "games": len(games),
        "unmatched_team_week_rows": unmatched,
    }
    for group in ("status", "qb_status", "non_qb_out"):
        sides = team_sets[group]
        result[group] = {
            "team_weeks": len(sides),
            "both_teams_games": sum(
                (w, h) in sides and (w, a) in sides for w, _, h, a in games
            ),
        }
    result["cutoff_examples_utc"] = {
        str(week): deadline.isoformat()
        for (week, _), deadline in deadlines.items()
        if week in (1, 2, 15, 16)
    }
    return result


def audit(directory):
    snapshot = verified_a06()
    reports, sources = {}, {}
    with closing(readonly(snapshot / "inputs.sqlite3")) as db:
        for year, digest in SOURCE.items():
            path = directory / f"injuries_{year}.csv"
            receipt = fingerprint(path)
            if receipt["sha256"] != digest:
                raise CoverageError(f"Injury source changed for {year}.")
            games = db.execute(
                """SELECT season_week.week,week_cutoff.cutoff_utc,
                          season_week.home_franchise,season_week.away_franchise
                   FROM games season_week JOIN weeks week_cutoff USING(season,week)
                   WHERE season_week.season=?""",
                (year,),
            ).fetchall()
            with path.open(newline="") as handle:
                reports[str(year)] = season_coverage(csv.DictReader(handle), year, games)
            sources[str(year)] = receipt
    return {
        "scope": "timestamp screen only",
        "snapshot": A06,
        "game_labels_read": False,
        "fits": 0,
        "reports": reports,
        "sources": sources,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write_record(args.output, audit(args.directory))


if __name__ == "__main__":
    main()

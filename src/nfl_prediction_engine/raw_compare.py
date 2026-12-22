"""Compare a small pinned game sample. This is not a general nflfastR parser."""

import gzip
import json
import re
from pathlib import Path
from typing import NamedTuple

import polars as pl

from .audit_inputs import YEARS
from .play_review import FAMILIES

# Offensive stat IDs in nflfastR's R/helper_tidy_play_stats.R. A completion can
# include a receiver's stat too. Only the primary offensive stat enters the sum.
PRIMARY = {"RUSH": {10, 11}, "PASS": {14, 15, 16}, "INTERCEPTION": {19}, "SACK": {20}}
OFFENSE = set.union(*PRIMARY.values())
CONVERSION = {75, 76, 77, 78, 99, 100, 104, 105}
LATERAL = {12, 13, 23, 24}
NON_OFFENSE = {
    "TIMEOUT",
    "KICK_OFF",
    "PENALTY",
    "FIELD_GOAL",
    "PUNT",
    "UNSPECIFIED",
    "END_QUARTER",
    "GAME_START",
    "XP_KICK",
    "END_GAME",
}


class Play(NamedTuple):
    disposition: str
    down: int
    possession: str
    yards: int


def _reconstruct(row: dict, teams: set[str]) -> Play | None:
    """Use the raw event alone. Reject unfamiliar offensive cases in this pilot."""
    kind = row["playType"]
    if row["playDeleted"] is True:
        return None
    if row["playDeleted"] is not False or not isinstance(row["playStats"], list):
        raise ValueError("Missing deletion flag or stat list.")
    codes = {s["statId"] for s in row["playStats"]}
    if codes & CONVERSION:
        return None
    primary = [s for s in row["playStats"] if s["statId"] in OFFENSE]
    if kind in NON_OFFENSE and not primary:
        return None
    if (
        len(primary) != 1
        or primary[0]["statId"] not in PRIMARY.get(kind, set())
        or codes & LATERAL
    ):
        raise ValueError("Unsupported or ambiguous offensive stat.")
    stat = primary[0]
    team = row.get("possessionTeam.abbreviation")
    down, yards = row.get("down"), stat.get("yards")
    if (
        type(down) is not int
        or down not in range(1, 5)
        or type(yards) is not int
        or team not in teams
        or stat.get("team.abbreviation") != team
        or not row.get("playDescription")
    ):
        raise ValueError("Incomplete or inconsistent offensive fields.")
    # Use only action words locally. No descriptions leave this function.
    description = row["playDescription"].lower()
    if re.search(r"\b(kneels?|spikes?)\b", description):
        return None
    if kind == "RUSH":
        disposition = "scramble" if re.search(r"\bscrambles?\b", description) else "run"
    else:
        disposition = "sack" if kind == "SACK" else "pass"
    return Play(disposition, down, team, yards)


def _index(events: list[dict], key: str) -> dict:
    indexed = {}
    for event in events:
        identifier = event.get(key)
        if (
            type(identifier) not in (int, float)
            or not float(identifier).is_integer()
            or identifier in indexed
        ):
            raise ValueError("Missing, invalid or duplicate play key.")
        indexed[identifier] = event
    return indexed


def compare_game(path: Path, game_id: str, processed: pl.DataFrame) -> dict:
    """Audit one raw file against one classified game. Caller verifies pins and dates."""
    year, week, away, home = game_id.split("_")
    if int(year) not in YEARS or path.name != f"{game_id}.json.gz":
        raise ValueError("Unreviewed game path or season.")
    if set(processed.select("season", "week", "game_id").rows()) != {
        (int(year), int(week), game_id)
    }:
        raise ValueError("Expected a single matching processed game.")
    with gzip.open(path, "rt", encoding="utf8") as stream:
        game = json.load(stream)["data"]["viewer"]["gameDetail"]
    if game["homeTeam"]["abbreviation"] != [home] or game["visitorTeam"]["abbreviation"] != [
        away
    ]:
        raise ValueError("Raw matchup disagrees with game ID.")

    raw = _index(game["plays"], "playId")
    markers = [x for x in raw.values() if x["playType"] == "END_GAME" and not x["playDeleted"]]
    if (
        game.get("phase") != ["FINAL"]
        or len(markers) != 1
        or markers[0]["orderSequence"] != max(x["orderSequence"] for x in raw.values())
    ):
        raise ValueError("Missing or inconsistent game completion evidence.")
    fields = ["play_id", "play_family", "disposition", "down", "posteam", "yards_gained"]
    reference = _index(processed.select(fields).to_dicts(), "play_id")
    derived = {i: p for i, row in raw.items() if (p := _reconstruct(row, {away, home}))}
    retained = {
        i: Play(r["disposition"], r["down"], r["posteam"], r["yards_gained"])
        for i, r in reference.items()
        if r["play_family"] is not None
    }
    extra = raw.keys() - reference.keys()
    shared = derived.keys() & retained.keys()
    report = {
        "raw_final": True,
        "end_markers": len(markers),
        "end_marker_has_time": bool(markers[0].get("timeOfDay")),
        "raw_rows": len(raw),
        "processed_rows": len(reference),
        "raw_only": len(extra),
        "raw_only_timeout": sum(raw[i]["playType"] == "TIMEOUT" for i in extra),
        "raw_only_deleted": sum(raw[i]["playDeleted"] for i in extra),
        "processed_only": len(reference.keys() - raw.keys()),
        "raw_eligible": len(derived),
        "processed_eligible": len(retained),
        "eligible_raw_only": len(derived.keys() - retained.keys()),
        "eligible_processed_only": len(retained.keys() - derived.keys()),
        "matched_eligible": len(shared),
        "top_level_yard_differences": sum(
            raw[i].get("yards") != p.yards for i, p in derived.items()
        ),
        "yard_differences_on_interceptions": sum(
            raw[i]["playType"] == "INTERCEPTION" and raw[i].get("yards") != p.yards
            for i, p in derived.items()
        ),
    }
    for field in Play._fields:
        report[f"different_{field}"] = sum(
            getattr(derived[i], field) != getattr(retained[i], field) for i in shared
        )
    for source, plays in (("raw", derived), ("processed", retained)):
        for family in ("pass", "run"):
            yards = [p.yards for p in plays.values() if FAMILIES[p.disposition] == family]
            report[f"{source}_{family}_count"] = len(yards)
            report[f"{source}_{family}_yards"] = sum(yards)
    return report

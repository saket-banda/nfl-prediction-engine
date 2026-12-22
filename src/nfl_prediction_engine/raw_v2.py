"""Phase 2G audit only. Normalize reviewed exceptions before the frozen A11 rules."""

import re

from .raw_compare import LATERAL, OFFENSE, Play, _index, _reconstruct


def terminal(game: dict, game_id: str) -> dict:
    _, _, away, home = game_id.split("_")
    if (
        game["homeTeam"]["abbreviation"] != [home]
        or game["visitorTeam"]["abbreviation"] != [away]
        or game.get("phase") not in (["FINAL"], ["FINAL_OVERTIME"])
    ):
        raise ValueError("Wrong teams or nonfinal game.")
    events = _index(game["plays"], "playId")
    ends = [
        e
        for e in events.values()
        if e.get("playType") == "END_GAME" and e["playDeleted"] is False
    ]
    if len(ends) != 1 or ends[0]["orderSequence"] != max(
        e["orderSequence"] for e in events.values()
    ):
        raise ValueError("Inconsistent end marker.")
    return events


def reconstruct(event: dict, teams: set[str]) -> Play | None:
    if event["playDeleted"] is True:
        return None
    kind = event["playType"]
    stats = event["playStats"]
    text = (event.get("playDescription") or "").lower()
    primary = [s for s in stats if s["statId"] in OFFENSE]
    codes = {s["statId"] for s in stats}
    if kind == "PASS" and codes & OFFENSE == {19} and re.search(r"\bintercept", text):
        event = dict(event, playType="INTERCEPTION")
    if kind == "UNSPECIFIED" and codes & OFFENSE == {10}:
        event = dict(event, playType="RUSH")
    if kind == "PASS" and codes & LATERAL == {23} and codes & OFFENSE == {15}:
        # The passer already includes both receiving segments.
        parts = [s for s in stats if s["statId"] in (21, 23)]
        if (
            len(primary) == 1
            and len(parts) == 2
            and 21 in codes
            and all(
                type(s["yards"]) is int
                and s["team.abbreviation"] == primary[0]["team.abbreviation"]
                for s in parts
            )
            and sum(s["yards"] for s in parts) == primary[0]["yards"]
        ):
            event = dict(event, playStats=[s for s in stats if s["statId"] != 23])
    play = _reconstruct(event, teams)
    if kind == "PASS" and 14 in codes and re.search(r"\bspiked\b", text):
        return None
    return play

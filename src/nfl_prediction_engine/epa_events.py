"""Reconcile cutoff-eligible EPA and series inputs from pinned event sequences."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isfinite

import polars as pl

from .audit import FRANCHISES
from .audit_inputs import CACHE, YEARS
from .p01 import CoverageError

FIELDS = (
    "game_id",
    "play_id",
    "order_sequence",
    "qtr",
    "game_half",
    "quarter_end",
    "desc",
    "posteam",
    "defteam",
    "down",
    "ydstogo",
    "yardline_100",
    "half_seconds_remaining",
    "play_type",
    "play_deleted",
    "two_point_attempt",
    "touchdown",
    "td_team",
    "safety",
    "field_goal_result",
    "first_down",
    "first_down_penalty",
    "interception",
    "fumble_lost",
    "series",
    "series_success",
    "total_home_score",
    "total_away_score",
)
SCRIMMAGE = {"pass", "run", "punt", "field_goal", "qb_kneel", "qb_spike"}
OTHER = {"kickoff", "extra_point", "no_play", None}
FAMILY_INDEX = {"pass": 0, "run": 1}
State = tuple[int, int, int, int]


@dataclass
class GameEvents:
    observations: list
    plays: list
    series: dict
    eligible: Counter
    valid_transitions: Counter
    transition_types: Counter
    series_candidates: int
    series_excluded_kneels: int
    epa_issues: Counter
    series_issues: Counter
    evidence: list | None = None

    def flag(self, group, reason, *rows, **details):
        (self.epa_issues if group == "epa" else self.series_issues)[reason] += 1
        if self.evidence is not None:
            self.evidence.append(
                {
                    "group": group,
                    "reason": reason,
                    "play_ids": [int(row["play_id"]) for row in rows if row is not None],
                    **details,
                }
            )


def normalize(team):
    return FRANCHISES.get(team, team)


def official(row):
    return row["play_deleted"] != 1 and row["two_point_attempt"] != 1


def state(row, teams) -> State | None:
    if not official(row) or row["play_type"] not in SCRIMMAGE:
        return None
    down, distance, field, clock = (
        row[name] for name in ("down", "ydstogo", "yardline_100", "half_seconds_remaining")
    )
    if (
        {normalize(row["posteam"]), normalize(row["defteam"])} != set(teams)
        or down not in (1, 2, 3, 4)
        or not all(
            isinstance(x, (int, float)) and isfinite(x) and x == int(x)
            for x in (distance, field, clock)
        )
        or distance <= 0
        or not 0 <= field <= 100
        or not 0 <= clock <= 1800
    ):
        return None
    return (
        int(down) - 1,
        int(distance > 2) + int(distance > 6) + int(distance > 10),
        max(0, (int(field) - 1) // 10),
        int(clock > 120) + int(clock > 300) + int(clock > 900),
    )


def score_event(row, teams):
    if not official(row) or row["play_type"] == "extra_point":
        return None
    events = [
        (flag, normalize(team), points)
        for flag, team, points in (
            (row["touchdown"] == 1, row["td_team"], 7),
            (row["field_goal_result"] == "made", row["posteam"], 3),
            (row["safety"] == 1, row["defteam"], 2),
        )
        if flag
    ]
    if not events:
        return None
    if len(events) != 1 or events[0][1] not in teams:
        raise CoverageError("ambiguous score credit")
    _, scorer, amount = events[0]
    return scorer, amount


def signed(score, offense):
    return score[1] if score[0] == offense else -score[1]


def validate_score_events(rows, teams, output):
    prior = (0, 0)
    for row in rows:
        tally = (row["total_home_score"], row["total_away_score"])
        if any(value is None for value in tally):
            output.flag("epa", "missing running score", row)
            continue
        try:
            score = score_event(row, teams)
        except CoverageError:
            score = None  # epa_half records the ambiguous scoring event.
        if score and row["qtr"] in (1, 2, 3, 4):
            changes = tuple(value - old for value, old in zip(tally, prior, strict=True))
            scorer = teams.index(score[0])
            scoreboard_value = 6 if score[1] == 7 else score[1]
            if changes[scorer] != scoreboard_value or changes[1 - scorer] != 0:
                output.flag(
                    "epa", "scoring flag differs from running score", row, score_change=changes
                )
        prior = tally


def complete_half(half, rows, all_rows):
    q = 2 if half == "Half1" else 4
    if any(row["quarter_end"] == 1 and row["qtr"] == q for row in rows):
        return True
    return half == "Half2" and (
        any((row["desc"] or "").startswith("END GAME") and row["qtr"] == 4 for row in rows)
        or any(row["qtr"] == 5 and row["game_half"] == "Overtime" for row in all_rows)
    )


def epa_half(rows, teams, eligible, complete, output):
    next_cell, next_team, next_score = None, None, None
    # Track ambiguity only as far back as a verified state or score resolves it.
    transition_block = False
    scoring_block = False
    blocker = None
    if not complete:
        output.flag("epa", "unverified half terminal", *rows[-1:])
    for row in reversed(rows):
        identity = int(row["play_id"])
        team = normalize(row["posteam"])
        kind = row["play_type"]
        cell = state(row, teams)
        current_score = None
        try:
            current_score = score_event(row, teams)
        except CoverageError as error:
            output.flag("epa", str(error), row)
            blocker = row
            scoring_block = transition_block = True
        if current_score is not None:
            next_score, scoring_block = current_score, False
        if cell is not None:
            if not scoring_block and (next_score is not None or complete):
                output.observations.append(
                    (cell, signed(next_score, team) if next_score else 0)
                )
        elif official(row) and kind in SCRIMMAGE:
            output.flag("epa", "invalid official scrimmage state", row)
            transition_block = True
            blocker = row
        elif official(row) and kind not in OTHER:
            output.flag("epa", "unrecognized official event", row)
            transition_block = True
            blocker = row
        if identity in eligible:
            family, expected_offense, expected_defense = eligible[identity]
            output.eligible[family] += 1
            if (team, normalize(row["defteam"])) != (expected_offense, expected_defense):
                output.flag("epa", "eligible play orientation mismatch", row)
            elif cell is None:
                output.flag("epa", "missing eligible state", row)
            elif current_score is not None:
                output.plays.append((team, family, cell, None, signed(current_score, team)))
                output.valid_transitions[family] += 1
                output.transition_types["score_terminal"] += 1
            elif transition_block:
                output.flag("epa", "unresolved intervening event", row, blocker)
            elif next_cell is not None:
                output.plays.append(
                    (team, family, cell, next_cell, 1 if team == next_team else -1)
                )
                output.valid_transitions[family] += 1
                output.transition_types[
                    "possession_retained" if team == next_team else "possession_changed"
                ] += 1
            elif complete:
                output.plays.append((team, family, cell, None, 0))
                output.valid_transitions[family] += 1
                output.transition_types["half_terminal"] += 1
            else:
                output.flag("epa", "missing eligible endpoint", row)
        if cell is not None:
            next_cell, next_team, transition_block = cell, team, False
        elif current_score is not None:
            # A scoring event without a valid intervening snap needs explicit attribution.
            next_cell, next_team, transition_block = None, None, True
            blocker = row
        elif official(row) and kind == "kickoff":
            transition_block = True
            blocker = row


def series_half(rows, teams, eligible, complete, output):
    oriented, candidates = defaultdict(list), defaultdict(list)
    following = {}
    next_snap = None
    for index in reversed(range(len(rows))):
        row = rows[index]
        following[index] = next_snap
        if official(row) and row["play_type"] in SCRIMMAGE:
            next_snap = row
    for index, row in enumerate(rows):
        offense = normalize(row["posteam"])
        key = (offense, row["series"])
        if int(row["play_id"]) in eligible:
            candidates[key].append(row)
        if (
            official(row)
            and offense in teams
            and (row["play_type"] in SCRIMMAGE or row["first_down_penalty"] == 1)
        ):
            oriented[key].append((index, row))
    for key in sorted(candidates, key=str):
        output.series_candidates += 1
        offense, identity = key
        events = oriented[key]
        if (
            not events
            or not isinstance(identity, (int, float))
            or not isfinite(identity)
            or identity < 1
            or identity != int(identity)
        ):
            output.flag("series", "missing official series boundary", *candidates[key])
            continue
        index, last = events[-1]
        if last["play_type"] == "qb_kneel":
            output.series_excluded_kneels += 1
            continue
        try:
            score = score_event(last, teams)
        except CoverageError:
            output.flag("series", "ambiguous series score credit", last)
            continue
        later = following[index]
        if score is not None:
            outcome = int(score == (offense, 7))
        elif last["first_down"] == 1 or last["first_down_penalty"] == 1:
            if (later is None and not complete) or (
                later is not None
                and (normalize(later["posteam"]) != offense or later["series"] == identity)
            ):
                output.flag(
                    "series", "first-down endpoint lacks new same-offense series", last, later
                )
                continue
            outcome = 1
        elif (
            last["play_type"] in ("punt", "field_goal")
            or last["interception"] == 1
            or last["fumble_lost"] == 1
            or (
                later is not None
                and normalize(later["posteam"]) in teams
                and normalize(later["posteam"]) != offense
            )
            or (later is None and complete)
        ):
            outcome = 0
        else:
            output.flag("series", "unresolved series terminal", last, later)
            continue
        supported = {row["series_success"] for _, row in events}
        if supported != {outcome}:
            output.flag(
                "series",
                "observed endpoint conflicts with series evidence",
                last,
                later,
                expected=outcome,
                supplied=sorted(supported, key=str),
            )
            continue
        count, successes = output.series[offense]
        output.series[offense] = (count + 1, successes + outcome)


def reconcile(rows, teams, eligible, *, evidence=None):
    if len({row["game_id"] for row in rows}) != 1 or len(set(teams)) != 2:
        raise CoverageError("Invalid game scope.")
    keys = [row["play_id"] for row in rows]
    if any(
        not isinstance(k, (float, int)) or not isfinite(k) or int(k) != k or k <= 0
        for k in keys
    ):
        raise CoverageError("Invalid official play ID.")
    if len(keys) != len(set(keys)) or not set(eligible) <= set(keys):
        raise CoverageError("Duplicate or missing official play keys.")
    output = GameEvents(
        [],
        [],
        dict.fromkeys(teams, (0, 0)),
        Counter(),
        Counter(),
        Counter(),
        0,
        0,
        Counter(),
        Counter(),
        evidence,
    )
    sequence = [int(row["order_sequence"]) for row in rows]
    if sequence != sorted(sequence):
        raise CoverageError("Pinned row order differs from official event sequence.")
    active_sequence = Counter(
        int(row["order_sequence"])
        for row in rows
        if official(row)
        and (row["play_type"] in SCRIMMAGE or row["first_down_penalty"] == 1)
        and row["qtr"] in (1, 2, 3, 4)
    )
    if any(count > 1 for count in active_sequence.values()):
        tied = [row for row in rows if active_sequence[int(row["order_sequence"])] > 1]
        for group in ("epa", "series"):
            output.flag(group, "tied official scrimmage sequence", *tied)
    validate_score_events(rows, teams, output)
    for half, quarters in (("Half1", (1, 2)), ("Half2", (3, 4))):
        group = [row for row in rows if row["game_half"] == half and row["qtr"] in quarters]
        complete = complete_half(half, group, rows)
        epa_half(group, teams, eligible, complete, output)
        series_half(group, teams, eligible, complete, output)
    return output


def projected_season(year):
    if year not in YEARS:
        raise CoverageError("Refuse an unapproved event season.")
    return (
        pl.scan_parquet(CACHE / f"play_by_play_{year}.parquet")
        .filter((pl.col("season_type") == "REG") & (pl.col("season") == year))
        .select(*FIELDS)
        .collect()
    )

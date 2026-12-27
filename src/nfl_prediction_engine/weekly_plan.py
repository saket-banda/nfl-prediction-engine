"""Validate a reviewed regular-season slate and select work from its UTC deadlines."""

import base64
import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256

from .forecast_contract import LOOKBACK, CoverageError
from .kalshi import ContractMatch, _utc_stamp, _validate_match

MIN_CAPTURE_LEAD = timedelta(minutes=5)
CAPTURE_WINDOW = timedelta(minutes=45)
RETRY_WINDOW = timedelta(hours=2)
MIN_SETTLEMENT_WAIT = timedelta(hours=5)
SETTLEMENT_WINDOW = timedelta(days=7)
# The completed pilot has its own immutable receipts and scheduler.
PILOT = (2026, 17)


@dataclass(frozen=True)
class WeeklyPlan:
    season: int
    week: int
    schedule_sha256: str
    contracts: dict[str, ContractMatch]
    digest: str

    @property
    def cutoff(self):
        return next(iter(self.contracts.values())).cutoff_at

    @property
    def settlement_start(self):
        return max(match.kickoff_at for match in self.contracts.values()) + MIN_SETTLEMENT_WAIT


def load_plan(payload, expected_digest):
    digest = sha256(payload).hexdigest()
    if digest != expected_digest:
        raise CoverageError("The weekly plan differs from the reviewed file.")
    raw = json.loads(payload)
    season, week = raw["season"], raw["week"]
    if (
        type(season) is not int
        or type(week) is not int
        or season < 2026
        or (season, week) <= PILOT
        or not LOOKBACK < week <= 18
    ):
        raise CoverageError("Require a post-pilot regular-season slate with eligible history.")
    revision = raw["schedule_sha256"]
    if not re.fullmatch(r"[a-f0-9]{64}", revision):
        raise CoverageError("Require a pinned schedule digest.")
    contracts = {}
    cutoff = _utc_stamp(raw["cutoff_at"])
    for row in raw["matches"]:
        away, home = row["away_team"], row["home_team"]
        game = f"{season}_{week:02}_{away}_{home}"
        if (
            game in contracts
            or row["game_id"] != game
            or away == home
            or not all(re.fullmatch(r"[A-Z]{2,3}", team) for team in (away, home))
        ):
            raise CoverageError("Invalid or repeated weekly fixture identity.")
        contract = ContractMatch(
            game,
            season,
            cutoff,
            _utc_stamp(row["kickoff_at"]),
            row["event_ticker"],
            row["market_ticker"],
            row["home_label"],
            row["rules_primary"],
            row["rules_secondary"],
            week,
        )
        _validate_match(contract)
        contracts[game] = contract
    if (
        not contracts
        or len({match.market_ticker for match in contracts.values()}) != len(contracts)
        or len({match.event_ticker for match in contracts.values()}) != len(contracts)
        or min(match.kickoff_at for match in contracts.values()) - timedelta(hours=24) != cutoff
    ):
        raise CoverageError(
            "Require distinct strikes and one cutoff 24 hours before the opener."
        )
    return WeeklyPlan(season, week, revision, contracts, digest)


def due_action(plan, now):
    lead = plan.cutoff - now
    if MIN_CAPTURE_LEAD <= lead <= CAPTURE_WINDOW:
        return "capture"
    if -RETRY_WINDOW <= lead <= timedelta(0):
        return "publish"
    if plan.settlement_start <= now <= plan.settlement_start + SETTLEMENT_WINDOW:
        return "settle"
    return None


def planned_jobs(raw, clock, *, manual_slate="", manual_action=""):
    plans = set()
    jobs = []
    for digest, encoded in json.loads(raw).items():
        payload = base64.b64decode(encoded, validate=True)
        plan = load_plan(payload, digest)
        identity = plan.season, plan.week
        if identity in plans:
            raise CoverageError("Provide one reviewed plan per weekly slate.")
        plans.add(identity)
        if manual_action:
            if f"{plan.season}-{plan.week:02}" != manual_slate:
                continue
            allowed = {
                "capture": due_action(plan, clock) == "capture",
                "publish": clock >= plan.cutoff,
                "settle": clock >= plan.settlement_start,
                "rehearse": clock < plan.cutoff,
            }
            if not allowed.get(manual_action, False):
                raise CoverageError("Manual action is outside its approved slate window.")
            action = manual_action
        else:
            action = due_action(plan, clock)
        if action:
            jobs.append((action, plan, payload))
    if not plans or (manual_action and not jobs):
        raise CoverageError("No reviewed slate matches the requested work.")
    return sorted(jobs, key=lambda job: (job[0] != "capture", job[1].cutoff))


def jobs_from_environment():
    return planned_jobs(
        os.environ["NFL_WEEKLY_PLANS"],
        datetime.now(UTC),
        manual_slate=os.environ.get("NFL_WEEKLY_SLATE", ""),
        manual_action=os.environ.get("NFL_WEEKLY_ACTION", ""),
    )


if __name__ == "__main__":
    try:
        due = bool(jobs_from_environment())
    except (ValueError, KeyError, TypeError, CoverageError):
        raise SystemExit(
            "Recurring workflow requires valid reviewed plans and dispatch inputs."
        ) from None
    print(f"due={str(due).lower()}")

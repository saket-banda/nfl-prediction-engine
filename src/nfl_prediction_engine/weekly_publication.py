"""Capture and settle reviewed recurring slates with the frozen paper-only engine."""

import base64
import gzip
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import ROUND_UP, Decimal
from hashlib import sha256
from pathlib import Path
from time import sleep

from .baseline import write_record
from .kalshi import _digest, _get, _utc_stamp, prospective_snapshot, verify_prospective_match
from .live_models import B_CLOUD_SHA256, live_forecasts
from .live_slate import FEES, RULES, TABLES, _sql
from .live_sources import history, now, scoreboard
from .market_evaluation import paper_decision
from .p01 import CoverageError
from .weekly_archive import ARCHIVE, archive_sql, db, read_batch, source_paths
from .weekly_plan import due_action, jobs_from_environment

# Same two artifact seals as the authorized pilot, with separate recurring credentials.
SHADOW_SHA256 = "bbbfb6080a74a77534c104398982f81f9882b2e5d478a842aa81f6285179162c"


def frozen_models(encoded):
    baseline, shadow = gzip.decompress(base64.b64decode(encoded, validate=True)).split(b"\0")
    if (sha256(baseline).hexdigest(), sha256(shadow).hexdigest()) != (
        B_CLOUD_SHA256,
        SHADOW_SHA256,
    ):
        raise CoverageError("Recurring models differ from the frozen pilot artifacts.")
    return json.loads(baseline), json.loads(shadow)


def check_fixtures(plan, games):
    if games.keys() != plan.contracts.keys() or any(
        fixture["kickoff"] != plan.contracts[game].kickoff_at for game, fixture in games.items()
    ):
        raise CoverageError("The live scoreboard differs from the complete reviewed slate.")


def quote_with_fees(contract, series, changes):
    quote, evidence = prospective_snapshot(contract)
    market = evidence["market"]
    event = _get(f"/events/{market['event_ticker']}")["event"]
    if event["event_ticker"] != market["event_ticker"]:
        raise CoverageError("Fee event disagrees with the verified market.")
    fee_evidence = {"series": series, "event": event, "scheduled_changes": changes}
    evidence.update(fee_series=series, fee_event=event, fee_changes=changes)
    quote.update(yes_fee=None, no_fee=None, fee_reference=None)
    overrides = any(
        change["event_ticker"] == contract.event_ticker
        and _utc_stamp(change["scheduled_ts"]) <= contract.cutoff_at
        for change in changes["event_fee_changes"]
    )
    kind = event.get("fee_type_override") or series.get("fee_type")
    multiplier = event.get("fee_multiplier_override")
    if multiplier is None:
        multiplier = series.get("fee_multiplier")
    if (
        not overrides
        and not changes.get("cursor")
        and series.get("ticker") == "KXNFLGAME"
        and kind in ("quadratic", "quadratic_with_maker_fees")
        and multiplier is not None
        and Decimal(str(multiplier)) > 0
    ):
        rate = Decimal("0.07") * Decimal(str(multiplier))
        prices = (Decimal(quote["yes_ask"]), 1 - Decimal(quote["yes_bid"]))
        fees = [
            str((rate * p * (1 - p)).quantize(Decimal(".01"), rounding=ROUND_UP))
            for p in prices
        ]
        quote.update(
            yes_fee=fees[0],
            no_fee=fees[1],
            fee_reference=FEES
            + "#"
            + _digest(fee_evidence | {"price_rounding": "cent-ceiling-conservative"}),
        )
    quote["evidence_sha256"] = _digest(evidence)
    return quote, evidence


def capture_tables(plan, root, models):
    if due_action(plan, now()) != "capture":
        raise CoverageError("New weekly capture must begin in the pre-cutoff window.")
    prior, plays, receipts = history(
        root / "sources", plan.cutoff, plan.week - 1, season=plan.season
    )
    targets, receipt = scoreboard(root / "sources", plan.week, season=plan.season)
    check_fixtures(plan, targets)
    if _utc_stamp(receipt["received_at"]) > plan.cutoff or any(
        row["final"] for row in targets.values()
    ):
        raise CoverageError("Missing a timely pregame fixture receipt.")
    probabilities = live_forecasts(prior, plays, list(targets.values()), plan.cutoff, *models)
    generated = now()
    series = _get("/series/KXNFLGAME")["series"]
    changes = _get("/events/fee_changes", series_ticker="KXNFLGAME", limit=100)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(verify_prospective_match, plan.contracts.values()))
        wait = (plan.cutoff - timedelta(seconds=52) - now()).total_seconds()
        if wait > 0:
            sleep(wait)
        quotes = list(
            pool.map(
                lambda match: quote_with_fees(match, series, changes), plan.contracts.values()
            )
        )
    decided_at = now()
    if decided_at > plan.cutoff:
        raise CoverageError("The complete weekly market capture missed the cutoff.")

    tables = {name: [] for name in TABLES}
    files = {}
    for (game, match), (quote, proof) in zip(plan.contracts.items(), quotes, strict=True):
        path = root / "quotes" / f"{game}.json"
        write_record(path, proof)
        files[f"quotes/{path.name}"] = path
        cutoff = plan.cutoff.isoformat()
        tables["games"].append(
            dict(
                game_id=game,
                season=plan.season,
                week=plan.week,
                home_team=targets[game]["home"],
                away_team=targets[game]["away"],
                kickoff_at=match.kickoff_at.isoformat(),
                cutoff_at=cutoff,
                schedule_revision=plan.schedule_sha256,
            )
        )
        tables["contracts"].append(
            dict(
                game_id=game,
                home_team=targets[game]["home"],
                event_ticker=match.event_ticker,
                market_ticker=match.market_ticker,
                rules_url=RULES,
                evidence_sha256=quote["evidence_sha256"],
                verified_at=proof["verified_at"],
            )
        )
        tables["snapshots"].append(quote)
        for version, probability in probabilities[game].items():
            forecast = dict(
                game_id=game,
                cutoff_at=cutoff,
                study="prospective",
                arm="independent",
                model_version=version,
                generated_at=generated.isoformat(),
                home_probability=probability,
            )
            tables["forecasts"].append(forecast)
            tables["paper_decisions"].append(paper_decision(forecast, quote, decided_at))
    return tables, receipts + [receipt], files


def settlement_tables(plan, root):
    games, receipt = scoreboard(root / "sources", plan.week, season=plan.season)
    check_fixtures(plan, games)
    if not all(fixture["final"] for fixture in games.values()):
        return None
    tables = {"results": [], "settlements": []}
    files = {}
    for game, fixture in games.items():
        ticker = plan.contracts[game].market_ticker
        market = _get(f"/markets/{ticker}")["market"]
        if market["ticker"] != ticker:
            raise CoverageError("Settlement market differs from the pinned strike.")
        if (
            market.get("settlement_ts") is None
            or market.get("settlement_value_dollars") is None
        ):
            return None
        payout = Decimal(market["settlement_value_dollars"])
        settled = _utc_stamp(market["settlement_ts"])
        if not 0 <= payout <= 1 or not fixture["kickoff"] < settled <= now():
            raise CoverageError("Invalid exchange payout or settlement time.")
        path = root / "settlement" / f"{game}.json"
        write_record(path, market)
        files[f"settlement/{path.name}"] = path
        tables["results"].append(
            dict(
                game_id=game,
                published_at=receipt["received_at"],
                home_score=fixture["home_score"],
                away_score=fixture["away_score"],
                source_revision=receipt["sha256"],
            )
        )
        tables["settlements"].append(
            dict(
                game_id=game,
                published_at=settled.isoformat(),
                yes_payout=str(payout),
                source_revision=_digest(market),
            )
        )
    return tables, [receipt], files


def archive_batch(plan, phase, root, plan_file, result):
    tables, receipts, files = result
    record = {"plan_sha256": plan.digest, "tables": tables, "receipts": receipts}
    batch = root / "batch.json"
    write_record(batch, record)
    paths = files | source_paths(root, receipts) | {"batch.json": batch, "plan.json": plan_file}
    db(archive_sql(plan, phase, paths))
    return record


def run(plan, plan_file, root, action, encoded_models):
    if action == "rehearse":
        frozen_models(encoded_models)
        db(f"""
begin;
insert into {ARCHIVE} (season, week, phase, file, digest, payload)
values ({plan.season}, {plan.week}, 'capture', 'role-rehearsal', repeat('0', 64), decode('', 'hex'));
rollback;
""")
        print(
            f"{plan.season} Week {plan.week}: frozen inputs and archive role verified in rollback."
        )
        return
    capture = read_batch(plan, "capture")
    if action == "capture" and capture is None:
        result = capture_tables(plan, root, frozen_models(encoded_models))
        capture = archive_batch(plan, "capture", root, plan_file, result)
    if capture is None:
        raise CoverageError("No timely archived capture exists for this slate.")
    db(_sql(capture["tables"]))
    if action == "settle":
        settlement = read_batch(plan, "settlement")
        if settlement is None:
            result = settlement_tables(plan, root)
            if result is None:
                print(f"{plan.season} Week {plan.week}: awaiting finals or exchange payouts.")
                return
            settlement = archive_batch(plan, "settlement", root, plan_file, result)
        db(_sql(settlement["tables"]))
    print(f"{plan.season} Week {plan.week}: {action} verified for {len(plan.contracts)} games.")


def main():
    try:
        jobs = jobs_from_environment()
        os.environ.pop("NFL_WEEKLY_PLANS")
        if jobs and db("select current_user;") != "nfl_weekly_publisher":
            raise CoverageError("Unexpected recurring publisher role.")
        for action, plan, payload in jobs:
            root = Path(os.environ["RUNNER_TEMP"]) / f"weekly-{plan.season}-{plan.week}"
            root.mkdir()
            plan_file = root / "plan.json"
            plan_file.write_bytes(payload)
            run(plan, plan_file, root, action, os.environ["NFL_WEEKLY_MODELS"])
    except Exception as error:
        # Raw URLs, database errors, plan bytes and credentials stay out of Actions logs.
        message = str(error) if isinstance(error, CoverageError) else type(error).__name__
        raise SystemExit(f"Weekly paper workflow stopped: {message}") from None


if __name__ == "__main__":
    main()

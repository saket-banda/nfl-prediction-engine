"""Capture and publish the approved Week 17 paper slate using one weekly cutoff."""

import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import ROUND_UP, Decimal
from hashlib import sha256
from pathlib import Path
from time import sleep

from .baseline import write_record
from .kalshi import (
    ContractMatch,
    _digest,
    _get,
    _utc_stamp,
    prospective_snapshot,
    verify_prospective_match,
)
from .live_models import freeze_challenger, live_forecasts, load_baseline
from .live_sources import SEASON, history, now, scoreboard
from .market_evaluation import paper_decision
from .p01 import CoverageError

WEEK = 17
CUTOFF = datetime(2026, 12, 31, 1, 15, tzinfo=UTC)
ROOT = Path("artifacts/prospective/week-17")
PREFLIGHT = Path("artifacts/prospective/week-17-preflight") / (
    "preflight-d729266b479da7066a5d9e8bb044d1cd90a82e951392ad3c589aa26d4d3799da.json"
)
RULES = "https://assets.kalshi.com/contract_terms/FOOTBALLGAMEWIN.pdf"
FEES = "https://kalshi.com/docs/kalshi-fee-schedule.pdf"
TABLES = {
    "games": ("game_id",),
    "contracts": ("game_id",),
    "forecasts": ("game_id", "cutoff_at", "study", "arm", "model_version"),
    "snapshots": ("game_id", "cutoff_at", "study"),
    "paper_decisions": ("game_id", "cutoff_at", "model_version", "strategy_version"),
    "results": ("game_id", "published_at"),
    "settlements": ("game_id", "published_at"),
}


def matches():
    payload = PREFLIGHT.read_bytes()
    raw = json.loads(payload)
    if (
        sha256(payload).hexdigest() != PREFLIGHT.stem.removeprefix("preflight-")
        or datetime.fromisoformat(raw["cutoff_at"]) != CUTOFF
    ):
        raise CoverageError("Week 17 preflight cutoff changed.")
    if raw["blocked"] or len(raw["matches"]) != 16:
        raise CoverageError("Require all 16 reviewed Week 17 mappings.")
    contracts = {}
    for entry in raw["matches"]:
        market = entry["evidence"]["market"]
        game = entry["game_id"]
        if game in contracts or game != f"2026_17_{entry['away_team']}_{entry['home_team']}":
            raise CoverageError("Unexpected preflight game identity.")
        contract = ContractMatch(
            game,
            SEASON,
            CUTOFF,
            datetime.fromisoformat(entry["kickoff_at"]),
            market["event_ticker"],
            market["ticker"],
            market["yes_sub_title"],
            market["rules_primary"],
            market["rules_secondary"],
            WEEK,
        )
        contracts[game] = contract
    if min(m.kickoff_at for m in contracts.values()) - timedelta(hours=24) != CUTOFF:
        raise CoverageError("The opener does not establish the reviewed cutoff.")
    return raw["schedule_sha256"], contracts


def prepare_slate(last_week):
    revision, contracts = matches()
    baseline = load_baseline(cloud=os.environ.get("NFL_WEEK17_CLOUD") == "1")
    shadow = json.loads((ROOT / "shadow.json").read_text())
    prior, plays, receipts = history(ROOT / "sources", CUTOFF, last_week)
    targets, receipt = scoreboard(ROOT / "sources", WEEK)
    if (
        targets.keys() != contracts.keys()
        or any(
            game["kickoff"] != contracts[key].kickoff_at or game["final"]
            for key, game in targets.items()
        )
        or datetime.fromisoformat(receipt["received_at"]) > CUTOFF
    ):
        raise CoverageError("The 2026 Week 17 fixtures disagree with the reviewed schedule.")
    probabilities = live_forecasts(
        prior, plays, list(targets.values()), CUTOFF, baseline, shadow
    )
    generated = now()
    if generated > CUTOFF:
        raise CoverageError("Both model forecasts must exist by the weekly cutoff.")
    return revision, contracts, targets, receipts + [receipt], probabilities, generated


def fee_schedule(evidence, snapshot, series, changes):
    market = evidence["market"]
    event = _get(f"/events/{market['event_ticker']}")["event"]
    if event["event_ticker"] != market["event_ticker"]:
        raise CoverageError("Fee event ticker disagrees with the captured winner strike.")
    evidence["fee_event"] = event
    overrides = [
        change
        for change in changes["event_fee_changes"]
        if change["event_ticker"] == event["event_ticker"]
        and _utc_stamp(change["scheduled_ts"]) <= CUTOFF
    ]
    kind = event.get("fee_type_override") or series.get("fee_type")
    multiplier = event.get("fee_multiplier_override")
    if multiplier is None:
        multiplier = series.get("fee_multiplier")
    if (
        overrides
        or changes.get("cursor")
        or series.get("ticker") != "KXNFLGAME"
        or kind not in ("quadratic", "quadratic_with_maker_fees")
        or multiplier is None
        or Decimal(str(multiplier)) <= 0
    ):
        return snapshot
    rate = Decimal("0.07") * Decimal(str(multiplier))
    prices = (Decimal(snapshot["yes_ask"]), 1 - Decimal(snapshot["yes_bid"]))
    fees = [
        str((rate * p * (1 - p)).quantize(Decimal("0.01"), rounding=ROUND_UP)) for p in prices
    ]
    return snapshot | {
        "yes_fee": fees[0],
        "no_fee": fees[1],
        "fee_reference": FEES
        + "#"
        + _digest(
            {
                "series": series,
                "event": event,
                "scheduled_changes": changes,
                "price_rounding": "cent-ceiling-conservative",
            }
        ),
    }


def _fetch_quote(contract, series, changes):
    snapshot, evidence = prospective_snapshot(contract)
    evidence.update(fee_series=series, fee_changes=changes)
    snapshot.update(yes_fee=None, no_fee=None, fee_reference=None)
    snapshot = fee_schedule(evidence, snapshot, series, changes)
    snapshot["evidence_sha256"] = _digest(evidence)
    return snapshot, evidence


def capture(*, publish=True):
    if (ROOT / "batch.json").exists():
        return upload_existing("batch") if publish else "batch"
    if not CUTOFF - timedelta(minutes=25) <= now() < CUTOFF:
        raise CoverageError("Run the Week 17 capture job in the 25 minutes before the cutoff.")
    revision, contracts, targets, receipts, predictions, generated = prepare_slate(16)
    series = _get("/series/KXNFLGAME")["series"]
    changes = _get("/events/fee_changes", series_ticker="KXNFLGAME", limit=100)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(verify_prospective_match, contracts.values()))
    start = CUTOFF - timedelta(seconds=52)
    while now() < start:
        sleep(min(15, max(0, (start - now()).total_seconds())))
    with ThreadPoolExecutor(max_workers=8) as pool:
        quotes = dict(
            zip(
                contracts,
                pool.map(
                    lambda contract: _fetch_quote(contract, series, changes), contracts.values()
                ),
                strict=True,
            )
        )
    decision_time = now()
    if decision_time > CUTOFF:
        raise CoverageError("Complete paper evaluation after quote receipt exceeded cutoff.")
    tables = {table: [] for table in TABLES}
    for game, contract in contracts.items():
        target = targets[game]
        quote, evidence = quotes[game]
        write_record(ROOT / "quotes" / f"{game}-{quote['evidence_sha256']}.json", evidence)
        tables["games"].append(
            dict(
                game_id=game,
                season=SEASON,
                week=WEEK,
                home_team=target["home"],
                away_team=target["away"],
                kickoff_at=contract.kickoff_at.isoformat(),
                cutoff_at=CUTOFF.isoformat(),
                schedule_revision=revision,
            )
        )
        tables["contracts"].append(
            dict(
                game_id=game,
                home_team=target["home"],
                event_ticker=contract.event_ticker,
                market_ticker=contract.market_ticker,
                rules_url=RULES,
                evidence_sha256=quote["evidence_sha256"],
                verified_at=evidence["verified_at"],
            )
        )
        tables["snapshots"].append(quote)
        for version, probability in predictions[game].items():
            forecast = dict(
                game_id=game,
                cutoff_at=CUTOFF.isoformat(),
                study="prospective",
                arm="independent",
                model_version=version,
                generated_at=generated.isoformat(),
                home_probability=probability,
            )
            tables["forecasts"].append(forecast)
            tables["paper_decisions"].append(paper_decision(forecast, quote, decision_time))
    write_record(ROOT / "batch.json", {"tables": tables, "receipts": receipts})
    return upload_existing("batch") if publish else "batch"


def _sql(tables):
    statements = ["begin;"]
    for table, keys in TABLES.items():
        rows = tables.get(table)
        if not rows:
            continue
        columns = ", ".join(rows[0])
        if any(row.keys() != rows[0].keys() for row in rows):
            raise CoverageError(f"Inconsistent insert columns for {table}.")
        encoded = json.dumps(rows, allow_nan=False).encode().hex()
        literal = f"convert_from(decode('{encoded}', 'hex'), 'UTF8')::jsonb"
        pk = ", ".join(keys)
        match = " and ".join(f"t.{key}=p.{key}" for key in keys)
        compare = " and ".join(f"t.{key} is not distinct from p.{key}" for key in rows[0])
        source = f"jsonb_populate_recordset(null::nfl_market.{table}, {literal})"
        statements.append(f"""
insert into nfl_market.{table} ({columns})
select {columns} from {source}
on conflict ({pk}) do nothing;
do $verify$
begin
    if exists (select from {source} p where not exists (
        select from nfl_market.{table} t where {match} and {compare}
    )) then raise exception 'Conflicting immutable {table} record'; end if;
end $verify$;
""")
    return "\n".join([*statements, "commit;"])


def upload_existing(name):
    artifact = json.loads((ROOT / f"{name}.json").read_text())
    sql = _sql(artifact["tables"])
    subprocess.run(
        ["psql", "-X", "-w", "-v", "ON_ERROR_STOP=1", "service=nfl-week17"],
        input=sql,
        text=True,
        check=True,
    )
    print(f"Published {name}: { {k: len(v) for k, v in artifact['tables'].items()} }")


def settle(*, publish=True):
    latest = ROOT / "settled.json"
    if latest.exists():
        print("The complete Week 17 settlement has already been published.")
        return
    if not (ROOT / "batch.json").exists():
        raise CoverageError("There is no verified Week 17 batch to settle.")
    _, contracts = matches()
    games, receipt = scoreboard(ROOT / "sources", WEEK)
    tables = {"results": [], "settlements": []}
    for game, fixture in games.items():
        if not fixture["final"]:
            continue
        market = _get(f"/markets/{contracts[game].market_ticker}")["market"]
        if (
            market["ticker"] != contracts[game].market_ticker
            or market.get("settlement_ts") is None
            or market.get("settlement_value_dollars") is None
        ):
            continue
        payout = Decimal(market["settlement_value_dollars"])
        if not 0 <= payout <= 1:
            raise CoverageError(f"Unrecognized exchange settlement for {game}.")
        table_score = dict(
            game_id=game,
            published_at=receipt["received_at"],
            home_score=fixture["home_score"],
            away_score=fixture["away_score"],
            source_revision=receipt["sha256"],
        )
        exchange = dict(
            game_id=game,
            published_at=market["settlement_ts"],
            yes_payout=str(payout),
            source_revision=_digest(market),
        )
        write_record(
            ROOT / "settlement-source" / f"{game}-{exchange['source_revision']}.json", market
        )
        tables["results"].append(table_score)
        tables["settlements"].append(exchange)
    if len(tables["settlements"]) != len(contracts):
        raise CoverageError(
            "Week 17 settlement remains incomplete. Retry after the exchange finalizes all games."
        )
    name = "settlement-" + receipt["sha256"]
    file = ROOT / f"{name}.json"
    if not file.exists():
        write_record(file, {"tables": tables, "receipts": [receipt]})
    if publish:
        upload_existing(name)
        write_record(latest, {"file": file.name, "count": len(contracts)})
    return name


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "action", choices=("freeze", "rehearse", "verify", "capture", "publish", "settle")
    )
    action = cli.parse_args().action
    if action in ("verify", "capture", "settle") and not (
        datetime(2026, 12, 24, tzinfo=UTC) <= now() < datetime(2027, 1, 11, tzinfo=UTC)
    ):
        raise CoverageError("The approved Week 17 pilot window is closed.")
    if action == "freeze":
        print(freeze_challenger(ROOT / "shadow.json"))
    elif action in ("rehearse", "verify"):
        last_week = 15 if action == "rehearse" else 16
        _, _, targets, receipts, probabilities, generated = prepare_slate(last_week)
        write_record(
            ROOT / f"{action}-{generated.strftime('%Y%m%dT%H%M%S%f')}.json",
            {
                "last_week": last_week,
                "source_receipts": receipts,
                "targets": sorted(targets),
                "arms": sorted(next(iter(probabilities.values()))),
            },
        )
        print(f"Reconciled Weeks 1–{last_week} and scored {len(targets)} targets locally.")
    elif action == "capture":
        capture()
    elif action == "publish":
        upload_existing("batch")
    else:
        settle()


if __name__ == "__main__":
    main()

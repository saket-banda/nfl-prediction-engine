"""Read-only market data on explicitly reviewed NFL fixture and strike mappings."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import urlopen

BASE_URL = "https://external-api.kalshi.com/trade-api/v2"
MAX_QUOTE_AGE = timedelta(minutes=1)
HOLDOUT = (2024, 2025)


@dataclass(frozen=True)
class ContractMatch:
    game_id: str
    season: int
    cutoff_at: datetime
    kickoff_at: datetime
    event_ticker: str
    market_ticker: str
    home_label: str
    rules_primary: str
    rules_secondary: str
    week: int | None = None


def _get(path, **query):
    url = f"{BASE_URL}{path}?{urlencode(query)}"
    with urlopen(url, timeout=10) as response:
        return json.load(response)


def _digest(payload):
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _utc_stamp(value):
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("Kalshi timestamps must include a timezone.")
    return instant.astimezone(UTC)


def _validate_match(match):
    if match.season in HOLDOUT:
        raise ValueError("Reserved seasons are sealed.")
    if (
        not re.fullmatch(r"KXNFLGAME-[A-Z0-9]+", match.event_ticker)
        or not re.fullmatch(re.escape(match.event_ticker) + r"-[A-Z0-9]+", match.market_ticker)
        or not match.home_label
        or not match.rules_primary
        or match.cutoff_at.utcoffset() != timedelta(0)
        or match.kickoff_at.utcoffset() != timedelta(0)
        or match.cutoff_at >= match.kickoff_at
    ):
        raise ValueError(
            "Require an explicitly reviewed NFL game-winner contract and UTC cutoff."
        )


def _verify_contract(market, match, kickoff):
    if (
        market["ticker"] != match.market_ticker
        or market["event_ticker"] != match.event_ticker
        or market["market_type"] != "binary"
        or market["yes_sub_title"] != match.home_label
        or market["rules_primary"] != match.rules_primary
        or market["rules_secondary"] != match.rules_secondary
        or _utc_stamp(market["open_time"]) > match.cutoff_at
        or kickoff != match.kickoff_at
    ):
        raise ValueError("Kalshi metadata disagrees with the reviewed fixture or rule text.")


def verify_prospective_match(match: ContractMatch) -> dict:
    """Use the football milestone for kickoff and the reviewed strike for settlement."""
    _validate_match(match)
    if match.week not in range(1, 19):
        raise ValueError("Require the official regular-season week for a live contract.")
    response = _get(
        "/milestones", related_event_ticker=match.event_ticker, type="football_game", limit=5
    )
    stamps = [
        row
        for row in response["milestones"]
        if row["type"] == "football_game"
        and row.get("details", {}).get("main_game_event_ticker") == match.event_ticker
        and match.event_ticker in row.get("primary_event_tickers", ())
    ]
    if response.get("cursor") or len(stamps) != 1:
        raise ValueError("Require a unique primary football game milestone.")
    milestone = stamps[0]
    details = milestone["details"]
    if details.get("league") != "NFL" or details.get("season") != {
        "type": "REG",
        "year": match.season,
        "week": match.week,
    }:
        raise ValueError("Kalshi milestone disagrees with the reviewed NFL season or week.")
    market = _get(f"/markets/{match.market_ticker}")["market"]
    _verify_contract(market, match, _utc_stamp(milestone["start_date"]))
    return {
        "market": market,
        "milestone": {
            "id": milestone["id"],
            "title": milestone["title"],
            "start_date": milestone["start_date"],
            "last_updated_ts": milestone.get("last_updated_ts"),
            "event_ticker": match.event_ticker,
            "season": details["season"],
        },
        "verified_at": datetime.now(UTC).isoformat(),
    }


def _snapshot(match, evidence, *, study, observed, retrieved, bid, ask, sizes=(None, None)):
    if not (0 < bid <= ask < 1 and timedelta(0) <= match.cutoff_at - observed <= MAX_QUOTE_AGE):
        raise ValueError("Require a fresh two-sided market quote at the forecast cutoff.")
    return {
        "game_id": match.game_id,
        "cutoff_at": match.cutoff_at.isoformat(),
        "study": study,
        "observed_at": observed.isoformat(),
        "retrieved_at": retrieved.isoformat(),
        "yes_bid": str(bid),
        "yes_ask": str(ask),
        "yes_bid_size": str(sizes[0]) if sizes[0] is not None else None,
        "yes_ask_size": str(sizes[1]) if sizes[1] is not None else None,
        "evidence_sha256": _digest(evidence),
    }


def historical_snapshot(match: ContractMatch) -> tuple[dict, dict]:
    """Return an analysis-only bar and its evidence, with no inferred book depth."""
    _validate_match(match)
    split = _utc_stamp(_get("/historical/cutoff")["market_settled_ts"])
    archive = match.kickoff_at < split
    prefix = "/historical" if archive else ""
    market = _get(f"{prefix}/markets/{match.market_ticker}")["market"]
    _verify_contract(market, match, _utc_stamp(market["occurrence_datetime"]))
    if archive and _utc_stamp(market["settlement_ts"]) >= split:
        raise ValueError("Settlement and archive partition disagree.")
    path = (
        f"/historical/markets/{match.market_ticker}/candlesticks"
        if archive
        else f"/series/KXNFLGAME/markets/{match.market_ticker}/candlesticks"
    )
    end = int(match.cutoff_at.timestamp())
    payload = _get(path, start_ts=end - 60, end_ts=end, period_interval=1)
    retrieved = datetime.now(UTC)
    if payload["ticker"] != match.market_ticker:
        raise ValueError("Candlestick ticker does not match the contract.")
    # A cutoff-aligned bin can include activity at the boundary. Use a strictly earlier close.
    candles = [bar for bar in payload["candlesticks"] if end - 60 <= bar["end_period_ts"] < end]
    if len(candles) != 1:
        raise ValueError("Expected one complete pre-cutoff minute candle.")
    bar = candles[0]
    bid, ask = (
        bar[name].get("close", bar[name].get("close_dollars"))
        for name in ("yes_bid", "yes_ask")
    )
    if bid is None or ask is None:
        raise ValueError("Pre-cutoff candle has incomplete quotes.")
    evidence = {"market": market, "quote": bar}
    return _snapshot(
        match,
        evidence,
        study="historical",
        observed=datetime.fromtimestamp(bar["end_period_ts"], UTC),
        retrieved=retrieved,
        bid=Decimal(bid),
        ask=Decimal(ask),
    ), evidence


def prospective_snapshot(match: ContractMatch) -> tuple[dict, dict]:
    """Capture the contemporaneous book. This client has no order endpoints."""
    evidence = verify_prospective_match(match)
    if evidence["market"]["status"] not in ("active", "open"):
        raise ValueError("Market must be open for a prospective snapshot.")
    observed = datetime.now(UTC)
    if not timedelta(0) <= match.cutoff_at - observed <= MAX_QUOTE_AGE:
        raise ValueError(
            "Book requests must start during the minute before the forecast cutoff."
        )
    payload = _get(f"/markets/{match.market_ticker}/orderbook", depth=1)
    retrieved = datetime.now(UTC)
    if retrieved > match.cutoff_at:
        raise ValueError("Book response arrived after the forecast cutoff.")
    bid, ask, bid_size, ask_size = _best_quotes(payload)
    evidence["quote"] = payload["orderbook_fp"]
    return _snapshot(
        match,
        evidence,
        study="prospective",
        observed=observed,
        retrieved=retrieved,
        bid=bid,
        ask=ask,
        sizes=(bid_size, ask_size),
    ), evidence


def _best_quotes(payload):
    book = payload["orderbook_fp"]
    if len(book["yes_dollars"]) != 1 or len(book["no_dollars"]) != 1:
        raise ValueError("Require one bid level on each side of the book.")
    (bid, bid_size), (no_bid, ask_size) = (
        tuple(map(Decimal, book[side][0])) for side in ("yes_dollars", "no_dollars")
    )
    if not (bid_size.is_finite() and ask_size.is_finite() and min(bid_size, ask_size) > 0):
        raise ValueError("Invalid best-quote book depth.")
    ask = 1 - no_bid
    if not (bid.is_finite() and ask.is_finite() and 0 < bid <= ask < 1):
        raise ValueError("Require a two-sided, uncrossed best quote.")
    return bid, ask, bid_size, ask_size


def preliminary_snapshot(match: ContractMatch) -> tuple[dict, dict]:
    """Read a live pregame book independently of the frozen weekly snapshot."""
    evidence = verify_prospective_match(match)
    observed = datetime.now(UTC)
    if evidence["market"]["status"] not in ("active", "open") or observed >= match.kickoff_at:
        raise ValueError("Require an open pregame market.")
    payload = _get(f"/markets/{match.market_ticker}/orderbook", depth=1)
    retrieved = datetime.now(UTC)
    if (
        retrieved >= match.kickoff_at
        or not timedelta(0) <= retrieved - observed <= MAX_QUOTE_AGE
    ):
        raise ValueError("Pregame quote was not received in time.")
    bid, ask, _, _ = _best_quotes(payload)
    evidence["quote"] = payload["orderbook_fp"]
    return {
        "market_ticker": match.market_ticker,
        "market_observed_at": observed.isoformat(),
        "market_retrieved_at": retrieved.isoformat(),
        "yes_bid": str(bid),
        "yes_ask": str(ask),
        "market_evidence_sha256": _digest(evidence),
    }, evidence

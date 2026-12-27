"""Evaluate one immutable matched cohort from the market benchmark read view."""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from math import isfinite
from statistics import mean

from .p01_scoring import RESAMPLES, block_intervals, probability_summary
from .p01_selection import _log_loss


def evaluate_market(rows, *, study, versions):
    """Use common decided games across the specified model versions and Kalshi."""
    if study not in ("historical", "prospective"):
        raise ValueError("Select one market evidence study.")
    if not {"independent"} <= versions.keys() <= {"independent", "combined", "shadow"}:
        raise ValueError(
            "Select an independent model and optionally a shadow or combined model."
        )
    by_version = {
        ("independent" if arm == "shadow" else arm, version): arm
        for arm, version in versions.items()
    }
    if len(by_version) != len(versions):
        raise ValueError("Independent models need distinct model versions.")
    groups = defaultdict(dict)
    for row in rows:
        arm = by_version.get((row["arm"], row["model_version"]))
        if row["study"] != study or arm is None:
            continue
        key = row["game_id"], row["cutoff_at"]
        if arm in groups[key]:
            raise ValueError(f"Duplicate market evaluation key: {key} {arm}")
        groups[key][arm] = row
    games = []
    for pair in groups.values():
        if pair.keys() != versions.keys():
            continue
        row = pair["independent"]
        shared = (
            "season",
            "week",
            "observed_at",
            "market_ticker",
            "market_probability",
            "home_score",
            "away_score",
            "outcome_revision",
        )
        if any(other[key] != row[key] for other in pair.values() for key in shared):
            raise ValueError("Comparison rows disagree on market or outcome evidence.")
        if row["home_score"] is None or row["home_score"] == row["away_score"]:
            continue
        label = int(row["home_score"] > row["away_score"])
        probabilities = {"kalshi": float(row["market_probability"])} | {
            arm: float(source["model_probability"]) for arm, source in pair.items()
        }
        if any(not isfinite(p) or not 0 <= p <= 1 for p in probabilities.values()):
            raise ValueError("Invalid market evaluation probability.")
        games.append((row["season"], row["week"], label, probabilities))
    if not games:
        return {"study": study, "candidate_games": len(groups), "matched_decided_games": 0}

    arms = ("kalshi", *versions)
    observations = {arm: [(p[arm], label) for _, _, label, p in games] for arm in arms}
    metrics = {
        arm: probability_summary(data)
        | {"winner_accuracy": mean((p >= 0.5) == bool(label) for p, label in data)}
        for arm, data in observations.items()
    }
    weekly_games = defaultdict(list)
    for season, week, label, probabilities in games:
        weekly_games[season, week].append((label, probabilities))
    history = []
    for (season, week), slate in sorted(weekly_games.items()):
        for arm in arms:
            data = [(p[arm], label) for label, p in slate]
            scores = probability_summary(data)
            history.append(
                {
                    "season": season,
                    "week": week,
                    "arm": arm,
                    "games": len(data),
                    "log_loss": scores["log_loss"],
                    "brier": scores["brier"],
                    "winner_accuracy": mean((p >= 0.5) == bool(label) for p, label in data),
                }
            )
    comparisons = {}
    contrasts = [(arm, "kalshi") for arm in versions]
    contrasts.extend((arm, "independent") for arm in ("combined", "shadow") if arm in versions)
    for arm, benchmark in contrasts:
        weeks = defaultdict(list)
        for season, week, label, p in games:
            weeks[season, week].append(
                (
                    _log_loss(p[arm], label) - _log_loss(p[benchmark], label),
                    (p[arm] - label) ** 2 - (p[benchmark] - label) ** 2,
                    int((p[arm] >= 0.5) == bool(label))
                    - int((p[benchmark] >= 0.5) == bool(label)),
                )
            )
        comparisons[f"{arm}_minus_{benchmark}"] = {
            metric: _paired(weeks, index)
            for index, metric in enumerate(("log_loss", "brier", "winner_accuracy"))
        }
    return {
        "study": study,
        "versions": versions,
        "candidate_games": len(groups),
        "matched_decided_games": len(games),
        "metrics": metrics,
        "history": history,
        "paired": comparisons,
    }


def _paired(weeks, index):
    totals = defaultdict(list)
    for (season, _), games in sorted(weeks.items()):
        totals[season].append((len(games), sum(game[index] for game in games)))
    mean_difference = sum(total for rows in totals.values() for _, total in rows) / sum(
        count for rows in totals.values() for count, _ in rows
    )
    interval = None
    if len(weeks) >= 8 and all(len(rows) >= 4 for rows in totals.values()):
        interval = block_intervals(totals, RESAMPLES, (3,))["3"]
    return {"mean_difference": mean_difference, "interval_95": interval}


def summarize_paper(rows):
    """Summarize one prospective strategy/version from the paper-results view."""
    seen = set()
    selections = settled = 0
    cost = pnl = Decimal(0)
    series = defaultdict(lambda: Decimal(0))
    scope = None
    for row in rows:
        identity = row["game_id"], row["cutoff_at"]
        current_scope = row["study"], row["model_version"], row["strategy_version"]
        if scope is None:
            scope = current_scope
        if identity in seen or current_scope != scope or current_scope[0] != "prospective":
            raise ValueError(
                "Choose one prospective strategy and model version without duplicates."
            )
        seen.add(identity)
        selections += row["side"] != "skip"
        if row["net_pnl"] is not None:
            net = Decimal(str(row["net_pnl"]))
            cost += Decimal(str(row["price"])) + Decimal(str(row["fee"]))
            pnl += net
            settled += 1
            series[row["season"], row["week"]] += net
    return {
        "decisions": len(seen),
        "selections": selections,
        "settled": settled,
        "cash_committed": cost,
        "net_pnl": pnl,
        "return_on_cost": pnl / cost if cost else None,
        "weekly_net_pnl": [
            {"season": season, "week": week, "net_pnl": amount}
            for (season, week), amount in sorted(series.items())
        ],
    }


def paper_decision(forecast, snapshot, decided_at):
    """Freeze a one-contract paper decision with a 2-cent edge after fees."""
    keys = ("game_id", "cutoff_at", "study")
    if (
        any(forecast[key] != snapshot[key] for key in keys)
        or forecast["study"] != "prospective"
        or forecast["arm"] != "independent"
        or not max(
            datetime.fromisoformat(forecast["generated_at"]),
            datetime.fromisoformat(snapshot["retrieved_at"]),
        )
        <= decided_at
        <= datetime.fromisoformat(forecast["cutoff_at"])
    ):
        raise ValueError(
            "Paper decisions require a common prospective cutoff and timely inputs."
        )
    p = Decimal(str(forecast["home_probability"]))
    yes_bid = Decimal(str(snapshot["yes_bid"]))
    yes_ask = Decimal(str(snapshot["yes_ask"]))
    if not (p.is_finite() and 0 <= p <= 1 and 0 < yes_bid <= yes_ask < 1):
        raise ValueError("Invalid paper forecast or quote.")
    qualifying = {}
    for side, win_probability, price, depth_key in (
        ("yes", p, yes_ask, "yes_ask_size"),
        ("no", 1 - p, 1 - yes_bid, "yes_bid_size"),
    ):
        fee, depth = snapshot.get(f"{side}_fee"), snapshot.get(depth_key)
        if not snapshot.get("fee_reference") or fee is None or depth is None:
            continue
        fee, depth = Decimal(str(fee)), Decimal(str(depth))
        if fee.is_finite() and depth.is_finite() and fee >= 0 and depth >= 1:
            edge = win_probability - price - fee
            if edge >= Decimal("0.02"):
                qualifying[side] = edge
    return {key: forecast[key] for key in (*keys, "arm", "model_version")} | {
        "strategy_version": "one-contract-v1",
        "decided_at": decided_at.isoformat(),
        "side": max(qualifying, key=qualifying.get, default="skip"),
    }

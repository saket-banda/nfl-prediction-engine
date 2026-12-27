"""Publish append-only, pregame projections from the two frozen live models."""

import argparse
import base64
import json
import os
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import InvalidOperation
from hashlib import sha256
from pathlib import Path

from .baseline import write_record
from .forecast_contract import LOOKBACK, CoverageError
from .kalshi import ContractMatch, _digest, _utc_stamp, _validate_match, preliminary_snapshot
from .live_models import B_CLOUD_SHA256, B_FOLDER, live_forecast_details
from .live_sources import SEASON, history, now, scoreboard
from .weekly_publication import SHADOW_SHA256

ROOT = Path("artifacts/prospective/preliminary")
SERVICE_FILE = Path(".supabase/preliminary/pg_service.conf")
PSQL = ("psql", "-X", "-w", "-qAt", "-v", "ON_ERROR_STOP=1", "service=nfl-preliminary")
DISPLAY_FACTORS = (
    "point_margin",
    "pass_offense_yp",
    "run_offense_yp",
    "pass_defense_yp",
    "run_defense_yp",
    "rating_points",
)
FORECAST_FIELDS = {
    "game_id": "text",
    "season": "smallint",
    "week": "smallint",
    "home_team": "text",
    "away_team": "text",
    "kickoff_at": "timestamptz",
    "generated_at": "timestamptz",
    "inputs_received_at": "timestamptz",
    "plays_received_at": "timestamptz",
    "fixture_received_at": "timestamptz",
    "history_week": "smallint",
    "plan_sha256": "text",
    "plays_sha256": "text",
    "fixture_sha256": "text",
    "capture_sha256": "text",
    "model_b_version": "text",
    "challenger_version": "text",
    "model_b_probability": "numeric",
    "challenger_probability": "numeric",
    "factors": "jsonb",
    "market_ticker": "text",
    "market_observed_at": "timestamptz",
    "market_retrieved_at": "timestamptz",
    "yes_bid": "numeric",
    "yes_ask": "numeric",
    "market_evidence_sha256": "text",
}
FINAL_FIELDS = {
    "game_id": "text",
    "received_at": "timestamptz",
    "home_score": "smallint",
    "away_score": "smallint",
    "fixture_sha256": "text",
}


def load_plan(path):
    payload = path.read_bytes()
    digest = sha256(payload).hexdigest()
    if path.name != f"plan-{digest}.json":
        raise CoverageError("The preliminary plan differs from its reviewed revision.")
    plan = json.loads(payload)
    season, week = plan["season"], plan["week"]
    if (
        type(season) is not int
        or season < SEASON
        or type(week) is not int
        or not (LOOKBACK < week <= 18)
    ):
        raise CoverageError("Require a scoped regular-season plan with eligible history.")
    revision = plan["schedule_sha256"]
    if len(revision) != 64 or any(char not in "0123456789abcdef" for char in revision):
        raise CoverageError("Require a reviewed schedule fingerprint.")
    fixtures = {}
    for match in plan["matches"]:
        away, home = match["away_team"], match["home_team"]
        key = f"{season}_{week:02d}_{away}_{home}"
        if home == away or match["game_id"] != key or key in fixtures:
            raise CoverageError("Invalid or repeated preliminary fixture.")
        fixtures[key] = match | {"kickoff": _utc_stamp(match["kickoff_at"])}
    if not fixtures:
        raise CoverageError("An empty preliminary slate cannot be published.")
    return season, week, fixtures, digest


def pinned_models():
    models = []
    for path, digest in (
        (B_FOLDER / "primary-model.json", B_CLOUD_SHA256),
        (Path("artifacts/prospective/week-17/shadow.json"), SHADOW_SHA256),
    ):
        payload = path.read_bytes()
        if sha256(payload).hexdigest() != digest:
            raise CoverageError("Preliminary model bytes do not match the frozen artifacts.")
        models.append(json.loads(payload))
    return models


def reviewed_board(directory, season, week, fixtures):
    board, receipt = scoreboard(directory, week, season=season)
    if board.keys() != fixtures.keys() or any(
        target["kickoff"] != fixtures[game]["kickoff"] for game, target in board.items()
    ):
        raise CoverageError("The scoreboard differs from the complete reviewed slate.")
    return board, receipt


def prior_week(directory, season, week):
    for prior in range(week - 1, LOOKBACK - 1, -1):
        board, _ = scoreboard(directory, prior, season=season)
        if all(game["final"] for game in board.values()):
            return prior
    raise CoverageError("There is no complete eligible history window.")


def get_quote(fixture, season, week, generated):
    mapping = fixture.get("market")
    if mapping is None:
        return {}, None, "No reviewed Kalshi mapping."
    try:
        match = ContractMatch(
            fixture["game_id"], season, generated, fixture["kickoff"], week=week, **mapping
        )
        _validate_match(match)
        quote, proof = preliminary_snapshot(match)
        return quote, proof, None
    except (OSError, KeyError, ValueError, InvalidOperation) as error:
        return {}, None, f"Kalshi quote unavailable ({type(error).__name__})."


def capture(path, root):
    season, week, fixtures, digest = load_plan(path)
    first = min(row["kickoff"] for row in fixtures.values())
    last = max(row["kickoff"] for row in fixtures.values())
    if not first - timedelta(days=10) <= now() <= last + timedelta(days=7):
        return None
    root.mkdir(parents=True, exist_ok=True)
    sources = root / "sources"
    board, receipt = reviewed_board(sources, season, week, fixtures)
    candidates = [
        game for game in board.values() if game["pregame"] and now() < game["kickoff"]
    ]
    forecasts = []
    proofs = {}
    unavailable = {}
    receipts = []
    final_receipt = receipt
    scored_as_of = None
    if candidates:
        through = prior_week(sources, season, week)
        # Keep later games eligible if an earlier kickoff passes during ingestion.
        deadline = max(game["kickoff"] for game in candidates)
        prior, plays, receipts = history(sources, deadline, through, season=season)
        plays_receipt = receipts[-1]
        input_time = max(_utc_stamp(row["received_at"]) for row in [receipt, *receipts])
        appearances = Counter(team for game in prior for team in (game["home"], game["away"]))
        for game in candidates:
            if any(appearances[game[side]] < LOOKBACK for side in ("home", "away")):
                unavailable[game["game_id"]] = (
                    f"Fewer than {LOOKBACK} verified games for a team."
                )
        as_of = now()
        candidates = [
            game
            for game in candidates
            if game["game_id"] not in unavailable and as_of < game["kickoff"]
        ]
        if candidates:
            if input_time > as_of:
                raise CoverageError("A preliminary input was received after scoring began.")
            models = pinned_models()
            scores = live_forecast_details(prior, plays, candidates, as_of, *models)
            scored_as_of = as_of.isoformat()
            generated = now()
            candidates = [game for game in candidates if generated < game["kickoff"]]
            args = [(fixtures[game["game_id"]], season, week, generated) for game in candidates]
            with ThreadPoolExecutor(max_workers=8) as pool:
                quotes = list(pool.map(lambda item: get_quote(*item), args))
            board, fixture_receipt = reviewed_board(sources, season, week, fixtures)
            final_receipt = fixture_receipt
            model_b, challenger = [model["model_version"] for model in models]
            for target, (quote, proof, error) in zip(candidates, quotes, strict=True):
                key = target["game_id"]
                if not board[key]["pregame"] or now() >= target["kickoff"]:
                    continue
                probabilities, factors = scores[key]
                if proof is not None:
                    proofs[key] = proof
                if error is not None:
                    unavailable[key] = error
                forecasts.append(
                    dict(
                        game_id=key,
                        season=season,
                        week=week,
                        home_team=target["home"],
                        away_team=target["away"],
                        kickoff_at=target["kickoff"].isoformat(),
                        generated_at=generated.isoformat(),
                        inputs_received_at=input_time.isoformat(),
                        plays_received_at=plays_receipt["received_at"],
                        fixture_received_at=fixture_receipt["received_at"],
                        history_week=through,
                        plan_sha256=digest,
                        plays_sha256=plays_receipt["sha256"],
                        fixture_sha256=fixture_receipt["sha256"],
                        model_b_version=model_b,
                        challenger_version=challenger,
                        model_b_probability=probabilities[model_b],
                        challenger_probability=probabilities[challenger],
                        factors={
                            f"{side}_{name}": factors[f"{side}_{name}"]
                            for name in DISPLAY_FACTORS
                            for side in ("away", "home")
                        },
                    )
                    | quote
                )
            receipts.append(fixture_receipt)
    finals = [
        dict(
            game_id=game["game_id"],
            received_at=final_receipt["received_at"],
            home_score=game["home_score"],
            away_score=game["away_score"],
            fixture_sha256=final_receipt["sha256"],
        )
        for game in board.values()
        if game["final"] and game["kickoff"] < _utc_stamp(final_receipt["received_at"])
    ]
    return dict(
        forecasts=forecasts,
        finals=finals,
        receipts=[receipt, *receipts],
        scored_as_of=scored_as_of,
        quote_proofs=proofs,
        unavailable=unavailable,
    )


def records(rows, fields):
    # Base64 is an SQL-literal-safe transport for the validated JSON rows.
    payload = base64.b64encode(json.dumps(rows, allow_nan=False).encode()).decode()
    types = ", ".join(f"{name} {kind}" for name, kind in fields.items())
    return f"jsonb_to_recordset(convert_from(decode('{payload}', 'base64'), 'UTF8')::jsonb) x({types})"


def publication_sql(batch, digest):
    forecasts = records(
        [row | {"capture_sha256": digest} for row in batch["forecasts"]], FORECAST_FIELDS
    )
    finals = records(batch["finals"], FINAL_FIELDS)
    return f"""
begin;
set local statement_timeout = '10s';
select pg_advisory_xact_lock(20261227, 16);
do $check_retry$
begin
    if exists (
        select 1 from {forecasts}
        join nfl_market.preliminary_forecasts f using (game_id, generated_at)
        where f.capture_sha256 <> x.capture_sha256
    ) then
        raise exception 'Preliminary forecast retry differs from the archived capture';
    end if;
end $check_retry$;
with written as (
    insert into nfl_market.preliminary_forecasts ({", ".join(FORECAST_FIELDS)})
    select x.* from {forecasts} where clock_timestamp() < x.kickoff_at
    on conflict (game_id, generated_at) do nothing returning game_id
)
select count(*) from written;
with written as (
    insert into nfl_market.preliminary_finals ({", ".join(FINAL_FIELDS)})
    select x.* from {finals}
    where exists (
        select 1 from nfl_market.preliminary_forecasts f
        where f.game_id = x.game_id and f.kickoff_at <= x.received_at
    ) and (x.home_score, x.away_score) is distinct from (
        select row(home_score, away_score) from nfl_market.preliminary_finals r
        where r.game_id = x.game_id and r.received_at <= x.received_at
        order by r.received_at desc limit 1
    )
    on conflict (game_id, received_at) do nothing returning game_id
)
select count(*) from written;
commit;
"""


def database(sql):
    env = os.environ | {
        "PGSERVICEFILE": os.environ.get("NFL_PRELIMINARY_SERVICE_FILE", str(SERVICE_FILE))
    }
    return subprocess.run(
        PSQL, input=sql, env=env, capture_output=True, text=True, check=True, timeout=25
    ).stdout.strip()


def run(paths, *, publish):
    if publish and database("select current_user;") != "nfl_preliminary_publisher":
        raise CoverageError("Unexpected preliminary publisher role.")
    failure = False
    for path in paths:
        try:
            batch = capture(path, path.parent)
            if batch and (batch["forecasts"] or batch["finals"]):
                digest = _digest(batch)
                write_record(path.parent / f"capture-{digest}.json", batch)
                if publish:
                    counts = database(publication_sql(batch, digest)).split()
                    print(
                        f"{path.parent.name}: {counts[-2]} forecasts, {counts[-1]} finals appended."
                    )
                else:
                    print(f"{path.parent.name}: {len(batch['forecasts'])} verified in dry run.")
            if batch:
                for game, reason in batch["unavailable"].items():
                    print(f"{game}: {reason}")
        except (OSError, KeyError, ValueError, subprocess.SubprocessError) as error:
            failure = True
            reason = str(error) if isinstance(error, CoverageError) else type(error).__name__
            print(f"{path.parent.name}: preliminary refresh blocked ({reason}).")
    if failure:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plans", nargs="*", type=Path)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    plans = args.plans or sorted(ROOT.glob("*/plan-*.json"))
    if not plans:
        parser.error("Provide a reviewed preliminary plan.")
    if len({path.parent for path in plans}) != len(plans):
        parser.error("Enable only one reviewed plan per slate directory.")
    run(plans, publish=args.publish)


if __name__ == "__main__":
    main()

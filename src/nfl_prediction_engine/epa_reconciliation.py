"""Audit a proposed common EPA cohort using only frozen input and fold keys."""

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .baseline import write_record
from .epa_preflight import audited_fit_keys, collect_event_coverage
from .fold_audit import key_hash
from .p01 import A06, OUTER_START, CoverageError, verified_a06
from .retrospective import fingerprint, readonly
from .situational_comparison import SCHEDULE_REFERENCE
from .team_form_comparison import frozen_b_folds
from .timing import POLICIES, install
from .xgboost_controls import read_json

PREFLIGHT = Path("artifacts/epa_success_rate/preflight-02")


def common_scopes(inputs, events, quarantine):
    install(inputs, A06)
    fixtures = {
        game: (year, week, datetime.fromisoformat(kickoff))
        for game, year, week, kickoff in inputs.execute(
            "SELECT game_id,season,week,kickoff_utc FROM games"
        )
    }
    scopes = {p: read_json(PREFLIGHT / f"{p}_fit_scopes.json") for p in POLICIES}
    names = scopes["primary"].keys()
    if any(saved.keys() != names for saved in scopes.values()):
        raise CoverageError("The original policy calendars differ.")
    all_rows, retained = {}, {}
    for name in sorted(names):
        season, week = int(name[:4]), int(name[6:8])
        histories, references = {}, {}
        for policy, saved in scopes.items():
            source = saved[name]
            reference = SCHEDULE_REFERENCE / policy / "focal_histories" / name
            if fingerprint(reference) != source["reference"]:
                raise CoverageError(f"Frozen focal source differs for {policy} {name}.")
            references[policy] = read_json(reference)["games"]
            eligible = {
                game
                for (game,) in inputs.execute(
                    """SELECT game_id FROM timing_history WHERE
                       policy=? AND forecast_season=? AND forecast_week=?""",
                    (policy, season, week),
                )
            }
            if key_hash(frozenset(eligible)) != source["source_keys_sha256"]:
                raise CoverageError(f"Timing history differs for {policy} {name}.")
            histories[policy] = eligible
        targets = scopes["primary"][name]["targets"]
        if any(saved[name]["targets"].keys() != targets.keys() for saved in scopes.values()):
            raise CoverageError(f"The original policy targets differ for {name}.")
        for game, row in targets.items():
            cutoff = datetime.fromisoformat(row["cutoff_utc"])
            all_rows[game] = row["cutoff_utc"]
            accepted = game not in quarantine
            fits = {}
            for policy, eligible in histories.items():
                audited = scopes[policy][name]["targets"][game]
                if datetime.fromisoformat(audited["cutoff_utc"]) != cutoff:
                    raise CoverageError(f"The policy cutoffs differ for {game}.")
                if audited["focal"] != references[policy][game]:
                    raise CoverageError(f"Frozen ordered focal history differs for {game}.")
                focal = set(audited["focal"]["home"]) | set(audited["focal"]["away"])
                if focal != set(audited["excluded"]):
                    raise CoverageError(f"Frozen focal exclusions differ for {game}.")
                training = frozenset(
                    audited_fit_keys(eligible, focal, fixtures, (season, week), cutoff)
                )
                if (len(training), key_hash(training)) != (
                    audited["ep_fitting_count"],
                    audited["ep_fitting_keys_sha256"],
                ):
                    raise CoverageError(f"Original EP membership differs for {game}.")
                accepted &= not (
                    focal & quarantine
                    or audited["ep_focal_blocked"]
                    or audited["series_blocked"]
                )
                clean = training - quarantine
                if not clean or not any(events[key].observations for key in clean):
                    raise CoverageError(f"Empty eligible EP training scope for {game}.")
                fits[policy] = {
                    "count": len(clean),
                    "sha256": key_hash(clean),
                    "focal": audited["focal"],
                }
            if accepted:
                retained[game] = {"cutoff_utc": row["cutoff_utc"], "ep_scopes": fits}
    return all_rows, retained


def verify_folds(all_rows, retained):
    frozen = {policy: frozen_b_folds(policy) for policy in POLICIES}
    if any(folds.keys() != frozen["primary"].keys() for folds in frozen.values()):
        raise CoverageError("The original predictor fold calendars differ.")
    folds = {}
    for slate, original in frozen["primary"].items():
        cutoff = datetime.fromisoformat(original["cutoff_utc"])
        targets = original["targets"]
        policy_training = {}
        for policy, saved in frozen.items():
            base = saved[slate]
            if (
                base["targets"] != targets
                or datetime.fromisoformat(base["cutoff_utc"]) != cutoff
            ):
                raise CoverageError(f"Original predictor folds differ at {slate}.")
            if any(datetime.fromisoformat(all_rows[key]) != cutoff for key in targets):
                raise CoverageError(f"Original target deadlines differ at {slate}.")
            training = {}
            for key, stamp in base["training"]:
                if datetime.fromisoformat(stamp) != datetime.fromisoformat(all_rows[key]):
                    raise CoverageError(f"Original training deadline differs for {key}.")
                if datetime.fromisoformat(stamp) >= cutoff:
                    raise CoverageError(f"Nonchronological training game {key}.")
                training[key] = stamp
            policy_training[policy] = training
        common = [
            key
            for key in policy_training["primary"]
            if key in retained and all(key in keys for keys in policy_training.values())
        ]
        selected = [key for key in targets if key in retained]
        if selected and not common:
            raise CoverageError(f"Empty matched predictor training fold at {slate}.")
        folds[f"{slate[0]}-W{slate[1]:02}"] = {
            "cutoff_utc": original["cutoff_utc"],
            "original_targets": len(targets),
            "targets": selected,
            "training": common,
        }
    return folds


def audit(folder):
    snapshot = verified_a06()
    old = read_json(PREFLIGHT / "result.json")
    if (old["snapshot"], old["source"]) != (A06, fingerprint(snapshot / "manifest.json")):
        raise CoverageError("The preflight does not match the verified A06 manifest.")
    evidence = {}
    with closing(readonly(snapshot / "inputs.sqlite3")) as inputs:
        events, seasons = collect_event_coverage(inputs, issue_evidence=evidence)
        if seasons != old["seasons"]:
            raise CoverageError("The evidence pass changed the original preflight.")
        quarantine = set(evidence)
        all_rows, retained = common_scopes(inputs, events, quarantine)
    folds = verify_folds(all_rows, retained)
    outer = Counter()
    for week, fold in folds.items():
        year = int(week[:4])
        if year >= OUTER_START:
            outer[year, "original"] += fold["original_targets"]
            outer[year, "retained"] += len(fold["targets"])
            outer[year, "weeks"] += bool(fold["targets"])
    clean_events = [item for game, item in events.items() if game not in quarantine]
    summary = {
        "status": "structural audit only; approval required",
        "snapshot": A06,
        "source": old["source"],
        "source_games": len(events),
        "retained_regulation_plays": sum(sum(item.eligible.values()) for item in clean_events),
        "retained_series": sum(
            count for item in clean_events for count, _ in item.series.values()
        ),
        "outer_week_count": sum(outer[year, "weeks"] for year in range(OUTER_START, 2024)),
        "preflight_receipts": {
            name: fingerprint(PREFLIGHT / name)
            for name in ("result.json", *(f"{p}_fit_scopes.json" for p in POLICIES))
        },
        "quarantined_games": sorted(quarantine),
        "rows_available": len(all_rows),
        "rows_retained": len(retained),
        "outer_by_year": {
            str(year): {name: outer[year, name] for name in ("original", "retained", "weeks")}
            for year in sorted({year for year, _ in outer})
        },
        "ep_fits": 0,
        "game_predictor_fits": 0,
    }
    folder.mkdir(parents=True, exist_ok=False)
    for name, payload in (
        ("summary", summary),
        ("issue_inventory", evidence),
        ("reduced_folds", folds),
        ("reduced_rows", retained),
    ):
        write_record(folder / f"{name}.json", payload)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(audit(parser.parse_args().output))


if __name__ == "__main__":
    main()

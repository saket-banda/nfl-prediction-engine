"""Forecast and score the single approved Version 1 holdout in separate stages."""

import argparse
import subprocess
from collections import defaultdict
from datetime import UTC, datetime

import numpy as np
from threadpoolctl import threadpool_limits

from .baseline import write_record
from .dynamic_scoring import NEW_COLUMNS
from .final_controls import verify_files
from .p01 import CoverageError, team_form
from .p01_scoring import block_intervals, probability_summary
from .p01_selection import BASE, _log_loss
from .retrospective import fingerprint, snapshot_id
from .schedule_evaluation import period_report
from .schedule_features import Fixture
from .timing import POLICIES
from .version_one_freeze import FOLDER as FREEZE
from .version_one_freeze import points, predict, verify_gate
from .version_one_intake import ROOT
from .xgboost_controls import read_json
from .xgboost_evaluation import block_draws, verified_outer


class FinalPanel:
    arms = ("B", "dynamic", "reference")
    contrasts = {
        "B_minus_reference": {"B": 1, "reference": -1},
        "dynamic_minus_B": {"dynamic": 1, "B": -1},
    }


PANEL = FinalPanel()


def coverage_for(root):
    verify_gate()
    coverage = read_json(root / "coverage.json")
    core = {k: v for k, v in coverage.items() if k != "snapshot"}
    if (
        coverage["status"] != "verified"
        or coverage["snapshot"] != snapshot_id(core)
        or coverage["fit_seal"] != fingerprint(FREEZE / "fit_seal.json")
        or coverage["source_lock"] != fingerprint(root / "source_lock.json")
        or (coverage["games"], coverage["weeks"]) != (544, 36)
    ):
        raise CoverageError("Restricted coverage or fit seal differs.")
    calendar = {
        (int(name[:4]), int(name[6:])): keys for name, keys in coverage["calendar"].items()
    }
    if len({g for keys in calendar.values() for g in keys}) != 544 or set(calendar) != {
        (year, week) for year in (2024, 2025) for week in range(1, 19)
    }:
        raise CoverageError("Incorrect sealed regular-season calendar.")
    return coverage, {policy: calendar for policy in POLICIES}


def forecast_slate(payload, fit, target_cutoffs, quarantine):
    stamp = datetime.fromisoformat(payload["cutoff"])
    year, week = payload["season"], payload["week"]
    prior = {}
    actual = {}
    for game, y, w, kickoff, home, away, site, h, a in payload["history"]:
        if game in prior:
            raise CoverageError("Duplicate game in scoped history.")
        prior[game] = Fixture(y, w, datetime.fromisoformat(kickoff), "", home, away, site)
        actual[game] = (h, a)
    targets = {
        game: Fixture(year, week, stamp, payload["cutoff"], home, away, site)
        for game, home, away, site in payload["targets"]
    }
    allowed = {
        game
        for game, g in prior.items()
        if (g.season, g.week) < (year, week - POLICIES[payload["policy"]]) and g.kickoff < stamp
    }
    if (
        allowed != prior.keys()
        or allowed & (targets.keys() | quarantine)
        or targets.keys() != target_cutoffs.keys()
        or set(target_cutoffs.values()) != {payload["cutoff"]}
        or len(targets) != len(payload["targets"])
    ):
        raise CoverageError("Scoped history or targets include an ineligible key.")
    keys = sorted(prior)
    ordered = sorted(keys, key=lambda game: (-prior[game].kickoff.timestamp(), game))
    predictions = {arm: {} for arm in PANEL.arms}
    expected = points(prior, keys, actual.__getitem__, list(targets.values()), stamp)
    for (game, target), matchup in zip(targets.items(), expected, strict=True):
        base = {"neutral_site": 1 - target.venue}
        for side, team in (("home", target.home), ("away", target.away)):
            history = [g for g in ordered if team in (prior[g].home, prior[g].away)][:8]
            if history != payload["focal"][team] or len(history) != 8:
                raise CoverageError("The materialized eight-game history differs.")
            fixtures = [(g, prior[g].home, prior[g].away) for g in history]
            values, _ = team_form(team, fixtures, payload["plays"], actual.__getitem__)
            base.update(
                {f"{side}_{col}": val for col, val in values.items() if f"{side}_{col}" in BASE}
            )
        predictions["reference"][game] = fit["reference"]
        predictions["B"][game] = predict(fit["models"]["B"], base)
        predictions["dynamic"][game] = predict(
            fit["models"]["dynamic"], base | dict(zip(NEW_COLUMNS, matchup, strict=True))
        )
    return predictions


def forecast(root=ROOT):
    coverage, calendars = coverage_for(root)
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        raise CoverageError("Commit the evaluated forecast implementation before sealing.")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    seal_path = root / "forecast_seal.json"
    if seal_path.exists():
        raise CoverageError("Holdout forecasts are already sealed.")
    verify_files(
        root / "history",
        coverage["history"],
        {
            f"{policy}-{y}-W{w:02}.json"
            for policy, calendar in calendars.items()
            for y, w in calendar
        },
    )
    from .final_combined import REDUCED

    quarantine = set(read_json(REDUCED / "summary.json")["quarantined_games"])
    for policy, calendar in calendars.items():
        fit_path = FREEZE / f"{policy}.json"
        fit = read_json(fit_path)
        for (y, w), targets in sorted(calendar.items()):
            name = f"{y}-W{w:02}.json"
            payload = read_json(root / "history" / f"{policy}-{name}")
            if (payload["policy"], payload["season"], payload["week"]) != (policy, y, w):
                raise CoverageError("Wrong requested history partition.")
            arms = forecast_slate(payload, fit, targets, quarantine)
            write_record(
                root / policy / "outer_predictions" / name,
                {
                    "snapshot": coverage["snapshot"],
                    "policy": policy,
                    "season": y,
                    "week": w,
                    "target_cutoffs": targets,
                    "arms": arms,
                    "fit": fingerprint(fit_path),
                    "history": coverage["history"][f"{policy}-{name}"],
                    "generated_at_utc": datetime.now(UTC).isoformat(),
                },
            )
    predictions, files = verified_outer(
        root, calendars, arms=PANEL.arms, snapshot=coverage["snapshot"]
    )
    for policy, weeks in predictions.items():
        ref = read_json(FREEZE / f"{policy}.json")["reference"]
        if any(set(arms["reference"].values()) != {ref} for arms in weeks.values()):
            raise CoverageError("Reference changed across holdout forecasts.")
    write_record(
        seal_path,
        {
            "status": "verified",
            "coverage": fingerprint(root / "coverage.json"),
            "fit_seal": coverage["fit_seal"],
            "snapshot": coverage["snapshot"],
            "revision": revision,
            "files": files,
        },
    )


def score(root=ROOT):
    if (root / "results.json").exists():
        raise CoverageError("The approved holdout has already been scored.")
    coverage, calendar = coverage_for(root)
    seal = read_json(root / "forecast_seal.json")
    if (seal["status"], seal["snapshot"], seal["coverage"], seal["fit_seal"]) != (
        "verified",
        coverage["snapshot"],
        fingerprint(root / "coverage.json"),
        coverage["fit_seal"],
    ):
        raise CoverageError(
            "Require the exact sealed holdout forecast ledger before label access."
        )
    forecasts, _ = verified_outer(
        root, calendar, seal["files"], arms=PANEL.arms, snapshot=coverage["snapshot"]
    )
    path = root / "restricted-labels" / "scores.json"
    if fingerprint(path) != coverage["labels"]:
        raise CoverageError("Restricted evaluation labels differ.")
    write_record(
        root / "label_access.json",
        {
            "forecast_seal": fingerprint(root / "forecast_seal.json"),
            "generated_at_utc": datetime.now(UTC).isoformat(),
        },
    )
    labels = read_json(path)
    targets = calendar["primary"]
    slates = sorted(targets)
    if set(labels) != {game for keys in targets.values() for game in keys}:
        raise CoverageError("Evaluation labels do not reconcile to sealed forecasts.")
    report = {}
    blocks = (2, 3, 4)
    weights = {length: block_draws(slates, length, 10000) for length in blocks}
    for policy, saved in forecasts.items():
        report[policy] = {
            "pooled": period_report(slates, targets, saved, labels, weights, panel=PANEL)
        }
        for year in (2024, 2025):
            subset = [slate for slate in slates if slate[0] == year]
            report[policy][str(year)] = period_report(
                subset, targets, saved, labels, {}, panel=PANEL
            )
        weekly = defaultdict(list)
        for slate in slates:
            keys = targets[slate]
            total = sum(
                _log_loss(saved[slate]["B"][g], int(labels[g][0] > labels[g][1]))
                - _log_loss(saved[slate]["reference"][g], int(labels[g][0] > labels[g][1]))
                for g in keys
            )
            weekly[slate[0]].append((len(keys), total))
        independent = block_intervals(weekly, 10000, blocks)
        contrast = report[policy]["pooled"]["contrasts"]["B_minus_reference"]["log_loss"]
        for length in blocks:
            np.testing.assert_allclose(
                independent[str(length)],
                contrast["blocks"][str(length)]["interval_95"],
                atol=1e-12,
                rtol=0,
            )
        for arm in PANEL.arms:
            rows = [
                (saved[s][arm][g], int(labels[g][0] > labels[g][1]))
                for s in slates
                for g in targets[s]
            ]
            independent_arm = probability_summary(rows)
            pooled = report[policy]["pooled"]["arms"][arm]
            decided = [
                (saved[s][arm][g], labels[g])
                for s in slates
                for g in targets[s]
                if labels[g][0] != labels[g][1]
            ]
            picks = sum((p >= 0.5) == (h > a) for p, (h, a) in decided)
            if (
                picks != pooled["correct_winner_picks"]
                or len(decided) != pooled["decided_games"]
            ):
                raise CoverageError("Independent decided-game counts differ.")
            for metric in ("log_loss", "brier"):
                np.testing.assert_allclose(
                    independent_arm[metric], pooled[metric], atol=1e-12, rtol=0
                )
            if [b["count"] for b in independent_arm["calibration"]] != [
                b["count"] for b in pooled["calibration"]
            ]:
                raise CoverageError("Independent holdout calibration counts differ.")
    interval = report["primary"]["pooled"]["contrasts"]["B_minus_reference"]["log_loss"][
        "blocks"
    ]["3"]["interval_95"]
    decision = (
        "supports_B"
        if interval[1] < 0
        else ("supports_reference" if interval[0] > 0 else "unresolved")
    )
    write_record(
        root / "results.json",
        {
            "study": "revised_retrospective_final",
            "snapshot": coverage["snapshot"],
            "forecast_seal": fingerprint(root / "forecast_seal.json"),
            "games": 544,
            "decision": decision,
            "bootstrap": {"draws": 10000, "seed": 42, "block_weeks": blocks},
            "policies": report,
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("forecast", "score"))
    stage = parser.parse_args().stage
    with threadpool_limits(limits=1, user_api="blas"):
        (forecast if stage == "forecast" else score)()


if __name__ == "__main__":
    main()

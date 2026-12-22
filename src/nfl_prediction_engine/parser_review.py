"""Compare frozen Phase 2G rules on regression and disjoint samples, offline by default."""

import csv
import gzip
import hashlib
import io
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import polars as pl

from . import coverage_inputs as inputs
from . import raw_v2, slate_review, validation_audit
from .coverage_audit import comparator
from .raw_compare import Play, _index
from .result_checks import check_result_keys
from .versions import PublishedFinal

SAMPLE = Path("config/phase2g_sample.csv")
SAMPLE_HASH = "055e220b4c2bf0603d9345d46c429cbad9f38034c10f2e73df7a041120942427"
RULE_HASH = "399ab332e52d001acea296df958c164e0a95bd2e148c51d6d80566b9a4612e4e"


def samples():
    old = inputs.sample()
    data = SAMPLE.read_bytes()
    if (
        hashlib.sha256(data).hexdigest() != SAMPLE_HASH
        or hashlib.sha256(Path(raw_v2.__file__).read_bytes()).hexdigest() != RULE_HASH
    ):
        raise ValueError("Changed Phase 2G sample or parser.")
    fresh = list(csv.DictReader(io.StringIO(data.decode())))
    actual = set()
    for row in fresh:
        row.update(season=int(row["season"]), week=int(row["week"]))
        actual.add((row["season"], row["week"], row["game_id"], row["revision"]))
    expected = set()
    evidence = inputs.load_evidence()
    for schedule in json.loads(slate_review.MANIFEST.read_text()):
        inputs.check_slate(old, schedule)
        w = schedule["week"]
        if schedule["season"] == 2023 and w in (13, 16):
            path = inputs.CACHE / "slates" / f"{schedule['schedule_commit']}.csv"
            fixtures, _ = slate_review.read_window(path, 2023, w, reference=False)
            expected.update(
                (2023, w, k, evidence[2023, w, "raw"]["revision"])
                for k, (y, n, _, _) in fixtures.items()
                if (y, n) == (2023, w - 2)
            )
    if (
        expected != actual
        or len(actual) != len(fresh)
        or {r["game_id"] for r in old} & {r["game_id"] for r in fresh}
    ):
        raise ValueError("Incomplete or overlapping sample.")
    return old, fresh


def fetch():
    _, fresh = samples()
    for row in fresh:
        print(inputs._verified_file(row, fetch=True).name, flush=True)


def compare(events, game_id, reference):
    fields = ["play_id", "play_family", "disposition", "down", "posteam", "yards_gained"]
    if (
        not reference.height
        or "review" in reference["disposition"]
        or set(reference["game_id"]) != {game_id}
    ):
        return "reference_gap", None
    rows = _index(reference.select(fields).to_dicts(), "play_id")
    target = {
        i: Play(r["disposition"], r["down"], r["posteam"], r["yards_gained"])
        for i, r in rows.items()
        if r["play_family"] is not None
    }
    teams = set(game_id.split("_")[2:])
    try:
        raw = {i: p for i, e in events.items() if (p := raw_v2.reconstruct(e, teams))}
    except (KeyError, ValueError, TypeError, AttributeError):
        return "unsupported", None
    if not target or target != raw:
        return "disagreement", None
    return "exact", len(target)


def review():
    groups = samples()
    details = []
    for window, results, pilot, original, _ in validation_audit.pilot_windows():
        year, week = window.season, window.week
        cutoff = datetime.fromisoformat(pilot["cutoff_utc"])
        proofs = [original]
        for lag, group in enumerate(groups, 1):
            selected = [r for r in group if (r["season"], r["week"]) == (year, week)]
            if not selected:
                continue
            reference, archive = comparator(year, week, lag=lag)
            statuses = Counter()
            for row in selected:
                key = row["game_id"]
                path = inputs._verified_file(row, fetch=False)
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                with gzip.open(path, "rt") as stream:
                    game = json.load(stream)["data"]["viewer"]["gameDetail"]
                try:
                    events = raw_v2.terminal(game, key)
                except (KeyError, ValueError, TypeError):
                    status, count = "terminal_failure", None
                else:
                    proof = PublishedFinal(
                        game_id=key,
                        raw_sha256=digest,
                        revision=row["revision"],
                        event_id=original.event_id,
                        pushed_at=original.pushed_at,
                        raw_final=True,
                        end_markers=1,
                    )
                    if row["revision"] != original.revision or not proof.confirms_before(
                        window.fixtures[key][2], cutoff
                    ):
                        raise ValueError("Missing publication proof.")
                    proofs.append(proof)
                    status, count = compare(
                        events, key, reference.filter(pl.col("game_id") == key)
                    )
                statuses[status] += 1
                details.append(
                    dict(
                        **row,
                        group="regression" if lag == 1 else "new",
                        cutoff=pilot["cutoff_utc"],
                        archive=archive["archive"],
                        status=status,
                        exact_game_plays=count,
                    )
                )
            print(year, week, "source week", week - lag, dict(statuses))
        known = check_result_keys(window, results, proofs)
        print("Confirmed prior results", len(known), "of", len(results.scores))
    if len(details) != sum(map(len, groups)):
        raise ValueError("Missing pilot window.")
    path = Path("artifacts/parser_review.csv")
    path.parent.mkdir(exist_ok=True)
    with path.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)


if __name__ == "__main__":
    review()

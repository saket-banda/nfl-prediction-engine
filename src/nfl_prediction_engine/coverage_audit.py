"""Run the frozen parser on the fixed sample. Keep completion and play agreement separate."""

import csv
import gzip
import hashlib
import json
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path

import polars as pl

from . import coverage_inputs, raw_compare, raw_pilot, slate_review, validation_audit
from .audit_inputs import verify
from .history import HISTORY, sources
from .play_review import REVIEW_FIELDS, classify_plays
from .raw_compare import compare_game
from .rds import read_regular_plays
from .result_checks import check_result_keys
from .validation_store import LEDGER, connect
from .versions import PublishedFinal

DIFFERENCES = (
    "eligible_raw_only",
    "eligible_processed_only",
    "different_disposition",
    "different_down",
    "different_possession",
    "different_yards",
)


def check_terminal(game: dict, game_id: str) -> None:
    """Separate the final marker from what the frozen play parser can understand."""
    _, _, away, home = game_id.split("_")
    plays = game["plays"]
    if (
        game["homeTeam"]["abbreviation"] != [home]
        or game["visitorTeam"]["abbreviation"] != [away]
        or game.get("phase") != ["FINAL"]
        or not plays
    ):
        raise ValueError("Missing final state or wrong matchup.")
    markers = [e for e in plays if e["playType"] == "END_GAME" and e["playDeleted"] is False]
    if len(markers) != 1 or markers[0]["orderSequence"] != max(
        e["orderSequence"] for e in plays
    ):
        raise ValueError("Missing or inconsistent terminal marker.")


def comparison(path: Path, game_id: str, reference: pl.DataFrame) -> dict:
    """An unparsed game has no agreement denominator. Never impute zero differences."""
    fields = ("matched_eligible", "raw_eligible", "processed_eligible", *DIFFERENCES)
    out = dict.fromkeys(fields)
    if not reference.height or "review" in reference["disposition"]:
        return out | dict(status="reference_gap", reason="missing_or_ambiguous_reference")
    try:
        result = compare_game(path, game_id, reference)
    except ValueError as exc:
        return out | dict(status="unsupported", reason=str(exc))
    except (KeyError, TypeError, IndexError) as exc:
        return out | dict(status="unsupported", reason=type(exc).__name__)
    differences = [key for key in DIFFERENCES if result[key]]
    if not result["matched_eligible"]:
        differences.append("no_matched_plays")
    return {key: result[key] for key in fields} | dict(
        status="disagreement" if differences else "matched", reason="|".join(differences)
    )


def comparator(season: int, week: int, *, lag: int = 1) -> tuple[pl.DataFrame, dict]:
    tag = raw_pilot.COMPARISONS[season, week]
    with HISTORY.open() as f:
        [record] = [row for row in csv.DictReader(f) if row["archive"] == tag]
    [(path, _, meta)] = sources([record])
    verify(path, meta)
    plays = read_regular_plays(path, REVIEW_FIELDS)
    if set(plays["season"]) != {season}:
        raise ValueError("Comparator season mismatch.")
    return classify_plays(plays.filter(pl.col("week") == week - lag)), record


def diagnostics(game: dict, game_id: str, reference: pl.DataFrame, status: str) -> list[dict]:
    """Post-hoc error inventory only. Never modify the original comparison or eligibility."""
    findings = Counter()
    if status == "terminal_failure":
        if game.get("phase") == ["FINAL_OVERTIME"]:
            findings["final_overtime"] += 1
        findings["missing_play_type"] += sum("playType" not in e for e in game["plays"])
    elif status in ("unsupported", "disagreement"):
        teams = set(game_id.split("_")[2:])
        dispositions = dict(reference.select("play_id", "disposition").iter_rows())
        for event in game["plays"]:
            try:
                reconstructed = raw_compare._reconstruct(event, teams)
            except (KeyError, TypeError, ValueError, IndexError):
                codes = sorted(
                    s["statId"]
                    for s in event.get("playStats", [])
                    if s.get("statId") in raw_compare.OFFENSE | raw_compare.LATERAL
                )
                findings[
                    f"unsupported_{event.get('playType')}_{'_'.join(map(str, codes))}"
                ] += 1
                continue
            if status == "disagreement" and reconstructed:
                kind = dispositions.get(event["playId"], "absent")
                if kind not in ("run", "scramble", "pass", "sack"):
                    findings[f"raw_only_reference_{kind}"] += 1
    return [
        dict(game_id=game_id, status=status, diagnostic=k, occurrences=n)
        for k, n in sorted(findings.items())
        if n
    ]


def audit_windows() -> tuple[list[dict], list[dict], list[dict]]:
    sample = coverage_inputs.sample()
    for schedule in json.loads(slate_review.MANIFEST.read_text()):
        coverage_inputs.check_slate(sample, schedule)
    games, windows, findings = [], [], []
    for window, results, pilot, original, score_event in validation_audit.pilot_windows():
        year, week = window.season, window.week
        cutoff = datetime.fromisoformat(pilot["cutoff_utc"])
        if not pilot["bound_before_cutoff"]:
            raise ValueError("Recheck the original pilot before expanding.")
        proofs = [original]
        reference, archive = comparator(year, week)
        reference_time = raw_pilot.comparator_time(archive)
        assessments = []
        for row in sample:
            if (row["season"], row["week"]) != (year, week):
                continue
            game_id = row["game_id"]
            path = coverage_inputs.get_file(row, fetch=False)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            detail = dict(
                **row,
                sha256=digest,
                event_id=original.event_id,
                pushed_at=original.pushed_at.isoformat(),
                cutoff=pilot["cutoff_utc"],
                comparator=archive["archive"],
                comparator_by_cutoff=reference_time <= cutoff,
            )
            with gzip.open(path, "rt", encoding="utf8") as stream:
                game = json.load(stream)["data"]["viewer"]["gameDetail"]
            processed = reference.filter(pl.col("game_id") == game_id)
            try:
                check_terminal(game, game_id)
            except (KeyError, TypeError, ValueError) as exc:
                findings.extend(diagnostics(game, game_id, processed, "terminal_failure"))
                assessments.append(
                    detail
                    | dict(
                        completion_bound=False,
                        status="terminal_failure",
                        reason=str(exc) if isinstance(exc, ValueError) else type(exc).__name__,
                    )
                )
                continue
            proof = PublishedFinal(
                game_id=game_id,
                raw_sha256=digest,
                revision=row["revision"],
                event_id=original.event_id,
                pushed_at=original.pushed_at,
                raw_final=True,
                end_markers=1,
            )
            if not proof.confirms_before(window.fixtures[game_id][2], cutoff):
                raise ValueError("The frozen sample is not timely.")
            proofs.append(proof)
            check = comparison(path, game_id, processed)
            assessments.append(detail | dict(completion_bound=True) | check)
            findings.extend(diagnostics(game, game_id, processed, check["status"]))
        games.extend(assessments)
        known = check_result_keys(window, results, proofs)
        unchecked = len(results.scores) - len(known)
        if len(assessments) != 15 or unchecked <= 0:
            raise ValueError("Unexpected coverage. Review the sample.")
        # Only aggregate findings and immutable references go to the diagnostic ledger.
        windows.append(
            dict(
                policy="expanded_replay_audit_v1",
                season=year,
                week=week,
                cutoff_utc=pilot["cutoff_utc"],
                schedule_ref=window.schedule_ref,
                schedule_event_id=score_event,
                raw_ref=original.revision,
                raw_event_id=original.event_id,
                detail_sha256=hashlib.sha256(
                    json.dumps(assessments, sort_keys=True).encode()
                ).hexdigest(),
                prior_games=len(results.scores),
                new_games=len(assessments),
                new_bounds=len(proofs) - 1,
                confirmed_including_pilot=len(known),
                unchecked=unchecked,
                **{
                    s: sum(r["status"] == s for r in assessments)
                    for s in (
                        "matched",
                        "disagreement",
                        "unsupported",
                        "reference_gap",
                        "terminal_failure",
                    )
                },
                status="blocked",
                reasons="unverified_prior_games",
            )
        )
    if len(games) != len(sample) or len(windows) != 3:
        raise ValueError("Incomplete evaluation of preselected games.")
    return games, windows, findings


def main() -> None:
    games, windows, findings = audit_windows()
    with closing(connect(LEDGER)) as db:
        validation_audit.persist(db, windows)
    out = Path("artifacts")
    out.mkdir(exist_ok=True)
    for name, rows in (
        ("coverage_games", games),
        ("coverage_windows", windows),
        ("coverage_diagnostics", findings),
    ):
        with (out / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(
                f, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
            )
            writer.writeheader()
            writer.writerows(rows)
    for row in windows:
        print(
            {
                k: row[k]
                for k in (
                    "season",
                    "week",
                    "new_games",
                    "new_bounds",
                    "matched",
                    "disagreement",
                    "unsupported",
                    "reference_gap",
                    "terminal_failure",
                    "unchecked",
                )
            }
        )
    print("Diagnostic coverage only. No inputs frozen or models trained.")


if __name__ == "__main__":
    main()

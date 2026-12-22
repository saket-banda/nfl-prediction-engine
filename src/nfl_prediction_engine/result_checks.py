"""Check historical result joins against the exact archived schedule used for a week."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from .audit_timing import _utc
from .validation_store import Window
from .versions import PublishedFinal


@dataclass(frozen=True, kw_only=True)
class ArchivedResults:
    """Projection of pre-verified nfldata bytes. The caller checks the original digest."""

    revision: str
    sha256: str
    published_at: datetime
    scores: tuple[tuple[str, int, int], ...]


def check_result_keys(
    window: Window, results: ArchivedResults, finals: Iterable[PublishedFinal]
) -> frozenset[str]:
    """Return keys with both a timely result and final evidence. Partial sets are audit only."""
    cutoff, by_season, _ = window.plan("replay")
    if (
        window.evidence != "archive"
        or results.revision != window.schedule_ref
        or results.sha256 != window.schedule_sha256
        or _utc(results.published_at) != window.available_at
        or _utc(results.published_at) > cutoff
    ):
        raise ValueError("Result version does not match the frozen schedule and publication.")
    required = set.union(*by_season.values())
    keys = {game for game, _, _ in results.scores}
    if keys != required or len(keys) != len(results.scores):
        raise ValueError("Require one score pair per prior game and no target results.")
    if any(
        type(x) is not int or x < 0 for _, home, away in results.scores for x in (home, away)
    ):
        raise ValueError("Missing or invalid score.")

    confirmed = set()
    sources = {}
    for proof in finals:
        game = proof.game_id
        if game in confirmed or game not in required:
            raise ValueError("Duplicate or unexpected completion evidence.")
        season, _, start = window.fixtures[game]
        source = proof.revision, proof.event_id, proof.pushed_at
        if sources.setdefault(season, source) != source:
            raise ValueError("Mixed play revisions within a source season.")
        # In this pilot the score file must be at least as recent as the final-state proof.
        # An earlier file can contain an in-progress score.
        if not proof.confirms_before(start, cutoff) or proof.pushed_at > results.published_at:
            raise ValueError("Completion evidence is late or comes after the score file.")
        confirmed.add(game)
    return frozenset(confirmed)


def join_prior_results(
    window: Window, results: ArchivedResults, finals: Iterable[PublishedFinal]
) -> dict[str, tuple[int, int]]:
    """Exercise the join only for a fully documented window. No label encoding or model fit."""
    confirmed = check_result_keys(window, results, finals)
    if len(confirmed) != len(results.scores):
        raise ValueError("Incomplete completion evidence. Refusing a partial result join.")
    return {game: (home, away) for game, home, away in results.scores}

"""Replay joins use fabricated fixtures and outcomes in tests only."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from nfl_prediction_engine.result_checks import (
    ArchivedResults,
    check_result_keys,
    join_prior_results,
)
from nfl_prediction_engine.validation_store import Window
from nfl_prediction_engine.versions import PublishedFinal

C = datetime(2023, 10, 4, 20, tzinfo=UTC)
H = timedelta(hours=1)
WINDOW = Window(
    season=2023,
    week=4,
    schedule_ref="a" * 40,
    schedule_sha256="b" * 64,
    evidence="archive",
    available_at=C - H,
    fixtures={
        "a": (2023, 3, C - 96 * H),
        "b": (2023, 3, C - 48 * H),
        "x": (2023, 4, C + 24 * H),
        "y": (2023, 4, C + 96 * H),
    },
)
RESULTS = ArchivedResults(
    revision=WINDOW.schedule_ref,
    sha256=WINDOW.schedule_sha256,
    published_at=C - H,
    scores=(("b", 17, 17), ("a", 14, 7)),
)
A = PublishedFinal(
    game_id="a",
    raw_sha256="c" * 64,
    revision="d" * 40,
    event_id="123",
    pushed_at=C - 12 * H,
    raw_final=True,
    end_markers=1,
)
B = replace(A, game_id="b", raw_sha256="e" * 64)


def test_join_uses_game_ids_and_only_prior_results():
    assert join_prior_results(WINDOW, RESULTS, (A, B)) == {"a": (14, 7), "b": (17, 17)}
    assert check_result_keys(WINDOW, RESULTS, (A,)) == {"a"}
    with pytest.raises(ValueError, match="partial"):
        join_prior_results(WINDOW, RESULTS, (A,))
    # Results can be released exactly at the cutoff if earlier completion is verified.
    assert join_prior_results(
        replace(WINDOW, available_at=C), replace(RESULTS, published_at=C), (A, B)
    )["b"] == (17, 17)


@pytest.mark.parametrize(
    "changes",
    [
        dict(revision="revised"),
        dict(sha256="a" * 64),
        dict(published_at=C + H),
        dict(published_at=C.replace(tzinfo=None)),
        dict(scores=(("a", 1, 0),)),
        dict(scores=(("a", 1, 0), ("a", 3, 4))),
        dict(scores=RESULTS.scores + (("x", 0, 0),)),
        dict(scores=(("a", True, 0), ("b", 0, 0))),
        dict(scores=(("a", 2, -1), ("b", 0, 0))),
    ],
)
def test_wrong_release_duplicate_missing_and_target_results_rejected(changes):
    with pytest.raises(ValueError):
        join_prior_results(WINDOW, replace(RESULTS, **changes), (A, B))


@pytest.mark.parametrize(
    "proofs",
    [
        (A, A),
        (A, replace(B, game_id="x")),
        (A, replace(B, event_id="456")),
        (replace(A, pushed_at=C), replace(B, pushed_at=C)),
        (replace(A, pushed_at=C - H / 2), replace(B, pushed_at=C - H / 2)),
    ],
)
def test_reject_mixed_or_late_completion(proofs):
    with pytest.raises(ValueError):
        join_prior_results(WINDOW, RESULTS, proofs)


def test_later_corrections_and_revised_data_cannot_replace_original():
    correction = replace(
        RESULTS, published_at=C + H, revision="later", scores=(("a", 1, 2), ("b", 3, 4))
    )
    with pytest.raises(ValueError):
        join_prior_results(WINDOW, correction, (A, B))
    with pytest.raises(ValueError):
        join_prior_results(replace(WINDOW, evidence="revised_only"), RESULTS, (A, B))
    assert join_prior_results(WINDOW, RESULTS, (A, B))["a"] == (14, 7)

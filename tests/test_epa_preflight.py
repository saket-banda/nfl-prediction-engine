"""Preflight tests use synthetic official events and fitting keys without outcomes."""

from datetime import UTC, datetime

import pytest

from nfl_prediction_engine.epa_events import FIELDS, reconcile
from nfl_prediction_engine.epa_preflight import audited_fit_keys
from nfl_prediction_engine.p01 import CoverageError


def event(key, order, **extra):
    return (
        dict.fromkeys(FIELDS)
        | {
            "game_id": "SYN",
            "play_id": key,
            "order_sequence": order,
            "qtr": 2,
            "game_half": "Half1",
            "quarter_end": 0,
            "posteam": "A",
            "defteam": "B",
            "down": 1,
            "ydstogo": 10,
            "yardline_100": 40,
            "half_seconds_remaining": 50,
            "play_type": "pass",
            "series": 1,
            "series_success": 1,
            "total_home_score": 0,
            "total_away_score": 0,
        }
        | extra
    )


def example():
    return [
        event(11, 1, first_down=1),
        event(
            8,
            2,
            touchdown=1,
            td_team="A",
            series=2,
            total_home_score=6,
            half_seconds_remaining=30,
        ),
        event(90, 3, quarter_end=1, play_type=None, total_home_score=6),
        event(
            91,
            4,
            qtr=4,
            game_half="Half2",
            desc="END GAME postgame note",
            play_type=None,
            total_home_score=6,
        ),
    ]


def test_official_sequence_scores_and_series_endpoints_ignore_play_id_order():
    data = reconcile(example(), ("A", "B"), {11: ("pass", "A", "B"), 8: ("run", "A", "B")})
    assert not data.epa_issues and not data.series_issues
    assert data.series["A"] == (2, 2)
    assert data.transition_types == {"possession_retained": 1, "score_terminal": 1}
    assert [target for _, target in data.observations] == [7, 7]


def test_incomplete_or_ambiguous_event_evidence_is_preserved():
    rows = example()
    rows[1]["order_sequence"] = 1
    rows[1]["total_home_score"] = 0
    rows.pop()
    evidence = []
    data = reconcile(
        rows, ("A", "B"), {11: ("pass", "A", "B"), 8: ("run", "A", "B")}, evidence=evidence
    )
    assert [flag["play_ids"] for flag in evidence if flag["reason"].startswith("tied")] == [
        [11, 8],
        [11, 8],
    ]
    assert next(flag for flag in evidence if flag["reason"].startswith("scoring"))[
        "play_ids"
    ] == [8]
    assert data.epa_issues["tied official scrimmage sequence"] == 1
    assert data.series_issues["tied official scrimmage sequence"] == 1
    assert data.epa_issues["scoring flag differs from running score"] == 1
    assert data.epa_issues["unverified half terminal"] == 1
    with pytest.raises(CoverageError, match="missing official play keys"):
        reconcile(rows, ("A", "B"), {99: ("pass", "A", "B")})


def test_cutoff_scope_excludes_focal_and_rejects_current_or_delayed_history():
    before = datetime(2022, 9, 1, tzinfo=UTC)
    cutoff = datetime(2022, 9, 12, tzinfo=UTC)
    after = datetime(2022, 9, 13, tzinfo=UTC)
    fixtures = {
        "focal": (2022, 1, before),
        "prior-season": (2021, 18, before),
        "current": (2022, 2, before),
        "delayed": (2022, 1, after),
    }
    assert audited_fit_keys(
        {"focal", "prior-season"}, {"focal"}, fixtures, (2022, 2), cutoff
    ) == ["prior-season"]
    for invalid in ("current", "delayed"):
        with pytest.raises(CoverageError, match="Later game"):
            audited_fit_keys({"focal", invalid}, {"focal"}, fixtures, (2022, 2), cutoff)

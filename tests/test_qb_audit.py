"""Check attribution and ambiguous latest-game exposure without game labels."""

from collections import Counter

from nfl_prediction_engine.qb_audit import previous_leader, valid_attempt


def test_attempt_needs_valid_official_identity_and_consistent_event_flags():
    assert valid_attempt("00-0039999", 1, 0)
    assert valid_attempt("00-0039999", 0, 0)
    assert valid_attempt("00-0039999", 0, 1)
    assert not valid_attempt("QB Name", 1, 0)
    assert not valid_attempt("00-0039999", 1, 1)
    assert not valid_attempt("00-0039999", None, 1)


def test_missing_attempt_attribution_cannot_create_a_majority():
    attempts = Counter({"qb1": 15, "qb2": 10})
    assert previous_leader(attempts, 4) == "qb1"
    assert previous_leader(attempts, 5) is None
    assert previous_leader(Counter({"qb1": 15, "qb2": 15}), 0) is None
    assert previous_leader(Counter(), 1) is None

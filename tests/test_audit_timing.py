"""Exercise the timing screen with synthetic kickoffs and publication times."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from nfl_prediction_engine.audit_timing import weekly_windows

LAST = datetime(2022, 9, 10, 0, tzinfo=UTC)
FIRST = LAST + timedelta(days=3)
CUTOFF = FIRST - timedelta(hours=24)
SLATES = {
    (2022, 2): [FIRST + timedelta(days=3), FIRST],
    (2022, 1): [LAST, LAST - timedelta(days=1)],
}


@pytest.mark.parametrize(
    ("stamp", "by_cutoff", "before_kickoff"),
    [
        (LAST, False, False),
        (LAST + timedelta(seconds=1), True, True),
        (CUTOFF.astimezone(timezone(timedelta(hours=-4))), True, True),
        (CUTOFF + timedelta(seconds=1), False, True),
        (FIRST, False, False),
    ],
)
def test_uses_whole_slate_and_counts_each_window_once(stamp, by_cutoff, before_kickoff):
    (row,) = weekly_windows(SLATES, {2022: [stamp, stamp]})
    assert row["by_cutoff"] is by_cutoff
    assert bool(row["first_archive_before_opener"]) is before_kickoff


def test_groups_by_nfl_season_and_excludes_week_one():
    january = datetime(2022, 1, 1, tzinfo=UTC)
    slates = {
        **SLATES,
        (2021, 1): [january - timedelta(days=4)],
        (2021, 2): [january + timedelta(days=2)],
        (2021, 3): [january + timedelta(days=9)],
        (2023, 1): [FIRST + timedelta(days=365)],
    }
    windows = weekly_windows(slates, {2021: [january, CUTOFF]})
    assert [(r["season"], r["week"], r["by_cutoff"]) for r in windows] == [
        (2021, 2, True),
        (2021, 3, False),
        (2022, 2, False),
    ]


def test_overlapping_slates_leave_no_candidate_window():
    slates = {(2022, 1): [LAST], (2022, 2): [LAST + timedelta(hours=12)]}
    (row,) = weekly_windows(slates, {2022: [LAST]})
    assert not row["by_cutoff"]


def test_naive_kickoffs_and_assets_are_rejected():
    naive = LAST.replace(tzinfo=None)
    with pytest.raises(ValueError, match="timezone-aware"):
        weekly_windows({(2022, 1): [naive]}, {})
    with pytest.raises(ValueError, match="timezone-aware"):
        weekly_windows(SLATES, {2022: [CUTOFF, naive]})


def test_missing_slate_is_not_silently_skipped():
    with pytest.raises(ValueError, match="prior slate"):
        weekly_windows({(2022, 2): [FIRST]}, {})
    with pytest.raises(ValueError, match="No scheduled kickoffs"):
        weekly_windows({(2022, 1): []}, {})

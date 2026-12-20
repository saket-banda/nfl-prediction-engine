"""Screen play-by-play archive timestamps against proposed weekly deadlines."""

from datetime import UTC, datetime, timedelta


def _utc(stamp: datetime) -> datetime:
    if stamp.utcoffset() is None:
        raise ValueError("Kickoffs and archive timestamps must be timezone-aware.")
    return stamp.astimezone(UTC)


def weekly_windows(
    kickoffs: dict[tuple[int, int], list[datetime]],
    asset_times: dict[int, list[datetime]],
) -> list[dict]:
    """Screen dated archives for each regular-season week after Week 1.

    Supply all scheduled regular-season kickoffs keyed by (season, week).
    Skip week 1. A candidate falls after the previous slate's last scheduled
    kickoff and at or before 24 hours ahead of this slate's first kickoff.
    This optimistic screen cannot prove provenance, game completion, or that
    a file contains all required plays.
    """
    assets = {season: [_utc(t) for t in times] for season, times in asset_times.items()}
    slates = {}
    for key, times in kickoffs.items():
        if not times:
            raise ValueError(f"No scheduled kickoffs for {key}.")
        stamps = [_utc(t) for t in times]
        slates[key] = min(stamps), max(stamps)

    rows = []
    for season, week in sorted(slates):
        if week == 1:
            continue
        if (season, week - 1) not in slates:
            raise ValueError(f"Missing prior slate for season {season}, week {week}.")
        previous = slates[season, week - 1][1]
        opener = slates[season, week][0]
        cutoff = opener - timedelta(hours=24)
        first = min((t for t in assets.get(season, []) if previous < t < opener), default=None)
        rows.append(
            {
                "season": season,
                "week": week,
                "previous_last_kickoff": previous.isoformat(),
                "cutoff": cutoff.isoformat(),
                "opener": opener.isoformat(),
                "first_archive_before_opener": first.isoformat() if first else None,
                "by_cutoff": first is not None and first <= cutoff,
            }
        )
    return rows

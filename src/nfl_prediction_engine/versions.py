"""Offline selection of complete, versioned event feeds for one NFL season."""

import re
from collections.abc import Iterable, Set
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal

from .audit_inputs import YEARS


def _utc(stamp: datetime) -> datetime:
    if not isinstance(stamp, datetime) or stamp.utcoffset() is None:
        raise ValueError("A timezone-aware timestamp is required.")
    return stamp.astimezone(UTC)


@dataclass(frozen=True, kw_only=True)
class Snapshot:
    """Metadata for immutable bytes. Upstream checks must verify the digest and evidence.

    Use completed games only. Future fixtures belong in a separate schedule feed.
    Archive evidence must establish public availability of this exact version.
    """

    feed: str
    season: int
    version_ref: str
    sha256: str
    evidence: Literal["capture", "archive", "revised_only"]
    published_at: datetime | None
    captured_at: datetime
    last_event_at: datetime
    game_ids: frozenset[str]

    def __post_init__(self) -> None:
        if not self.feed.strip() or not self.version_ref.strip():
            raise ValueError("Missing feed or immutable evidence reference.")
        if not re.fullmatch("[0-9a-f]{64}", self.sha256):
            raise ValueError("Missing or invalid SHA-256 digest.")
        if self.evidence not in {"capture", "archive", "revised_only"}:
            raise ValueError("Unknown evidence type.")
        if self.evidence == "archive" and self.published_at is None:
            raise ValueError("Historical evidence requires a documented publication time.")
        object.__setattr__(self, "game_ids", frozenset(self.game_ids))
        object.__setattr__(self, "captured_at", _utc(self.captured_at))
        object.__setattr__(self, "last_event_at", _utc(self.last_event_at))
        if self.published_at is not None:
            object.__setattr__(self, "published_at", _utc(self.published_at))
        publication_bound = self.published_at or self.captured_at
        if not self.last_event_at <= publication_bound <= self.captured_at:
            raise ValueError("Invalid event, publication or capture order.")

    @property
    def available_at(self) -> datetime:
        # Only a documented archive may establish availability before local capture.
        if self.evidence == "archive" and self.published_at is not None:
            return self.published_at
        return self.captured_at


def select_snapshot(
    snapshots: Iterable[Snapshot],
    *,
    feed: str,
    season: int,
    cutoff: datetime,
    mode: Literal["live", "replay"],
    required_games: Set[str],
) -> Snapshot:
    """Choose one snapshot by the deadline. Fail closed on missing history or ties."""
    deadline = _utc(cutoff)
    if mode not in {"live", "replay"} or season not in YEARS or not required_games:
        raise ValueError("Use a supported mode, development season and required game IDs.")
    eligible: dict[str, Snapshot] = {}
    for row in snapshots:
        if (row.feed, row.season) != (feed, season) or row.evidence == "revised_only":
            continue
        if mode == "live" and row.evidence != "capture":
            continue
        if row.available_at > deadline or row.last_event_at >= deadline:
            continue
        previous = eligible.get(row.version_ref)
        if previous is not None:
            if replace(row, captured_at=previous.captured_at) != previous:
                raise ValueError("Conflicting retry for an immutable source version.")
            # Downloading the same version again cannot make it the freshest update.
            if previous.captured_at <= row.captured_at:
                continue
        eligible[row.version_ref] = row
    if not eligible:
        raise ValueError("No eligible snapshot by the cutoff.")
    latest = max(row.available_at for row in eligible.values())
    winners = [row for row in eligible.values() if row.available_at == latest]
    if len(winners) != 1:
        raise ValueError("Ambiguous latest source version.")
    selected = winners[0]
    if not required_games <= selected.game_ids:
        raise ValueError("Latest snapshot is missing required games.")
    return selected

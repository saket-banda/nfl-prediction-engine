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
class PublishedFinal:
    """An upstream-verified final game and terminal marker in one public revision."""

    game_id: str
    raw_sha256: str
    revision: str
    event_id: str
    pushed_at: datetime
    raw_final: bool
    end_markers: int

    def __post_init__(self) -> None:
        if (
            not self.game_id.strip()
            or not re.fullmatch("[0-9a-f]{64}", self.raw_sha256)
            or not re.fullmatch("[0-9a-f]{40}", self.revision)
            or not re.fullmatch("[0-9]+", self.event_id)
            or self.raw_final is not True
            or type(self.end_markers) is not int
            or self.end_markers != 1
        ):
            raise ValueError("Missing final state, terminal marker or public evidence.")
        object.__setattr__(self, "pushed_at", _utc(self.pushed_at))

    def confirms_before(self, kickoff: datetime, cutoff: datetime) -> bool:
        return _utc(kickoff) < self.pushed_at < _utc(cutoff)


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
    last_event_at: datetime | None
    game_ids: frozenset[str]
    finals: tuple[PublishedFinal, ...] = ()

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
        if self.published_at is not None:
            object.__setattr__(self, "published_at", _utc(self.published_at))
        proofs = tuple(sorted(self.finals, key=lambda p: p.game_id))
        object.__setattr__(self, "finals", proofs)
        if self.last_event_at is None:
            if (
                self.evidence != "archive"
                or self.feed != "plays"
                or not proofs
                or len(proofs) != len(self.game_ids)
                or {p.game_id for p in proofs} != self.game_ids
                or any(
                    p.revision != self.version_ref
                    or p.event_id != proofs[0].event_id
                    or p.pushed_at != self.published_at
                    for p in proofs
                )
            ):
                raise ValueError(
                    "A replay bound requires every final game in the same public revision."
                )
        else:
            if proofs:
                raise ValueError("Keep exact times separate from completion bounds.")
            object.__setattr__(self, "last_event_at", _utc(self.last_event_at))
        publication_bound = self.published_at or self.captured_at
        if not self.completed_by <= publication_bound <= self.captured_at:
            raise ValueError("Invalid event, publication or capture order.")

    @property
    def completed_by(self) -> datetime:
        """For eligibility only. A publication bound must never supply an exact end time."""
        return (
            self.last_event_at if self.last_event_at is not None else self.finals[0].pushed_at
        )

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
        if row.available_at > deadline or row.completed_by >= deadline:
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

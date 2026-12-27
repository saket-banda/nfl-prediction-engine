"""Lightweight coverage requirements shared by inference and scheduling."""

LOOKBACK = 8


class CoverageError(ValueError):
    """Required feature or join data are missing or invalid."""

"""Describe overlap among unscaled P01 inputs without joining target labels."""

import csv
import sqlite3
from collections import defaultdict
from collections.abc import Sequence
from contextlib import closing
from itertools import combinations
from math import isfinite
from pathlib import Path
from statistics import correlation

from .p01 import (
    OUTER_START,
    RECENT_START,
    CandidateInputs,
    CoverageError,
    FeatureRow,
    checked_feature_week,
    verified_a06,
)
from .retrospective import readonly
from .timing import paired_report

HIGH_CORRELATION = 0.90


def column_overlap(rows: Sequence[FeatureRow]):
    """Return distinct counts and signed Pearson correlations for one cohort."""
    if len(rows) < 2:
        raise CoverageError("Need at least two complete rows for redundancy checks.")
    names = sorted(rows[0].values)
    columns = {name: [] for name in names}
    for row in rows:
        if row.values.keys() != columns.keys():
            raise CoverageError(f"Candidate columns disagree for {row.key}.")
        for name in names:
            value = row.values[name]
            if not isfinite(value):
                raise CoverageError(f"Non-finite value for {row.key}: {name}.")
            columns[name].append(value)

    distinct = {name: len(set(values)) for name, values in columns.items()}
    pairs = {
        (a, b): correlation(columns[a], columns[b])
        if distinct[a] > 1 and distinct[b] > 1
        else None
        for a, b in combinations(names, 2)
    }
    return distinct, pairs


def cohorts(inputs: sqlite3.Connection, results: sqlite3.Connection, version: str):
    weeks = paired_report(inputs, results, version)
    candidate = CandidateInputs(inputs, results, version)
    by_policy = defaultdict(list)
    for week in weeks:
        if week["season"] < OUTER_START:
            continue
        rows, errors = checked_feature_week(candidate, week)
        if errors:
            raise CoverageError(f"Incomplete candidate coverage: {errors[0]}")
        by_policy[week["policy"]].extend((week["season"], row) for row in rows.values())

    for policy, entries in sorted(by_policy.items()):
        keys = [row.key for _, row in entries]
        if len(set(keys)) != len(keys):
            raise CoverageError("Feature key repeated across weeks.")
        latest = max(season for season, _ in entries)
        yield policy, f"{OUTER_START}-{latest}", [row for _, row in entries]
        yield (
            policy,
            f"{RECENT_START}-{latest}",
            [row for season, row in entries if season >= RECENT_START],
        )
        by_season = defaultdict(list)
        for season, row in entries:
            by_season[season].append(row)
        for season, rows in sorted(by_season.items()):
            yield policy, str(season), rows


def main() -> None:
    folder = verified_a06()
    with (
        closing(readonly(folder / "inputs.sqlite3")) as inputs,
        closing(readonly(folder / "results.sqlite3")) as results,
    ):
        summaries = [
            (policy, window, len(rows), *column_overlap(rows))
            for policy, window, rows in cohorts(inputs, results, folder.name)
        ]

    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    with (
        (output / "p01_candidate_correlations.csv").open("w", newline="") as pair_file,
        (output / "p01_candidate_distinct.csv").open("w", newline="") as column_file,
    ):
        pairs_csv, columns_csv = csv.writer(pair_file), csv.writer(column_file)
        fields = ["study", "snapshot", "policy", "window", "games"]
        pairs_csv.writerow([*fields, "feature_a", "feature_b", "pearson_r"])
        columns_csv.writerow([*fields, "feature", "distinct_values"])
        for policy, window, count, distinct, pairs in summaries:
            key = ("retrospective", folder.name, policy, window, count)
            pairs_csv.writerows((*key, a, b, r) for (a, b), r in pairs.items())
            columns_csv.writerows((*key, name, n) for name, n in distinct.items())
            defined = {pair: r for pair, r in pairs.items() if r is not None}
            if defined:
                strongest = max(defined, key=lambda pair: abs(defined[pair]))
                print(
                    policy,
                    window,
                    f"games={count}",
                    f"constant={sum(n == 1 for n in distinct.values())}",
                    f"|r|>={HIGH_CORRELATION:g}={sum(abs(r) >= HIGH_CORRELATION for r in defined.values())}",
                    *strongest,
                    f"r={defined[strongest]:.3f}",
                )


if __name__ == "__main__":
    main()

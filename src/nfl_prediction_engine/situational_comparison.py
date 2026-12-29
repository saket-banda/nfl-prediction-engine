"""Run the registered situational efficiency comparison on pinned local A06."""

from collections import Counter
from dataclasses import replace
from datetime import datetime
from functools import partial
from hashlib import sha256
from pathlib import Path

import numpy as np

from .baseline import write_record
from .p01 import SUBGROUP_MIN, CoverageError, checked_feature_week
from .p01_selection import Groups
from .retrospective import fingerprint
from .schedule_comparison import Comparison, run
from .schedule_evaluation import FeaturePanel
from .team_form_comparison import run_cli
from .xgboost_controls import design, read_json

OUTPUT = Path("artifacts/situational_efficiency")
SCHEDULE_REFERENCE = Path("artifacts/strength_of_schedule/schedule-a06-01")
PROTOCOL = "80a812fb3ecbdad067c959785b9100e963e72ef7"
PANEL = FeaturePanel(
    {
        "early_passing": "B",
        "early_rushing": "B",
        "first_passing": "early_passing",
        "first_rushing": "early_rushing",
        "matchup_passing": "early_passing",
        "matchup_rushing": "early_rushing",
    },
    "situational efficiency",
    "primary_upper_bonferroni",
)


def prepare_features(candidate, timing, folder: Path, policy: str):
    reference = SCHEDULE_REFERENCE / policy / "focal_histories"
    if read_json(SCHEDULE_REFERENCE / "status.json")["status"] != "finished":
        raise CoverageError("Require verified schedule focal-history records.")
    features, counts = {}, Counter()
    for week in timing:
        if week["policy"] != policy or week["season"] <= 2010:
            continue
        year, number = week["season"], week["week"]
        name = f"{year}-W{number:02}.json"
        histories = {}
        rows, failures = checked_feature_week(candidate, week, histories=histories)
        if failures:
            raise CoverageError(
                f"Missing situational features for {policy} {name}: {failures[:3]}"
            )
        cutoff = week["cutoff_utc"]
        deadline = datetime.fromisoformat(cutoff)
        if read_json(reference / name) != {
            "games": histories,
            "cutoff_utc": cutoff,
            "policy": policy,
        } or any(
            datetime.fromisoformat(key.cutoff_utc) != deadline or key in features
            for key in rows
        ):
            raise CoverageError(
                f"Pinned situational history or cutoff differs for {policy} {name}."
            )
        fallbacks = {
            key.game_id: list(row.fallbacks) for key, row in rows.items() if row.fallbacks
        }
        counts["rows"] += len(rows)
        counts.update(value for flags in fallbacks.values() for value in flags)
        write_record(
            folder / "feature_histories" / name,
            {
                "policy": policy,
                "cutoff_utc": cutoff,
                "reference": fingerprint(reference / name),
                "focal_histories": histories,
                "fallbacks": fallbacks,
            },
        )
        features.update(rows)
    write_record(folder / "coverage.json", {"rows_and_fallback_counts": dict(counts)})
    return features


def matchup_design(fold, early, record, family):
    targets, training, _ = fold
    columns = record["columns"]
    pairs = [
        (f"{side}_{family}_offense_early_delta", f"{other}_{family}_defense_early_delta")
        for side, other in (("home", "away"), ("away", "home"))
    ]

    def augment(matrix, rows):
        products, zero_counts = [], {}
        for left, right in pairs:
            permitted = np.fromiter(
                (left not in row.fallbacks and right not in row.fallbacks for row in rows),
                dtype=bool,
                count=len(rows),
            )
            permitted &= bool(record["scaling"][left][1] and record["scaling"][right][1])
            name = f"{left}_x_{right}"
            products.append(
                np.where(
                    permitted,
                    matrix[:, columns.index(left)] * matrix[:, columns.index(right)],
                    0.0,
                )
            )
            zero_counts[name] = int((~permitted).sum())
        return np.column_stack((matrix, *products)), zero_counts

    train, train_zeros = augment(early.training, training)
    test, test_zeros = augment(early.targets, targets)
    return replace(early, training=train, targets=test), record | {
        "columns": columns + list(train_zeros),
        "training_values_sha256": sha256(train.tobytes()).hexdigest(),
        "target_values_sha256": sha256(test.tobytes()).hexdigest(),
        "masked_training_products": train_zeros,
        "masked_target_products": test_zeros,
    }


def situational_designs(fold):
    matrices = {}
    for family, name in (("pass", "passing"), ("run", "rushing")):
        early, record = design(fold, Groups(family=family))
        matrices[f"early_{name}"] = early, record
        matrices[f"first_{name}"] = design(fold, Groups(family=family, first_down=True))
        matrices[f"matchup_{name}"] = matchup_design(fold, early, record, family)
    return matrices


SITUATIONAL = Comparison(
    PROTOCOL,
    "SituationalEfficiency",
    PANEL,
    prepare_features,
    situational_designs,
    {"min_subgroup_plays": SUBGROUP_MIN, "new_tuning_trials": 0},
)

if __name__ == "__main__":
    run_cli(partial(run, comparison=SITUATIONAL), OUTPUT, __doc__)

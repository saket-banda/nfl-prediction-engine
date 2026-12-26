"""Compare recency-weighted team form with the frozen Model B A06 forecasts."""

from pathlib import Path

from .baseline import POLICY, write_record
from .p01 import (
    A06,
    LOOKBACK,
    OUTER_START,
    CandidateInputs,
    CoverageError,
    checked_feature_week,
)
from .p01_logistic import fit_logistic
from .p01_scoring import Calendar
from .p01_selection import P01Study
from .team_form_comparison import history_digest, run_cli, run_team_form
from .timing import paired_report

APPROVAL = "2910c74d48c2ff622933a062253917b9d08a041c"
OUTPUT = Path("artifacts/recency")
HALF_LIVES = (2, 4)
ARM = "Recency"


def game_weights(half_life: int) -> tuple[float, ...]:
    if half_life not in HALF_LIVES:
        raise ValueError("Half-life outside the approved recency grid.")
    return tuple(2 ** (-rank / half_life) for rank in range(LOOKBACK))


def prepare_studies(inputs, results, folder: Path) -> tuple[dict[int, P01Study], Calendar]:
    timing = paired_report(inputs, results, A06)
    candidate = CandidateInputs(inputs, results, A06)
    weights = {h: game_weights(h) for h in HALF_LIVES}
    features = {h: {} for h in HALF_LIVES}
    calendar: Calendar = {}
    for week in timing:
        year, number = week["season"], week["week"]
        if week["policy"] != POLICY or year <= 2010:
            continue
        original = {}
        baseline, errors = checked_feature_week(candidate, week, histories=original)
        if errors:
            raise CoverageError(f"Unweighted B coverage failed: {errors[:5]}")
        baseline_digest = history_digest(original)
        digests = {}
        for half_life, values in weights.items():
            actual = {}
            rows, errors = checked_feature_week(
                candidate, week, weights=values, histories=actual
            )
            if errors or rows.keys() != baseline.keys():
                raise CoverageError(
                    f"Recency coverage differs for {year} W{number}: {errors[:5]}"
                )
            digest = history_digest(actual)
            if digest != baseline_digest:
                raise CoverageError(f"Ordered team histories differ for {year} W{number}.")
            features[half_life].update(rows)
            digests[str(half_life)] = digest
        write_record(
            folder / "feature_histories" / f"{year}-W{number:02}.json",
            {"B": baseline_digest, "recency": digests, "cutoff_utc": week["cutoff_utc"]},
        )
        if year >= OUTER_START - 3:
            calendar[year, number] = {key.game_id: key.cutoff_utc for key in baseline}

    studies = {
        h: P01Study(candidate, rows, POLICY, fit_logistic) for h, rows in features.items()
    }
    return studies, calendar


def run_recency(run_id: str, revision: str, folder: Path) -> None:
    run_team_form(
        run_id,
        revision,
        folder,
        arm=ARM,
        approval=APPROVAL,
        prepare=prepare_studies,
        setting_name="half_life",
        setting_params={"half_lives": ",".join(map(str, HALF_LIVES))},
        prefer_larger=True,
    )


def main() -> None:
    run_cli(run_recency, OUTPUT, __doc__)


if __name__ == "__main__":
    main()

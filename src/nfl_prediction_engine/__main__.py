"""Check a local draft and display the proposed forecast boundary."""

import argparse
from pathlib import Path

from .config import load_draft


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path("config/project.toml"))
    args = parser.parse_args()
    try:
        settings = load_draft(args.config)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    forecast, evaluation = settings["forecast"], settings["evaluation"]
    last = evaluation["last_season"]
    reserved = range(last - evaluation["holdout_seasons"] + 1, last + 1)
    print(
        f"Valid draft for {forecast['target']}, "
        f"{forecast['hours_before_week_opener']}h before the weekly opener (UTC).\n"
        f"Option B separates retrospective development ({evaluation['first_season']}–"
        f"{reserved.start - 1}) from forecast validation.\n"
        f"Proposed evaluation uses {evaluation['split']} splits and "
        f"{evaluation['primary_metric']}.\nProvisionally reserved seasons: "
        f"{', '.join(map(str, reserved))}.\n"
        "Configuration validation only. Training requires methodology and pipeline approval."
    )


if __name__ == "__main__":
    main()

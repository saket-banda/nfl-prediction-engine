"""Print a macOS LaunchAgent for the local preliminary forecast publisher."""

import plistlib
import shutil
import sys
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    label = "com.nfl-prediction.preliminary"
    psql = shutil.which("psql")
    python = root / ".venv/bin/python"
    if psql is None or not python.is_file():
        raise SystemExit("Require psql and the project virtual environment.")
    logs = root / "artifacts/prospective/preliminary"
    if not logs.is_dir():
        raise SystemExit("Install at least one reviewed preliminary plan first.")
    plistlib.dump(
        {
            "Label": label,
            "ProgramArguments": [
                str(python),
                "-m",
                "nfl_prediction_engine.preliminary",
                "--publish",
            ],
            "WorkingDirectory": str(root),
            "EnvironmentVariables": {
                "PATH": f"{Path(psql).parent}:/usr/bin:/bin",
                "PYTHONUNBUFFERED": "1",
            },
            "StartInterval": 1800,
            "RunAtLoad": True,
            "StandardOutPath": str(logs / "refresh.log"),
            "StandardErrorPath": str(logs / "refresh.log"),
        },
        sys.stdout.buffer,
    )


if __name__ == "__main__":
    main()

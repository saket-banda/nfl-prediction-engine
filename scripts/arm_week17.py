"""Install and verify local launchd jobs for the approved one-time Week 17 run."""

import os
import plistlib
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOB_DIR = ROOT / "artifacts/prospective/week-17"
SERVICE = ROOT / ".supabase/week17/pg_service.conf"
JOBS = {
    "verify": ("2026-12-30T18:00:00+00:00", "2026-12-30T23:20:00+00:00"),
    "capture": ("2026-12-31T01:06:00+00:00", "2026-12-31T01:11:00+00:00"),
    "settle": (
        "2027-01-05T14:00:00+00:00",
        "2027-01-06T14:00:00+00:00",
        "2027-01-07T14:00:00+00:00",
        "2027-01-09T14:00:00+00:00",
    ),
}


def main():
    publisher = shutil.which("psql")
    if not publisher or not SERVICE.is_file() or not (JOB_DIR / "shadow.json").is_file():
        raise RuntimeError(
            "Arm only after preparing both model artifacts and the database writer."
        )
    env = {"PGSERVICEFILE": str(SERVICE), "PATH": f"{Path(publisher).parent}:/usr/bin:/bin"}
    subprocess.run(
        [
            publisher,
            "-X",
            "-w",
            "-v",
            "ON_ERROR_STOP=1",
            "service=nfl-week17",
            "-Atc",
            "select count(*) from nfl_market.market_coverage",
        ],
        env=os.environ | env,
        check=True,
    )
    domain = f"gui/{os.getuid()}"
    directory = Path.home() / "Library/LaunchAgents"
    directory.mkdir(parents=True, exist_ok=True)
    for action, timings in JOBS.items():
        label = f"com.nfl-prediction.week17.{action}"
        stamp = [datetime.fromisoformat(t) for t in timings]
        local = [t.astimezone() for t in stamp if t > datetime.now(UTC)]
        if not local:
            raise RuntimeError(f"Launch dates for {action} have already passed.")
        path = directory / f"{label}.plist"
        plist = {
            "Label": label,
            "ProgramArguments": [
                str(ROOT / ".venv/bin/python"),
                "-m",
                "nfl_prediction_engine.live_slate",
                action,
            ],
            "WorkingDirectory": str(ROOT),
            "EnvironmentVariables": env,
            "StartCalendarInterval": [
                {"Month": t.month, "Day": t.day, "Hour": t.hour, "Minute": t.minute}
                for t in local
            ],
            "StandardOutPath": str(JOB_DIR / f"launchd-{action}.log"),
            "StandardErrorPath": str(JOB_DIR / f"launchd-{action}.log"),
        }
        content = plistlib.dumps(plist)
        if path.exists() and path.read_bytes() != content:
            raise RuntimeError(f"Job {label} is already configured differently.")
        path.write_bytes(content)
        check = subprocess.run(
            ["launchctl", "print", f"{domain}/{label}"], capture_output=True, text=True
        )
        if check.returncode != 0:
            subprocess.run(["launchctl", "bootstrap", domain, str(path)], check=True)
        subprocess.run(
            ["launchctl", "print", f"{domain}/{label}"], check=True, stdout=subprocess.DEVNULL
        )
        print(f"Armed {label}: {', '.join(t.isoformat() for t in stamp)}")


if __name__ == "__main__":
    main()

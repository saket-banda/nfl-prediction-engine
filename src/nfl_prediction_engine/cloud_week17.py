"""Run the locked Week 17 pilot on a hosted runner and preserve its private receipts."""

import argparse
import base64
import gzip
import json
import os
import re
import subprocess
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from time import sleep

from . import live_slate
from .live_models import B_CLOUD_SHA256, B_FOLDER
from .p01 import CoverageError

SHADOW_DIGEST = "bbbfb6080a74a77534c104398982f81f9882b2e5d478a842aa81f6285179162c"
CUTOFF = live_slate.CUTOFF
ROOT = live_slate.ROOT
PSQL = ["psql", "-X", "-w", "-qAt", "-v", "ON_ERROR_STOP=1", "service=nfl-week17"]


def initialize():
    """Restore only three locked inputs and a scoped database service."""
    bundle = gzip.decompress(
        base64.b64decode(os.environ.pop("WEEK17_INPUTS"), validate=True)
    ).split(b"\0")
    files = {
        "baseline": (B_FOLDER / "primary-model.json", B_CLOUD_SHA256),
        "shadow": (ROOT / "shadow.json", SHADOW_DIGEST),
        "preflight": (
            live_slate.PREFLIGHT,
            live_slate.PREFLIGHT.stem.removeprefix("preflight-"),
        ),
    }
    if len(bundle) != len(files):
        raise CoverageError("Unexpected cloud input manifest.")
    for (key, (target, digest)), data in zip(files.items(), bundle, strict=True):
        if sha256(data).hexdigest() != digest:
            raise CoverageError(f"Cloud {key} input differs from the pinned bytes.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    config = Path(os.environ["RUNNER_TEMP"]) / "nfl-week17-db"
    config.mkdir(mode=0o700, exist_ok=True)
    host = "aws-1-us-west-2.pooler.supabase.com"
    user = "nfl_week17_cloud.qioakgdccmkkvbpwrndv"
    password = os.environ.pop("WEEK17_DB_PASSWORD")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,80}", password):
        raise CoverageError("Invalid scoped publisher configuration.")
    ca = config / "prod-ca-2021.crt"
    ca.write_bytes(base64.b64decode(os.environ.pop("WEEK17_DB_CA"), validate=True))
    passfile = config / "pgpass"
    passfile.touch(mode=0o600, exist_ok=False)
    passfile.write_text(f"{host}:5432:postgres:{user}:{password}\n")
    service = config / "pg_service.conf"
    service.write_text(
        f"[nfl-week17]\nhost={host}\nport=5432\ndbname=postgres\nuser={user}\n"
        f"sslmode=verify-full\nsslrootcert={ca}\nconnect_timeout=10\npassfile={passfile}\n"
    )
    os.environ.update(PGSERVICEFILE=str(service), NFL_WEEK17_CLOUD="1")


def db(sql):
    result = subprocess.run(PSQL, input=sql, text=True, capture_output=True, timeout=180)
    if result.returncode:
        # Public Actions logs must not echo SQL or source payloads from PostgreSQL errors.
        raise CoverageError("The private Week 17 database operation failed.")
    return result.stdout.strip()


def archive_sql(phase, artifact_name):
    """Atomically preserve the sealed batch and its exact receipts, without GitHub artifacts."""
    artifact = ROOT / f"{artifact_name}.json"
    record = json.loads(artifact.read_bytes())
    paths = {"batch.json": artifact}
    for receipt in record["receipts"]:
        name = receipt["file"]
        if Path(name).name != name:
            raise CoverageError("Unexpected source receipt path.")
        path = ROOT / "sources" / name
        if sha256(path.read_bytes()).hexdigest() != receipt["sha256"]:
            raise CoverageError("Archived source bytes differ from their receipt.")
        paths[f"sources/{name}"] = path
    subdir = "quotes" if phase == "capture" else "settlement-source"
    for path in (ROOT / subdir).glob("*.json"):
        paths[f"{subdir}/{path.name}"] = path
    rows = []
    for filename, path in sorted(paths.items()):
        if not re.fullmatch(r"[a-zA-Z0-9._/-]+", filename):
            raise CoverageError("Unexpected archive filename.")
        payload = path.read_bytes()
        rows.append(f"{phase}\t{filename}\t{sha256(payload).hexdigest()}\t{payload.hex()}")
    return (
        "begin;\n"
        "create temporary table week17_upload (phase text, file text, digest text, data text);\n"
        "copy week17_upload from stdin;\n" + "\n".join(rows) + "\n\\.\n"
        "insert into nfl_market.week17_cloud_archive (phase,file,digest,payload) "
        "select phase,file,digest,decode(data,'hex') from week17_upload "
        "on conflict (phase,file) do nothing;\n"
        "do $$ begin if exists (select 1 from week17_upload u "
        "left join nfl_market.week17_cloud_archive a using (phase,file) "
        "where a.digest is distinct from u.digest) then "
        "raise exception 'Conflicting paper pilot archive'; end if; end $$;\ncommit;\n"
    )


def restore(phase, destination):
    if phase not in {"capture", "settlement"}:
        raise ValueError("Unknown archive phase.")
    stored = db(
        "select digest || ':' || encode(payload,'hex') from nfl_market.week17_cloud_archive "
        f"where phase='{phase}' and file='batch.json';"
    )
    if not stored:
        return False
    digest, encoded = stored.split(":", 1)
    payload = bytes.fromhex(encoded)
    if sha256(payload).hexdigest() != digest:
        raise CoverageError("Stored sealed batch fingerprint is invalid.")
    destination.write_bytes(payload)
    return True


def publish(name):
    artifact = json.loads((ROOT / f"{name}.json").read_bytes())
    db(live_slate._sql(artifact["tables"]))
    counts = {key: len(rows) for key, rows in artifact["tables"].items() if rows}
    print(f"Published {name}: {counts}")


def run(action):
    now = datetime.now(UTC)
    if action != "rehearse" and not (
        datetime(2026, 12, 30, tzinfo=UTC) <= now < datetime(2027, 1, 11, tzinfo=UTC)
    ):
        raise CoverageError("The one-time Week 17 cloud pilot window is closed.")
    initialize()
    if db("select current_user;") != "nfl_week17_cloud":
        raise CoverageError("Unexpected cloud publisher identity.")
    if action in ("rehearse", "verify"):
        week = 15 if action == "rehearse" else 16
        _, _, targets, _, _, _ = live_slate.prepare_slate(week)
        # Prove the cloud account can write its private archive without leaving a test row.
        db(
            "begin; insert into nfl_market.week17_cloud_archive (phase,file,digest,payload)"
            " values ('capture','smoke-only',repeat('0',64),decode('','hex')); rollback;"
        )
        print(f"Verified 2026 Weeks 1–{week} and scored {len(targets)} targets.")
    elif action == "capture":
        if not restore("capture", ROOT / "batch.json"):
            start = CUTOFF - timedelta(minutes=19)
            while datetime.now(UTC) < start:
                sleep(min(30, max(0, (start - datetime.now(UTC)).total_seconds())))
            name = live_slate.capture(publish=False)
            db(archive_sql("capture", name))
        publish("batch")
    elif action == "settle":
        if not restore("capture", ROOT / "batch.json"):
            raise CoverageError("No verified cloud capture is available to settle.")
        if not restore("settlement", ROOT / "cloud-settlement.json"):
            name = live_slate.settle(publish=False)
            db(archive_sql("settlement", name))
            (ROOT / f"{name}.json").rename(ROOT / "cloud-settlement.json")
        publish("cloud-settlement")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["rehearse", "verify", "capture", "settle"])
    action = parser.parse_args().action
    try:
        run(action)
    except Exception as error:
        message = str(error) if isinstance(error, CoverageError) else type(error).__name__
        parser.exit(1, f"Week 17 {action} failed: {message}\n")


if __name__ == "__main__":
    main()

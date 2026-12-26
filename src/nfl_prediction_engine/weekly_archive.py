"""Keep recurring run receipts private, append-only and scoped to one slate."""

import json
import re
import subprocess
from hashlib import sha256
from pathlib import Path

from .forecast_contract import CoverageError

ARCHIVE = "nfl_market.weekly_archive"


def db(sql):
    result = subprocess.run(
        ["psql", "-X", "-w", "-qAt", "-v", "ON_ERROR_STOP=1", "service=nfl-weekly"],
        input=sql,
        text=True,
        capture_output=True,
        timeout=240,
    )
    if result.returncode:
        raise CoverageError("The private weekly database operation failed.")
    return result.stdout.strip()


def archive_sql(plan, phase, files):
    """Archive one immutable plan and its exact batch, receipt, and quote bytes."""
    if phase not in {"capture", "settlement"} or "batch.json" not in files:
        raise ValueError("An archive requires a sealed batch and a supported phase.")
    rows = []
    for name, path in sorted(files.items()):
        if not re.fullmatch(r"[A-Za-z0-9._/-]+", name):
            raise ValueError("Invalid weekly archive filename.")
        data = path.read_bytes()
        rows.append(f"{name}\t{sha256(data).hexdigest()}\t{data.hex()}")
    key = f"{plan.season}, {plan.week}, '{phase}'"
    return f"""
begin;
select pg_advisory_xact_lock({plan.season}, {plan.week});
create temporary table upload (file text primary key, digest text, data text);
copy upload from stdin;
{chr(10).join(rows)}
\\.
insert into {ARCHIVE} (season, week, phase, file, digest, payload)
select {key}, file, digest, decode(data,'hex') from upload
on conflict (season, week, phase, file) do nothing;
do $$
begin
  if (select count(*) from {ARCHIVE} where (season, week, phase) = ({key}))
     <> (select count(*) from upload)
     or exists (
        select from upload u left join {ARCHIVE} a
        on (a.season, a.week, a.phase, a.file) = ({key}, u.file)
        where a.digest is distinct from u.digest
     ) then
    raise exception 'Conflicting immutable weekly archive';
  end if;
end $$;
commit;
"""


def read_batch(plan, phase):
    if phase not in {"capture", "settlement"}:
        raise ValueError("Unsupported archive phase.")
    stored = db(f"""
select digest || ':' || encode(payload,'hex')
from {ARCHIVE} where season={plan.season} and week={plan.week}
and phase='{phase}' and file='batch.json';
""")
    if not stored:
        return None
    digest, encoded = stored.split(":", 1)
    payload = bytes.fromhex(encoded)
    if sha256(payload).hexdigest() != digest:
        raise CoverageError("Stored weekly batch fingerprint is invalid.")
    batch = json.loads(payload)
    if batch["plan_sha256"] != plan.digest:
        raise CoverageError("Stored weekly batch belongs to a different reviewed plan.")
    return batch


def source_paths(root, receipts):
    paths = {}
    for receipt in receipts:
        name = receipt["file"]
        if Path(name).name != name:
            raise CoverageError("Unexpected weekly source receipt path.")
        path = root / "sources" / name
        if sha256(path.read_bytes()).hexdigest() != receipt["sha256"]:
            raise CoverageError("Weekly source bytes differ from their receipt.")
        paths[f"sources/{name}"] = path
    return paths

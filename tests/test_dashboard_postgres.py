"""Optional isolated PostgreSQL rehearsal through the real reader and Streamlit app."""

import json
import os
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from dashboard.data import read_dashboard

from nfl_prediction_engine.p01 import CoverageError
from nfl_prediction_engine.weekly_archive import archive_sql, db, read_batch
from nfl_prediction_engine.weekly_plan import load_plan

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def postgres(monkeypatch):
    if not (bin_dir := os.environ.get("NFL_TEST_POSTGRES_BIN")):
        pytest.skip("Set NFL_TEST_POSTGRES_BIN to run the isolated PostgreSQL acceptance test.")
    binaries = Path(bin_dir)
    with TemporaryDirectory(dir="/tmp", prefix="nfl-pg-") as temporary:
        folder = Path(temporary)
        cluster = folder / "db"

        def invoke(binary, *args):
            return subprocess.run(
                [str(binaries / binary), *map(str, args)],
                capture_output=True,
                text=True,
                check=True,
            )

        invoke("initdb", "-D", cluster, "-A", "trust", "-U", "postgres", "--no-locale")
        invoke(
            "pg_ctl",
            "-D",
            cluster,
            "-l",
            folder / "postgres.log",
            "-o",
            f"-k {folder} -c listen_addresses=''",
            "-w",
            "start",
        )
        try:
            monkeypatch.setenv("PATH", str(binaries) + os.pathsep + os.environ["PATH"])
            service = folder / "service.conf"
            service.write_text(
                f"[nfl-dashboard]\nhost={folder}\nuser=nfl_dashboard_reader\ndbname=postgres\n"
                f"[nfl-weekly]\nhost={folder}\nuser=nfl_weekly_publisher\ndbname=postgres\n"
            )
            monkeypatch.setenv("PGSERVICEFILE", str(service))
            monkeypatch.setenv("NFL_DASHBOARD_SERVICE_FILE", str(service))

            def admin(sql):
                return invoke(
                    "psql",
                    "-XqAt",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-h",
                    folder,
                    "-U",
                    "postgres",
                    "-d",
                    "postgres",
                    "-c",
                    sql,
                ).stdout.strip()

            admin("create role anon; create role authenticated; create role service_role;")
            for path in sorted((ROOT / "supabase/migrations").glob("*.sql")):
                invoke(
                    "psql",
                    "-Xq",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-h",
                    folder,
                    "-U",
                    "postgres",
                    "-d",
                    "postgres",
                    "-f",
                    path,
                )
            admin((ROOT / "supabase/drafts/weekly_publication.sql").read_text())
            admin(
                "alter role nfl_dashboard_reader login; alter role nfl_weekly_publisher login;"
            )
            yield admin
        finally:
            invoke("pg_ctl", "-D", cluster, "-m", "immediate", "-w", "stop")


def test_paired_capture_and_settlement_round_trip_to_streamlit(postgres):
    streamlit = pytest.importorskip("streamlit.testing.v1")
    assert read_dashboard() == {"role": "nfl_dashboard_reader", "odds": [], "paper": []}
    postgres("""
        insert into nfl_market.games values ('fixture', 2026, 18, 'CIN', 'BAL',
            '2027-01-09T21:00Z','2027-01-08T21:00Z','synthetic-schedule');
        insert into nfl_market.contracts values ('fixture', 'CIN', 'fixture-event', 'fixture-yes',
            'https://example.test', repeat('1',64), '2027-01-08T20:50Z');
        insert into nfl_market.forecasts values
            ('fixture','2027-01-08T21:00Z','prospective','independent','B-fixture',
             '2027-01-08T20:55Z',0.70),
            ('fixture','2027-01-08T21:00Z','prospective','independent','dynamic-season-reset-fixture',
             '2027-01-08T20:55Z',0.55);
        insert into nfl_market.snapshots (
            game_id,cutoff_at,study,observed_at,retrieved_at,yes_bid,yes_ask,yes_bid_size,
            yes_ask_size,yes_fee,no_fee,fee_reference,evidence_sha256
        ) values ('fixture','2027-01-08T21:00Z','prospective','2027-01-08T20:59:30Z',
            '2027-01-08T20:59:31Z',0.54,0.56,2,2,0.02,0.02,'synthetic-fees',repeat('2',64));
        insert into nfl_market.paper_decisions values
            ('fixture','2027-01-08T21:00Z','prospective','independent','B-fixture',
             'one-contract-v1','2027-01-08T20:59:45Z','yes'),
            ('fixture','2027-01-08T21:00Z','prospective','independent','dynamic-season-reset-fixture',
             'one-contract-v1','2027-01-08T20:59:45Z','skip');
    """)
    app = streamlit.AppTest.from_file(str(ROOT / "dashboard/app.py")).run()
    assert not app.exception and not app.error
    assert app.dataframe[0].value.iloc[0]["Kalshi midpoint"] == 0.55
    assert app.dataframe[2].value.iloc[0]["Status"] == "Pending"
    postgres("""
        insert into nfl_market.results values
            ('fixture','2027-01-10T01:00Z',21,14,'synthetic-result');
        insert into nfl_market.settlements values
            ('fixture','2027-01-10T01:05Z',1,'synthetic-payout');
    """)
    app.run()
    assert not app.exception and not app.error
    assert app.dataframe[2].value.iloc[0]["Net P&L"] == pytest.approx(0.42)
    assert any("1 matched decided games" in caption.value for caption in app.caption)
    assert (
        postgres("""
        select not has_table_privilege('nfl_dashboard_reader','nfl_market.forecasts','select,insert')
        and not has_table_privilege('nfl_dashboard_reader','nfl_market.weekly_archive','select')
        and not has_schema_privilege('anon','nfl_market','usage');
    """)
        == "t"
    )


def test_weekly_archive_retries_are_private_and_immutable(postgres, tmp_path):
    raw = json.dumps(
        {
            "season": 2026,
            "week": 18,
            "cutoff_at": "2027-01-08T21:00:00Z",
            "schedule_sha256": "1" * 64,
            "matches": [
                {
                    "game_id": "2026_18_BAL_CIN",
                    "away_team": "BAL",
                    "home_team": "CIN",
                    "kickoff_at": "2027-01-09T21:00:00Z",
                    "event_ticker": "KXNFLGAME-TEST",
                    "market_ticker": "KXNFLGAME-TEST-CIN",
                    "home_label": "Cincinnati",
                    "rules_primary": "Synthetic home winner",
                    "rules_secondary": "",
                }
            ],
        }
    ).encode()
    plan = load_plan(raw, sha256(raw).hexdigest())
    plan_file = tmp_path / "plan.json"
    plan_file.write_bytes(raw)
    batch = tmp_path / "batch.json"
    record = {"plan_sha256": plan.digest, "tables": {}, "receipts": []}
    batch.write_text(json.dumps(record))
    paths = {"batch.json": batch, "plan.json": plan_file}
    for _ in range(2):
        db(archive_sql(plan, "capture", paths))
    assert read_batch(plan, "capture") == record
    assert postgres("select count(*) from nfl_market.weekly_archive;") == "2"
    batch.write_text("{}")
    with pytest.raises(CoverageError):
        db(archive_sql(plan, "capture", paths))
    assert read_batch(plan, "capture") == record
    with pytest.raises(CoverageError):
        db("update nfl_market.weekly_archive set digest = repeat('0',64);")

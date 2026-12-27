"""Optional isolated PostgreSQL rehearsal through the real reader and Streamlit app."""

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from dashboard.data import read_dashboard

from nfl_prediction_engine.p01 import CoverageError
from nfl_prediction_engine.preliminary import database, publication_sql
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
                f"[nfl-preliminary]\nhost={folder}\nuser=nfl_preliminary_publisher\ndbname=postgres\n"
            )
            monkeypatch.setenv("PGSERVICEFILE", str(service))
            monkeypatch.setenv("NFL_DASHBOARD_SERVICE_FILE", str(service))
            monkeypatch.setenv("NFL_PRELIMINARY_SERVICE_FILE", str(service))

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
                "alter role nfl_preliminary_publisher login;"
            )
            yield admin
        finally:
            invoke("pg_ctl", "-D", cluster, "-m", "immediate", "-w", "stop")


def test_paired_capture_and_settlement_round_trip_to_streamlit(postgres):
    streamlit = pytest.importorskip("streamlit.testing.v1")
    assert read_dashboard() == {
        "role": "nfl_dashboard_reader",
        "odds": [],
        "paper": [],
        "preliminary": [],
    }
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
    assert "<dt>Kalshi midpoint</dt><dd>55.0%" in app.get("html")[0].proto.body
    assert app.dataframe[0].value.iloc[0]["Status"] == "Pending"
    postgres("""
        insert into nfl_market.results values
            ('fixture','2027-01-10T01:00Z',21,14,'synthetic-result');
        insert into nfl_market.settlements values
            ('fixture','2027-01-10T01:05Z',1,'synthetic-payout');
    """)
    app.run()
    assert not app.exception and not app.error
    assert app.dataframe[0].value.iloc[0]["Net P&L"] == pytest.approx(0.42)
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


def test_preliminary_revisions_are_pregame_and_isolated(postgres):
    now = datetime.now(UTC)
    kickoff = now + timedelta(hours=2)
    game_id = "2026_16_CLE_BAL"
    first = dict(
        game_id=game_id,
        season=2026,
        week=16,
        home_team="BAL",
        away_team="CLE",
        kickoff_at=kickoff.isoformat(),
        generated_at=(now - timedelta(minutes=20)).isoformat(),
        inputs_received_at=(now - timedelta(minutes=22)).isoformat(),
        plays_received_at=(now - timedelta(minutes=23)).isoformat(),
        fixture_received_at=(now - timedelta(minutes=18)).isoformat(),
        history_week=15,
        plan_sha256="1" * 64,
        plays_sha256="2" * 64,
        fixture_sha256="3" * 64,
        model_b_version="B-test",
        challenger_version="dynamic-season-reset-test",
        model_b_probability=0.7,
        challenger_probability=0.55,
        factors={"away_point_margin": -4, "home_point_margin": 3},
        market_ticker="KXNFLGAME-TEST-BAL",
        market_observed_at=(now - timedelta(minutes=19)).isoformat(),
        market_retrieved_at=(now - timedelta(minutes=19) + timedelta(seconds=1)).isoformat(),
        yes_bid="0.51",
        yes_ask="0.55",
        market_evidence_sha256="4" * 64,
    )
    batch = {"forecasts": [first], "finals": []}
    assert database(publication_sql(batch, "5" * 64)).split() == ["1", "0"]
    assert database(publication_sql(batch, "5" * 64)).split() == ["0", "0"]
    with pytest.raises(subprocess.CalledProcessError, match="returned non-zero"):
        database(publication_sql(batch, "b" * 64))
    revised = first | {
        "generated_at": (now - timedelta(minutes=19, seconds=30)).isoformat(),
        "model_b_probability": 0.72,
        "challenger_probability": 0.54,
    }
    late = first | {
        "game_id": "2026_16_BUF_MIA",
        "home_team": "MIA",
        "away_team": "BUF",
        "kickoff_at": (now - timedelta(minutes=17)).isoformat(),
    }
    early_result = dict(
        game_id=game_id,
        received_at=now.isoformat(),
        home_score=7,
        away_score=0,
        fixture_sha256="6" * 64,
    )
    batch = {"forecasts": [revised, late], "finals": [early_result]}
    assert database(publication_sql(batch, "7" * 64)).split() == ["1", "0"]
    payload = read_dashboard()
    assert payload["odds"] == payload["paper"] == []
    [row] = payload["preliminary"]
    assert row["game_id"] == game_id
    assert row["model_b_change"] == pytest.approx(0.02)
    assert row["challenger_change"] == pytest.approx(-0.01)
    assert row["market_probability"] == 0.53
    assert row["home_score"] is None
    assert (
        postgres(
            "select not has_table_privilege('nfl_preliminary_publisher','nfl_market.forecasts','insert') "
            "and not has_table_privilege('nfl_preliminary_publisher','nfl_market.preliminary_forecasts','update') "
            "and not has_table_privilege('nfl_dashboard_reader','nfl_market.preliminary_forecasts','select');"
        )
        == "t"
    )

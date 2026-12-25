import json
from hashlib import sha256

import pytest

from nfl_prediction_engine import cloud_week17
from nfl_prediction_engine.p01 import CoverageError


def test_archive_binds_source_bytes_to_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(cloud_week17, "ROOT", tmp_path)
    sources = tmp_path / "sources"
    sources.mkdir()
    raw = b"original source"
    (sources / "source.json").write_bytes(raw)
    artifact = tmp_path / "batch.json"
    artifact.write_text(
        json.dumps({"receipts": [{"file": "source.json", "sha256": sha256(raw).hexdigest()}]})
    )
    sql = cloud_week17.archive_sql("capture", "batch")
    assert raw.hex() in sql
    assert "on conflict (phase,file) do nothing" in sql
    (sources / "source.json").write_bytes(b"changed")
    with pytest.raises(CoverageError, match="differ from their receipt"):
        cloud_week17.archive_sql("capture", "batch")


def test_restore_refuses_a_mismatched_fingerprint(tmp_path, monkeypatch):
    monkeypatch.setattr(cloud_week17, "db", lambda _sql: f"{'0' * 64}:61")
    dest = tmp_path / "batch.json"
    with pytest.raises(CoverageError, match="fingerprint"):
        cloud_week17.restore("capture", dest)
    assert not dest.exists()

import csv
import json
from pathlib import Path
import pytest
from nasdaq_ai.quality import DataQualityError
from nasdaq_ai.snapshots import create_snapshot, sha256
from nasdaq_ai.cli import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/fixtures/qqq_synthetic.csv"


def test_manifest_and_replay(tmp_path):
    first = create_snapshot(FIXTURE, tmp_path)
    m = json.loads((first / "manifest.json").read_text())
    assert m["record_count"] == 10
    assert m["data_kind"] == "synthetic"
    assert m["point_in_time_verified"] is False
    assert m["quality_status"] == "PASSED_F0_SCHEMA_ONLY"
    assert m["raw_sha256"] == sha256(first / "provider_raw.csv")
    assert m["clean_sha256"] == sha256(first / "qqq_daily.csv")
    assert first == create_snapshot(FIXTURE, tmp_path)
    assert len(list(tmp_path.iterdir())) == 1


def test_reject_tampered_snapshot(tmp_path):
    first = create_snapshot(FIXTURE, tmp_path)
    (first / "qqq_daily.csv").write_text("modified", encoding="utf-8")
    with pytest.raises(DataQualityError, match="immutable clean"):
        create_snapshot(FIXTURE, tmp_path)


def test_provenance_cannot_change_on_replay(tmp_path):
    create_snapshot(FIXTURE, tmp_path)
    with pytest.raises(DataQualityError, match="provenance mismatch"):
        create_snapshot(FIXTURE, tmp_path, data_kind="real")


def test_bad_input_cannot_leave_partial_snapshot(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,open,high,low,close,volume\n2026-09-14,5,4,3,2,-5\n")
    with pytest.raises(DataQualityError):
        create_snapshot(bad, tmp_path / "snapshots")
    assert not (tmp_path / "snapshots").exists()


def test_cli_happy_path(tmp_path, capsys):
    status = main(["--input", str(FIXTURE), "--snapshots-dir", str(tmp_path)])
    assert status == 0
    assert '"record_count": 10' in capsys.readouterr().out


def test_cli_fail_closed(tmp_path, capsys):
    bad = tmp_path / "missing.csv"
    assert main(["--input", str(bad), "--snapshots-dir", str(tmp_path)]) == 2
    assert "ERROR" in capsys.readouterr().err

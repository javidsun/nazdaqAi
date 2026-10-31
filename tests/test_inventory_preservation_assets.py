"""Synthetic-only contract tests for private historical SUN asset inventory."""
from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import audit_preservation
import inventory_preservation_assets as tool


def make_rift(tmp_path, monkeypatch, *, exclude=(), empty=()):
    files = {
        name: b"fixture-" + name.encode("utf-8")
        for name in (*tool.DERIVED, *tool.ANNUAL)
        if name not in exclude
    }
    for name in empty:
        files[name] = b""
    path = tmp_path / "RIFT_synthetic.zip"
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    monkeypatch.setitem(
        audit_preservation.SPECS, "RIFT",
        {"filename": path.name, "sha256": digest,
         "size": path.stat().st_size, "members": []},
    )
    ck = hashlib.sha256(files[tool.CHECKPOINT]).hexdigest() if tool.CHECKPOINT in files else None
    return path, ck


def test_full_verified_inventory_without_extraction(tmp_path, monkeypatch):
    original, checkpoint_sha = make_rift(tmp_path, monkeypatch)
    before = set(tmp_path.iterdir())
    result = tool.inventory(original, expected_checkpoint=checkpoint_sha)
    assert result["status"] == "STAGE40_ARCHIVE_INVENTORY_PASS"
    assert result["sun_checkpoint"]["sha256_match"] is True
    assert result["sun_checkpoint"]["extracted"] is False
    assert len(result["annual_sip_archives"]) == 5
    assert len(result["derived_outputs"]) == 5
    assert not result["market_data_uploaded"]
    assert not result["historical_retraining_executed"]
    assert set(tmp_path.iterdir()) == before


def test_fails_closed_on_missing_historical_output(tmp_path, monkeypatch):
    original, checkpoint_sha = make_rift(
        tmp_path, monkeypatch, exclude=(tool.DERIVED[0],)
    )
    with pytest.raises(ValueError, match="Missing Stage40 assets"):
        tool.inventory(original, expected_checkpoint=checkpoint_sha)


def test_rejects_empty_annual_archive(tmp_path, monkeypatch):
    original, checkpoint_sha = make_rift(
        tmp_path, monkeypatch, empty=(tool.ANNUAL[0],)
    )
    with pytest.raises(ValueError, match="Empty Stage40 assets"):
        tool.inventory(original, expected_checkpoint=checkpoint_sha)


def test_rejects_checkpoint_mismatch(tmp_path, monkeypatch):
    original, _ = make_rift(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="SUN checkpoint SHA256 mismatch"):
        tool.inventory(original, expected_checkpoint="0" * 64)


def test_rejects_unverified_master_sha(tmp_path, monkeypatch):
    original, checkpoint_sha = make_rift(tmp_path, monkeypatch)
    monkeypatch.setitem(
        audit_preservation.SPECS["RIFT"], "sha256", "f" * 64
    )
    with pytest.raises(ValueError, match="Master SHA256 mismatch"):
        tool.inventory(original, expected_checkpoint=checkpoint_sha)

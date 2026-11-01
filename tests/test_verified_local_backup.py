"""Synthetic-only tests for the offline backup tool; never copies real SIP data."""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import audit_preservation
import create_verified_local_backup as tool


def fixture(tmp_path, monkeypatch):
    original = tmp_path / "source"
    original.mkdir()
    destination = tmp_path / "encrypted_destination"
    destination.mkdir()
    sources = {}
    for label in ("NASDAQ", "RIFT"):
        filename = label + "_synthetic.zip"
        path = original / filename
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("evidence/synthetic.txt", label.encode())
        sources[label] = path
        spec = {
            "filename": filename,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size": path.stat().st_size,
            "members": ["evidence/synthetic.txt"],
        }
        monkeypatch.setitem(audit_preservation.SPECS, label, spec)
    return sources, destination


def test_dry_run_has_no_side_effects(tmp_path, monkeypatch):
    original, destination = fixture(tmp_path, monkeypatch)
    report = tool.backup(original, destination, execute=False,
                         authorized=False, encrypted_confirmed=False)
    assert report["status"] == "PREFLIGHT_PASS_NOT_COPIED"
    assert report["original_archive_sha256_verified"] is True
    assert list(destination.iterdir()) == []


def test_authorized_local_backup_verifies_copies(tmp_path, monkeypatch):
    originals, destination = fixture(tmp_path, monkeypatch)
    report = tool.backup(originals, destination, execute=True,
                         authorized=True, encrypted_confirmed=True, full_crc=True)
    assert report["status"] == "TWO_LOCAL_BACKUP_COPIES_SHA256_VERIFIED"
    assert report["off_platform_copy_confirmed"] is False
    assert report["encryption_independently_verified"] is False
    assert len(report["files"]) == 2
    for label, path in originals.items():
        assert (destination / path.name).read_bytes() == path.read_bytes()
    receipt = json.loads((destination / "PRESERVATION_BACKUP_RECEIPT.json").read_text())
    assert receipt["original_archive_sha256_verified"] is True


def test_missing_explicit_attestation_blocks_copy(tmp_path, monkeypatch):
    original, dest = fixture(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="Execution requires"):
        tool.backup(original, dest, execute=True,
                    authorized=True, encrypted_confirmed=False)
    assert list(dest.iterdir()) == []


def test_mutated_input_archive_rejected(tmp_path, monkeypatch):
    original, dest = fixture(tmp_path, monkeypatch)
    original["NASDAQ"].write_bytes(b"unsafe")
    with pytest.raises(ValueError, match="verification failed"):
        tool.backup(original, dest, execute=True,
                    authorized=True, encrypted_confirmed=True)
    assert list(dest.iterdir()) == []


def test_refuses_preexisting_backup(tmp_path, monkeypatch):
    original, dest = fixture(tmp_path, monkeypatch)
    (dest / original["NASDAQ"].name).write_bytes(b"pre-existing")
    with pytest.raises(ValueError, match="Refusing to overwrite"):
        tool.backup(original, dest, execute=True,
                    authorized=True, encrypted_confirmed=True)


def test_rejects_target_inside_git_checkout(tmp_path):
    repo = tmp_path / "repo"
    dest = repo / "data"
    dest.mkdir(parents=True)
    source = tmp_path / "master.zip"
    source.write_bytes(b"test")
    with pytest.raises(ValueError, match="outside the Git checkout"):
        tool.validate_destination(dest, {"NASDAQ": source}, repo)

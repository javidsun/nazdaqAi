"""Synthetic safety checks for macOS external-disk preservation tool; no real data copied."""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import audit_preservation
import backup_verified_external as tool


def setup(tmp_path, monkeypatch):
    originals = {}
    for label in ("NASDAQ", "RIFT"):
        original = tmp_path / f"{label}_download (1).zip"
        with zipfile.ZipFile(original, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("test/source.txt", f"canonical original {label}".encode("utf-8"))
        digest = hashlib.sha256(original.read_bytes()).hexdigest()
        monkeypatch.setitem(audit_preservation.SPECS, label, {
            "filename": f"{label}_canonical.zip",
            "sha256": digest,
            "size": original.stat().st_size,
            "members": ["test/source.txt"],
        })
        originals[label] = original
    external = tmp_path / "simulated_external_volume"
    external.mkdir()
    monkeypatch.setattr(tool, "verify_external", lambda path, sources: external)
    return originals, external


def test_read_only_discovery_does_not_copy(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(tool, "external_volumes", lambda: [{"volume": "Simulated"}])
    result = tool.preserve(originals, None, execute=False)
    assert result["status"] == "PREFLIGHT_PASS_NOT_COPIED"
    assert result["external_volumes"][0]["volume"] == "Simulated"
    assert list(external.iterdir()) == []


def test_destination_preflight_does_not_create_folder(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    result = tool.preserve(originals, external, execute=False)
    assert result["status"] == "PREFLIGHT_PASS_NOT_COPIED"
    assert result["external_volume_verified_by_diskutil"] is True
    assert list(external.iterdir()) == []


def test_explicit_authorized_copy_and_crc_round_trip(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    result = tool.preserve(originals, external, execute=True, authorized=True, encrypted_confirmed=True)
    assert result["status"] == "EXTERNAL_VOLUME_COPIES_SHA256_AND_CRC_VERIFIED"
    assert result["volume_encryption_independently_verified"] is False
    destination = external / tool.BACKUP_FOLDER
    for label in originals:
        output = destination / f"{label}_canonical.zip"
        assert output.read_bytes() == originals[label].read_bytes()
        assert tool.sha256(output) == audit_preservation.SPECS[label]["sha256"]
    assert (destination / "PRESERVATION_BACKUP_RECEIPT.json").is_file()


def test_without_authorization_refuses_copy(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="Explicit authorized-copy"):
        tool.preserve(originals, external, execute=True, authorized=False, encrypted_confirmed=True)
    assert not (external / tool.BACKUP_FOLDER).exists()


def test_does_not_overwrite_verified_backup_folder(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    destination = external / tool.BACKUP_FOLDER
    destination.mkdir()
    sentinel = destination / "sentinel.txt"
    sentinel.write_text("do not overwrite")
    with pytest.raises(FileExistsError, match="Backup folder already exists"):
        tool.preserve(originals, external, execute=True, authorized=True, encrypted_confirmed=True)
    assert sentinel.read_text() == "do not overwrite"


def test_fails_if_original_master_sha_wrong(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    monkeypatch.setitem(audit_preservation.SPECS["RIFT"], "sha256", "0" * 64)
    with pytest.raises(ValueError, match="Master SHA256 mismatch"):
        tool.preserve(originals, external, execute=True, authorized=True, encrypted_confirmed=True)
    assert list(external.iterdir()) == []


def test_real_external_checker_rejects_internal_volume(tmp_path, monkeypatch):
    originals, external = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(tool.sys, "platform", "darwin")
    monkeypatch.setattr(tool, "disk_info", lambda path: {
        "Internal": True, "MountPoint": str(external),
    })
    # Restore the actual checker, avoiding the synthetic fixture's stub.
    original_checker = tool.verify_external
    monkeypatch.undo()
    monkeypatch.setattr(tool.sys, "platform", "darwin")
    monkeypatch.setattr(tool, "disk_info", lambda path: {"Internal": True, "MountPoint": str(external)})
    with pytest.raises(ValueError, match="EXTERNAL"):
        original_checker(external, originals)

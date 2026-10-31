"""Preservation audit contracts using synthetic ZIP fixtures only."""
import hashlib
import importlib.util
import shutil
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "audit_preservation.py"
spec = importlib.util.spec_from_file_location("archive_audit", SCRIPT)
audit_tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_tool)

def fixture(tmp_path, monkeypatch):
    specs = {}
    originals = {}
    for label in ("NASDAQ", "RIFT"):
        folder = tmp_path / label / "original"
        folder.mkdir(parents=True)
        filename = "synthetic_" + label + ".zip"
        archive = folder / filename
        names = [f"project/{label}/source.txt", f"project/{label}/config.txt"]
        with zipfile.ZipFile(archive, "w") as z:
            for name in names:
                z.writestr(name, f"synthetic-{label}-{name}")
        specs[label] = {
            "filename": filename, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "size": archive.stat().st_size, "members": names,
        }
        originals[label] = archive
    monkeypatch.setattr(audit_tool, "SPECS", specs)
    return originals

def test_verifies_both_synthetic_archives_without_calling_them_backups(tmp_path, monkeypatch):
    originals = fixture(tmp_path, monkeypatch)
    report = audit_tool.audit(originals, {"NASDAQ": None, "RIFT": None}, crc=True)
    assert report["all_primary_archives_verified"]
    assert report["status"] == "PRIMARY_VERIFIED"
    assert report["independent_backup_verified"] is False
    assert all(item["primary"]["full_crc"] == "PASS" for item in report["artifacts"])

def test_detects_modified_archive_bytes(tmp_path, monkeypatch):
    originals = fixture(tmp_path, monkeypatch)
    original = originals["NASDAQ"]
    original.write_bytes(original.read_bytes() + b"tampered")
    result = audit_tool.audit(originals, {}, crc=False)
    assert result["status"] == "BLOCKED"
    assert result["artifacts"][0]["primary"]["reason"] == "SIZE_MISMATCH"

def test_compares_second_copy_and_does_not_infer_independence(tmp_path, monkeypatch):
    originals = fixture(tmp_path, monkeypatch)
    backups = {}
    for label, source in originals.items():
        target = tmp_path / label / "second-copy" / source.name
        target.parent.mkdir(parents=True)
        shutil.copy2(source, target)
        backups[label] = target
    report = audit_tool.audit(originals, backups, crc=False)
    assert report["all_backup_copies_byte_verified"]
    assert report["independent_backup_verified"] is False
    assert all(x["independent_backup"]["independent_failure_domain_confirmed"] is False
               for x in report["artifacts"])

def test_detects_same_backup_path(tmp_path, monkeypatch):
    originals = fixture(tmp_path, monkeypatch)
    result = audit_tool.audit(originals, originals)
    assert not result["all_backup_copies_byte_verified"]
    assert all(x["independent_backup"]["reason"] == "SAME_PATH"
               for x in result["artifacts"])

def test_missing_critical_member_blocked(tmp_path, monkeypatch):
    originals = fixture(tmp_path, monkeypatch)
    audit_tool.SPECS["RIFT"]["members"].append("must-exist.txt")
    report = audit_tool.audit(originals, {})
    assert not report["all_primary_archives_verified"]
    assert report["artifacts"][1]["primary"]["reason"] == "MISSING_CRITICAL_MEMBERS"


def test_verified_browser_renamed_archive_is_accepted(tmp_path, monkeypatch):
    originals = fixture(tmp_path, monkeypatch)
    original = originals["NASDAQ"]
    renamed = original.with_name(original.stem + " (1).zip")
    original.rename(renamed)
    originals["NASDAQ"] = renamed
    report = audit_tool.audit(originals, {}, crc=False)
    assert report["all_primary_archives_verified"] is True
    assert report["artifacts"][0]["primary"]["download_name_variant"] is True
    assert report["artifacts"][0]["primary"]["sha256_verified"] is True

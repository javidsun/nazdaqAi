"""Offline contract tests for verified config restoration; no real Master required."""
import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "restore_verified_configs.py"
spec = importlib.util.spec_from_file_location("verified_restore", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def prepare(tmp_path, monkeypatch, payloads):
    repo = tmp_path / "repo"
    (repo / "manifests").mkdir(parents=True)
    (repo / "manifests" / "MASTER_RELEASES.json").write_text("{}")
    path = tmp_path / mod.MASTER_NAME
    with zipfile.ZipFile(path, "w") as archive:
        for name, value in payloads.items():
            archive.writestr(mod.PREFIX + name, value)
    monkeypatch.setattr(mod, "FILES", tuple(payloads))
    monkeypatch.setattr(mod, "MASTER_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    return repo, path

def test_restore_exact_bytes_and_receipt(tmp_path, monkeypatch):
    payloads = {
        "configs/feature_catalog.yml": b"metadata:\n  feature_count: 7\n",
        "pyproject.toml": b"[build-system]\nrequires=[]\n",
    }
    repo, source = prepare(tmp_path, monkeypatch, payloads)
    mod.recover(source, repo)
    for relative, content in payloads.items():
        assert (repo / "legacy" / relative).read_bytes() == content
    receipt = json.loads((repo / "docs/qa/CONFIG_RESTORATION_RECEIPT.json").read_text())
    assert receipt["status"] == "RESTORED_FROM_VERIFIED_MASTER_NOT_COMMITTED"
    assert len(receipt["restored"]) == 2

def test_reject_invalid_original_master_sha(tmp_path, monkeypatch):
    repo, source = prepare(tmp_path, monkeypatch, {"configs/feature_catalog.yml": b"ok\n"})
    monkeypatch.setattr(mod, "MASTER_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="Master SHA256 mismatch"):
        mod.recover(source, repo)
    assert not (repo / "legacy").exists()

def test_reject_embedded_private_key(tmp_path, monkeypatch):
    repo, source = prepare(tmp_path, monkeypatch, {
        "configs/feature_catalog.yml": b"-----BEGIN " + b"PRIVATE KEY-----\nFAKE\n"
    })
    with pytest.raises(ValueError, match="Possible embedded credential"):
        mod.recover(source, repo)
    assert not (repo / "legacy").exists()

def test_never_overwrite_existing_config(tmp_path, monkeypatch):
    repo, source = prepare(tmp_path, monkeypatch, {"configs/feature_catalog.yml": b"original\n"})
    target = repo / "legacy/configs/feature_catalog.yml"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"modified\n")
    with pytest.raises(ValueError, match="different bytes"):
        mod.recover(source, repo)
    assert target.read_bytes() == b"modified\n"

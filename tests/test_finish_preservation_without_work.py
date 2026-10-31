"""Only synthetic ZIP fixtures; no market bytes or network needed."""
import hashlib
import importlib.util
import json
import sys
import zipfile
from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import audit_preservation
import restore_verified_configs
import finish_preservation_without_work as tool


def make_zip(path, members):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_discovery_accepts_renamed_archive_only_when_byte_identical(tmp_path, monkeypatch):
    filename = tool.SPECS["NASDAQ"]["filename"]
    renamed = tmp_path / (Path(filename).stem + " (1).zip")
    digest = make_zip(renamed, {"evidence/a.txt": b"synthetic original"})
    monkeypatch.setitem(tool.SPECS, "NASDAQ", {
        "filename": filename, "sha256": digest, "size": renamed.stat().st_size,
        "members": ["evidence/a.txt"]})
    assert tool.discover("NASDAQ", [tmp_path]) == renamed
    monkeypatch.setitem(tool.SPECS["NASDAQ"], "sha256", "0" * 64)
    assert tool.discover("NASDAQ", [tmp_path]) is None


def test_one_shot_restores_exact_13_configs_and_receipts(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "manifests").mkdir(parents=True)
    (repo / "manifests/MASTER_RELEASES.json").write_text("{}")
    original = tmp_path / "NAS_CONFIG_FIX (1).zip"
    payloads = {
        restore_verified_configs.PREFIX + rel:
            (f"fixture config for {rel}\n").encode()
        for rel in restore_verified_configs.FILES
    }
    digest = make_zip(original, payloads)
    monkeypatch.setattr(restore_verified_configs, "MASTER_SHA256", digest)
    monkeypatch.setitem(tool.SPECS, "NASDAQ", {
        "filename": "NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip",
        "sha256": digest, "size": original.stat().st_size,
        "members": list(payloads)})
    result = tool.finish(repo, original, None, push=False)
    assert result["source_config_restored"] is True
    assert result["remote_push_completed"] is False
    assert result["masters"]["RIFT"]["status"] == "NOT_FOUND_NOT_VERIFIED"
    for full_path, raw in payloads.items():
        rel = full_path[len(restore_verified_configs.PREFIX):]
        assert (repo / "legacy" / rel).read_bytes() == raw
    receipt = json.loads((repo / "docs/qa/CONFIG_RESTORATION_RECEIPT.json").read_text())
    assert len(receipt["restored"]) == 13
    report = json.loads((repo / "docs/qa/MASTER_PRESERVATION_VERIFICATION.json").read_text())
    assert report["scope"] == "PRESERVATION_ONLY_NO_MARKET_TRAINING"


def test_invalid_sha_does_not_restore_any_configs(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "manifests").mkdir(parents=True)
    (repo / "manifests/MASTER_RELEASES.json").write_text("{}")
    original = tmp_path / "original.zip"
    make_zip(original, {"x": b"wrong data"})
    with pytest.raises(ValueError, match="Wrong canonical Master byte count"):
        tool.finish(repo, original, None)
    assert not (repo / "legacy").exists()


def test_missing_masters_rejected(tmp_path):
    repo = tmp_path / "repo"
    (repo / "manifests").mkdir(parents=True)
    (repo / "manifests/MASTER_RELEASES.json").write_text("{}")
    with pytest.raises(FileNotFoundError, match="No canonical Master"):
        tool.finish(repo, None, None)

def test_push_refuses_malicious_lookalike_remote(tmp_path, monkeypatch):
    def fake_git(args, *, cwd):
        if args[:2] == ["branch", "--show-current"]:
            return tool.BRANCH
        if args[:2] == ["status", "--porcelain"]:
            return ""
        if args[:3] == ["remote", "get-url", "origin"]:
            return "https://example.org/fake/javidsun/nazdaqAi.git"
        raise AssertionError(args)
    monkeypatch.setattr(tool, "git", fake_git)
    with pytest.raises(ValueError, match="expected GitHub host"):
        tool.assert_safe_git_branch(tmp_path)


def test_push_accepts_only_exact_authenticated_github_origin(tmp_path, monkeypatch):
    def fake_git(args, *, cwd):
        if args[:2] == ["branch", "--show-current"]:
            return tool.BRANCH
        if args[:2] == ["status", "--porcelain"]:
            return ""
        if args[:3] == ["remote", "get-url", "origin"]:
            return "git@github.com:javidsun/nazdaqAi.git"
        raise AssertionError(args)
    monkeypatch.setattr(tool, "git", fake_git)
    tool.assert_safe_git_branch(tmp_path)

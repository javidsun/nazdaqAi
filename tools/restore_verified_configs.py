#!/usr/bin/env python3
"""Restore byte-identical NASDAQ source configuration from its verified Master.

Offline only; does not upload data. Requires Python >= 3.10. Run from the
NASDQ Git worktree with the original canonical Master available locally.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
import zipfile
from pathlib import Path

MASTER_NAME = "NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip"
MASTER_SHA256 = "fc14e40d4e473c113a20a19531cc8f9df6d6e88599885f893a643f04b92d08a7"
PREFIX = "NASDAQ_AI_MASTER_v1.8.0/project/"
FILES = (
    "configs/f0.json",
    "configs/f3_baselines.yml",
    "configs/f4_challengers.yml",
    "configs/f5_backtest.yml",
    "configs/f7r_regime.yml",
    "configs/feature_catalog.yml",
    "configs/g3_1_protocol.yml",
    "configs/g3_2_protocol.yml",
    "configs/g3_4_shadow_protocol.yml",
    "configs/g3_protocol.yml",
    "configs/reward_protocol_four_models_v1.yml",
    "configs/reward_protocol_v1.yml",
    "pyproject.toml",
)
MAX_CONFIG_BYTES = 2_000_000
SECRET_PATTERN = re.compile(
    rb"-----BEGIN [^-\r\n]*PRIVATE KEY-----"
    rb"|gh[pousr]_[A-Za-z0-9_]{20,}"
    rb"|github_pat_[A-Za-z0-9_]{30,}"
    rb"|AKIA[0-9A-Z]{16}"
    rb"|(?i:api[_-]?key|client[_-]?secret|access[_-]?token|password)"
    rb"\s*[:=]\s*['\"]?[A-Za-z0-9_+./=-]{24,}"
)

def hash_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()

def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def recover(master: Path, repo: Path) -> None:
    master = master.resolve()
    repo = repo.resolve()
    if master.suffix.lower() != ".zip":
        raise ValueError("Master archive must be a ZIP file")
    # Renamed Downloads such as "(1).zip" are accepted ONLY if the entire
    # original canonical ZIP passes the immutable SHA-256 check below.
    if not (repo / "manifests" / "MASTER_RELEASES.json").is_file():
        raise ValueError(f"Not the NASDAQ research Git worktree: {repo}")
    actual = hash_file(master)
    if actual != MASTER_SHA256:
        raise ValueError(f"Master SHA256 mismatch: {actual}")
    planned = []
    with zipfile.ZipFile(master, "r") as archive:
        for relative in FILES:
            name = PREFIX + relative
            info = archive.getinfo(name)
            if info.is_dir() or stat.S_IFMT(info.external_attr >> 16) == stat.S_IFLNK:
                raise ValueError(f"Invalid configuration member type: {name}")
            if info.file_size > MAX_CONFIG_BYTES:
                raise ValueError(f"Configuration unexpectedly large: {name}")
            payload = archive.read(info)
            payload.decode("utf-8")
            if SECRET_PATTERN.search(payload):
                raise ValueError(f"Possible embedded credential; manual review required: {name}")
            target = repo / "legacy" / relative
            if target.is_symlink() or any(p.is_symlink() for p in target.parents if p != repo.parent):
                raise ValueError(f"Unsafe destination symlink: {target}")
            if target.exists() and target.read_bytes() != payload:
                raise ValueError(f"Target exists with different bytes; refusing overwrite: {target}")
            planned.append((name, relative, payload, target))
    # Only write after validating all inputs. Git commits/reviews remain separate.
    for _name, _relative, payload, target in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(payload)
        if hash_file(target) != hash_bytes(payload):
            raise RuntimeError(f"Post-write digest mismatch: {target}")
    receipt = {
        "status": "RESTORED_FROM_VERIFIED_MASTER_NOT_COMMITTED",
        "master_name": MASTER_NAME,
        "master_sha256": actual,
        "restored": [
            {"original_member": original, "destination": f"legacy/{relative}",
             "bytes": len(payload), "sha256": hash_bytes(payload)}
            for original, relative, payload, _target in planned
        ],
    }
    out = repo / "docs" / "qa" / "CONFIG_RESTORATION_RECEIPT.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"RESTORED_AND_VERIFIED: {len(planned)} files; receipt: {out}")
    print("No network access, market data extraction, or Git push performed.")

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--master", required=True, type=Path)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    options = parser.parse_args()
    recover(options.master, options.repo)

if __name__ == "__main__":
    main()

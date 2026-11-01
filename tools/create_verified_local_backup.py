#!/usr/bin/env python3
"""Verify canonical Master archives and create checked copies to an *already*
encrypted/authorized offline volume. Never creates/encrypts a volume, uploads
files, touches Git, mutates input ZIPs or overwrites existing backup files.

EXPLICIT OPT-IN: --execute --authorized-copy --encrypted-destination-confirmed.
The last two are operator attestations, NOT independently verifiable facts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from audit_preservation import SPECS, inspect


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_destination(destination: Path, sources: dict[str, Path], repo: Path) -> None:
    if not destination.is_dir() or destination.is_symlink():
        raise ValueError("Backup destination must be an existing, non-symlink directory")
    dest = destination.resolve()
    if dest == repo or repo in dest.parents:
        raise ValueError("Backup destination must be outside the Git checkout")
    receipt = dest / "PRESERVATION_BACKUP_RECEIPT.json"
    if receipt.exists() or receipt.is_symlink():
        raise ValueError("Refusing existing backup receipt before any copying")
    for path in sources.values():
        source = path.resolve()
        if source == dest or dest in source.parents:
            raise ValueError("Destination contains original Master; backup must be separate")
        if dest == source.parent:
            raise ValueError("Destination equals the original Master folder")
        target = dest / path.name
        if target.exists() or target.is_symlink():
            raise ValueError(f"Refusing to overwrite backup target: {target.name}")
        if (dest / (path.name + ".partial")).exists():
            raise ValueError(f"Partial output already exists: {path.name}")


def verified_copy(source: Path, destination: Path, expected_sha256: str) -> dict:
    target = destination / source.name
    partial = destination / (source.name + ".partial")
    if target.exists() or target.is_symlink() or partial.exists() or partial.is_symlink():
        raise FileExistsError(f"Backup target already exists: {source.name}")
    try:
        with source.open("rb") as inp, partial.open("xb") as out:
            shutil.copyfileobj(inp, out, length=2 * 1024 * 1024)
            out.flush()
            os.fsync(out.fileno())
        observed = sha256_file(partial)
        if observed != expected_sha256:
            raise RuntimeError(f"Backup SHA256 mismatch: {source.name}")
        partial.rename(target)
        return {
            "filename": target.name,
            "size_bytes": target.stat().st_size,
            "sha256": observed,
            "status": "COPY_SHA256_PASS",
        }
    finally:
        if partial.exists():
            partial.unlink()


def backup(primary: dict[str, Path], destination: Path, *,
           execute: bool, authorized: bool, encrypted_confirmed: bool,
           full_crc: bool = False) -> dict:
    repo = Path(__file__).resolve().parents[1]
    if set(primary) != set(SPECS):
        raise ValueError("Exactly NASDAQ and RIFT original Masters are required")
    validate_destination(destination, primary, repo)
    verified = {key: inspect(key, path, crc=full_crc) for key, path in primary.items()}
    bad = {name: item.get("reason") for name, item in verified.items()
           if item["status"] != "PASS"}
    if bad:
        raise ValueError(f"Original archive verification failed: {bad}")
    result = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PREFLIGHT_PASS_NOT_COPIED",
        "original_archive_sha256_verified": True,
        "full_zip_crc_executed": full_crc,
        "off_platform_copy_confirmed": False,
        "encryption_independently_verified": False,
        "licensed_copy_authorization_attested": bool(authorized),
        "storage_encryption_attested_by_operator": bool(encrypted_confirmed),
        "files": [
            {"filename": SPECS[key]["filename"],
             "sha256": SPECS[key]["sha256"],
             "size_bytes": SPECS[key]["size"]}
            for key in sorted(primary)
        ],
    }
    if not execute:
        return result
    if not authorized or not encrypted_confirmed:
        raise ValueError("Execution requires authorized copying and an existing encrypted destination")
    total = sum(path.stat().st_size for path in primary.values())
    if shutil.disk_usage(destination).free < total + 128 * 1024 * 1024:
        raise OSError("Insufficient free disk space for checked archive copies")
    copied = []
    for key in sorted(primary):
        copied.append(verified_copy(primary[key], destination, SPECS[key]["sha256"]))
    result["files"] = copied
    result["status"] = "TWO_LOCAL_BACKUP_COPIES_SHA256_VERIFIED"
    # Local byte integrity is proven; device independence and storage encryption
    # must be independently checked by the operator.
    result["off_platform_copy_confirmed"] = False
    receipt = destination / "PRESERVATION_BACKUP_RECEIPT.json"
    if receipt.exists() or receipt.is_symlink():
        raise FileExistsError("Receipt already exists; refusing overwrite")
    receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nasdaq", type=Path, required=True)
    parser.add_argument("--rift", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True,
                        help="Already-mounted, encrypted, authorized local volume")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--authorized-copy", action="store_true")
    parser.add_argument("--encrypted-destination-confirmed", action="store_true")
    parser.add_argument("--full-crc", action="store_true")
    args = parser.parse_args()
    report = backup(
        {"NASDAQ": args.nasdaq, "RIFT": args.rift},
        args.destination,
        execute=args.execute,
        authorized=args.authorized_copy,
        encrypted_confirmed=args.encrypted_destination_confirmed,
        full_crc=args.full_crc,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    if report["status"] == "PREFLIGHT_PASS_NOT_COPIED":
        print("Dry-run only: no backup made. Use --execute and explicit attestations.")
    else:
        print("Byte-verified local copies made. Verify independent physical storage and encryption separately.")


if __name__ == "__main__":
    main()

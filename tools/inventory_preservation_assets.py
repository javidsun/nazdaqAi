#!/usr/bin/env python3
"""Offline inventory of original RIFT Stage40 research assets: NO extraction, replay or upload.

Reads the user's already verified canonical RIFT Master ZIP, revalidates its
full SHA-256 and safe members, confirms annual market archive presence, checks
expected historical derived outputs, and streams the SUN checkpoint to verify
its historical SHA-256. Uses only the Python standard library.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

from finish_preservation_without_work import candidate_roots, discover, validate

CHECKPOINT = "08_DERIVED/STAGE40/checkpoints/SUN_v0.1_final_2024.npz"
CHECKPOINT_SHA256 = "bcd501e9a6734b2c63ac4b064b8af9222fe9a09071272d18e2b6ee4be30f9750"
DERIVED = (
    "08_DERIVED/STAGE40/PRIMARY_METRICS.csv",
    "08_DERIVED/STAGE40/MODEL_REGISTRY.json",
    "08_DERIVED/STAGE40/RAW_RECEIPTS.csv",
    "08_DERIVED/STAGE40/FEATURE_LABEL_PANEL.csv",
    "08_DERIVED/STAGE40/QQQ_DAILY.csv",
    CHECKPOINT,
)
ANNUAL = tuple(
    f"07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{year}.zip"
    for year in range(2020, 2025)
)


def hash_zip_member(archive: zipfile.ZipFile, name: str) -> str:
    digest = hashlib.sha256()
    with archive.open(name) as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inventory(master: Path, *, expected_checkpoint: str = CHECKPOINT_SHA256) -> dict:
    master = Path(master).expanduser()
    validation = validate("RIFT", master)  # Whole Master SHA-256 and ZIP safety check.
    with zipfile.ZipFile(master) as archive:
        members = {item.filename: item for item in archive.infolist()}
        required = set(DERIVED) | set(ANNUAL)
        missing = sorted(required - members.keys())
        if missing:
            raise ValueError("Missing Stage40 assets: " + ", ".join(missing))
        zero = [name for name in sorted(required) if members[name].file_size <= 0]
        if zero:
            raise ValueError("Empty Stage40 assets: " + ", ".join(zero))
        checksum = hash_zip_member(archive, CHECKPOINT)
        if checksum != expected_checkpoint:
            raise ValueError(f"SUN checkpoint SHA256 mismatch: {checksum}")
        # This is archive/asset PRESENCE validation, not scientific replay or
        # verification of each market row/underlying data vendor permissions.
        return {
            "status": "STAGE40_ARCHIVE_INVENTORY_PASS",
            "scope": "OFFLINE_PRESERVATION_ONLY",
            "master_sha256": validation["sha256"],
            "full_master_sha256_verified": True,
            "zip_members_safety_verified": True,
            "sun_checkpoint": {
                "member": CHECKPOINT,
                "size_bytes": members[CHECKPOINT].file_size,
                "sha256": checksum,
                "sha256_match": True,
                "extracted": False,
            },
            "annual_sip_archives": [
                {"year": year, "member": name, "size_bytes": members[name].file_size}
                for year, name in zip(range(2020, 2025), ANNUAL)
            ],
            "derived_outputs": [
                {"member": name, "size_bytes": members[name].file_size}
                for name in DERIVED if name != CHECKPOINT
            ],
            "market_data_uploaded": False,
            "market_data_extracted": False,
            "checkpoint_uploaded_or_extracted": False,
            "historical_retraining_executed": False,
            "individual_inner_sip_archives_deep_validated": False,
            "independent_backup_confirmed": False,
            "model_promotion_performed": False,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rift", type=Path, help="Original, canonical RIFT Master ZIP")
    parser.add_argument("--search-root", type=Path, action="append", default=[])
    parser.add_argument("--receipt", type=Path, help="OPTIONAL: store a non-sensitive JSON receipt outside Git")
    args = parser.parse_args()
    path = args.rift or discover("RIFT", candidate_roots(args.search_root))
    if path is None:
        parser.error("RIFT original Master not found in standard folders; use --rift /path/to/ZIP")
    result = inventory(path)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.receipt:
        destination = args.receipt.expanduser().resolve()
        repo = Path(__file__).resolve().parents[1]
        if destination == repo or repo in destination.parents:
            parser.error("Local archive inventory receipt must stay outside Git")
        if destination.exists() or destination.is_symlink():
            parser.error("Receipt exists; refusing overwrite")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8") as out:
            out.write(rendered)
    print(rendered)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as exc:
        print(f"STAGE40_ASSET_INVENTORY_FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

#!/usr/bin/env python3
"""Read-only integrity audit of canonical research ZIPs and optional independent copies.

Python standard library only. Never extracts data, commits, uploads, trains, or
executes files inside archives. No network access. Writes a redacted receipt.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import stat
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

SPECS = {
    "NASDAQ": {
        "filename": "NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip",
        "sha256": "fc14e40d4e473c113a20a19531cc8f9df6d6e88599885f893a643f04b92d08a7",
        "size": 251054440,
        "members": [
            "NASDAQ_AI_MASTER_v1.8.0/project/configs/" + name
            for name in (
                "f0.json", "f3_baselines.yml", "f4_challengers.yml",
                "f5_backtest.yml", "f7r_regime.yml", "feature_catalog.yml",
                "g3_1_protocol.yml", "g3_2_protocol.yml",
                "g3_4_shadow_protocol.yml", "g3_protocol.yml",
                "reward_protocol_four_models_v1.yml", "reward_protocol_v1.yml",
            )
        ] + ["NASDAQ_AI_MASTER_v1.8.0/project/pyproject.toml"],
    },
    "RIFT": {
        "filename": "RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip",
        "sha256": "0d380991e864078db73662c8bb4a379f37bf01bdc977e733d75a2e80ee441b10",
        "size": 451566720,
        "members": [
            "02_CODE/STAGE40/sun_model.py",
            "02_CODE/STAGE40/train.py",
            "02_CODE/STAGE40/data_pipeline.py",
            "08_DERIVED/STAGE40/checkpoints/SUN_v0.1_final_2024.npz",
        ] + [
            f"07_DATA/ALPACA_SIP_RAW/ANNUAL_ARCHIVES/RIFT135_Alpaca_SIP_{y}.zip"
            for y in range(2020, 2025)
        ],
    },
}

def sha256_file(filename: Path) -> str:
    h = hashlib.sha256()
    with filename.open("rb") as f:
        for part in iter(lambda: f.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()

def inspect(label: str, filename: Path, *, crc: bool = False) -> dict:
    spec = SPECS[label]
    path = Path(filename)
    result = {"archive": label, "expected_filename": spec["filename"],
              "status": "FAIL", "sha256_verified": False,
              "required_members_verified": False, "full_crc": "NOT_RUN"}
    if not path.is_file():
        result["reason"] = "FILE_NOT_FOUND"
        return result
    # Browser downloads may append (1), (2), etc. The full SHA-256 below,
    # not the user-controlled basename, is the authoritative identity check.
    if path.suffix.lower() != ".zip":
        result["reason"] = "NOT_A_ZIP_FILENAME"
        return result
    result["download_name_variant"] = path.name != spec["filename"]
    result["bytes"] = path.stat().st_size
    if result["bytes"] != spec["size"]:
        result["reason"] = "SIZE_MISMATCH"
        return result
    digest = sha256_file(path)
    result["observed_sha256"] = digest
    if digest != spec["sha256"]:
        result["reason"] = "SHA256_MISMATCH"
        return result
    result["sha256_verified"] = True
    try:
        with zipfile.ZipFile(path) as z:
            info = z.infolist()
            names = {i.filename for i in info}
            if len(names) != len(info):
                result["reason"] = "DUPLICATE_ZIP_MEMBERS"
                return result
            for item in info:
                name = item.filename
                if ("\\" in name or name.startswith("/") or
                    any(part in (".", "..") for part in name.split("/")) or
                    stat.S_IFMT(item.external_attr >> 16) == stat.S_IFLNK):
                    result["reason"] = "UNSAFE_ZIP_MEMBER"
                    return result
            missing = sorted(set(spec["members"]) - names)
            if missing:
                result["reason"] = "MISSING_CRITICAL_MEMBERS"
                result["missing"] = missing
                return result
            result["required_members_verified"] = True
            result["member_count"] = len(info)
            if crc:
                bad = z.testzip()
                if bad is not None:
                    result["full_crc"] = "FAIL"
                    result["reason"] = "CORRUPT_MEMBER"
                    result["first_corrupt_member"] = bad
                    return result
                result["full_crc"] = "PASS"
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        result["reason"] = "ARCHIVE_READ_ERROR"
        result["exception_type"] = type(exc).__name__
        return result
    result["status"] = "PASS"
    result["reason"] = "VERIFIED"
    return result

def audit(primary: dict[str, Path], backups: dict[str, Path | None],
          *, crc: bool = False) -> dict:
    rows = []
    for label in SPECS:
        original = inspect(label, primary[label], crc=crc)
        backup = backups.get(label)
        row = {"label": label, "primary": original,
               "independent_backup": {"status": "NOT_PROVIDED"}}
        if backup is not None:
            src, copy = Path(primary[label]), Path(backup)
            if src.resolve() == copy.resolve():
                row["independent_backup"] = {"status": "FAIL", "reason": "SAME_PATH"}
            else:
                result = inspect(label, copy, crc=crc)
                row["independent_backup"] = result
                if result["status"] == "PASS":
                    result["independent_failure_domain_confirmed"] = False
                    result["independent_backup_encryption_confirmed"] = False
                    result["note"] = (
                        "Byte integrity only: operator must independently confirm "
                        "storage medium, physical independence, encryption and licensing."
                    )
        rows.append(row)
    all_originals_ok = all(x["primary"]["status"] == "PASS" for x in rows)
    all_copies_ok = all(x["independent_backup"]["status"] == "PASS" for x in rows)
    return {
        "schema_version": "1.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PRIMARY_VERIFIED" if all_originals_ok else "BLOCKED",
        "all_primary_archives_verified": all_originals_ok,
        "all_backup_copies_byte_verified": all_copies_ok,
        "independent_backup_verified": False,
        "research_code_or_training_executed": False,
        "restricted_data_uploaded": False,
        "artifacts": rows,
    }

def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nasdaq", type=Path, required=True)
    p.add_argument("--rift", type=Path, required=True)
    p.add_argument("--backup-nasdaq", type=Path)
    p.add_argument("--backup-rift", type=Path)
    p.add_argument("--full-crc", action="store_true", help="Stream and verify CRC of all ZIP members")
    p.add_argument("--receipt", type=Path, help="Local non-sensitive JSON receipt; never stores full file paths")
    args = p.parse_args()
    result = audit(
        {"NASDAQ": args.nasdaq, "RIFT": args.rift},
        {"NASDAQ": args.backup_nasdaq, "RIFT": args.backup_rift},
        crc=args.full_crc,
    )
    rendered = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.receipt:
        if args.receipt.exists():
            p.error("Refusing to overwrite previous receipt")
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(rendered, encoding="utf-8")
    print(rendered)
    if not result["all_primary_archives_verified"]:
        sys.exit(1)
    if (args.backup_nasdaq or args.backup_rift) and not result["all_backup_copies_byte_verified"]:
        sys.exit(2)

if __name__ == "__main__":
    main()

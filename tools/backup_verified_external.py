#!/usr/bin/env python3
"""Read-only by default; preserve both verified Masters to one external macOS volume.

NO Git upload, no model training, no Master extraction. Requires an already
mounted encrypted external disk and explicit operator consent for copying
licensed materials. Its encryption flag is an ATTESTATION, not cryptographic proof.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from audit_preservation import SPECS
from finish_preservation_without_work import candidate_roots, discover, validate

BACKUP_FOLDER = "NASDAQ_AI_MASTER_BACKUP_2026-10-31"


def disk_info(path: Path) -> dict:
    result = subprocess.run(
        ["diskutil", "info", "-plist", str(path)], capture_output=True, check=True
    )
    info = plistlib.loads(result.stdout)
    if not isinstance(info, dict):
        raise ValueError("Unrecognized diskutil information")
    return info


def external_volumes() -> list[dict]:
    volume_root = Path("/Volumes")
    found = []
    if sys.platform != "darwin" or not volume_root.is_dir():
        return found
    for volume in sorted(volume_root.iterdir()):
        if volume.is_symlink() or not volume.is_dir():
            continue
        try:
            info = disk_info(volume)
        except (OSError, ValueError, subprocess.CalledProcessError, plistlib.InvalidFileException):
            continue
        if info.get("Internal") is False and Path(info.get("MountPoint", "")).resolve() == volume.resolve():
            found.append({
                "volume": volume.name,
                "mount_point": str(volume),
                "reported_external": True,
                "diskutil_filesystem": str(info.get("FileSystemPersonality", "UNKNOWN")),
                "encryption_independently_verified": False,
            })
    return found


def verify_external(destination: Path, originals: dict[str, Path]) -> Path:
    if sys.platform != "darwin":
        raise RuntimeError("External-device verification requires macOS diskutil")
    if destination.is_symlink() or not destination.is_dir():
        raise ValueError("Destination must be an existing mounted volume, not a symlink")
    destination = destination.resolve()
    info = disk_info(destination)
    mount = info.get("MountPoint")
    if info.get("Internal") is not False or not mount:
        raise ValueError("diskutil did not confirm an EXTERNAL physical volume")
    if Path(mount).resolve() != destination or destination.parent != Path("/Volumes"):
        raise ValueError("Select an external /Volumes/<name> mount root, not a nested folder")
    destination_device = os.stat(destination).st_dev
    for source in originals.values():
        if os.stat(source).st_dev == destination_device:
            raise ValueError("Source and backup destination are on the same filesystem")
    if shutil.disk_usage(destination).free < sum(path.stat().st_size for path in originals.values()) + 128 * 1024 * 1024:
        raise OSError("Insufficient free storage on external destination")
    return destination


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as inp:
        for block in iter(lambda: inp.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_canonical(label: str, path: Path, *, full_crc: bool) -> dict:
    identity = validate(label, path)
    if full_crc:
        with zipfile.ZipFile(path) as z:
            failure = z.testzip()
            if failure:
                raise ValueError(f"ZIP CRC mismatch for {label}: {failure}")
    return {"label": label, "sha256": identity["sha256"],
            "source_crc": "PASS" if full_crc else "NOT_RUN"}


def copy_verified(source: Path, destination: Path, label: str) -> dict:
    name = SPECS[label]["filename"]  # normalize browser-numbered source names only at DESTINATION
    target = destination / name
    temp = destination / (name + ".partial")
    if target.exists() or target.is_symlink() or temp.exists() or temp.is_symlink():
        raise FileExistsError(f"Refusing to overwrite prior backup: {name}")
    try:
        with source.open("rb") as inp, temp.open("xb") as out:
            shutil.copyfileobj(inp, out, length=2 * 1024 * 1024)
            out.flush()
            os.fsync(out.fileno())
        if sha256(temp) != SPECS[label]["sha256"]:
            raise ValueError(f"Backup SHA-256 mismatch for {label}")
        with zipfile.ZipFile(temp) as archive:
            corrupt = archive.testzip()
        if corrupt is not None:
            raise ValueError(f"Backup CRC mismatch for {label}: {corrupt}")
        temp.rename(target)
        return {"filename": name, "sha256": SPECS[label]["sha256"],
                "size_bytes": target.stat().st_size,
                "copy_verified": True, "copy_crc": "PASS"}
    finally:
        if temp.exists():
            temp.unlink()


def preserve(originals: dict[str, Path], dest: Path | None, *,
             execute: bool = False, authorized: bool = False,
             encrypted_confirmed: bool = False) -> dict:
    if set(originals) != set(SPECS):
        raise ValueError("Exactly both canonical Master ZIPs required")
    preflight = {label: verify_canonical(label, path, full_crc=False)
                 for label, path in originals.items()}
    report = {
        "status": "PREFLIGHT_PASS_NOT_COPIED", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "primary_masters_sha256_verified": True,
        "independent_external_backup_completed": False,
        "licensed_material_copy_authorized_by_operator": bool(authorized),
        "external_volume_encryption_attested_by_operator": bool(encrypted_confirmed),
        "volume_encryption_independently_verified": False,
        "market_data_or_checkpoint_uploaded": False,
        "originals": preflight,
    }
    if dest is None:
        if execute:
            raise ValueError("Provide --destination /Volumes/<encrypted-external-drive>")
        report["external_volumes"] = external_volumes()
        report["next_step"] = "Mount a separately encrypted external drive, then supply --destination; no files copied."
        return report
    mounted = verify_external(dest, originals)
    report["destination"] = mounted.name  # do not reveal the absolute local path
    report["external_volume_verified_by_diskutil"] = True
    folder = mounted / BACKUP_FOLDER
    if folder.exists() or folder.is_symlink():
        raise FileExistsError(f"Backup folder already exists: {BACKUP_FOLDER}; no overwrite")
    if not execute:
        report["next_step"] = "External volume verified; explicit --execute --authorized-copy --encrypted-confirmed required."
        return report
    if not authorized or not encrypted_confirmed:
        raise ValueError("Explicit authorized-copy and encrypted-confirmed flags required")
    folder.mkdir(mode=0o700)
    try:
        copied = [copy_verified(originals[label], folder, label) for label in ("NASDAQ", "RIFT")]
        report["backups"] = copied
        report["status"] = "EXTERNAL_VOLUME_COPIES_SHA256_AND_CRC_VERIFIED"
        report["independent_external_backup_completed"] = True
        (folder / "PRESERVATION_BACKUP_RECEIPT.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    except Exception:
        # Preserve already verified files and partial-failure evidence; never delete originals.
        raise
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nasdaq", type=Path, help="Override discovery with original NASDAQ Master")
    parser.add_argument("--rift", type=Path, help="Override discovery with original RIFT Master")
    parser.add_argument("--search-root", action="append", type=Path, default=[])
    parser.add_argument("--destination", type=Path, help="Mounted ENCRYPTED external volume at /Volumes/<name>")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--authorized-copy", action="store_true")
    parser.add_argument("--encrypted-confirmed", action="store_true")
    args = parser.parse_args()
    roots = candidate_roots(args.search_root)
    sources = {
        "NASDAQ": args.nasdaq or discover("NASDAQ", roots),
        "RIFT": args.rift or discover("RIFT", roots)
    }
    missing = [label for label, path in sources.items() if path is None]
    if missing:
        parser.error("Canonical original Master ZIPs not found: " + ", ".join(missing))
    report = preserve(sources, args.destination, execute=args.execute,
                      authorized=args.authorized_copy,
                      encrypted_confirmed=args.encrypted_confirmed)
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        print(f"BACKUP_GATE_BLOCKED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

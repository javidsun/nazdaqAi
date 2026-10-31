"""Content-addressed offline snapshots with manifest and checksum verification."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone, date
from pathlib import Path
from typing import Literal

from .quality import DailyBar, DataQualityError, validate_csv


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _save_json_atomic(target: Path, value: dict) -> None:
    """Avoid writing partial manifest on process interruption."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                     prefix=".tmp-", delete=False) as fd:
        json.dump(value, fd, ensure_ascii=False, sort_keys=True, indent=2)
        tmp = Path(fd.name)
    try:
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def _write_clean(path: Path, rows: list[DailyBar]) -> None:
    has_adj = rows[0].adjusted_close is not None
    with path.open("w", encoding="utf-8", newline="") as f:
        fields = ["date", "open", "high", "low", "close", "volume"] + (["adjusted_close"] if has_adj else [])
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for r in rows:
            out = dict(date=r.date.isoformat(), open=str(r.open), high=str(r.high),
                       low=str(r.low), close=str(r.close), volume=str(r.volume))
            if has_adj:
                out["adjusted_close"] = str(r.adjusted_close)
            writer.writerow(out)


def create_snapshot(input_csv: Path, snapshots_dir: Path, *, symbol: str = "QQQ",
                    provider: str = "local_csv", data_kind: Literal["synthetic", "real"] = "synthetic",
                    cutoff_session: date | None = None) -> Path:
    if not symbol or not symbol.isalnum():
        raise ValueError("invalid symbol")
    bars = validate_csv(input_csv, cutoff_session=cutoff_session)
    source_sha = sha256(input_csv)
    policy = "adjusted_and_raw" if bars[0].adjusted_close is not None else "raw_close_only"
    snapshot_id = f"{symbol.lower()}-{source_sha[:20]}-{policy}"
    destination = snapshots_dir / snapshot_id
    if destination.exists():
        manifest_path = destination / "manifest.json"
        if not manifest_path.exists():
            raise DataQualityError("existing snapshot is incomplete, manual review required")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("raw_sha256") != source_sha or sha256(destination / "provider_raw.csv") != source_sha:
            raise DataQualityError("immutable raw snapshot changed")
        if manifest.get("clean_sha256") != sha256(destination / "qqq_daily.csv"):
            raise DataQualityError("immutable clean snapshot changed")
        if manifest.get("symbol") != symbol or manifest.get("provider") != provider or manifest.get("data_kind") != data_kind:
            raise DataQualityError("snapshot replay provenance mismatch")
        return destination
    destination.mkdir(parents=True, exist_ok=False)
    try:
        raw_dest = destination / "provider_raw.csv"
        raw_dest.write_bytes(input_csv.read_bytes())
        clean_dest = destination / "qqq_daily.csv"
        _write_clean(clean_dest, bars)
        manifest = {
            "schema_version": "f0-v1",
            "snapshot_id": snapshot_id,
            "symbol": symbol,
            "provider": provider,
            "data_kind": data_kind,
            "format": "csv",  # F0 only; Parquet requires a separate F1 integration
            "adjustment_policy": policy,
            "point_in_time_verified": False,
            "exchange_calendar_verified": False,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "record_count": len(bars),
            "first_session": bars[0].date.isoformat(),
            "last_session": bars[-1].date.isoformat(),
            "raw_sha256": source_sha,
            "clean_sha256": sha256(clean_dest),
            "quality_status": "PASSED_F0_SCHEMA_ONLY",
            "warnings": ["Calendar holidays, provider release timestamps and provider licensing NOT verified"],
        }
        _save_json_atomic(destination / "manifest.json", manifest)
        return destination
    except BaseException:
        # F0 is single-user; incomplete snapshots must never be silently accepted.
        for file in destination.glob("*"):
            if file.is_file(): file.unlink()
        destination.rmdir()
        raise

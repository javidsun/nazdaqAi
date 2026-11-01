"""F0 CLI. Does not fetch any market prices or execute trades."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from .quality import DataQualityError
from .snapshots import create_snapshot


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="nasdaq-data", description="Validate local OHLCV CSV and snapshot it (F0)")
    parser.add_argument("--input", required=True, type=Path, help="local CSV file; no online retrieval")
    parser.add_argument("--snapshots-dir", default=Path("data/snapshots"), type=Path)
    parser.add_argument("--symbol", default="QQQ")
    parser.add_argument("--provider", default="local_csv")
    parser.add_argument("--data-kind", choices=("synthetic", "real"), default="synthetic")
    parser.add_argument("--cutoff-session", type=date.fromisoformat)
    args = parser.parse_args(argv)
    try:
        out = create_snapshot(args.input, args.snapshots_dir, symbol=args.symbol,
                              provider=args.provider, data_kind=args.data_kind,
                              cutoff_session=args.cutoff_session)
        report = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"snapshot_path": str(out), "quality_status": report["quality_status"],
                      "record_count": report["record_count"], "data_kind": report["data_kind"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

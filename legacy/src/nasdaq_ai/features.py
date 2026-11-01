"""F2 daily OHLCV feature engineering with versioned machine-readable catalog.

Feature rows use only session t and the past, never future bars. Labels are
separately materialized *after* their corresponding future session matures.
This is an offline research tool; not a trading signal.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from nasdaq_ai.quality import validate_csv

DEFAULT_CATALOG = Path(__file__).resolve().parents[2] / "configs" / "feature_catalog.yml"


def load_catalog(path: Path = DEFAULT_CATALOG) -> dict:
    catalog = yaml.safe_load(path.read_text(encoding="utf-8"))
    features = catalog["features"]
    ids = [f["id"] for f in features]
    if len(set(ids)) != len(ids) or len(ids) != 7:
        raise ValueError("Expected seven unique v0.2 features")
    if catalog["metadata"]["feature_count"] != len(features):
        raise ValueError("Catalog feature_count mismatch")
    if catalog["metadata"]["targets"]["horizons_sessions"] != [1, 3, 5]:
        raise ValueError("Mismatched forecast horizon scope")
    for f in features:
        if f["latest_input_session_offset"] > 0:
            raise ValueError(f"Lookahead feature disallowed: {f['id']}")
    return catalog


def read_validated_bars(csv_path: Path) -> pd.DataFrame:
    bars = validate_csv(csv_path)
    df = pd.DataFrame([{
        "date": b.date.isoformat(),
        "open": float(b.open), "high": float(b.high), "low": float(b.low),
        "close": float(b.close), "volume": b.volume,
    } for b in bars]).set_index("date")
    # F0 CSV may include adjusted_close; no silent mixing of price scales.
    if any(b.adjusted_close is not None for b in bars):
        adj = np.array([float(b.adjusted_close) for b in bars])
        if not np.allclose(adj, df["close"].to_numpy(), rtol=0, atol=1e-9):
            raise ValueError("Close/adjusted_close differ: choose an explicit price series first")
    return df


def evaluate_operation(bars: pd.DataFrame, definition: dict) -> pd.Series:
    """Fixed operation whitelist; YAML is declarative data, not executable code."""
    op = definition["operation"]
    p = definition["parameters"]
    if op == "pct_change":
        result = bars[p["field"]].pct_change(periods=p["periods"], fill_method=None)
    elif op == "rolling_std_pct_change":
        result = bars[p["field"]].pct_change(periods=p["change_periods"], fill_method=None).rolling(
            window=p["window"], min_periods=p["window"]
        ).std(ddof=p["ddof"])
    elif op == "price_to_sma_gap":
        result = bars[p["field"]] / bars[p["field"]].rolling(
            p["window"], min_periods=p["window"]
        ).mean() - 1.0
    elif op == "high_low_range_ratio":
        result = (bars[p["high"]] - bars[p["low"]]) / bars[p["denominator"]]
    elif op == "volume_to_rolling_mean":
        denominator = bars[p["field"]].rolling(p["window"], min_periods=p["window"]).mean()
        result = bars[p["field"]].div(denominator.replace(0, np.nan))
    else:
        raise ValueError(f"Unknown catalog operation: {op}")
    return result.rename(definition["id"]).astype(float)


def build_features(bars: pd.DataFrame, catalog: dict) -> pd.DataFrame:
    frame = pd.concat([evaluate_operation(bars, spec) for spec in catalog["features"]], axis=1)
    return frame.replace([np.inf, -np.inf], np.nan)


def build_training_dataset(bars: pd.DataFrame, features: pd.DataFrame, h: int) -> pd.DataFrame:
    if h not in (1, 3, 5):
        raise ValueError("Unsupported forecast horizon")
    # Session-index based horizon, not calendar-day offsets.
    future = bars["close"].shift(-h)
    outcome = (future > bars["close"]).astype("Int64").where(future.notna(), pd.NA)
    result = features.copy()
    result[f"target_up_{h}d"] = outcome
    result[f"future_return_{h}d"] = future / bars["close"] - 1.0
    result[f"target_end_session_{h}d"] = pd.Series(bars.index, index=bars.index).shift(-h)
    # An unknown target MUST NOT be silently converted to zero.
    result = result.dropna()
    return result


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(csv_path: Path, output_dir: Path, catalog_path: Path = DEFAULT_CATALOG,
        *, price_basis: str | None = None) -> dict:
    if price_basis not in {"synthetic", "adjusted", "unadjusted"}:
        raise ValueError("Explicit --price-basis required: synthetic, adjusted, or unadjusted")
    cat = load_catalog(catalog_path)
    bars = read_validated_bars(csv_path)
    frame = build_features(bars, cat)
    output_dir.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_dir / "features_all_sessions.csv", index_label="date", float_format="%.17g")
    training_rows = {}
    for h in cat["metadata"]["targets"]["horizons_sessions"]:
        data = build_training_dataset(bars, frame, h)
        data.to_csv(output_dir / f"training_h{h}.csv", index_label="date", float_format="%.17g")
        training_rows[f"h{h}"] = int(len(data))
    report = {
        "phase": "F2", "status": "OFFLINE_SYNTHETIC_VALIDATED" if price_basis == "synthetic" else "OFFLINE_CSV_PROCESSED",
        "price_basis": price_basis,
        "source_csv": str(csv_path), "source_sha256": sha256(csv_path),
        "catalog": "configs/feature_catalog.yml" if catalog_path.resolve() == DEFAULT_CATALOG.resolve() else str(catalog_path), "catalog_sha256": sha256(catalog_path),
        "catalog_version": cat["metadata"]["version"],
        "rows_input": int(len(bars)), "rows_features": int(len(frame)),
        "features": list(frame.columns), "complete_training_rows": training_rows,
        "target_definition": cat["metadata"]["targets"],
        "real_market_data_verified": False,
        "profitability_verified": False,
    }
    (output_dir / "f2_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic offline F2 feature construction")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--price-basis", required=True, choices=["synthetic", "adjusted", "unadjusted"])
    args = parser.parse_args()
    print(json.dumps(run(args.input, args.output, args.catalog, price_basis=args.price_basis), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

"""Minimal fail-closed OHLCV checks. No network or third-party packages."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable

REQUIRED = ("date", "open", "high", "low", "close", "volume")
OPTIONAL = ("adjusted_close",)


class DataQualityError(ValueError):
    """Input is not safe for quantitative research."""


@dataclass(frozen=True)
class DailyBar:
    date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    adjusted_close: Decimal | None = None


def _number(value: str | None, *, row: int, field: str) -> Decimal:
    if value is None or not value.strip():
        raise DataQualityError(f"row {row}: missing {field}")
    try:
        num = Decimal(value)
    except InvalidOperation as e:
        raise DataQualityError(f"row {row}: invalid {field}: {value!r}") from e
    if not num.is_finite():
        raise DataQualityError(f"row {row}: nonfinite {field}")
    return num


def validate_rows(rows: Iterable[dict[str, str]], *, cutoff_session: date | None = None) -> list[DailyBar]:
    """Validate in file order, not sorted order: catches duplicates and unsorted input."""
    bars: list[DailyBar] = []
    last_date: date | None = None
    adjusted_policy: bool | None = None
    for i, row in enumerate(rows, start=2):
        if any(key not in row for key in REQUIRED):
            raise DataQualityError(f"row {i}: missing schema column")
        raw_date = row["date"]
        try:
            session = date.fromisoformat(raw_date)
        except (ValueError, TypeError) as e:
            raise DataQualityError(f"row {i}: invalid date {raw_date!r}") from e
        if session.isoformat() != raw_date:
            raise DataQualityError(f"row {i}: date must be ISO YYYY-MM-DD")
        if session.weekday() >= 5:
            raise DataQualityError(f"row {i}: weekend is not an exchange session")
        if last_date is not None and session <= last_date:
            raise DataQualityError(f"row {i}: non-increasing or duplicate session date")
        if cutoff_session is not None and session > cutoff_session:
            raise DataQualityError(f"row {i}: session later than permitted cutoff")
        prices = {k: _number(row[k], row=i, field=k) for k in ("open", "high", "low", "close")}
        if any(price <= 0 for price in prices.values()):
            raise DataQualityError(f"row {i}: OHLC must be positive")
        if not (prices["low"] <= min(prices["open"], prices["close"]) and
                prices["high"] >= max(prices["open"], prices["close"]) and
                prices["low"] <= prices["high"]):
            raise DataQualityError(f"row {i}: inconsistent OHLC range")
        raw_volume = _number(row["volume"], row=i, field="volume")
        if raw_volume < 0 or raw_volume != raw_volume.to_integral_value():
            raise DataQualityError(f"row {i}: volume must be nonnegative integer")
        has_adj = "adjusted_close" in row and row["adjusted_close"] is not None and bool(row["adjusted_close"].strip())
        if adjusted_policy is not None and has_adj != adjusted_policy:
            raise DataQualityError(f"row {i}: inconsistent adjusted_close presence")
        adjusted_policy = has_adj
        adj = _number(row["adjusted_close"], row=i, field="adjusted_close") if has_adj else None
        if adj is not None and adj <= 0:
            raise DataQualityError(f"row {i}: adjusted_close must be positive")
        bars.append(DailyBar(session, prices["open"], prices["high"], prices["low"],
                             prices["close"], int(raw_volume), adj))
        last_date = session
    if not bars:
        raise DataQualityError("empty dataset")
    return bars


def validate_csv(path: Path, *, cutoff_session: date | None = None) -> list[DailyBar]:
    """Strictly read a CSV file with expected daily OHLCV columns."""
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames or []
            if len(fields) != len(set(fields)):
                raise DataQualityError("duplicate columns")
            if any(col not in fields for col in REQUIRED):
                raise DataQualityError(f"missing columns: {set(REQUIRED) - set(fields)}")
            if any(col not in (*REQUIRED, *OPTIONAL) for col in fields):
                raise DataQualityError("unexpected columns: fail closed on schema drift")
            return validate_rows(reader, cutoff_session=cutoff_session)
    except (UnicodeDecodeError, csv.Error) as e:
        raise DataQualityError(f"unreadable CSV: {e}") from e

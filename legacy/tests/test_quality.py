from datetime import date
from decimal import Decimal
import pytest
from nasdaq_ai.quality import DataQualityError, validate_rows, validate_csv


def good(date_str="2026-09-14"):
    return {"date": date_str, "open": "100", "high": "102", "low": "98", "close": "101", "volume": "12345"}


def test_exact_clean_bar():
    bar = validate_rows([good()])[0]
    assert bar.close == Decimal("101")
    assert bar.volume == 12345


def test_reject_bad_low_high():
    row = good(); row["low"] = "101.5"
    with pytest.raises(DataQualityError, match="OHLC"):
        validate_rows([row])


def test_reject_negative_volume():
    row = good(); row["volume"] = "-1"
    with pytest.raises(DataQualityError, match="volume"):
        validate_rows([row])


def test_reject_float_volume():
    row = good(); row["volume"] = "2.4"
    with pytest.raises(DataQualityError, match="volume"):
        validate_rows([row])


def test_reject_nonfinite():
    row = good(); row["close"] = "NaN"
    with pytest.raises(DataQualityError, match="nonfinite"):
        validate_rows([row])


def test_reject_duplicate_and_unsorted():
    with pytest.raises(DataQualityError, match="non-increasing"):
        validate_rows([good(), good()])
    with pytest.raises(DataQualityError, match="non-increasing"):
        validate_rows([good("2026-09-15"), good("2026-09-14")])


def test_reject_future_cutoff():
    with pytest.raises(DataQualityError, match="cutoff"):
        validate_rows([good("2026-09-15")], cutoff_session=date(2026, 9, 14))


def test_reject_weekend():
    with pytest.raises(DataQualityError, match="weekend"):
        validate_rows([good("2026-09-19")])


def test_reject_empty():
    with pytest.raises(DataQualityError, match="empty"):
        validate_rows([])


def test_reject_missing_columns(tmp_path):
    f = tmp_path / "bad.csv"; f.write_text("date,close\n2026-09-14,1\n", encoding="utf-8")
    with pytest.raises(DataQualityError, match="missing columns"):
        validate_csv(f)


def test_reject_duplicate_columns(tmp_path):
    f = tmp_path / "bad.csv"; f.write_text("date,open,high,low,close,volume,close\n2026-09-14,1,2,1,2,3,2\n", encoding="utf-8")
    with pytest.raises(DataQualityError, match="duplicate columns"):
        validate_csv(f)


def test_reject_inconsistent_adj():
    a = good(); a["adjusted_close"] = "100.7"
    b = good("2026-09-15"); b["adjusted_close"] = ""
    with pytest.raises(DataQualityError, match="adjusted_close"):
        validate_rows([a,b])

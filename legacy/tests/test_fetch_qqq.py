"""F1 tests cover vendor schema, calendar and adjustment without network."""
from __future__ import annotations
from datetime import date
from pathlib import Path
import csv
import pandas as pd
import pytest

from nasdaq_ai.fetch_qqq import to_provider_csv, adjusted_ohlcv, verify_calendar
from nasdaq_ai.quality import validate_csv


def two_rows():
    dates=pd.to_datetime(['2026-10-15','2026-10-16']).tz_localize('America/New_York')
    return pd.DataFrame({'Open':[100.,104.],'High':[105.,108.],
        'Low':[99.,102.],'Close':[104.,107.], 'Adj Close':[52.,53.5],
        'Volume':[1000,1100]},index=dates)


def test_provider_csv_keeps_raw_plus_adjustment(tmp_path):
    path=tmp_path/'raw.csv'
    to_provider_csv(two_rows(),path)
    bars=validate_csv(path)
    assert bars[0].close==104
    assert bars[0].adjusted_close==52
    assert len(bars)==2


def test_adjusted_ohlcv_is_consistent_and_different_from_raw(tmp_path):
    raw=tmp_path/'raw.csv';to_provider_csv(two_rows(),raw)
    adjusted=tmp_path/'adjusted.csv';adjusted_ohlcv(raw,adjusted)
    result=validate_csv(adjusted)
    assert result[0].open==50
    assert result[0].close==52
    assert result[0].volume==1000
    assert result[0].adjusted_close is None


def test_reject_missing_vendor_adjustment(tmp_path):
    df=two_rows().drop(columns='Adj Close')
    with pytest.raises(ValueError,match='adjusted close'):
        to_provider_csv(df,tmp_path/'raw.csv')


def test_reject_invalid_vendor_data(tmp_path):
    frame=two_rows();frame.iloc[1,0]=float('nan')
    with pytest.raises(ValueError,match='Missing/nonfinite'):
        to_provider_csv(frame,tmp_path/'raw.csv')


def test_calendar_detects_holiday_gap(tmp_path):
    # On 2026-10-15 and 2026-10-16 XNYS was open both sessions.
    file=tmp_path/'raw.csv';to_provider_csv(two_rows(),file)
    v=verify_calendar(file,date(2026,10,15),date(2026,10,17))
    assert v['expected_sessions']==2
    file.write_text('\n'.join(file.read_text().splitlines()[:-1])+'\n')
    with pytest.raises(ValueError,match='missing'):
        verify_calendar(file,date(2026,10,15),date(2026,10,17))

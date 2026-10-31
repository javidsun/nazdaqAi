"""F1 research data acquisition entry point (not a real-time trading feed).

- Uses yfinance as a research-only provider; yfinance is optional.
- Requires an explicit historical end-exclusive date to avoid live partial bars.
- Independently checks XNYS full session dates using exchange_calendars.
- Retains vendor raw OHLCV and Adj Close in F0 snapshot; produces a separately
  marked, split/dividend adjusted OHLCV derived CSV for offline research only.
- All provider revised history is retrospective; point-in-time verification
  and licensed market feed are NOT established by this tool.
"""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from nasdaq_ai.snapshots import create_snapshot, sha256


def to_provider_csv(frame: pd.DataFrame, out: Path) -> None:
    """Normalize yfinance 1-day OHLCV; require explicit actual Adj Close."""
    expected = ('Open','High','Low','Close','Volume','Adj Close')
    if not set(expected).issubset(frame.columns):
        raise ValueError('Vendor did not provide raw OHLCV + adjusted close')
    if frame.empty:
        raise ValueError('QQQ history empty')
    if frame.index.tz is not None:
        frame = frame.tz_convert('America/New_York')
    dates = [v.date().isoformat() for v in frame.index]
    if len(set(dates)) != len(dates) or dates != sorted(dates):
        raise ValueError('Duplicate/unsorted vendor session dates')
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['date','open','high','low','close','volume','adjusted_close'],lineterminator='\n')
        w.writeheader()
        for idx,(_,bar) in enumerate(frame.iterrows()):
            vals=[bar[col] for col in expected]
            if any(pd.isna(x) or not np.isfinite(float(x)) for x in vals):
                raise ValueError(f'Missing/nonfinite provider data row {idx}')
            if float(bar['Volume'])<0 or not float(bar['Volume']).is_integer():
                raise ValueError(f'Invalid volume row {idx}')
            w.writerow({'date':dates[idx],'open':f"{bar['Open']:.12g}",
                'high':f"{bar['High']:.12g}", 'low':f"{bar['Low']:.12g}",
                'close':f"{bar['Close']:.12g}", 'volume':int(bar['Volume']),
                'adjusted_close':f"{bar['Adj Close']:.12g}"})


def verify_calendar(provider_csv: Path, start: date, end_exclusive: date) -> dict:
    try:
        import exchange_calendars as xcals
    except ImportError as e:
        raise RuntimeError("Requires optional market dependency exchange_calendars") from e
    calendar = xcals.get_calendar('XNYS')
    expected = [dt.strftime('%Y-%m-%d') for dt in calendar.sessions_in_range(
        pd.Timestamp(start),pd.Timestamp(end_exclusive)-pd.Timedelta(days=1))]
    with provider_csv.open(newline='',encoding='utf-8') as f:
        actual=[r['date'] for r in csv.DictReader(f)]
    if actual != expected:
        missing=sorted(set(expected)-set(actual))
        excess=sorted(set(actual)-set(expected))
        raise ValueError(f'XNYS calendar mismatch: missing={missing[:8]} excess={excess[:8]}')
    return {'calendar':'XNYS','expected_sessions':len(expected),
            'first':expected[0] if expected else None,'last':expected[-1] if expected else None,
            'verified':'exact_session_coverage_in_requested_range'}


def adjusted_ohlcv(provider_csv: Path, output_csv: Path) -> None:
    """Apply same vendor adjustment ratio to OHLC; keep volume UNadjusted.

    Deliberately separate from raw data and never call adjusted OHLC executable.
    Future Yahoo historical restatements remain possible.
    """
    from nasdaq_ai.quality import validate_csv
    bars = validate_csv(provider_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['date','open','high','low','close','volume'],lineterminator='\n')
        writer.writeheader()
        for b in bars:
            if b.adjusted_close is None:
                raise ValueError('Adjustment missing')
            factor=b.adjusted_close/b.close
            writer.writerow({'date':b.date.isoformat(),'open':str(b.open*factor),
                'high':str(b.high*factor),'low':str(b.low*factor),
                'close':str(b.adjusted_close),'volume':b.volume})


def fetch(start: date, end_exclusive: date, output: Path) -> dict:
    ny_today=datetime.now(ZoneInfo('America/New_York')).date()
    if not (date(2000,1,1)<=start<end_exclusive<=ny_today):
        raise ValueError('Require historical start < end_exclusive <= current New York date')
    try:
        import yfinance as yf
    except ImportError as e:
        raise RuntimeError('Install market extras: python -m pip install -e ".[market]"') from e
    provider_dir=output/'provider'
    provider_dir.mkdir(parents=True,exist_ok=True)
    # Never use auto_adjust=True silently; preserve raw and adjusted fields.
    frame=yf.Ticker('QQQ').history(start=start.isoformat(),end=end_exclusive.isoformat(),
                                    interval='1d',auto_adjust=False,actions=False)
    if isinstance(frame.columns,pd.MultiIndex):
        raise ValueError('Unexpected yfinance multi-ticker column schema')
    raw=provider_dir/'qqq_raw.csv'
    to_provider_csv(frame,raw)
    calendar=verify_calendar(raw,start,end_exclusive)
    snapshot=create_snapshot(raw,output/'snapshots',symbol='QQQ',provider='yfinance_yahoo',
                             data_kind='real',cutoff_session=end_exclusive)
    research_csv=output/'research_adjusted_ohlcv.csv'
    adjusted_ohlcv(snapshot/'provider_raw.csv', research_csv)
    report={'phase':'F1','status':'RESEARCH_VENDOR_SESSION_VERIFIED_NOT_POINT_IN_TIME',
            'provider':'yfinance_yahoo','symbol':'QQQ','start':start.isoformat(),
            'end_exclusive':end_exclusive.isoformat(),'calendar':calendar,
            'raw_snapshot':str(snapshot),'adjusted_research_csv':str(research_csv),
            'provider_csv_sha256':sha256(raw),'research_csv_sha256':sha256(research_csv),
            'yfinance_version':yf.__version__,'point_in_time_verified':False,
            'provider_license_verified_for_commercial_trading':False,
            'retrospective_adjustment':True,
            'note':'Do not use retrospective adjusted OHLC as actual fill prices; verify licensing, source revisions and data availability.'}
    (output/'f1_report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report


def main() -> None:
    p=argparse.ArgumentParser(description='Fetch historical QQQ (research only, not real-time)')
    p.add_argument('--start',type=date.fromisoformat,default=date(2015,1,1))
    p.add_argument('--end-exclusive',type=date.fromisoformat,required=True,
                   help='Date NOT included in download; must be <= NY today')
    p.add_argument('--output',type=Path,default=Path('data/f1_qqq'))
    a=p.parse_args()
    report=fetch(a.start,a.end_exclusive,a.output)
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()

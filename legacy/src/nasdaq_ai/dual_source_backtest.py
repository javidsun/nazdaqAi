"""F6 price-basis repair. Dual-source research-only QQQ evaluation.

Never use current-retrospectively-adjusted OHLC directly as executable quotes.
Frozen input sources, explicit reconciliation, next-session executions and
approximate dividend accounting. No broker orders, no live claims.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import io

import numpy as np
import pandas as pd

from nasdaq_ai.real_research import (
    SOURCE_BLOB_SHA, SOURCE_URL, git_blob_sha, load_qqq,
    prepare_labels, walk_forward, model_probabilities, prediction_metrics,
    MODELS, FEE_BPS, SLIP_BPS, THRESHOLD, HOLDOUT_START
)

RAW_SOURCE_COMMIT = 'aedf2e6b57367731959072e242ef22e205d2505b'
RAW_SOURCE_URL = ('https://raw.githubusercontent.com/gitacoco/Allocast/'
                  f'{RAW_SOURCE_COMMIT}/data/qqq_daily_adjusted.csv')
RAW_SOURCE_GIT_BLOB_SHA = '9b6f7f329008cba6790efd1a66af81e866306322'
START = '2015-01-01'
DEV_END = '2025-01-01'
INITIAL_CASH = 10_000.0


def download_source(url: str, path: Path, expected_git_sha: str) -> Path:
    import requests
    response = requests.get(url, timeout=50)
    response.raise_for_status()
    if git_blob_sha(response.content) != expected_git_sha:
        raise ValueError('Source checksum mismatch: refuse new or edited vendor data')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(response.content)
    return path


def reconcile(adjusted_csv: bytes, paired_closes_csv: bytes, *, require_pinned: bool = True):
    """Return research-adjusted OHLC, reconstructed raw OHLC & candidate dividends.

    For a date t: raw_ohlc_t = adjusted_ohlc_t * raw_close_t / adjusted_close_t.
    Independent close anchor is a separate public dataset, and no adjustment
    ratio is leaked into model features. Historical dividend amount is estimated
    from changes of the adjustment factor, NOT officially verified dividends.
    """
    if require_pinned and git_blob_sha(adjusted_csv) != SOURCE_BLOB_SHA:
        raise ValueError('Adjusted OHLCV source not pinned')
    if require_pinned and git_blob_sha(paired_closes_csv) != RAW_SOURCE_GIT_BLOB_SHA:
        raise ValueError('Raw+adjusted close source not pinned')
    base = pd.read_csv(io.BytesIO(adjusted_csv))
    raw = pd.read_csv(io.BytesIO(paired_closes_csv))
    if list(base.columns) != ['date','o','h','l','c','v']:
        raise ValueError('Adjusted feed columns have changed')
    if list(raw.columns) != ['symbol','date','close','adj_close']:
        raise ValueError('Raw feed columns have changed')
    if not (raw.symbol == 'QQQ').all():
        raise ValueError('Unexpected raw feed symbol')
    base = base[(base.date >= START) & (base.date < DEV_END)].copy()
    raw = raw[(raw.date >= START) & (raw.date < DEV_END)].copy()
    for name, frame in [('adjusted',base), ('raw',raw)]:
        if frame.date.duplicated().any() or not frame.date.is_monotonic_increasing:
            raise ValueError(f'{name} nonunique or out-of-order dates')
    if base.date.tolist() != raw.date.tolist():
        raise ValueError('Daily session mismatch across sources')
    if len(base) < 2400:
        raise ValueError('Insufficient historical coverage 2015-2024')
    dates = base.date.to_numpy()
    adjusted = pd.DataFrame({'date':dates, 'open':base.o.to_numpy(float),
        'high':base.h.to_numpy(float), 'low':base.l.to_numpy(float),
        'close':base.c.to_numpy(float), 'volume':base.v.to_numpy(float)}).set_index('date')
    raw_close = raw.close.to_numpy(float)
    adj_close = adjusted.close.to_numpy(float)
    if not np.isfinite(raw_close).all() or not (raw_close > 0).all():
        raise ValueError('Invalid vendor adjustment factors: raw close invalid')
    factor = adj_close / raw_close
    if not np.isfinite(factor).all() or not ((factor > 0) & (factor <= 1.01)).all():
        raise ValueError('Invalid vendor adjustment factors')
    multiplier = 1.0 / factor
    executable = adjusted.copy()
    for key in ('open','high','low','close'):
        executable[key] = adjusted[key].to_numpy(float) * multiplier
    executable['close'] = raw_close
    # Anchors and all OHLC hierarchy checked after reconstruction.
    if not np.isclose(executable.loc['2015-01-02','close'],102.94000244140625,atol=.01):
        raise ValueError('Independent 2015 raw close anchor mismatch')
    for col in ('open','high','low','close'):
        if not np.isfinite(executable[col]).all() or not (executable[col] > 0).all():
            raise ValueError('Invalid reconstructed raw price')
    if (executable.high < executable[['open','low','close']].max(axis=1)-1e-7).any():
        raise ValueError('Raw high below observed price')
    if (executable.low > executable[['open','high','close']].min(axis=1)+1e-7).any():
        raise ValueError('Raw low above observed price')
    if (executable.volume < 0).any():
        raise ValueError('Negative volume')
    # This is a PROXY. Actual ex-dates, pay-dates and cash dividends need
    # primary fund-action records to approve broker-economic accounting.
    prior = np.roll(factor,1)
    div = np.zeros(len(raw_close))
    estimate = np.roll(raw_close,1) * (1.0 - prior/factor)
    mask = (estimate > .04) & (estimate < 10.0)
    mask[0] = False
    div[mask] = estimate[mask]
    executable['dividend_estimated_at_ex_date'] = div
    return adjusted, executable, {
        'joined_sessions':len(executable), 'first_session':str(executable.index[0]),
        'last_session':str(executable.index[-1]), 'missing_sessions_between_sources':0,
        'raw_2015_01_02':float(executable.loc['2015-01-02','close']),
        'adj_2015_01_02':float(adjusted.loc['2015-01-02','close']),
        'estimated_dividend_event_count':int(mask.sum()),
        'estimated_total_dividends_per_share':float(div.sum()),
        'status':'RECONCILED_TWO_PUBLIC_SOURCES_RESEARCH_ONLY',
        'remaining_limitations':[
            'Source redistribution/commercial license unknown',
            'Dividends estimated from adjustment ratios, not independently audited fund-action cash ledger',
            'Provider vintages differ: dividend-adjusted signal history is retrospective',
            'No brokerage fill, actual spread, taxes, financing or live slippage verification'
        ]}


def simulate(raw_prices: pd.DataFrame, predicted: pd.DataFrame, model: str, horizon: int,
             *, fee_bps: float = FEE_BPS, slippage_bps: float = SLIP_BPS,
             threshold: float = THRESHOLD):
    """Long/cash, fully invested, no leverage, non-overlapping, no same-open reentry.

    Signal after close t -> buy at OPEN t+1 -> exit at OPEN t+h+1.
    Pay-date timing not modeled: approximate dividend credited on ex-date to a
    position held from the previous close. No buying with accrued dividend cash.
    """
    if not predicted.date.lt(HOLDOUT_START).all():
        raise ValueError('Holdout access forbidden')
    if not predicted.target_end_session.lt(HOLDOUT_START).all():
        raise ValueError('Holdout target leakage forbidden')
    if not (horizon in (1,3,5) and fee_bps >= 0 and slippage_bps >= 0):
        raise ValueError('Invalid strategy parameters')
    if predicted.empty or predicted.date.duplicated().any() or not predicted.date.is_monotonic_increasing:
        raise ValueError('Unordered, duplicate or empty forecasts')
    if model not in predicted.columns or not np.isfinite(predicted[model]).all() or not predicted[model].between(0,1).all():
        raise ValueError('Invalid forecast probability')
    if not predicted.date.isin(raw_prices.index).all():
        raise ValueError('Missing price session for forecast')
    if not (0 <= threshold <= 1):
        raise ValueError('Invalid threshold')
    bars = raw_prices.reset_index()
    signals = dict(zip(predicted.date,predicted[model]))
    first_signal = str(predicted.date.min())
    i0 = bars.index[bars.date == first_signal][0]+1
    i1 = len(bars)-1
    cash = INITIAL_CASH
    shares = 0.0
    exit_at = -1
    entry_equity = None
    trips = []
    div_credits = 0.0
    equity_curve = []
    for i in range(i0,i1+1):
        day = str(bars.at[i,'date'])
        px = float(bars.at[i,'open'])
        dividend = float(bars.at[i,'dividend_estimated_at_ex_date'])
        if shares and dividend:
            income = shares * dividend
            cash += income
            div_credits += income
        if shares and i == exit_at:
            cash += shares * px * (1-slippage_bps/10000) * (1-fee_bps/10000)
            trips.append({'exit_session':day,'entry_equity':entry_equity,
                          'exit_equity':cash,'net_return':cash/entry_equity-1})
            shares = 0.0
        elif not shares:
            # t-1 close is only known at this session's open. No intraday lookahead.
            signal = signals.get(str(bars.at[i-1,'date']),0.0)
            if signal >= threshold and i+horizon <= i1:
                entry_equity = cash
                shares = cash / (px*(1+slippage_bps/10000)*(1+fee_bps/10000))
                cash = 0.0
                exit_at = i+horizon
        current_equity = cash+shares*px
        equity_curve.append(current_equity)
    if shares:
        raise AssertionError('No live positions permitted across evaluation boundary')
    peak = np.maximum.accumulate(equity_curve)
    maxdd = float(np.min(np.asarray(equity_curve)/peak-1))
    return {'capital_start':INITIAL_CASH,'capital_end':float(cash),
            'net_profit':float(cash-INITIAL_CASH),'net_return':float(cash/INITIAL_CASH-1),
            'max_drawdown':maxdd,'round_trips':len(trips),
            'win_rate':sum(t['net_return']>0 for t in trips)/len(trips) if trips else None,
            'dividend_proxy_cash':div_credits,'fee_bps_per_side':fee_bps,
            'slippage_bps_per_side':slippage_bps,'threshold':threshold,
            'first_trade_eligible':str(bars.at[i0,'date']),
            'last_session':str(bars.at[i1,'date'])}


def buyhold(raw_prices:pd.DataFrame, predicted:pd.DataFrame,
            *, fee_bps: float=FEE_BPS, slippage_bps: float=SLIP_BPS):
    bars=raw_prices.reset_index()
    i0=bars.index[bars.date==str(predicted.date.min())][0]+1
    i1=len(bars)-1
    count=INITIAL_CASH/(float(bars.at[i0,'open'])*(1+(fee_bps+slippage_bps)/10000))
    dividends=0.0
    values=[]
    for i in range(i0,i1+1):
        # Purchased at the open on i0: not entitled to any ex-date
        # distribution occurring that same morning.
        if i > i0:
            dividends += count*float(bars.at[i,'dividend_estimated_at_ex_date'])
        values.append(dividends+count*float(bars.at[i,'open']))
    final=dividends+count*float(bars.at[i1,'open'])*(1-(fee_bps+slippage_bps)/10000)
    v=np.asarray(values)
    return {'capital_end':float(final),'net_profit':float(final-INITIAL_CASH),
            'net_return':float(final/INITIAL_CASH-1),
            'max_drawdown':float(np.min(v/np.maximum.accumulate(v)-1)),
            'dividend_proxy_cash':float(dividends)}


def run(adjusted_path:Path, paired_closes_path:Path, output:Path) -> dict:
    raw_a=adjusted_path.read_bytes()
    raw_b=paired_closes_path.read_bytes()
    adjusted, executable, audit=reconcile(raw_a,raw_b)
    data=prepare_labels(adjusted)
    output.mkdir(parents=True,exist_ok=True)
    horizons={}
    for h in (1,3,5):
        predicted, provenance=walk_forward(data[h],h)
        predicted.to_csv(output/f'predictions_h{h}.csv',index=False)
        models={}
        for name in MODELS:
            models[name]={'forecast':prediction_metrics(predicted,name),
                          'economic_proxy':simulate(executable,predicted,name,h)}
        horizons[f'h{h}']={'folds':provenance,'models':models,'benchmark':buyhold(executable,predicted)}
    report={'research_status':'DUAL_SOURCE_PRICE_RECONCILED_RESEARCH_ONLY',
            'actual_broker_trades':0,'realized_live_profit':0,
            'start_capital_assumed':INITIAL_CASH,
            'data_provenance':{'adjusted_source_url':SOURCE_URL,
              'adjusted_blob_sha':SOURCE_BLOB_SHA,'raw_close_source_url':RAW_SOURCE_URL,
              'raw_close_blob_sha':RAW_SOURCE_GIT_BLOB_SHA,
              'adjusted_sha256':hashlib.sha256(raw_a).hexdigest(),
              'raw_source_sha256':hashlib.sha256(raw_b).hexdigest()},
            'audit':audit,'economic_calculation':'raw_ohlc_reconstructed_plus_dividend_estimates',
            'holdout_2025_2026_scored':False,
            'market_live_profitability_verified':False,
            'horizons':horizons}
    (output/'corrected_market_research.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    p=argparse.ArgumentParser(description='Pinned dual-source QQQ price-basis corrected research')
    p.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'))
    p.add_argument('--raw-close',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'))
    p.add_argument('--output',type=Path,default=Path('reports/corrected_f6'))
    p.add_argument('--download',action='store_true')
    args=p.parse_args()
    if args.download:
        download_source(SOURCE_URL,args.adjusted,SOURCE_BLOB_SHA)
        download_source(RAW_SOURCE_URL,args.raw_close,RAW_SOURCE_GIT_BLOB_SHA)
    result=run(args.adjusted,args.raw_close,args.output)
    print(json.dumps({'status':result['research_status'],
                      'audit':result['audit'],'result_path':str(args.output)},indent=2))

if __name__=='__main__':main()

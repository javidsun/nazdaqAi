"""F8: audited research-only dual-source QQQ E2E runner.

Requires original pinned vendor bytes; synthetic mode forbidden. This pipeline
never sends orders and does not score the 2025+ reserved holdout.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

from nasdaq_ai.dual_source_backtest import (
    download_source, reconcile, simulate, buyhold, RAW_SOURCE_URL,
    RAW_SOURCE_GIT_BLOB_SHA, INITIAL_CASH,
)
from nasdaq_ai.real_research import (
    load_qqq, SOURCE_URL, SOURCE_BLOB_SHA, HOLDOUT_START, MODELS,
    git_blob_sha, prepare_labels, walk_forward, prediction_metrics,
    FEE_BPS, SLIP_BPS, THRESHOLD,
)
from nasdaq_ai.regimes import calculate_regimes, gated_signals, RegimeConfig


def _verify_input(raw: bytes, expected: str, name: str) -> None:
    if git_blob_sha(raw) != expected:
        raise ValueError(f'{name}: source not an exact pinned Git blob; fail closed')


def replay_ledger(prices: pd.DataFrame, forecasts: pd.DataFrame, model: str, horizon: int,
                  threshold: float = THRESHOLD, fee_bps: float = FEE_BPS,
                  slippage_bps: float = SLIP_BPS) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Independent event-ledger calculation; compare against legacy summary simulator.

    Entry occurs one session after the fully observed signal close; exit is
    exactly horizon further OPEN sessions. Cash dividends are proxy, not
    verified fund payment and are credited on inferred ex-date (economic proxy).
    """
    if horizon not in (1, 3, 5) or model not in forecasts.columns:
        raise ValueError('Unsupported strategy contract')
    if forecasts.empty or not forecasts.date.lt(HOLDOUT_START).all() or not forecasts.target_end_session.lt(HOLDOUT_START).all():
        raise ValueError('Holdout violation')
    if forecasts.date.duplicated().any() or not forecasts.date.is_monotonic_increasing:
        raise ValueError('Duplicate or unordered forecast dates')
    if (not np.isfinite(forecasts[model]).all() or
            not forecasts[model].between(0, 1).all()):
        raise ValueError('Invalid forecast probability')
    if not (0 <= threshold <= 1 and fee_bps >= 0 and slippage_bps >= 0):
        raise ValueError('Invalid trading parameters')
    if not forecasts.date.isin(prices.index).all():
        raise ValueError('Missing price session for forecast')
    frame = prices.reset_index()
    ix = frame.index[frame.date.eq(str(forecasts.date.min()))]
    if len(ix) != 1:
        raise ValueError('Missing first forecast session')
    start = int(ix[0]) + 1
    end = len(frame) - 1
    if end < start:
        raise ValueError('No settlement sessions')
    forecasts_by_date = dict(zip(forecasts.date, forecasts[model]))
    fee, slip = fee_bps / 10000., slippage_bps / 10000.
    cash, shares, expiry = INITIAL_CASH, 0.0, -1
    entry_dollars, entry_day, entry_signal, dividends = None, None, None, 0.0
    trades, equity = [], []
    highwater, worst_dd = INITIAL_CASH, 0.
    for i in range(start, end + 1):
        date = str(frame.at[i, 'date'])
        opening = float(frame.at[i, 'open'])
        dividend = float(frame.at[i, 'dividend_estimated_at_ex_date'])
        if opening <= 0 or not np.isfinite(opening) or dividend < 0 or not np.isfinite(dividend):
            raise ValueError('Invalid executable price or dividend proxy')
        if shares:
            # Only incumbent shares held overnight earn the ex-date entitlement.
            div_cash = shares * dividend
            cash += div_cash
            dividends += div_cash
        if shares and expiry == i:
            cash += shares * opening * (1 - slip) * (1 - fee)
            trades.append({'signal_date':entry_signal, 'entry_date':entry_day,
                           'exit_date':date, 'entry_equity':entry_dollars,
                           'exit_equity':cash, 'net_return':cash/entry_dollars-1})
            shares, entry_dollars, entry_day, entry_signal = 0., None, None, None
        elif not shares:
            signal_day = str(frame.at[i - 1, 'date'])
            probability = forecasts_by_date.get(signal_day, 0.)
            if not np.isfinite(probability):
                raise ValueError('Invalid forecast probability')
            if probability >= threshold and i + horizon <= end:
                entry_dollars = cash
                entry_day, entry_signal = date, signal_day
                shares = cash / (opening * (1 + slip) * (1 + fee))
                cash, expiry = 0., i + horizon
        value = cash + shares * opening
        highwater = max(highwater, value)
        worst_dd = min(worst_dd, value / highwater - 1)
        equity.append({'date':date, 'cash':cash, 'shares':shares,
                       'open_price':opening, 'equity':value,
                       'high_water':highwater,'drawdown':value/highwater-1})
    if shares:
        raise AssertionError('Open position across evaluation boundary')
    return (pd.DataFrame(trades, columns=['signal_date', 'entry_date', 'exit_date',
                                         'entry_equity', 'exit_equity', 'net_return']),
            pd.DataFrame(equity),
            {'capital_start':INITIAL_CASH,'capital_end':cash,'net_profit':cash-INITIAL_CASH,
             'net_return':cash/INITIAL_CASH-1,'round_trips':len(trades),
             'max_drawdown':worst_dd,'win_rate':float(np.mean([t['net_return']>0 for t in trades])) if trades else None,
             'dividend_proxy_cash':dividends})


def _assert_same_ledger(summary: dict, independent: dict) -> None:
    for field in ('capital_end','net_profit','net_return','max_drawdown','dividend_proxy_cash'):
        if not np.isclose(summary[field], independent[field], rtol=1e-9, atol=1e-7):
            raise AssertionError(f'Independent economic ledger mismatch: {field} '
                                 f'{summary[field]} != {independent[field]}')
    if summary['round_trips'] != independent['round_trips']:
        raise AssertionError('Independent trade count mismatch')
    if summary['win_rate'] is not None and not np.isclose(summary['win_rate'], independent['win_rate']):
        raise AssertionError('Independent win rate mismatch')


def run(adjusted_path: Path, raw_path: Path, output: Path) -> dict:
    raw_a, raw_b = adjusted_path.read_bytes(), raw_path.read_bytes()
    _verify_input(raw_a, SOURCE_BLOB_SHA, 'Adjusted source')
    _verify_input(raw_b, RAW_SOURCE_GIT_BLOB_SHA, 'Paired raw source')
    # Validate full pinned historical input including trading-calendar completeness.
    # A pair of sources can otherwise agree while BOTH omit the same session.
    load_qqq(raw_a, strict_calendar=True)
    # Evaluation is limited to 2015-2024; preserve final holdout.
    adjusted, executable, audit = reconcile(raw_a, raw_b)
    # Signal-to-executable-fill target alignment is mandatory for the G2 gate.
    # Model features are adjusted and strictly past-only; future raw opens
    # appear exclusively on the outcome/label side of the contract.
    from nasdaq_ai.executable_targets import make_execution_aligned_datasets
    training = make_execution_aligned_datasets(adjusted, executable)
    states = calculate_regimes(adjusted)
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    for horizon in (1,3,5):
        forecasts, folds = walk_forward(training[horizon], horizon)
        assert forecasts.target_end_session.lt(HOLDOUT_START).all()
        assert forecasts.date.lt(HOLDOUT_START).all()
        forecasts.to_csv(output / f'predictions_h{horizon}.csv',index=False,float_format='%.17g')
        models = {}
        for model in MODELS:
            summary = simulate(executable,forecasts,model,horizon)
            ledger, equity, independently = replay_ledger(executable,forecasts,model,horizon)
            _assert_same_ledger(summary,independently)
            ledger.to_csv(output / f'trades_h{horizon}_{model}.csv',index=False,float_format='%.17g')
            equity.to_csv(output / f'equity_h{horizon}_{model}.csv',index=False,float_format='%.17g')
            row = {'forecast':prediction_metrics(forecasts,model),
                   'backtest':summary,'independent_ledger_verified':True}
            if model=='logistic':
                protected = gated_signals(forecasts,states,model)
                protected_summary = simulate(executable,protected,'logistic_gated',horizon)
                gated_trade, gated_equity, gated_independent = replay_ledger(executable,protected,'logistic_gated',horizon)
                _assert_same_ledger(protected_summary,gated_independent)
                gated_trade.to_csv(output/f'trades_h{horizon}_logistic_gated.csv',index=False,float_format='%.17g')
                gated_equity.to_csv(output/f'equity_h{horizon}_logistic_gated.csv',index=False,float_format='%.17g')
                row['regime_gated'] = protected_summary
                row['regime_gated_independent_ledger_verified']=True
            models[model]=row
        results[f'h{horizon}'] = {'folds':folds,'models':models,
                                   'benchmark':buyhold(executable,forecasts)}
    states.loc[lambda f:f.index < HOLDOUT_START].to_csv(output/'regime_states.csv')
    # Immutable receipts for every generated per-session output. A downstream
    # gate must reject post-run edits, not just rely on boolean 'verified' flags.
    generated_sha256 = {p.name: sha256(p.read_bytes()).hexdigest()
                        for p in sorted(output.glob('*.csv'))}
    result = {'status':'EXECUTED_PINNED_PUBLIC_HISTORY_RESEARCH_ONLY',
              'executed_at_utc':datetime.now(timezone.utc).isoformat(),
              'verified_python_on_pinned_original_csv':True,
              'holdout_2025_2026_scored':False,
              'live_trades':0,'live_profitability_verified':False,
              'trade_target_mismatch_still_open':False,
              'target_contract':'close_t_signal__open_t_plus_1_entry__open_t_plus_h_plus_1_exit_net_of_fee_slippage',
              'cash_dividends_are_estimates':True,
              'vendor_corporate_actions_independently_verified':False,
              'source':{'adjusted_url':SOURCE_URL,'raw_url':RAW_SOURCE_URL,
                        'adjusted_git_blob_sha1':SOURCE_BLOB_SHA,
                        'raw_git_blob_sha1':RAW_SOURCE_GIT_BLOB_SHA,
                        'adjusted_sha256':sha256(raw_a).hexdigest(),
                        'raw_sha256':sha256(raw_b).hexdigest()},
              'audit':audit,'results':results, 'artifact_sha256':generated_sha256}
    (output/'python_real_e2e.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    (output/'python_real_e2e.yml').write_text(yaml.safe_dump(result,sort_keys=False,allow_unicode=True),encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description='F8 reproducible pinned real QQQ audit. No broker execution.')
    parser.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'))
    parser.add_argument('--paired-raw',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'))
    parser.add_argument('--output',type=Path,default=Path('reports/f8/real_run'))
    parser.add_argument('--download',action='store_true',help='Download immutable pinned original GitHub sources')
    args = parser.parse_args()
    if args.download:
        download_source(SOURCE_URL,args.adjusted,SOURCE_BLOB_SHA)
        download_source(RAW_SOURCE_URL,args.paired_raw,RAW_SOURCE_GIT_BLOB_SHA)
    result=run(args.adjusted,args.paired_raw,args.output)
    print(json.dumps({'status':result['status'],'report':str(args.output/'python_real_e2e.json'),
                      'holdout_scored':result['holdout_2025_2026_scored']},indent=2))


if __name__ == '__main__':
    main()

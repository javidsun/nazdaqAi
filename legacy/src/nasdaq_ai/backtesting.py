"""F5: research-only, time-safe long/cash OPEN-to-OPEN economic backtest.

Predictions from F3/F4 are made AFTER session t close; earliest fill t+1 open.
For horizon h, exit at t+h+1 open (after h complete sessions). This
execution return differs from F2's close[t] to close[t+h] classification.
Never load/use final holdout OHLCV for any fill or P&L figure.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from nasdaq_ai.features import sha256

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / 'configs' / 'f5_backtest.yml'
MODELS = ('always_up', 'always_down', 'unconditional', 'logistic', 'xgboost', 'lightgbm')


def load_config(path: Path = DEFAULT_CONFIG) -> dict:
    obj = yaml.safe_load(path.read_text(encoding='utf-8'))
    m, execution = obj['metadata'], obj['execution']
    if (m['horizons_sessions'] != [1, 3, 5] or not m['research_only'] or
        not m['no_final_holdout_scoring'] or m['data_kind_required'] != 'synthetic' or
        m['auto_model_promotion'] is not False or
        obj['strategy']['auto_choose_winner'] is not False or
        tuple(obj['strategy']['candidates']) != MODELS):
        raise ValueError('Unsafe F5 metadata/strategy policy')
    if (execution['signal_availability'] != 'after_session_close' or
        execution['entry'] != 'next_available_session_open' or
        execution['exit'] != 'open_after_h_full_sessions' or
        execution['mode'] != 'long_or_cash' or
        execution['prices'] != 'raw_unadjusted_or_synthetic_only' or
        execution['allow_shorting'] or execution['allow_leverage'] or
        not execution['allow_fractional_shares'] or
        execution['allow_same_open_exit_and_reentry'] or
        not 0 <= execution['probability_threshold'] <= 1 or
        execution['starting_cash'] <= 0 or
        execution['order_fee_bps'] < 0 or execution['per_side_slippage_bps'] < 0):
        raise ValueError('Unsafe F5 execution policy')
    return obj


def read_bars(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype={'date': str})
    req = ['date', 'open', 'high', 'low', 'close', 'volume']
    if any(c not in frame.columns for c in req):
        raise ValueError('OHLCV schema missing')
    frame = frame[req].copy()
    if (len(frame) < 5 or frame.isna().any().any() or frame['date'].duplicated().any()
        or not frame.date.is_monotonic_increasing):
        raise ValueError('Invalid bars/date ordering')
    dates = pd.to_datetime(frame['date'], format='%Y-%m-%d', errors='coerce')
    if dates.isna().any() or not dates.is_monotonic_increasing:
        raise ValueError('Bad session dates')
    for col in req[1:]:
        frame[col] = pd.to_numeric(frame[col], errors='raise')
        if not np.isfinite(frame[col]).all():
            raise ValueError('Nonfinite OHLCV')
    if ((frame[['open','high','low','close']] <= 0).any().any() or
        (frame['volume'] < 0).any() or
        (frame['high'] < frame[['open', 'close', 'low']].max(axis=1)).any() or
        (frame['low'] > frame[['open', 'close', 'high']].min(axis=1)).any()):
        raise ValueError('Impossible OHLCV bars')
    return frame


def verify_research_inputs(f2_dir: Path, f3_dir: Path, f4_dir: Path,
                           price_csv: Path, h: int) -> tuple[pd.DataFrame, str]:
    f2 = json.loads((f2_dir/'f2_report.json').read_text(encoding='utf-8'))
    f3 = json.loads((f3_dir/'f3_report.json').read_text(encoding='utf-8'))
    f4 = json.loads((f4_dir/'f4_report.json').read_text(encoding='utf-8'))
    if (f2['price_basis'] != 'synthetic' or f4['source_data_kind'] != 'synthetic' or
        f3['source_data_kind'] != 'synthetic' or
        f2['source_sha256'] != sha256(price_csv) or
        f3['source_f2_report_sha256'] != sha256(f2_dir/'f2_report.json') or
        f4['f2_report_sha256'] != sha256(f2_dir/'f2_report.json') or
        f4['f3_report_sha256'] != sha256(f3_dir/'f3_report.json') or
        f4['f3_config_sha256'] != sha256(ROOT/'configs/f3_baselines.yml') or
        f4['f4_config_sha256'] != sha256(ROOT/'configs/f4_challengers.yml') or
        f4['feature_catalog_sha256'] != sha256(ROOT/'configs/feature_catalog.yml') or
        f4['holdout_scored'] is not False or
        f3['final_holdout_scored'] is not False or f4['model_selection_allowed'] is not False):
        raise ValueError('Research provenance mismatch or real/holdout leakage')
    for name, source, expected in [
        ('f3', f3_dir/f'f3_dev_predictions_h{h}.csv',
         f3['inputs_and_outputs_sha256'][f'h{h}']['predictions_sha256']),
        ('f4', f4_dir/f'f4_dev_predictions_h{h}.csv',f4['prediction_sha256'][f'h{h}']),
    ]:
        if sha256(source) != expected:
            raise ValueError(f'{name} predictions modified since F3/F4')
    a = pd.read_csv(f3_dir/f'f3_dev_predictions_h{h}.csv', dtype={'date':str,'target_end_session':str})
    b = pd.read_csv(f4_dir/f'f4_dev_predictions_h{h}.csv', dtype={'date':str,'target_end_session':str})
    keys = ['date','target_end_session','target','fold']
    if a.date.duplicated().any() or b.date.duplicated().any():
        raise ValueError('Duplicate signal session')
    p = a.merge(b, how='inner',on=keys,validate='one_to_one')
    if len(p)!=len(a) or len(p)!=len(b) or any(c not in p for c in MODELS):
        raise ValueError('Signal panels do not align')
    holdout = f4['comparison'][f'h{h}']['first_holdout_session']
    if (len(p) < 1 or not p['date'].lt(holdout).all() or
        not p['target_end_session'].lt(holdout).all() or
        not p['date'].lt(p['target_end_session']).all()):
        raise ValueError('Prediction or target maturity crosses final holdout')
    for model in MODELS:
        v = pd.to_numeric(p[model], errors='raise')
        if not np.isfinite(v).all() or ((v<0)|(v>1)).any():
            raise ValueError(f'Invalid probabilities: {model}')
    return p.sort_values('date').reset_index(drop=True), holdout


def compute_max_drawdown(equity: list[float]) -> float:
    x=np.array(equity, dtype=float)
    if len(x)==0 or np.any(x<=0):
        raise ValueError('Invalid equity series')
    return float(np.min(x/np.maximum.accumulate(x)-1.0))


def simulate(bars: pd.DataFrame, signal: pd.DataFrame, *, model: str, horizon: int,
             first_holdout_session: str, initial: float = 10000., threshold: float=.6,
             fee_bps: float=1., slip_bps: float=2.) -> tuple[pd.DataFrame,pd.DataFrame,dict]:
    """Return ledger, round-trip trades and metrics; only OPEN prices < holdout.

    Signals are after prior day's close; no same-open exit/reentry.
    Fractional research shares, fixed all-in position, flat if no qualified signal.
    A new trade is allowed only when exit at open i+h remains < holdout.
    """
    if model not in MODELS or horizon not in (1,3,5):
        raise ValueError('Unregistered strategy/horizon')
    if not (initial >0 and 0 <= threshold <=1 and fee_bps>=0 and slip_bps>=0):
        raise ValueError('Invalid economic parameters')
    safe = bars.loc[bars.date < first_holdout_session].reset_index(drop=True).copy()
    if len(safe) < horizon + 3 or not set(signal.date).issubset(set(safe.date)):
        raise ValueError('Invalid time-safe market/signal coverage')
    if not signal.target_end_session.lt(first_holdout_session).all():
        raise ValueError('Label maturity crosses final holdout')
    if signal.date.duplicated().any():
        raise ValueError('Duplicate signals')
    by_date = {str(r.date): float(getattr(r,model)) for r in signal.itertuples()}
    # Start the common benchmark at first next-session open eligible for any signal.
    date_to_idx={str(d):i for i,d in enumerate(safe.date)}
    first_signal=min(signal.date)
    start=date_to_idx[first_signal]+1
    end=len(safe)-1
    if start>=end:
        raise ValueError('No safe evaluation sessions')
    # All-in benchmark with exactly the same execution friction and dates.
    b_entry=float(safe.iloc[start]['open'])*(1+slip_bps/10000)
    b_qty=initial/(b_entry*(1+fee_bps/10000))
    b_exit=float(safe.iloc[end]['open'])*(1-slip_bps/10000)
    b_end=b_qty*b_exit*(1-fee_bps/10000)
    cash=initial
    qty=0.0
    active=None
    trades=[]
    records=[]
    skipped_short=0
    attempts=0
    for idx in range(start, end+1):
        bar=safe.iloc[idx]
        day=str(bar.date)
        mid=float(bar['open'])
        event='HOLD_CASH' if qty==0 else 'HOLD_LONG'
        if active is not None and idx==active['exit_idx']:
            exit_fill=mid*(1-slip_bps/10000)
            gross=qty*exit_fill
            fee=gross*fee_bps/10000
            net=gross-fee
            entry_cost=active['entry_cost']
            trades.append({
                'model':model,'horizon_sessions':horizon,
                'signal_session':active['signal_session'], 'signal_probability':active['probability'],
                'entry_session':active['entry_session'],'exit_session':day,
                'entry_open_mid':active['entry_mid'],'entry_fill':active['entry_fill'],
                'exit_open_mid':mid,'exit_fill':exit_fill,'shares':qty,
                'entry_fee':active['entry_fee'],'exit_fee':fee,
                'pnl_net':net-entry_cost,'return_on_allocated_capital':net/entry_cost-1,
                'costs_vs_mid':active['entry_slippage_cost'] + (qty*(mid-exit_fill)) + fee + active['entry_fee'],
            })
            cash=net
            qty=0.0
            active=None
            event='EXIT'
        elif active is None and idx<end:
            # Only prior close signal is available at today's OPEN.
            prior_day=str(safe.iloc[idx-1].date)
            p=by_date.get(prior_day)
            if p is not None and p>=threshold:
                attempts+=1
                exit_idx=idx+horizon
                if exit_idx >= len(safe):
                    skipped_short+=1
                else:
                    fill=mid*(1+slip_bps/10000)
                    invested=cash
                    shares=cash/(fill*(1+fee_bps/10000))
                    entry_fee=shares*fill*fee_bps/10000
                    qty=shares
                    cash=0.0
                    active={'exit_idx':exit_idx,'entry_mid':mid,
                        'entry_fill':fill,'entry_fee':entry_fee,'entry_cost':invested,
                        'entry_slippage_cost':shares*(fill-mid),
                        'entry_session':day,'signal_session':prior_day,'probability':p}
                    event='ENTER'
        equity=cash+qty*mid
        benchmark_equity=b_qty*mid if idx<end else b_end
        if idx==start:
            # Benchmark and strategy both begin at the same first executable OPEN.
            pass
        records.append({'date':day,'event':event,'cash':cash,'shares':qty,
            'open_mid':mid,'equity_at_open':equity,'benchmark_equity_at_open':benchmark_equity,
            'active_exit_session':str(safe.iloc[active['exit_idx']].date) if active else ''})
    if active is not None or qty !=0:
        raise ValueError('Position not liquidated before holdout')
    ledger=pd.DataFrame.from_records(records)
    trade_df=pd.DataFrame.from_records(trades, columns=[
        'model','horizon_sessions','signal_session','signal_probability','entry_session','exit_session',
        'entry_open_mid','entry_fill','exit_open_mid','exit_fill','shares',
        'entry_fee','exit_fee','pnl_net','return_on_allocated_capital','costs_vs_mid'])
    net_return=cash/initial-1
    total_costs=float(trade_df['costs_vs_mid'].sum()) if len(trade_df) else 0.0
    metrics={
        'model':model,'horizon_sessions':horizon,'eval_start_open_session':str(safe.iloc[start].date),
        'eval_end_open_session':str(safe.iloc[end].date),'last_allowed_session_before_holdout':str(safe.iloc[end].date),
        'signals_available':int(len(signal)), 'eligible_signal_attempts':attempts,
        'skipped_insufficient_pre_holdout_exit_bars':skipped_short,
        'round_trips':int(len(trade_df)),'starting_cash':initial,'final_cash':float(cash),
        'net_return':float(net_return),'buy_hold_net_return':float(b_end/initial-1),
        'excess_return_vs_buy_hold':float(net_return-(b_end/initial-1)),
        'maximum_drawdown':compute_max_drawdown(ledger.equity_at_open.tolist()),
        'buy_hold_maximum_drawdown':compute_max_drawdown(ledger.benchmark_equity_at_open.tolist()),
        'win_rate_of_closed_trades':float((trade_df.pnl_net>0).mean()) if len(trade_df) else None,
        'estimated_strategy_transaction_costs':total_costs,
        'market_profitability_verified':False,'synthetic_fixture_only':True,
        'retrained_models_during_backtest':False,'final_holdout_accessed':False,
        'forecast_target_vs_trade_return_basis_mismatch':'CLOSE_TO_CLOSE_LABEL_VS_NEXT_OPEN_TO_OPEN_AFTER_H',
    }
    return ledger,trade_df,metrics


def run(price_csv: Path, f2_dir: Path, f3_dir: Path, f4_dir: Path, output: Path,
        config_path: Path = DEFAULT_CONFIG) -> dict:
    conf=load_config(config_path)
    bars=read_bars(price_csv)
    execution=conf['execution']
    output.mkdir(parents=True, exist_ok=True)
    result={}
    hashes={}
    for h in (1,3,5):
        signals, holdout=verify_research_inputs(f2_dir,f3_dir,f4_dir,price_csv,h)
        per_model={}
        for m in MODELS:
            ledger,trades,stats=simulate(bars,signals,model=m,horizon=h,
                first_holdout_session=holdout,initial=float(execution['starting_cash']),
                threshold=float(execution['probability_threshold']),
                fee_bps=float(execution['order_fee_bps']),
                slip_bps=float(execution['per_side_slippage_bps']))
            file_base=f'h{h}_{m}'
            ledger.to_csv(output/f'{file_base}_ledger.csv',index=False,float_format='%.17g')
            trades.to_csv(output/f'{file_base}_trades.csv',index=False,float_format='%.17g')
            hashes[f'{file_base}_ledger']=sha256(output/f'{file_base}_ledger.csv')
            hashes[f'{file_base}_trades']=sha256(output/f'{file_base}_trades.csv')
            per_model[m]=stats
        result[f'h{h}']={'first_final_holdout_session':holdout,
                         'strategies':per_model,'champion_promoted':None}
    report={
        'phase':'F5','status':'OFFLINE_SYNTHETIC_ECONOMIC_SIMULATION_ONLY',
        'horizons_sessions':[1,3,5],'market_data_verified':False,
        'net_market_profitability_demonstrated':False,
        'final_holdout_scored':False,'paper_traded':False,
        'policy':conf, 'comparison':result,
        'source_sha256':{'market_bars':sha256(price_csv),'f2_report':sha256(f2_dir/'f2_report.json'),
          'f3_report':sha256(f3_dir/'f3_report.json'),'f4_report':sha256(f4_dir/'f4_report.json'),
          'config':sha256(config_path)},'result_files_sha256':hashes,
        'limitations':['Artificial price series and synthetic model predictions only',
          'No real QQQ ingestion/provider license verified','Not evidence of real profit',
          'End-of-day forecasts enter next open; exit on open after h full sessions',
          'Synthetic includes weekday sessions that may not match XNYS official calendar',
          'Fractional quantities are for research only','Transaction costs fixed, not calibrated to broker'],
    }
    (output/'f5_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return report


def main(argv: list[str] | None = None) -> None:
    ap=argparse.ArgumentParser(description='F5 time-safe synthetic backtest — not for live trading')
    ap.add_argument('--prices',type=Path,default=ROOT/'data/fixtures/qqq_f2_synthetic_82.csv')
    ap.add_argument('--f2-dir',type=Path,default=ROOT/'data/f2_synthetic_results')
    ap.add_argument('--f3-dir',type=Path,default=ROOT/'data/f3_synthetic_results')
    ap.add_argument('--f4-dir',type=Path,default=ROOT/'data/f4_synthetic_results')
    ap.add_argument('--output',type=Path,default=ROOT/'data/f5_synthetic_results')
    ap.add_argument('--config',type=Path,default=DEFAULT_CONFIG)
    args=ap.parse_args(argv)
    report=run(args.prices,args.f2_dir,args.f3_dir,args.f4_dir,args.output,args.config)
    print('F5:',report['status'],'horizons=',report['horizons_sessions'])

if __name__ == '__main__':
    main()

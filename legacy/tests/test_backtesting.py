"""Independent F5 tests, including execution and holdout leakage failures."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from nasdaq_ai.backtesting import (ROOT, MODELS, compute_max_drawdown,
    read_bars, simulate, load_config, verify_research_inputs, run)


def bars(n: int=12, open_price: float=100.):
    ds=pd.bdate_range('2026-01-05',periods=n).strftime('%Y-%m-%d')
    return pd.DataFrame({'date':ds,'open':[open_price]*n,'high':[open_price+1]*n,
                         'low':[open_price-1]*n,'close':[open_price]*n,'volume':[1000]*n})


def signals(price: pd.DataFrame, horizon: int, p: float=0.9):
    rows=[]
    for i in range(0,len(price)-horizon):
        row={'date':price.date.iloc[i], 'target_end_session':price.date.iloc[i+horizon],
             'target':0,'fold':1}
        row.update({name:p for name in MODELS})
        rows.append(row)
    return pd.DataFrame(rows)


def test_flat_prices_net_cost_losses_are_not_inflated():
    x=bars()
    # Restrict signal sample to fully pre-holdout maturity.
    s=signals(x,1)
    led, trades, stats=simulate(x,s,model='logistic',horizon=1,
         first_holdout_session='2026-02-01', initial=10000, threshold=.6,
         fee_bps=10, slip_bps=20)
    assert len(trades)>0
    assert (trades.pnl_net<0).all()
    assert 0<stats['estimated_strategy_transaction_costs']
    assert stats['net_return']<0 and stats['buy_hold_net_return']<0
    assert float(led.cash.iloc[-1])==pytest.approx(stats['final_cash'])
    assert (led.cash>=0).all() and (led.shares>=0).all()
    assert not np.isnan(led.equity_at_open).any()
    assert led.shares.iloc[-1]==0
    assert all(led.loc[led.event=='ENTER','date'].isin(x.date[1:]))


def test_no_trade_stays_cash_and_benchmark_is_independent():
    x=bars()
    s=signals(x,1,p=.2)
    _, trades, stats=simulate(x,s,model='xgboost',horizon=1,
         first_holdout_session='2026-02-01',initial=10000)
    assert trades.empty
    assert stats['net_return']==0
    assert stats['round_trips']==0
    assert stats['win_rate_of_closed_trades'] is None
    assert stats['buy_hold_net_return']<0


def test_horizon_exit_after_full_h_sessions_and_no_reentry_on_exit_bar():
    x=bars(12)
    s=signals(x,3)
    led,trades,stats=simulate(x,s,model='logistic',horizon=3,
                              first_holdout_session='2026-02-01',fee_bps=0,slip_bps=0)
    assert len(trades)>=1
    entry_date=trades.entry_session.iloc[0]
    exit_date=trades.exit_session.iloc[0]
    dates=x.date.tolist()
    assert dates.index(exit_date)-dates.index(entry_date)==3
    assert stats['net_return']==pytest.approx(0.)
    assert not (led.loc[led.event=='EXIT','event']=='ENTER').any()


def test_cannot_use_last_signals_without_known_pre_holdout_exit():
    x=bars(12)
    s=signals(x,5)
    # Holdout last date; some signal labels mature before it, but trade exit does not.
    boundary=x.date.iloc[-1]
    s=s[(s.target_end_session<boundary) & (s.date==x.date.iloc[5])]
    ledger,trades,stats=simulate(x,s,model='logistic',horizon=5,
                                 first_holdout_session=boundary,fee_bps=0,slip_bps=0)
    assert stats['skipped_insufficient_pre_holdout_exit_bars']>0
    assert (trades.exit_session<boundary).all()
    assert (ledger.date<boundary).all()


def test_modifying_holdout_prices_has_no_effect_on_results():
    x=bars(12)
    s=signals(x,3)
    boundary=x.date.iloc[10]
    s=s[s.target_end_session<boundary].copy()
    _,a,first=simulate(x,s,model='logistic',horizon=3,
                        first_holdout_session=boundary)
    y=x.copy()
    y.loc[y.date>=boundary,['open','high','low','close']]=[999,1000,998,999]
    _,b,second=simulate(y,s,model='logistic',horizon=3,
                         first_holdout_session=boundary)
    assert first==second
    pd.testing.assert_frame_equal(a,b)


def test_open_not_same_day_close_and_signal_next_session_only():
    x=bars(12)
    x.loc[1,'open']=120
    x.loc[1,'high']=121
    x.loc[1,'low']=99
    s=signals(x,1)
    _,trades,_=simulate(x,s,model='logistic',horizon=1,
                         first_holdout_session='2026-02-01',fee_bps=0,slip_bps=0)
    assert trades.entry_session.iloc[0]==x.date.iloc[1]
    assert trades.entry_open_mid.iloc[0]==120
    assert trades.entry_open_mid.iloc[0]!=x.close.iloc[0]


def test_bad_signal_maturity_fails_closed():
    x=bars(12)
    s=signals(x,5)
    boundary=x.date.iloc[9]
    with pytest.raises(ValueError, match='maturity'):
        simulate(x,s,model='logistic',horizon=5,first_holdout_session=boundary)


def test_costs_reduce_net_returns_vs_cost_free():
    x=bars(12)
    s=signals(x,1)
    _,_,free=simulate(x,s,model='logistic',horizon=1,
                      first_holdout_session='2026-02-01',fee_bps=0,slip_bps=0)
    _,_,with_cost=simulate(x,s,model='logistic',horizon=1,
                           first_holdout_session='2026-02-01',fee_bps=10,slip_bps=20)
    assert with_cost['net_return'] < free['net_return']
    assert with_cost['buy_hold_net_return'] < free['buy_hold_net_return']


def test_ledger_drawdown():
    assert compute_max_drawdown([100,110,88,100])==pytest.approx(-.2)
    with pytest.raises(ValueError):
        compute_max_drawdown([100,0])


def test_reject_bad_bars(tmp_path):
    x=bars()
    x.loc[5,'high']=90
    path=tmp_path/'bad.csv'; x.to_csv(path,index=False)
    with pytest.raises(ValueError,match='Impossible'):
        read_bars(path)
    x=bars();x.loc[3,'date']=x.loc[2,'date']
    x.to_csv(path,index=False)
    with pytest.raises(ValueError,match='ordering'):
        read_bars(path)


def test_reject_unsafe_config(tmp_path):
    import yaml
    conf=load_config()
    conf['execution']['allow_leverage']=True
    path=tmp_path/'invalid.yml'
    path.write_text(yaml.safe_dump(conf))
    with pytest.raises(ValueError,match='Unsafe'):
        load_config(path)


def test_real_or_modified_fixture_not_accepted(tmp_path):
    fixture=ROOT/'data/fixtures/qqq_f2_synthetic_82.csv'
    x=fixture.read_text()
    tampered=tmp_path/'tampered.csv'
    tampered.write_text(x.replace('105000','105001',1))
    with pytest.raises(ValueError,match='provenance|mismatch'):
        verify_research_inputs(ROOT/'data/f2_synthetic_results',
           ROOT/'data/f3_synthetic_results',ROOT/'data/f4_synthetic_results',tampered,1)


def test_f3_and_f4_prediction_hashes_verified():
    source=ROOT/'data/fixtures/qqq_f2_synthetic_82.csv'
    preds,boundary=verify_research_inputs(ROOT/'data/f2_synthetic_results',
         ROOT/'data/f3_synthetic_results',ROOT/'data/f4_synthetic_results',source,3)
    assert len(preds)>0
    assert preds.target_end_session.lt(boundary).all()


def test_full_pipeline_report_is_deterministic_and_no_profit_promotion(tmp_path):
    kwargs={'price_csv':ROOT/'data/fixtures/qqq_f2_synthetic_82.csv',
            'f2_dir':ROOT/'data/f2_synthetic_results',
            'f3_dir':ROOT/'data/f3_synthetic_results',
            'f4_dir':ROOT/'data/f4_synthetic_results'}
    result=run(**kwargs,output=tmp_path/'first')
    result2=run(**kwargs,output=tmp_path/'second')
    assert result==result2
    assert (tmp_path/'first/f5_report.json').read_bytes()==(tmp_path/'second/f5_report.json').read_bytes()
    assert len(result['result_files_sha256'])==36
    assert result['market_data_verified'] is False
    assert result['net_market_profitability_demonstrated'] is False
    assert result['final_holdout_scored'] is False
    for h in (1,3,5):
        assert result['comparison'][f'h{h}']['champion_promoted'] is None

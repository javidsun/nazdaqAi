from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from nasdaq_ai.g3_metrics import (risk_metrics,probability_metrics,
                                   trade_diagnostics,benchmark_curve,evaluate)


def _equity():
    return pd.DataFrame({'date':['2022-01-03','2022-01-04','2022-01-05'],
     'cash':[0.,0.,0.], 'shares':[1.,1.,1.],
     'open_price':[100.,110.,105.], 'equity':[100.,110.,105.]})


def test_known_daily_returns_drawdown_and_net():
    r=risk_metrics(_equity(),capital=100.)
    assert r['net_return']==pytest.approx(.05)
    assert r['net_profit_usd']==5
    assert r['max_drawdown']==pytest.approx(105/110-1)
    assert r['sessions']==3
    assert r['invested_sessions']==3
    assert r['annual_linked_returns']['2022']['linked_return']==pytest.approx(.05)
    assert r['annualized_sharpe_rf0'] is not None


def test_reject_false_capital_ledger_and_nonfinite():
    frame=_equity()
    frame.loc[1,'equity']=999
    with pytest.raises(ValueError,match='Cash'):
        risk_metrics(frame)
    frame=_equity(); frame.loc[1,'equity']=np.inf
    with pytest.raises(ValueError,match='NaN'):
        risk_metrics(frame)


def test_holdout_is_closed_on_equity():
    frame=_equity();frame.loc[2,'date']='2025-01-02'
    with pytest.raises(ValueError,match='holdout'):
        risk_metrics(frame)


def test_probability_perfect_calibration_and_brier():
    p=pd.DataFrame({'date':[f'2022-01-{i:02d}' for i in range(1,21)],
                    'target_end_session':[f'2022-02-{i:02d}' for i in range(1,21)],
                    'target':[0,1]*10,'forecast':[0,1]*10})
    r=probability_metrics(p,'forecast')
    assert r['brier']==0
    assert r['expected_calibration_error_10_bins']==0
    assert r['roc_auc']==1
    assert r['accuracy_at_0_5']==1
    assert sum(x['count'] for x in r['reliability_bins'])==20


def test_probability_reject_out_of_range_and_holdout():
    p=pd.DataFrame({'date':['2020-01-02']*20,
                    'target_end_session':['2020-01-03']*20,
                    'target':[0,1]*10,'forecast':[.5]*20})
    p.loc[0,'forecast']=1.01
    with pytest.raises(ValueError,match='invalid probability'):
        probability_metrics(p,'forecast')
    p.loc[0,'forecast']=.5;p.loc[0,'target_end_session']='2026-03-02'
    with pytest.raises(ValueError,match='holdout'):
        probability_metrics(p,'forecast')


def test_trades_profit_factor_and_identity():
    t=pd.DataFrame({'entry_equity':[100,100], 'exit_equity':[110,95],
                    'net_return':[.1,-.05]})
    d=trade_diagnostics(t)
    assert d['profit_factor']==pytest.approx(2)
    assert d['win_rate']==.5
    assert d['trades']==2
    t.loc[0,'net_return']=0.2
    with pytest.raises(ValueError,match='inconsistency'):
        trade_diagnostics(t)


def test_buyhold_curve_exact_dividend_eligibility():
    dates=['2020-01-02','2020-01-03','2020-01-06','2020-01-07']
    bars=pd.DataFrame({'date':dates,'open':[100.,100.,105.,100.],
          'dividend_estimated_at_ex_date':[0.,1.,2.,3.]}).set_index('date')
    p=pd.DataFrame({'date':['2020-01-02']})
    eq=benchmark_curve(bars,p,fee_bps=0,slippage_bps=0)
    # Buy at Jan 3 open; Jan 3 $1 dividend NOT entitled; Jan 6 +2, Jan 7 +3.
    assert eq.equity.tolist()==pytest.approx([10000,10700,10500])
    assert eq.iloc[-1].shares==0
    assert eq.iloc[-1].cash==pytest.approx(10500)


def test_no_fabricated_report_when_source_missing(tmp_path):
    out=tmp_path/'g3.json'
    r=evaluate(tmp_path/'none-report.json',tmp_path/'none-a.csv',tmp_path/'none-b.csv',out)
    assert r['status']=='BLOCKED_SOURCE_OR_EVIDENCE'
    assert r['promotion_to_continuous_learning']=='BLOCKED'
    assert r['horizons']=={}
    assert 'missing_source_adjusted' in r['issues']
    assert out.exists() and json.loads(out.read_text())['status'].startswith('BLOCKED')


def test_bootstrap_alignment_and_comparator():
    from nasdaq_ai.g3_metrics import paired_return_bootstrap
    base=pd.DataFrame({'date':[f'2022-01-{i:02d}' for i in range(1,29)],
                       'equity':[10000*(1.01**i) for i in range(1,29)]})
    stronger=base.copy();stronger['equity']=[10000*(1.02**i) for i in range(1,29)]
    r=paired_return_bootstrap(stronger,base,block_size=5,resamples=150)
    assert r['lower_exceeds_zero']
    assert r['daily_mean_excess']>0
    with pytest.raises(ValueError,match='identical'):
        paired_return_bootstrap(stronger.iloc[::-1].reset_index(drop=True),base,block_size=5,resamples=150)


def test_full_g3_evaluator_positive_gate_path_is_exercised_with_only_synthetic_data(tmp_path, monkeypatch):
    """G2 evidence check is monkeypatched ONLY in test, never weakened in code."""
    from scripts import release_gate
    from nasdaq_ai import dual_source_backtest
    import nasdaq_ai.g3_metrics as g3
    all_dates=pd.bdate_range('2020-01-02', periods=52).strftime('%Y-%m-%d').tolist()
    executable=pd.DataFrame({'date':all_dates,'open':[100.]*52,
                              'dividend_estimated_at_ex_date':[0.]*52}).set_index('date')
    signals=all_dates[0:35]
    eqdates=all_dates[1:]
    empty_ledger=pd.DataFrame(columns=['signal_date','entry_date','exit_date','entry_equity','exit_equity','net_return'])
    no_trade_equity=pd.DataFrame({'date':eqdates,'cash':[10000.]*len(eqdates),
                                  'shares':[0.]*len(eqdates),
                                  'open_price':[100.]*len(eqdates),
                                  'equity':[10000.]*len(eqdates)})
    for h in (1,3,5):
        preds=pd.DataFrame({'date':signals,'target':([0,1]*18)[:35],
               'target_end_session':[all_dates[i+h+1] for i in range(35)],
               'fold_year':[2020]*35})
        for m in ('always_up','unconditional','logistic','xgboost','lightgbm'):
            preds[m]=(.7 if m!='always_up' else 1.)
            empty_ledger.to_csv(tmp_path/f'trades_h{h}_{m}.csv',index=False)
            no_trade_equity.to_csv(tmp_path/f'equity_h{h}_{m}.csv',index=False)
        preds.to_csv(tmp_path/f'predictions_h{h}.csv',index=False)
    byh={}
    for h in (1,3,5):
        byh[f'h{h}']={'models':{m:{'backtest':{'net_profit':0.,'max_drawdown':0.,'round_trips':0}}
                      for m in ('always_up','unconditional','logistic','xgboost','lightgbm')},
                      'benchmark':{'capital_end':9994.0009}}
    report=tmp_path/'python_real_e2e.json'
    report.write_text(json.dumps({'results':byh}))
    monkeypatch.setattr(release_gate,'check',lambda *a,**kw:{'research_gate_status':'PASS_PINNED_PUBLIC_RESEARCH_ONLY',
                        'real_python_run_approved':True,'issues':[]})
    monkeypatch.setattr(dual_source_backtest,'reconcile',lambda *a,**kw:(None,executable,{}))
    # Match benchmark correctly, not approximated from rounded presentation text.
    end=g3.benchmark_curve(executable,pd.read_csv(tmp_path/'predictions_h1.csv')).equity.iloc[-1]
    for h in (1,3,5):byh[f'h{h}']['benchmark']['capital_end']=float(end)
    report.write_text(json.dumps({'results':byh}))
    (tmp_path/'a').write_bytes(b'synthetic_a')
    (tmp_path/'b').write_bytes(b'synthetic_b')
    result=g3.evaluate(report,tmp_path/'a',tmp_path/'b',tmp_path/'g3.json')
    assert result['status']=='DEV_SCORED_NOT_EDGE_CERTIFIED'
    assert result['any_candidate_meets_development_gate'] is False
    assert result['promotion_to_continuous_learning'].startswith('BLOCKED')
    assert result['final_holdout_2025_2026_scored'] is False
    assert len(result['horizons'])==3
    assert result['horizons']['h3']['models']['logistic']['probability']['samples']==35


def test_bonferroni_two_sided_tail_probability_and_coverage():
    from nasdaq_ai.g3_metrics import paired_return_bootstrap
    dates=[f'2022-01-{i:02d}' for i in range(1,29)]
    c=pd.DataFrame({'date':dates,'equity':[10000*(1.012**i) for i in range(1,29)]})
    b=pd.DataFrame({'date':dates,'equity':[10000*(1.011**i) for i in range(1,29)]})
    r=paired_return_bootstrap(c,b,block_size=5,resamples=200,
                              familywise_alpha=0.05,comparisons=9)
    assert r['tail_probability']==pytest.approx(0.05/18)
    assert r['confidence_coverage_familywise']==pytest.approx(0.95)
    assert r['lower_bonferroni_percentile']<=r['daily_mean_excess']<=r['upper_bonferroni_percentile']

"""Regression coverage for G3.3 *historical* secondary replay limitations."""
import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from nasdaq_ai.real_e2e import replay_ledger

ROOT=Path(__file__).resolve().parents[1]
MOD=ROOT/'scripts/g3_3_secondary_economic_audit.py'
spec=importlib.util.spec_from_file_location('g33_audit_module',MOD)
g33=importlib.util.module_from_spec(spec)
spec.loader.exec_module(g33)


def test_reconstruct_pinned_missing_cash_event_and_original_full_portfolio():
    prices,meta=g33.reconstruct_open_div_from_g3(ROOT/'reports/g3/run_20261017T212507_8119')
    assert prices.index.min()=='2020-01-02'
    assert prices.index.max()=='2024-12-31'
    assert list(prices.index)[-1] < '2025-01-01'
    assert prices.at['2023-12-18','dividend_estimated_at_ex_date']==pytest.approx(.808017798158,rel=1e-9)
    assert meta['dividend_ex_date_events']==20
    assert meta['days_without_historical_position_coverage']==['2020-01-03','2023-12-18','2024-12-31']
    path=ROOT/'reports/g3/run_20261017T212507_8119'
    pred=pd.read_csv(path/'predictions_h5.csv')
    _,eq,_=replay_ledger(prices,pred,'logistic',5)
    original=pd.read_csv(path/'equity_h5_logistic.csv')
    assert np.max(np.abs(eq.equity-original.equity))<1e-6


def test_three_accounting_engines_agree_for_new_ablated_candidate():
    prices,_=g33.reconstruct_open_div_from_g3(ROOT/'reports/g3/run_20261017T212507_8119')
    predictions=pd.read_csv(ROOT/'reports/g3_2/real_source_feature_ablation/predictions_h5_xgboost_drop_return_3d.csv')
    _,ledger,report=g33.replay_ledger(prices,predictions,'xgboost',5)
    third=g33.third_engine(prices,predictions,'xgboost',5)
    assert np.max(np.abs(ledger.equity-third.equity))<1e-6
    assert report['net_profit']==pytest.approx(23307.380491194846,abs=1e-5)


def test_fail_closed_missing_history_and_dividend_disagreement(tmp_path):
    p=ROOT/'reports/g3/run_20261017T212507_8119'
    with pytest.raises(ValueError,match='Expected precisely 18'):
        g33.reconstruct_open_div_from_g3(tmp_path)
    assert g33._anchor_div('2023-12-15','2023-12-18')>.80


def test_statistics_familywise_max_rather_than_best_of_72():
    rng=np.random.default_rng(1)
    diff=rng.normal(0.,0.01,size=(72,1257))
    b=g33.simultaneous_max_bootstrap(diff,reps=2000,block=20,seed=42)
    assert b['resamples']==2000
    assert b['familywise_one_sided_95pct_max_centered_bootstrap_critical_daily_excess']>0
    with pytest.raises(ValueError,match='frozen 72-member'):
        g33.simultaneous_max_bootstrap(diff[:71],reps=2000)

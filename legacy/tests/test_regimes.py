"""F7R causal risk-off gate tests; all prices here are synthetic fixtures."""
from __future__ import annotations
import numpy as np
import pandas as pd
import pytest
from nasdaq_ai.regimes import RegimeConfig,calculate_regimes,gated_signals,compare_on_existing_predictions


def _frame(n=180):
    d=pd.bdate_range('2020-01-01',periods=n).strftime('%Y-%m-%d')
    vals=100*np.exp(np.cumsum(np.r_[0, np.full(n-1,.001)]))
    return pd.DataFrame({'close':vals},index=pd.Index(d,name='date'))


def test_warmup_refuses_entry():
    x=calculate_regimes(_frame())
    assert x.risk_off.iloc[0]
    assert x.regime.iloc[0]=='WARMUP'
    assert not x.risk_off.iloc[-1]


def test_stress_detection_from_data_no_future():
    bars=_frame()
    p=bars.close.to_numpy(copy=True)
    p[90:100] *= np.linspace(1,.78,10)
    p[100:] *= .77
    bars['close']=p
    x=calculate_regimes(bars)
    assert (x.loc[lambda z:z.index>='2020-05-01','risk_off']).any()
    assert x.regime.isin(['DRAWDOWN_STRESS','VOLATILITY_STRESS']).any()
    # Historical state must be invariant under future price changes.
    later=bars.copy()
    later.iloc[120:,0] *= 1.5
    other=calculate_regimes(later)
    pd.testing.assert_frame_equal(x.iloc[:120],other.iloc[:120])


def test_policy_preserves_probabilities_and_abstains():
    states=calculate_regimes(_frame())
    dates=list(states.index[[20,100]])
    predictions=pd.DataFrame({'date':dates,'target_end_session':list(states.index[[23,103]]),
                              'logistic':[.7,.7]})
    result=gated_signals(predictions,states,'logistic')
    assert result['logistic'].to_list()==[.7,.7]
    assert result['logistic_gated'].to_list()==[0.,.7]
    assert 'logistic_gated' not in predictions


def test_missing_state_fails_closed():
    states=calculate_regimes(_frame())
    predictions=pd.DataFrame({'date':['2021-01-01'],'target_end_session':['2021-01-06'],'logistic':[.9]})
    with pytest.raises(ValueError,match='No regime evidence'):
        gated_signals(predictions,states,'logistic')


def test_locked_holdout_rejected():
    states=calculate_regimes(_frame())
    p=pd.DataFrame({'date':['2025-01-02'],'target_end_session':['2025-01-03'],'logistic':[.9]})
    with pytest.raises(ValueError,match='Locked holdout'):
        gated_signals(p,states,'logistic')


def test_invalid_config_rejected():
    with pytest.raises(ValueError):RegimeConfig(vol_short=60,vol_long=20)
    with pytest.raises(ValueError):RegimeConfig(stress_drawdown=0.2)


def test_invalid_sorted_data():
    b=_frame().iloc[::-1]
    with pytest.raises(ValueError,match='sorted'):
        calculate_regimes(b)


def test_gate_no_trade_and_same_open_prohibited():
    from nasdaq_ai.dual_source_backtest import simulate
    ix=['2020-01-02','2020-01-03','2020-01-06','2020-01-07','2020-01-08']
    bars=pd.DataFrame({'open':[100,100,110,109,109], 'dividend_estimated_at_ex_date':0.},index=pd.Index(ix,name='date'))
    states=pd.DataFrame({'risk_off':[True,False,False,False,False]},index=pd.Index(ix,name='date'))
    pred=pd.DataFrame({'date':['2020-01-02'],'target_end_session':['2020-01-03'],'logistic':[.99]})
    guarded=gated_signals(pred,states,'logistic')
    raw=simulate(bars,pred,'logistic',1,fee_bps=0,slippage_bps=0)
    blocked=simulate(bars,guarded,'logistic_gated',1,fee_bps=0,slippage_bps=0)
    assert raw['round_trips']==1 and raw['capital_end']>10000
    assert blocked['round_trips']==0 and blocked['capital_end']==10000


def test_integration_entry_gate_compares_same_price_basis():
    # Existing forecasts and reconstructed execution OHLC remain independent.
    from nasdaq_ai.regimes import compare_on_existing_predictions
    bars=_frame(280)
    adj=bars.copy()
    raw=pd.DataFrame({'open':bars.close.to_numpy(), 'dividend_estimated_at_ex_date':0.},index=bars.index)
    days=list(bars.index)
    # Mature forecast dates in development, with a fixed probability.
    pred={}
    for h in (1,3,5):
        pred[h]=pd.DataFrame({'date':days[65:-h-1],
                              'target_end_session':days[65+h:-1],
                              'logistic':0.65})
    report=compare_on_existing_predictions(adj,raw,pred,models=('logistic',))
    assert report['holdout_scored'] is False
    for h in (1,3,5):
        r=report['results'][f'h{h}']['models']['logistic']
        assert r['baseline']['capital_end'] == pytest.approx(r['regime_gated']['capital_end'])
        assert r['baseline']['round_trips'] == r['regime_gated']['round_trips']


def test_regime_detection_beyond_holdout_cannot_be_used_to_gate_holdout():
    states=calculate_regimes(_frame(200))
    p=pd.DataFrame({'date':['2020-01-02'],'target_end_session':['2025-01-03'],'logistic':[.9]})
    with pytest.raises(ValueError,match='Locked holdout'):
        gated_signals(p,states,'logistic')

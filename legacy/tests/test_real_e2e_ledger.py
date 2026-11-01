"""Offline accounting invariants: fixtures here are synthetic, never QQQ market evidence."""
import pandas as pd
import pytest
from nasdaq_ai.dual_source_backtest import simulate
from nasdaq_ai.real_e2e import replay_ledger, _assert_same_ledger, _verify_input


def fixture():
    ix=['2020-01-02','2020-01-03','2020-01-06','2020-01-07',
        '2020-01-08','2020-01-09','2020-01-10']
    bars=pd.DataFrame({'open':[100.,100.,110.,106.,108.,109.,115.],
                       'dividend_estimated_at_ex_date':[0.,0.,1.,0.,0.,0.,0.]},
                      index=pd.Index(ix,name='date'))
    pred=pd.DataFrame({'date':['2020-01-02','2020-01-07'],
                       'target_end_session':['2020-01-03','2020-01-08'],
                       'logistic':[.75,.65]})
    return bars,pred


@pytest.mark.parametrize('horizon',[1,3,5])
def test_independent_ledger_matches_original_for_horizons(horizon):
    bars,pred=fixture()
    baseline=simulate(bars,pred,'logistic',horizon)
    trades,equity,independent=replay_ledger(bars,pred,'logistic',horizon)
    _assert_same_ledger(baseline,independent)
    assert not equity.empty
    assert not trades.empty
    assert all(trades.entry_date>trades.signal_date)
    assert trades.exit_date.le('2020-01-10').all()


def test_dividend_entitlement_only_after_prior_close():
    bars,pred=fixture()
    trades,equity,result=replay_ledger(bars,pred.iloc[:1].copy(),'logistic',1,threshold=.5,fee_bps=0,slippage_bps=0)
    assert result['dividend_proxy_cash']==pytest.approx(100.)
    assert result['capital_end']==pytest.approx(11100.)
    assert result['round_trips']==1


def test_large_transposed_target_fails_closed():
    bars,pred=fixture()
    pred.loc[0,'target_end_session']='2025-01-03'
    with pytest.raises(ValueError,match='Holdout'):
        replay_ledger(bars,pred,'logistic',1)


def test_checksum_does_not_silently_accept_fixture():
    with pytest.raises(ValueError,match='not an exact pinned'):
        _verify_input(b'fixture,not_market_data\n','deadbeef','QQQ')


def test_accounting_divergence_blocks_research_release():
    bars,pred=fixture()
    orig=simulate(bars,pred,'logistic',1)
    _,_,independent=replay_ledger(bars,pred,'logistic',1)
    independent['capital_end']+=100
    with pytest.raises(AssertionError,match='ledger mismatch'):
        _assert_same_ledger(orig,independent)


def test_missing_rows_dont_default_to_future_price():
    bars,pred=fixture()
    pred.loc[0,'logistic']=float('nan')
    with pytest.raises(ValueError,match='probability'):
        replay_ledger(bars,pred,'logistic',1)


def test_no_trade_has_real_10k_cash_book():
    bars,pred=fixture()
    _,curve,ledger=replay_ledger(bars,pred,'logistic',1,threshold=.99)
    assert ledger['capital_end']==pytest.approx(10000.)
    assert ledger['max_drawdown']==0.
    assert all(curve.shares==0)

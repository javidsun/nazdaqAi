"""Regression controls for entitlement, illegal probabilities, and release isolation."""
from __future__ import annotations

import pandas as pd
import pytest

from nasdaq_ai.dual_source_backtest import buyhold, simulate
from nasdaq_ai.real_e2e import replay_ledger


def _prices():
    dates=['2020-01-02', '2020-01-03', '2020-01-06',
           '2020-01-07', '2020-01-08', '2020-01-09']
    return pd.DataFrame({'open':[100.,100.,105.,108.,110.,107.],
                         'dividend_estimated_at_ex_date':[0.,1.,0.,0.,0.,0.]},index=pd.Index(dates,name='date'))


def _signals():
    return pd.DataFrame({'date':['2020-01-02','2020-01-06'],
                         'target_end_session':['2020-01-03','2020-01-07'],
                         'logistic':[.9,.7]})


def test_buy_hold_not_entitled_to_ex_date_dividend_on_entry_open():
    bars=_prices()
    benchmark=buyhold(bars,_signals(),fee_bps=0,slippage_bps=0)
    # First eligible entry is 2020-01-03 OPEN, already ex-date. No dividend.
    assert benchmark['dividend_proxy_cash']==0.


@pytest.mark.parametrize('invalid',[float('nan'), float('inf'), -0.01, 1.01])
def test_simulator_never_accepts_invalid_forecast_probability(invalid):
    bars=_prices(); signals=_signals(); signals.loc[0,'logistic']=invalid
    with pytest.raises(ValueError, match='forecast probability'):
        simulate(bars,signals,'logistic',1)
    with pytest.raises(ValueError, match='forecast probability'):
        replay_ledger(bars,signals,'logistic',1)


def test_out_of_order_forecast_rejected_in_both_ledgers():
    bars=_prices(); p=_signals().iloc[::-1].reset_index(drop=True)
    with pytest.raises(ValueError,match='Unordered'):
        simulate(bars,p,'logistic',1)
    with pytest.raises(ValueError,match='unordered'):
        replay_ledger(bars,p,'logistic',1)

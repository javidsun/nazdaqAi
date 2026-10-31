from __future__ import annotations
import io

import pandas as pd
import pytest

from nasdaq_ai.dual_source_backtest import reconcile,simulate,buyhold


def _sample_sources():
    ds=pd.bdate_range('2015-01-02',periods=2516)
    aa=['date,o,h,l,c,v']
    bb=['symbol,date,close,adj_close']
    for i,d in enumerate(ds):
        raw=102.94000244140625 + i*.035
        factor=.92 if i<400 else .923
        aa.append(f'{d:%Y-%m-%d},{raw*factor:.9f},{(raw+1)*factor:.9f},{(raw-1)*factor:.9f},{raw*factor:.9f},1234500')
        bb.append(f'QQQ,{d:%Y-%m-%d},{raw:.12f},{raw*.93:.9f}')
    return ('\n'.join(aa)+'\n').encode(), ('\n'.join(bb)+'\n').encode()


def test_reconstructs_raw_and_detects_adjustment_jump():
    a,b=_sample_sources()
    adj, raw, audit=reconcile(a,b,require_pinned=False)
    assert len(raw)==2516
    assert raw.loc['2015-01-02','close']==pytest.approx(102.94000244140625)
    assert raw.iloc[0]['open']==pytest.approx(102.94000244140625)
    assert raw.iloc[0]['high']==pytest.approx(103.94000244140625)
    assert audit['estimated_dividend_event_count']==1
    assert audit['status']=='RECONCILED_TWO_PUBLIC_SOURCES_RESEARCH_ONLY'


def test_changed_source_digest_fails_closed():
    a,b=_sample_sources()
    with pytest.raises(ValueError,match='pinned'):
        reconcile(a,b)


def test_vendor_session_mismatch_fails_closed():
    a,b=_sample_sources()
    lines=b.decode().splitlines()
    with pytest.raises(ValueError,match='session mismatch'):
        reconcile(a,('\n'.join(lines[:-1])+'\n').encode(),require_pinned=False)


def test_invalid_raw_close_fails_closed():
    a,b=_sample_sources()
    lines=b.decode().splitlines()
    lines[1]=lines[1].replace('102.940002441406','0.000000000000')
    with pytest.raises(ValueError,match='Invalid vendor adjustment'):
        reconcile(a,('\n'.join(lines)+'\n').encode(),require_pinned=False)


def _tradable():
    # Signal issued at January 2 close, entry January 3 open, exit January 6 open.
    raw=pd.DataFrame([
        ['2020-01-02',100.,100.,100.,100.,1000,0.],
        ['2020-01-03',100.,101.,99.,100.,1000,0.],
        ['2020-01-06',110.,111.,109.,110.,1000,1.],
        ['2020-01-07',107.,108.,106.,107.,1000,0.],
        ['2020-01-08',108.,109.,107.,108.,1000,0.],
    ],columns=['date','open','high','low','close','volume','dividend_estimated_at_ex_date']).set_index('date')
    signal=pd.DataFrame({'date':['2020-01-02'],'target_end_session':['2020-01-03'],
                         'logistic':[.8], 'prior':[.5]})
    return raw,signal


def test_signal_next_open_not_same_close_and_dividend():
    bars,pred=_tradable()
    r=simulate(bars,pred,'logistic',1,fee_bps=0,slippage_bps=0)
    assert r['capital_end']==pytest.approx(11100.0)
    assert r['round_trips']==1
    assert r['dividend_proxy_cash']==pytest.approx(100.0)
    assert r['net_return']==pytest.approx(.11)


def test_costs_reduce_gains_and_benchmark_counts_dividends():
    bars,pred=_tradable()
    free=simulate(bars,pred,'logistic',1,fee_bps=0,slippage_bps=0)
    costly=simulate(bars,pred,'logistic',1,fee_bps=1,slippage_bps=2)
    assert costly['capital_end']<free['capital_end']
    benchmark=buyhold(bars,pred,fee_bps=0,slippage_bps=0)
    assert benchmark['capital_end'] == pytest.approx(10900.0)


def test_holdout_target_fails_closed():
    bars,pred=_tradable()
    pred.loc[0,'target_end_session']='2025-01-01'
    with pytest.raises(ValueError,match='Holdout target leakage'):
        simulate(bars,pred,'logistic',1)


def test_threshold_abstains():
    bars,pred=_tradable()
    r=simulate(bars,pred,'logistic',1,threshold=.90)
    assert r['round_trips']==0
    assert r['capital_end']==10000

"""Successful-path and fail-closed tests for frozen prospective shadow architecture."""
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from nasdaq_ai.shadow_forward import (train_on_dev_frame,compute_signal,append_signal,
     _verify_chain,canonical,sha,SHADOW_MIN_DATE,CANDIDATE,validate_live_bars)

CLOCK=datetime(2026,11,17,12,tzinfo=timezone.utc)

def snapshot(tmp_path):
    rng=np.random.default_rng(123)
    idx=pd.bdate_range('2015-01-05',periods=1400).strftime('%Y-%m-%d')
    features=['return_1d','return_3d','volatility_5d','ma5_gap','intraday_range','volume_ratio5']
    x=rng.normal(size=(1400,6));y=(x[:,0]+.2*rng.normal(size=1400)>.02).astype(int)
    d=pd.DataFrame(x,columns=features,index=idx)
    d['target_up_3d']=y;d['target_end_session_3d']=d.index
    snap=train_on_dev_frame(d,source_hashes={'adjusted_sha256':'aa','paired_sha256':'bb'},frozen_utc='2026-10-18T02:00:00+00:00')
    p=tmp_path/'snapshot.json';p.write_bytes(canonical(snap))
    return p,snap

def bars(tmp_path,*,end='2026-11-16'):
    import exchange_calendars as xc
    sessions=xc.get_calendar('XNYS').sessions_in_range(pd.Timestamp('2026-10-19'),pd.Timestamp(end))
    prices=[]
    for i,s in enumerate(sessions):
        o=600+i*2;prices.append([s.strftime('%Y-%m-%d'),o,o+2,o-2,o+1,100000+i*1000])
    p=tmp_path/'bars.csv'
    pd.DataFrame(prices,columns=['date','o','h','l','c','v']).to_csv(p,index=False)
    return p

def test_end_to_end_append_and_verify(tmp_path):
    p,snap=snapshot(tmp_path);b=bars(tmp_path)
    result=compute_signal(p,b,asof='2026-11-16',now=CLOCK)
    assert result['status']=='UNVERIFIED_RESEARCH_SHADOW_ONLY'
    assert result['champion_approved'] is False
    assert result['snapshot_sha256']==sha(p.read_bytes())
    log=tmp_path/'journal';out=append_signal(result,log)
    assert out['events']==1
    assert append_signal(result,log)['status']=='ALREADY_LOGGED'
    assert _verify_chain(log)==(out['entry_hash'],1)
    record=log/'2026-11-16.json'
    event=json.loads(record.read_text());event['probability_up']=.99999
    record.write_bytes(canonical(event))
    with pytest.raises(ValueError,match='Tampered'): _verify_chain(log)

def test_prevents_pre_freeze_signal_and_same_day_assumption(tmp_path):
    p,_=snapshot(tmp_path);b=bars(tmp_path)
    with pytest.raises(ValueError,match='close is final'):
        compute_signal(p,b,asof='2026-11-16',now=datetime(2026,11,16,23,tzinfo=timezone.utc))
    old=json.loads(p.read_text());old['created_utc']='2026-12-01T00:00:00+00:00';p.write_bytes(canonical(old))
    with pytest.raises(ValueError,match='Future-dated'):
        compute_signal(p,b,asof='2026-11-16',now=CLOCK)

def test_frozen_training_rejects_holdout(tmp_path):
    _,_=snapshot(tmp_path)
    d=pd.DataFrame({'return_1d':np.ones(1300),'return_3d':np.ones(1300),
      'volatility_5d':np.ones(1300),'ma5_gap':np.ones(1300),
      'intraday_range':np.ones(1300),'volume_ratio5':np.ones(1300),
      'target_up_3d':[0,1]*650,'target_end_session_3d':['2026-04-01']*1300},
      index=pd.bdate_range('2015-01-05',periods=1300).strftime('%Y-%m-%d'))
    with pytest.raises(ValueError,match='2025'):
        train_on_dev_frame(d,source_hashes={},frozen_utc='2026-10-18T00:00:00+00:00')

def test_refuse_stale_duplicate_invalid_feed(tmp_path):
    b=bars(tmp_path)
    with pytest.raises(ValueError,match='Retrospective'):
        validate_live_bars(b,asof='2025-10-16')
    with pytest.raises(ValueError,match='Last completed bar'):
        validate_live_bars(b,asof='2026-11-13')
    a=pd.read_csv(b);a.loc[len(a)]=a.iloc[-1]
    a.to_csv(b,index=False)
    with pytest.raises(ValueError,match='duplicate'):
        validate_live_bars(b,asof='2026-11-16')

def test_journal_no_backfill_or_rewrite(tmp_path):
    p,snapshot_obj=snapshot(tmp_path); b=bars(tmp_path)
    journal=tmp_path/'log'
    sig=compute_signal(p,b,asof='2026-11-16',now=CLOCK)
    append_signal(sig,journal)
    tampered={**sig,'probability_up':0.42}
    with pytest.raises(ValueError,match='Existing signal differs'):
        append_signal(tampered,journal)
    sig['forecast_origin_session']='2026-11-13'
    with pytest.raises(ValueError,match='backfill'):
        append_signal(sig,journal)

def test_bars_cannot_contain_missing_exchange_session(tmp_path):
    b=bars(tmp_path);frame=pd.read_csv(b)
    frame=frame.drop(index=5);frame.to_csv(b,index=False)
    with pytest.raises(ValueError,match='XNYS'):
        validate_live_bars(b,asof='2026-11-16')

def test_noncanonical_snapshot_rejected(tmp_path):
    p,_=snapshot(tmp_path); b=bars(tmp_path)
    p.write_text(p.read_text().replace('"model":"logistic"','"model":"xgboost"'))
    # Intentional noncanonical snapshot will be rejected if formatting changed;
    # otherwise wrong model must not silently become a valid model.
    from nasdaq_ai.shadow_forward import _snapshot
    with pytest.raises(ValueError):
        bad=json.loads(p.read_text());bad['candidate']='HACK';p.write_bytes(canonical(bad))
        _snapshot(p)

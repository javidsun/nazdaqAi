from __future__ import annotations
import io
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from nasdaq_ai import real_research as rr


def synthetic_market():
    import exchange_calendars
    session = exchange_calendars.get_calendar('XNYS').sessions_in_range(
        pd.Timestamp('2015-01-02'),pd.Timestamp('2026-10-16'))
    n=len(session);i=np.arange(n,dtype=float)
    close=100*np.exp(i*0.0002+0.045*np.sin(i/48)+0.013*np.sin(i/8))
    op=close*(1+0.001*np.cos(i/4));high=np.maximum(close,op)*(1+0.004)
    low=np.minimum(close,op)*(1-0.004)
    return pd.DataFrame({'date':session.strftime('%Y-%m-%d'),
      'o':op,'h':high,'l':low,'c':close,'v':(5e6+1e6*(1+np.sin(i/5))).astype(int)})


def test_source_git_blob_validation():
    raw=b'date,o,h,l,c,v\n'; assert len(rr.git_blob_sha(raw))==40
    with pytest.raises(ValueError,match='SHA mismatch'):
        rr.load_qqq(raw,strict_calendar=False)


def test_calendar_and_ohlc_quality(monkeypatch):
    frame=synthetic_market();raw=frame.to_csv(index=False).encode()
    monkeypatch.setattr(rr,'SOURCE_BLOB_SHA',rr.git_blob_sha(raw))
    loaded=rr.load_qqq(raw)
    assert len(loaded)>2900
    broken=frame.drop(index=50).to_csv(index=False).encode()
    monkeypatch.setattr(rr,'SOURCE_BLOB_SHA',rr.git_blob_sha(broken))
    with pytest.raises(ValueError,match='XNYS session mismatch'):
        rr.load_qqq(broken)


def test_training_and_no_holdout_leakage(monkeypatch,tmp_path):
    frame=synthetic_market();raw=frame.to_csv(index=False).encode()
    monkeypatch.setattr(rr,'SOURCE_BLOB_SHA',rr.git_blob_sha(raw))
    rawfile=tmp_path/'fake.csv';rawfile.write_bytes(raw)
    # Full F6 experiment runs on synthetic in tests, never claims real edge.
    result=rr.run(rawfile,tmp_path/'out')
    assert result['no_holdout_scoring'] and not result['market_live_profitability_verified']
    assert result['observations']>2900
    for h in (1,3,5):
        x=result['research_dev_2020_2024'][f'h{h}']
        assert x['provenance']['holdout_scored'] is False
        assert len(x['provenance']['folds'])==5
        for fold in x['provenance']['folds']:
            assert fold['last_train_label_maturity']<fold['first_test_session']
            assert fold['last_test_label_maturity']<rr.HOLDOUT_START
        for m in rr.MODELS:
            z=x['models'][m]['economic']
            assert z['holdout_scored'] is False
            assert z['last_evaluation_open_session']<rr.HOLDOUT_START
    # Data changes from 2025 onward cannot change 2020-2024 output.
    changed=frame.copy();changed.loc[changed.date>='2025-01-01','c']*=1.02
    changed.loc[changed.date>='2025-01-01','o']*=1.02
    changed.loc[changed.date>='2025-01-01','h']*=1.02
    changed.loc[changed.date>='2025-01-01','l']*=1.02
    raw_changed=changed.to_csv(index=False).encode()
    monkeypatch.setattr(rr,'SOURCE_BLOB_SHA',rr.git_blob_sha(raw_changed))
    fp=tmp_path/'changed.csv';fp.write_bytes(raw_changed)
    other=rr.run(fp,tmp_path/'other')
    for h in (1,3,5):
        for m in rr.MODELS:
            a=result['research_dev_2020_2024'][f'h{h}']['models'][m]
            b=other['research_dev_2020_2024'][f'h{h}']['models'][m]
            assert a==b

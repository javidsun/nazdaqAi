"""G3.2 runner regression: reconcile's THREE outputs reach end-to-end DEV.

Entire test uses SYNTHETIC market bars and synthetic SHA anchors. Its success
is NOT a verified original-vendor-data run, statistical edge or holdout test.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import nasdaq_ai.g3_2_ablation as a
from nasdaq_ai.dual_source_backtest import reconcile as real_reconcile
from nasdaq_ai.real_research import git_blob_sha


def _synthetic_sources():
    days = pd.bdate_range('2015-01-02', '2024-12-31')
    adjusted = ['date,o,h,l,c,v']
    raw = ['symbol,date,close,adj_close']
    for i, date in enumerate(days):
        close = 102.94000244140625 if i == 0 else (103 + .056*i + 4*np.sin(i/13))
        opening = close + .14*np.cos(i/5)
        high = max(opening,close)+1.5
        low = min(opening,close)-1.5
        adjusted.append(f'{date:%Y-%m-%d},{opening*.92:.10f},{high*.92:.10f},{low*.92:.10f},{close*.92:.10f},{1000000+i}')
        raw.append(f'QQQ,{date:%Y-%m-%d},{close:.13f},{close*.92:.10f}')
    return ('\n'.join(adjusted)+'\n').encode(), ('\n'.join(raw)+'\n').encode()


def test_original_reconcile_contract_integration_all_horizons(tmp_path,monkeypatch):
    """A real run used to crash at `adj,exec_=reconcile` before any model fitting."""
    source1, source2 = _synthetic_sources()
    p1,p2=tmp_path/'a.csv',tmp_path/'b.csv'
    p1.write_bytes(source1);p2.write_bytes(source2)
    # Synthetic vendor anchors for THIS TEST ONLY; production pinned checks remain unchanged.
    monkeypatch.setattr(a,'SOURCE_BLOB_SHA',git_blob_sha(source1))
    monkeypatch.setattr(a,'RAW_SOURCE_GIT_BLOB_SHA',git_blob_sha(source2))
    monkeypatch.setattr(a,'reconcile',lambda a_bytes,b_bytes:real_reconcile(a_bytes,b_bytes,require_pinned=False))
    spec=Path(a.__file__).resolve().parents[2]/'configs/g3_2_protocol.yml'
    result=a.run(p1,p2,spec,tmp_path/'result',names=('full',),model_names=('logistic','xgboost','lightgbm'),prior=None)
    assert result['source_reconciliation_audit']['joined_sessions']>=2500
    assert result['source_reconciliation_audit']['status']=='RECONCILED_TWO_PUBLIC_SOURCES_RESEARCH_ONLY'
    assert result['experiment_count']==9
    assert result['holdout_2025_plus_scored'] is False
    assert result['promoted_model'] is None
    assert result['source_bytes_verified_in_this_python_run'] is True
    for h in (1,3,5):
        for name in ('logistic','xgboost','lightgbm'):
            r=result['horizons'][f'h{h}'][name]['full']
            assert len(r['folds'])==5
            assert r['decision']=='DIAGNOSTIC_ONLY_NO_PROMOTION'
            pred=pd.read_csv(tmp_path/'result'/f'predictions_h{h}_{name}_full.csv')
            assert pred['date'].max()<'2025-01-01'
            assert pred['target_end_session'].max()<'2025-01-01'
            assert pred[name].between(0,1).all()
    output=json.loads((tmp_path/'result'/'g3_2_ablation.json').read_text())
    assert output['experiment_count']==9


def test_original_reconcile_contract_is_three_elements():
    s1,s2=_synthetic_sources()
    values=real_reconcile(s1,s2,require_pinned=False)
    assert isinstance(values,tuple) and len(values)==3
    adj,raw,audit=values
    assert adj.index.equals(raw.index)
    assert audit['joined_sessions']==len(adj)

"""Synthetic contract tests; these are not real forward QQQ market results."""
from datetime import datetime,timezone
import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from nasdaq_ai import ensemble_forward as ef
from nasdaq_ai.reward_router import load_policy,rank

class DummyEstimator:
    def fit(self,X,y):
        self.classes_=np.array([0,1]);return self
    def predict_proba(self,X):
        return np.tile([.35,.65],(len(X),1))

def _training_frame(h):
    idx=pd.date_range('2015-01-02',periods=1350,freq='B').strftime('%Y-%m-%d')
    df=pd.DataFrame(np.tile(np.linspace(.01,.07,7),(len(idx),1)),columns=ef.FEATURES,index=idx)
    df[f'target_up_{h}d']=np.arange(len(idx))%2
    df[f'target_end_session_{h}d']=idx
    return df

def test_four_model_freeze_and_forward_router_with_controlled_input(tmp_path,monkeypatch):
    import joblib
    a=tmp_path/'a.csv';b=tmp_path/'b.csv';a.write_bytes(b'pinned-a');b.write_bytes(b'pinned-b')
    monkeypatch.setattr(ef,'reconcile',lambda a,b:(pd.DataFrame(),pd.DataFrame(),{'joined_sessions':1350}))
    monkeypatch.setattr(ef,'make_execution_aligned_datasets',lambda a,b:{h:_training_frame(h) for h in ef.HORIZONS})
    monkeypatch.setattr(ef,'estimator',lambda kind:DummyEstimator())
    registry=tmp_path/'registry'; z=ef.freeze(a,b,registry)
    assert z['models']==12
    assert len(list(registry.glob('*.joblib')))==12
    with pytest.raises(FileExistsError):ef.freeze(a,b,registry)
    bars=tmp_path/'bars.csv';bars.write_bytes(b'mock-bars')
    dates=pd.date_range('2026-10-19',periods=12,freq='B').strftime('%Y-%m-%d')
    latest=str(dates[-1]);now=datetime(2026,11,7,tzinfo=timezone.utc)
    monkeypatch.setattr(ef,'validate_live_bars',lambda path,asof,minimal:(pd.DataFrame(),ef.sha(path.read_bytes())))
    monkeypatch.setattr(ef,'build_features',lambda bars,catalog:pd.DataFrame([np.arange(7)/100],index=[latest],columns=ef.FEATURES))
    monkeypatch.setattr(ef,'load_catalog',lambda :{})
    # Freeze timestamp cannot be later than a prospective prediction in simulated tests.
    manifest=json.loads((registry/'manifest.json').read_bytes());manifest['created_utc']='2026-10-18T13:00:00+00:00'
    (registry/'manifest.json').write_bytes(ef.canonical(manifest))
    policy=Path(__file__).resolve().parents[1]/'configs/reward_protocol_four_models_v1.yml'
    journal=tmp_path/'journal'
    for h in (1,3,5):
        ans=ef.infer(registry,bars,origin=latest,horizon=h,policy_path=policy,journal=journal,now=now)
        assert ans['decision']['research_signal'] in ('RESEARCH_CONSENSUS_LONG','RESEARCH_STAY_CASH')
        assert ans['decision']['status']=='INSUFFICIENT_COMMON_MATURED_FORWARD_EVIDENCE'
        assert len(ans['decision']['weights'])==4
        assert set(ans['decision']['weights'].values())=={.25}
    with pytest.raises(FileExistsError):
        # A different timestamp is a conflicting immutable event.
        ef.infer(registry,bars,origin=latest,horizon=1,policy_path=policy,journal=journal,now=datetime(2026,11,7,0,1,tzinfo=timezone.utc))
    assert rank(journal,load_policy(policy),horizon=3,asof_utc=now.isoformat())['used_recent_sessions']==0


def test_registry_tampering_denied(tmp_path,monkeypatch):
    policy=Path(__file__).resolve().parents[1]/'configs/reward_protocol_four_models_v1.yml'
    registry=tmp_path/'registry';registry.mkdir();(registry/'manifest.json').write_text('{}')
    with pytest.raises(ValueError,match='Untrusted/invalid'):
        ef.infer(registry,tmp_path/'bars',origin='2026-11-02',horizon=3,policy_path=policy,journal=tmp_path/'journal',now=datetime(2026,11,4,tzinfo=timezone.utc))


def test_policy_exactly_four(tmp_path):
    from nasdaq_ai.reward_router import load_policy
    p=Path(__file__).resolve().parents[1]/'configs/reward_protocol_four_models_v1.yml'
    assert set(load_policy(p)['active_models'])==set(ef.MODEL_IDS)

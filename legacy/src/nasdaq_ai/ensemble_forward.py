"""Four-model forward SHADOW forecast bridge; no broker or retrospective scoring.

Train exclusively on 2015-2024 matured labels. Store locally trusted joblib
snapshots with a SHA-256 file manifest. Do not load untrusted pickles.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, date
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from nasdaq_ai.dual_source_backtest import reconcile
from nasdaq_ai.executable_targets import make_execution_aligned_datasets
from nasdaq_ai.real_research import FEATURES
from nasdaq_ai.reward_router import (SCHEMA, canonical, load_policy, register_forecast, route)
from nasdaq_ai.shadow_forward import validate_live_bars
from nasdaq_ai.features import build_features, load_catalog

DEV_CUTOFF='2025-01-01'
MODEL_IDS=('lightgbm','logistic','random_forest','xgboost')
HORIZONS=(1,3,5)
THRESHOLD=0.60


def estimator(kind:str):
    if kind=='logistic':return make_pipeline(StandardScaler(),LogisticRegression(C=0.1,max_iter=1500,random_state=42))
    if kind=='random_forest':return RandomForestClassifier(n_estimators=120,max_depth=5,min_samples_leaf=30,max_features='sqrt',random_state=42,n_jobs=1)
    if kind=='xgboost':
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=100,max_depth=2,learning_rate=.03,subsample=.85,colsample_bytree=.9,reg_lambda=10,eval_metric='logloss',random_state=42,n_jobs=1,tree_method='hist')
    if kind=='lightgbm':
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=100,num_leaves=7,max_depth=3,min_child_samples=40,learning_rate=.03,reg_lambda=10,random_state=42,n_jobs=1,verbosity=-1,deterministic=True,force_col_wise=True)
    raise ValueError('Unknown model')


def sha(data:bytes)->str:return sha256(data).hexdigest()


def freeze(adjusted:Path,paired:Path,output:Path)->dict[str,Any]:
    import joblib
    raw_a,raw_b=adjusted.read_bytes(),paired.read_bytes()
    adj,exe,audit=reconcile(raw_a,raw_b)  # pinned Git blob SHA verified by reconcile
    training=make_execution_aligned_datasets(adj,exe)
    if output.exists():raise FileExistsError('Immutable run directory already exists')
    output.mkdir(parents=True)
    entries=[]
    for h in HORIZONS:
        df=training[h]
        df=df.loc[(df.index < DEV_CUTOFF)&(df[f'target_end_session_{h}d']<DEV_CUTOFF)]
        if len(df)<1200:raise ValueError('Insufficient matured training data')
        X=df[list(FEATURES)].to_numpy(float);y=df[f'target_up_{h}d'].to_numpy(int)
        if not np.isfinite(X).all() or len(np.unique(y))!=2:raise ValueError('Invalid training data')
        for kind in MODEL_IDS:
            model=estimator(kind);model.fit(X,y)
            name=f'{kind}_h{h}.joblib';fp=output/name
            joblib.dump(model,fp,compress=3)
            entries.append({'model_id':kind,'horizon_sessions':h,'file':name,'sha256':sha(fp.read_bytes()),'rows':len(df),'last_target_maturity':str(df[f'target_end_session_{h}d'].max())})
    manifest={'schema':'NASDAQ_AI_FOUR_MODEL_SHADOW_REGISTRY_V1','status':'LOCAL_TRUSTED_SHADOW_ONLY','created_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':{'adjusted':sha(raw_a),'paired':sha(raw_b)},'training_end_exclusive':DEV_CUTOFF,'models':entries,'approved_champion':False,'orders_enabled':False,'auto_promotion_enabled':False,'holdout_2025_2026_scored':False,'disclosure':'Local joblib is executable pickle content: load only artifacts produced by your trusted local workflow.'}
    (output/'manifest.json').write_bytes(canonical(manifest))
    return {'status':'FOUR_MODEL_REGISTRY_FROZEN_SHADOW_ONLY','models':len(entries),'registry':str(output),'source_receipt':manifest['source_sha256'],'audit':audit}


def infer(registry:Path,live_bars:Path,*,origin:str,horizon:int,policy_path:Path,journal:Path,now:datetime|None=None)->dict:
    import joblib
    now=now or datetime.now(timezone.utc)
    policy=load_policy(policy_path)
    if tuple(sorted(policy['active_models']))!=MODEL_IDS:raise ValueError('Reward policy must activate exactly four frozen model families')
    if horizon not in HORIZONS:raise ValueError('Unsupported horizon')
    manifest_raw=(registry/'manifest.json').read_bytes()
    manifest=json.loads(manifest_raw)
    if canonical(manifest)!=manifest_raw or manifest.get('schema')!='NASDAQ_AI_FOUR_MODEL_SHADOW_REGISTRY_V1' or manifest.get('training_end_exclusive')!=DEV_CUTOFF or manifest.get('orders_enabled') is not False:raise ValueError('Untrusted/invalid model registry')
    # Never score same-day/retroactive bars; enforce market calendar with shadow_forward.
    if date.fromisoformat(origin)>=now.date() or date.fromisoformat(origin)<date.fromisoformat(manifest['created_utc'][:10]):raise ValueError('Stale, unfinished, or retrospectively backfilled origin')
    bars,bar_hash=validate_live_bars(live_bars,asof=origin,minimal='2026-10-19')
    feature_df=build_features(bars,load_catalog())
    row=feature_df.loc[origin,list(FEATURES)].to_numpy(float).reshape(1,-1)
    if not np.isfinite(row).all():raise ValueError('Incomplete forward features')
    preds=[]
    for kind in MODEL_IDS:
        matches=[r for r in manifest['models'] if r['model_id']==kind and r['horizon_sessions']==horizon]
        if len(matches)!=1:raise ValueError('Incomplete/fraudulent registry')
        record=matches[0];file=registry/record['file']
        if file.parent!=registry or file.is_symlink() or sha(file.read_bytes())!=record['sha256']:raise ValueError('Altered model snapshot')
        model=joblib.load(file)  # only verified *trusted local* snapshots; not safe with hostile manifest + files
        prob=float(model.predict_proba(row)[0,1])
        if not np.isfinite(prob) or not (0<=prob<=1):raise ValueError('Invalid probability')
        preds.append({'model_id':kind,'probability_up':prob,'action':'LONG' if prob>=THRESHOLD else 'CASH','model_snapshot_sha256':record['sha256']})
    payload={'schema':SCHEMA,'kind':'FORECAST','origin_session':origin,'horizon_sessions':horizon,'generated_utc':now.isoformat(),'predictions':preds}
    recorded=register_forecast(journal,payload,policy,now=now)
    decision=route(journal,policy,origin=origin,horizon=horizon,asof_utc=now.isoformat())
    return {'status':'FOUR_MODEL_SHADOW_FORECAST_RECORDED','journal':recorded,'decision':decision,'market_input_sha256':bar_hash,'model_registry_sha256':sha(manifest_raw),'orders_enabled':False,'holdout_backfilled':False}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    t=sub.add_parser('freeze');t.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'));t.add_argument('--paired',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'));t.add_argument('--output',type=Path,required=True)
    f=sub.add_parser('forecast');f.add_argument('--registry',type=Path,required=True);f.add_argument('--bars',type=Path,required=True);f.add_argument('--origin',required=True);f.add_argument('--horizon',type=int,choices=HORIZONS,required=True);f.add_argument('--policy',type=Path,default=Path('configs/reward_protocol_four_models_v1.yml'));f.add_argument('--journal',type=Path,default=Path('reports/g3_6/forward_reward_journal'))
    a=p.parse_args();out=freeze(a.adjusted,a.paired,a.output) if a.cmd=='freeze' else infer(a.registry,a.bars,origin=a.origin,horizon=a.horizon,policy_path=a.policy,journal=a.journal)
    print(json.dumps(out,indent=2,ensure_ascii=False,default=str))

if __name__=='__main__':main()

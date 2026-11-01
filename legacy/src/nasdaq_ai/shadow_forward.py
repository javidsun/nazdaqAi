"""G3.4 — fail-closed, prospectively timestamped research-only shadow signals.

No broker orders. No automatic champion promotion. Historical 2025+ performance
is not calculated. A single frozen logistic challenger can be trained on
verified 2015–2024 bytes; future signals require a NEW separately sourced feed.
"""
from __future__ import annotations
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from nasdaq_ai.dual_source_backtest import reconcile
from nasdaq_ai.executable_targets import make_execution_aligned_datasets
from nasdaq_ai.features import build_features, load_catalog
from nasdaq_ai.real_research import FEATURES

CANDIDATE = "G3_4_SHADOW_LOGISTIC_H3_DROP_RETURN_5D"
FEATURE_SUBSET = tuple(f for f in FEATURES if f != "return_5d")
DEV_LAST = "2024-12-31"
SHADOW_MIN_DATE = "2026-10-19"
START_CASH = 10000.0
PROBABILITY_THRESHOLD = .60
HORIZON = 3


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj: object) -> bytes:
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def _atomic_create(path: Path, payload: bytes):
    path.parent.mkdir(parents=True,exist_ok=True)
    # Exclusive creation. Existing snapshots and journal commits may never be overwritten.
    with path.open('xb') as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())


def train_on_dev_frame(frame: pd.DataFrame, *,source_hashes: dict, frozen_utc: str) -> dict:
    if frame.empty or not frame.index.is_monotonic_increasing or frame.index.has_duplicates:
        raise ValueError('Invalid training frame ordering')
    if not (frame.index < '2025-01-01').all() or not (frame['target_end_session_3d'] < '2025-01-01').all():
        raise ValueError('2025+ training or outcome label is forbidden')
    if tuple(FEATURE_SUBSET) != tuple(f for f in FEATURES if f!='return_5d'):
        raise ValueError('Feature contract changed')
    X=frame[list(FEATURE_SUBSET)].to_numpy(float)
    y=frame['target_up_3d'].to_numpy(dtype=int)
    if len(X)<1200 or len(set(y))!=2 or not np.isfinite(X).all():
        raise ValueError('Insufficient finite and balanced training evidence')
    sc=StandardScaler().fit(X)
    model=LogisticRegression(max_iter=1500,random_state=42,C=.1)
    model.fit(sc.transform(X),y)
    if model.classes_.tolist()!=[0,1]:raise ValueError('Unexpected class order')
    result={
       'format':'NASDAQ_AI_SHADOW_SNAPSHOT_V1', 'candidate':CANDIDATE,
       'status':'FROZEN_SHADOW_CHALLENGER_NOT_CHAMPION',
       'trained_only_with_labels_matured_by':DEV_LAST,
       'min_forward_signal_date':SHADOW_MIN_DATE,
       'created_utc':frozen_utc,
       'source_git_sha256':source_hashes,
       'model':'logistic','horizon_sessions':HORIZON,'selected_features':list(FEATURE_SUBSET),
       'threshold':PROBABILITY_THRESHOLD,'train_rows':len(X),
       'scaler_mean':sc.mean_.tolist(),'scaler_scale':sc.scale_.tolist(),
       'coefficients':model.coef_[0].tolist(),'intercept':float(model.intercept_[0]),
       'risk_rules':{'no_broker_execution':True,'no_automatic_promotion':True,
             'max_hypothetical_position_fraction':1.0,'no_leverage':True,
             'buy_next_open_only_if_probability_gte':PROBABILITY_THRESHOLD,
             'exit_after_sessions':HORIZON,'modeled_cost_bps_each_side':3},
       'disclosures':['Selected after extensive 2020-2024 experimentation; NOT independently validated',
                      'Requires fresh independently checked live data; past holdout must never be retrospectively scored',
                      'Dividend proxies and execution timing still research-only']
    }
    return result


def freeze(adjusted: Path, paired: Path, output: Path,*,now:datetime|None=None)->dict:
    a,b=adjusted.read_bytes(),paired.read_bytes()
    # reconcile enforces ORIGINAL Git blob hashes before reading the two CSVs.
    adjusted_df,raw_df,audit=reconcile(a,b)
    train=make_execution_aligned_datasets(adjusted_df,raw_df)[HORIZON]
    snapshot=train_on_dev_frame(train,source_hashes={'adjusted_sha256':sha(a),'paired_sha256':sha(b)},
                                frozen_utc=(now or datetime.now(timezone.utc)).isoformat())
    payload=canonical(snapshot)
    if output.exists():
        if output.read_bytes()!=payload:
            raise FileExistsError('Refusing to replace existing frozen model; use a new version/run ID')
    else:_atomic_create(output,payload)
    return {'status':snapshot['status'],'snapshot_sha256':sha(payload),'snapshot':str(output),
            'holdout_2025_plus_scored':False,'reconciled_session_count':audit['joined_sessions']}


def validate_live_bars(path: Path, *,asof: str, minimal: str=SHADOW_MIN_DATE) -> tuple[pd.DataFrame,str]:
    # It is impermissible to backfill a 2025+ outcome as if it had been predicted forward.
    if asof < minimal:raise ValueError('Retrospective/holdout scoring forbidden')
    rows=pd.read_csv(path,dtype={'date':str})
    if rows.columns.tolist()!=['date','o','h','l','c','v']:
        raise ValueError('Fresh adjusted market feed must be date,o,h,l,c,v (research basis)')
    if len(rows)<10 or rows.date.isna().any() or rows.date.duplicated().any() or not rows.date.is_monotonic_increasing:
        raise ValueError('Missing/unsorted/duplicate live market rows')
    if rows.date.iloc[-1]!=asof:raise ValueError('Last completed bar must equal --asof (no stale or future prices)')
    parsed=pd.to_datetime(rows.date,errors='raise')
    if not (parsed.dt.strftime('%Y-%m-%d')==rows.date).all():raise ValueError('Malformed market dates')
    arr=rows[['o','h','l','c','v']].to_numpy(float)
    if not np.isfinite(arr).all() or (arr[:,:4]<=0).any() or (arr[:,4]<0).any():raise ValueError('Bad OHLCV')
    if (arr[:,1]<arr[:,[0,2,3]].max(axis=1)).any() or (arr[:,2]>arr[:,[0,1,3]].min(axis=1)).any():
        raise ValueError('Bad high/low price hierarchy')
    data=rows.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'}).set_index('date')
    # Hard market-calendar check: weekends/holidays/missing sessions must never masquerade as clean daily bars.
    import exchange_calendars as xc
    sessions=xc.get_calendar('XNYS').sessions_in_range(pd.Timestamp(rows.date.iloc[0]),pd.Timestamp(rows.date.iloc[-1]))
    observed=pd.DatetimeIndex(rows.date)
    if sessions.tz is not None:observed=observed.tz_localize(sessions.tz)
    if len(sessions.difference(observed)) or len(observed.difference(sessions)):
        raise ValueError('Live OHLCV missing or unexpected XNYS sessions')
    return data,sha(path.read_bytes())


def _snapshot(path:Path)->tuple[dict,str]:
    raw=path.read_bytes();obj=json.loads(raw)
    if canonical(obj)!=raw or obj.get('candidate')!=CANDIDATE or obj.get('status')!='FROZEN_SHADOW_CHALLENGER_NOT_CHAMPION':
        raise ValueError('Wrong/noncanonical shadow snapshot')
    if (obj.get('selected_features')!=list(FEATURE_SUBSET) or obj.get('trained_only_with_labels_matured_by')!=DEV_LAST
        or obj.get('model')!='logistic' or obj.get('horizon_sessions')!=HORIZON
        or obj.get('threshold')!=PROBABILITY_THRESHOLD):
        raise ValueError('Changed frozen model contract')
    if len(obj['coefficients'])!=len(FEATURE_SUBSET) or len(obj['scaler_mean'])!=len(FEATURE_SUBSET):
        raise ValueError('Incomplete snapshot coefficients')
    return obj,sha(raw)


def compute_signal(snapshot:Path,bars:Path,*,asof:str,now:datetime|None=None)->dict:
    model,mhash=_snapshot(snapshot)
    current=now or datetime.now(timezone.utc)
    if datetime.fromisoformat(model['created_utc'])>current:
        raise ValueError('Future-dated model freeze')
    if date.fromisoformat(asof)>=current.date():
        # For same-day signal after NYSE close, a separate clock/venue check is required.
        # Safest default: score completed sessions no sooner than following UTC day.
        raise ValueError('Do not claim a close is final until after UTC date rollover')
    if date.fromisoformat(asof)<date.fromisoformat(model['created_utc'][:10]):
        raise ValueError('Cannot retroactively generate predictions before frozen model existed')
    frame,barhash=validate_live_bars(bars,asof=asof,minimal=model['min_forward_signal_date'])
    feat=build_features(frame,load_catalog());point=feat.loc[asof,list(FEATURE_SUBSET)].to_numpy(float)
    if not np.isfinite(point).all():raise ValueError('Insufficient recent history for a complete signal')
    means=np.asarray(model['scaler_mean'],float);scales=np.asarray(model['scaler_scale'],float)
    if np.any(scales<=0) or not np.isfinite(scales).all():raise ValueError('Invalid scaler')
    val=float(np.dot((point-means)/scales,np.asarray(model['coefficients'],float))+model['intercept'])
    prob=float(1/(1+math.exp(-max(-50,min(50,val)))))
    return {'schema':'NASDAQ_AI_FORWARD_SHADOW_SIGNAL_V1','status':'UNVERIFIED_RESEARCH_SHADOW_ONLY',
            'candidate':CANDIDATE,'forecast_origin_session':asof,'generated_utc':current.isoformat(),
            'prediction_horizon_sessions':HORIZON,'probability_up':prob,
            'signal':'CONSIDER_LONG_NEXT_OPEN' if prob>=PROBABILITY_THRESHOLD else 'STAY_CASH',
            'snapshot_sha256':mhash,'market_input_sha256':barhash,
            'feature_values':dict(zip(FEATURE_SUBSET,point.tolist())),
            'never_send_orders':True,'champion_approved':False,'holdout_retrospective_scored':False}


def _verify_chain(logdir:Path)->tuple[str,int]:
    entries=sorted(logdir.glob('*.json')) if logdir.exists() else []
    prior='GENESIS';prev_session='';n=0
    for fp in entries:
        record=json.loads(fp.read_bytes())
        if fp.name!=record['forecast_origin_session']+'.json' or record.get('previous_entry_hash')!=prior:
            raise ValueError('Broken/renamed event chain')
        if record['forecast_origin_session']<=prev_session:
            raise ValueError('Nonmonotone forward signal chain')
        digest=record.pop('entry_hash')
        if sha(canonical(record))!=digest:raise ValueError('Tampered forward signal')
        record['entry_hash']=digest
        prior=digest;prev_session=record['forecast_origin_session'];n+=1
    return prior,n


def append_signal(signal:dict,logdir:Path)->dict:
    if signal['status']!='UNVERIFIED_RESEARCH_SHADOW_ONLY' or not signal['never_send_orders']:
        raise ValueError('Not a valid research shadow event')
    prev,n=_verify_chain(logdir)
    date_str=signal['forecast_origin_session']; path=logdir/(date_str+'.json')
    if path.exists():
        old=json.loads(path.read_bytes())
        if any(old.get(k)!=v for k,v in signal.items()):raise ValueError('Existing signal differs; immutable')
        return {'status':'ALREADY_LOGGED','session':date_str,'events':n}
    if n and date_str<=max(f.stem for f in logdir.glob('*.json')):
        raise ValueError('Cannot backfill/reorder paper predictions')
    entry={**signal,'previous_entry_hash':prev}
    entry['entry_hash']=sha(canonical(entry))
    _atomic_create(path,canonical(entry))
    return {'status':'FORWARD_SHADOW_SIGNAL_RECORDED_NO_ORDERS','session':date_str,
            'events':n+1,'entry_hash':entry['entry_hash']}


def main():
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest='action',required=True)
    f=sub.add_parser('freeze'); f.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'))
    f.add_argument('--paired',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'))
    f.add_argument('--snapshot',type=Path,default=Path('reports/g3_4/shadow_frozen_snapshot.json'))
    s=sub.add_parser('signal'); s.add_argument('--snapshot',type=Path,default=Path('reports/g3_4/shadow_frozen_snapshot.json'))
    s.add_argument('--fresh-bars',type=Path,required=True);s.add_argument('--asof',required=True)
    s.add_argument('--journal',type=Path,default=Path('reports/g3_4/forward_events'))
    c=sub.add_parser('check');c.add_argument('--journal',type=Path,default=Path('reports/g3_4/forward_events'))
    args=ap.parse_args()
    if args.action=='freeze':result=freeze(args.adjusted,args.paired,args.snapshot)
    elif args.action=='signal':result=append_signal(compute_signal(args.snapshot,args.fresh_bars,asof=args.asof),args.journal)
    else:
        end,n=_verify_chain(args.journal);result={'status':'SHADOW_CHAIN_VALID','events':n,'last_hash':end,
           'champion_approved':False,'broker_execution':False}
    print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':main()

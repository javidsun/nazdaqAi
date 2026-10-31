"""F6: frozen, research-only third-party public QQQ OHLCV walk-forward experiment.

This module never places orders, reports no verified trading profitability,
and does not score the 2025-2026 holdout for model selection.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha1, sha256
import io
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, brier_score_loss, roc_auc_score, log_loss

from nasdaq_ai.features import build_features, build_training_dataset, load_catalog

SOURCE_COMMIT = 'f7e60d082b9bb1ff1532c9a467ec6a8aa8375680'
SOURCE_BLOB_SHA = 'abc978abc89bd0cda7f62fa57023e077be797c83'
SOURCE_URL = f'https://raw.githubusercontent.com/riverfjs/notification/{SOURCE_COMMIT}/data/tickers/QQQ.csv'
START = '2015-01-01'
END = '2026-10-16'
HOLDOUT_START = '2025-01-01'
DEV_START = '2020-01-01'
DEV_END = '2025-01-01'
THRESHOLD = 0.60  # Frozen BEFORE seeing development test metrics
FEE_BPS = 1.0
SLIP_BPS = 2.0
FEATURES = ('return_1d', 'return_3d', 'return_5d', 'volatility_5d',
            'ma5_gap', 'intraday_range', 'volume_ratio5')
MODELS = ('always_up', 'unconditional', 'logistic', 'xgboost', 'lightgbm')


def git_blob_sha(data: bytes) -> str:
    return sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def download_pinned(dest: Path, *, timeout: int = 25) -> Path:
    import requests
    resp = requests.get(SOURCE_URL, timeout=timeout)
    resp.raise_for_status()
    if git_blob_sha(resp.content) != SOURCE_BLOB_SHA:
        raise ValueError('Pinned source content SHA mismatch — reject')
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(resp.content)
    return dest


def load_qqq(raw: bytes, *, strict_calendar: bool = True) -> pd.DataFrame:
    if git_blob_sha(raw) != SOURCE_BLOB_SHA:
        raise ValueError('GitHub source blob SHA mismatch')
    frame = pd.read_csv(io.BytesIO(raw))
    if frame.columns.tolist() != ['date','o','h','l','c','v']:
        raise ValueError('Unexpected vendor schema')
    frame = frame.rename(columns=dict(o='open',h='high',l='low',c='close',v='volume'))
    frame = frame.loc[(frame.date >= START) & (frame.date <= END)].copy()
    if len(frame) < 2400 or frame.date.duplicated().any() or not frame.date.is_monotonic_increasing:
        raise ValueError('Missing, unsorted or duplicate QQQ days')
    parsed = pd.to_datetime(frame.date, errors='raise')
    if parsed.dt.strftime('%Y-%m-%d').ne(frame.date).any():
        raise ValueError('Noncanonical dates')
    x = frame[['open','high','low','close','volume']].to_numpy(dtype=float)
    if not np.isfinite(x).all() or np.any(x[:, :4] <= 0) or np.any(x[:, 4] < 0):
        raise ValueError('Missing / impossible price or volume')
    if np.any(x[:,1] < x[:,[0,2,3]].max(axis=1)) or np.any(x[:,2] > x[:,[0,1,3]].min(axis=1)):
        raise ValueError('Invalid OHLC hierarchy')
    if strict_calendar:
        import exchange_calendars as xcals
        cal = xcals.get_calendar('XNYS')
        sessions = cal.sessions_in_range(pd.Timestamp(frame.date.iloc[0]), pd.Timestamp(frame.date.iloc[-1]))
        observed = pd.DatetimeIndex(frame.date)
        if sessions.tz is not None:
            observed = observed.tz_localize(sessions.tz)
        missing = sessions.difference(observed)
        extra = observed.difference(sessions)
        if len(missing) or len(extra):
            raise ValueError(f'XNYS session mismatch: missing={list(missing[:5])}, extra={list(extra[:5])}')
    frame = frame.set_index('date')
    return frame


def prepare_labels(frame: pd.DataFrame) -> dict[int,pd.DataFrame]:
    features = build_features(frame, load_catalog())
    if tuple(features.columns) != FEATURES:
        raise ValueError('Unexpected feature engineering contract')
    return {h: build_training_dataset(frame, features, h) for h in (1,3,5)}


def model_probabilities(train: pd.DataFrame, test: pd.DataFrame, kind: str,
                        *, features: tuple[str,...] = FEATURES) -> np.ndarray:
    if not features or len(set(features))!=len(features) or not set(features).issubset(FEATURES):
        raise ValueError("Invalid model feature subset")
    X = train[list(features)].astype(float)
    y = train['target'].to_numpy(dtype=int)
    Z = test[list(features)].astype(float)
    prior = (y.sum()+1.0)/(len(y)+2.0)
    if kind == 'always_up': return np.ones(len(Z))
    if kind == 'unconditional': return np.full(len(Z),prior)
    if len(np.unique(y)) < 2: return np.full(len(Z),prior)
    if kind == 'logistic':
        mod = make_pipeline(StandardScaler(),LogisticRegression(max_iter=1500,random_state=42,C=0.1))
    elif kind == 'xgboost':
        from xgboost import XGBClassifier
        mod = XGBClassifier(n_estimators=100,max_depth=2,learning_rate=0.03,subsample=0.85,
                            colsample_bytree=0.9,reg_lambda=10,eval_metric='logloss',
                            random_state=42,n_jobs=1,tree_method='hist')
    elif kind == 'lightgbm':
        from lightgbm import LGBMClassifier
        mod = LGBMClassifier(n_estimators=100,num_leaves=7,max_depth=3,min_child_samples=40,
                             learning_rate=0.03,reg_lambda=10,random_state=42,n_jobs=1,
                             verbosity=-1,deterministic=True,force_col_wise=True)
    else: raise ValueError(f'Unknown model {kind}')
    mod.fit(X,y)
    return np.clip(mod.predict_proba(Z)[:,1],1e-8,1-1e-8)


def walk_forward(df: pd.DataFrame, h: int) -> tuple[pd.DataFrame,dict]:
    d = df.copy()
    d['target'] = d[f'target_up_{h}d'].astype(int)
    d['maturity'] = d[f'target_end_session_{h}d']
    if not d.index.is_monotonic_increasing: raise ValueError('Nonmonotonic dates')
    predictions=[]; summaries=[]
    for year in range(2020,2025):
        start=f'{year}-01-01'; end=f'{year+1}-01-01'
        # All training outcomes must have matured before first test session.
        train=d.loc[(d.index < start) & (d.maturity < start)]
        test=d.loc[(d.index >= start) & (d.index < end) & (d.maturity < HOLDOUT_START)]
        if len(train)<700 or len(test)<160: raise ValueError('Insufficient train/test samples')
        if train.maturity.max() >= test.index.min(): raise ValueError('Training target crosses test start')
        score = pd.DataFrame({'date':test.index,'target':test.target.to_numpy(),
                              'target_end_session':test.maturity.to_numpy(), 'fold_year':year})
        for model in MODELS:
            score[model] = model_probabilities(train,test,model)
        predictions.append(score)
        summaries.append({'year':year,'train_rows':len(train),'test_rows':len(test),
                          'last_train_label_maturity':str(train.maturity.max()),
                          'first_test_session':str(test.index.min()),
                          'last_test_label_maturity':str(test.maturity.max())})
    return pd.concat(predictions,ignore_index=True), {'folds':summaries,'holdout_start':HOLDOUT_START,
                                 'holdout_scored':False}


def prediction_metrics(p:pd.DataFrame,model:str)->dict:
    y=p.target.to_numpy(dtype=int);q=p[model].to_numpy(dtype=float)
    return {'brier':float(brier_score_loss(y,q)),
            'accuracy_at_0_5':float(accuracy_score(y,q>=.5)),
            'log_loss':float(log_loss(y,np.clip(q,1e-8,1-1e-8),labels=[0,1])),
            'roc_auc':float(roc_auc_score(y,q)) if len(np.unique(y))==2 else None,
            'samples':int(len(y))}


def simulate_development(bars:pd.DataFrame,predictions:pd.DataFrame,model:str,h:int)->tuple[pd.DataFrame,dict]:
    """Long/cash, nonoverlapping. Signals t close; entry t+1 open; exit t+h+1 open."""
    if model not in MODELS or h not in (1,3,5): raise ValueError('Unknown model/horizon')
    if not predictions.date.lt(HOLDOUT_START).all() or not predictions.target_end_session.lt(HOLDOUT_START).all():
        raise ValueError('Holdout price/label access disallowed')
    prices=bars.loc[bars.index < HOLDOUT_START].reset_index()
    idx={date:i for i,date in enumerate(prices.date)}
    signals={r.date:float(getattr(r,model)) for r in predictions.itertuples()}
    first=min(signals);last=max(signals)
    start=idx[first]+1
    # Last eligible price is last pre-holdout opening; held-out OHLC not touched.
    end=len(prices)-1
    cash=10000.; shares=0.; exit_idx=-1; active=None; trades=[]; equity=[]
    for i in range(start,end+1):
        date=str(prices.at[i,'date']);open_price=float(prices.at[i,'open'])
        if shares and i==exit_idx:
            exit_fill=open_price*(1-SLIP_BPS/10000)
            cash=shares*exit_fill*(1-FEE_BPS/10000)
            trades.append({'signal_date':active['signal_date'],'entry_date':active['entry_date'],
                           'exit_date':date,'probability':active['probability'],
                           'return_net':cash/active['allocated']-1})
            shares=0;active=None
        elif shares==0:
            previous=prices.at[i-1,'date']
            probability=signals.get(previous,0.0)
            if (probability>=THRESHOLD and i+h <= end):
                allocated=cash
                entry_fill=open_price*(1+SLIP_BPS/10000)
                shares=cash/(entry_fill*(1+FEE_BPS/10000))
                cash=0.;exit_idx=i+h
                active={'signal_date':previous,'entry_date':date,
                        'probability':probability,'allocated':allocated}
        equity.append(cash+shares*open_price)
    if shares:raise ValueError('Open position crossed holdout boundary')
    buy_entry=float(prices.at[start,'open'])*(1+SLIP_BPS/10000)
    bh_shares=10000./(buy_entry*(1+FEE_BPS/10000))
    bh_curve=[bh_shares*float(prices.at[j,'open']) for j in range(start,end+1)]
    bh_final=bh_shares*float(prices.at[end,'open'])*(1-SLIP_BPS/10000)*(1-FEE_BPS/10000)
    def dd(values):
        a=np.asarray(values,dtype=float)
        return float(np.min(a/np.maximum.accumulate(a)-1))
    tr=pd.DataFrame(trades,columns=['signal_date','entry_date','exit_date','probability','return_net'])
    return tr,{'net_return':cash/10000.-1,'buy_hold_net_return':bh_final/10000.-1,
               'max_drawdown':dd(equity),'buy_hold_max_drawdown':dd(bh_curve),
               'round_trips':int(len(tr)),
               'win_rate':float((tr.return_net>0).mean()) if len(tr) else None,
               'threshold':THRESHOLD,'fee_bps_per_side':FEE_BPS,'slippage_bps_per_side':SLIP_BPS,
               'first_entry_session':str(prices.at[start,'date']),
               'last_evaluation_open_session':str(prices.at[end,'date']),
               'capital_start':10000.0,'capital_end':float(cash),
               'holdout_scored':False,'profitability_verified':False,
               'note':'Third-party price adjustment basis unknown; open fills not independently verified.'}


def realized_market_diagnostics(bars:pd.DataFrame)->dict:
    close=bars['close'];rets=close.pct_change(fill_method=None)
    result={}
    for year, part in bars.groupby(bars.index.str[:4]):
        c=part.close;peak=c.cummax();draw=(c/peak-1).min()
        result[year]={'rows':len(part),'return_first_to_last_close':float(c.iloc[-1]/c.iloc[0]-1),
                      'within_year_max_close_drawdown':float(draw)}
    # Observations about holdout prices are descriptive, not prediction model scoring.
    return {'annual_descriptive_only':result, 'volatility_20d_latest':float(rets.rolling(20).std().iloc[-1]),
            'volatility_60d_latest':float(rets.rolling(60).std().iloc[-1])}


def run(source_csv:Path,out_dir:Path,*,require_pinned:bool=True,strict_calendar:bool=True)->dict:
    raw=source_csv.read_bytes()
    if require_pinned and git_blob_sha(raw)!=SOURCE_BLOB_SHA: raise ValueError('Unpinned QQQ dataset')
    bars=load_qqq(raw,strict_calendar=strict_calendar)
    datasets=prepare_labels(bars)
    out_dir.mkdir(parents=True,exist_ok=True)
    score={};pred_dir=out_dir/'predictions';pred_dir.mkdir(exist_ok=True)
    for h,data in datasets.items():
        p,provenance=walk_forward(data,h)
        p.to_csv(pred_dir/f'dev_h{h}.csv',index=False)
        stats={}
        for model in MODELS:
            trade,perf=simulate_development(bars,p,model,h)
            trade.to_csv(pred_dir/f'trades_h{h}_{model}.csv',index=False)
            stats[model]={'forecast':prediction_metrics(p,model),'economic':perf}
        score[f'h{h}']={'provenance':provenance,'models':stats}
    report={'phase':'F6','research_status':'THIRD_PARTY_PINNED_QQQ_CANDIDATE_NOT_VENDOR_AUDITED',
            'market_live_profitability_verified':False,'ticker':'QQQ',
            'source_url':SOURCE_URL,'source_blob_sha1':git_blob_sha(raw),
            'source_sha256':sha256(raw).hexdigest(),'observations':int(len(bars)),
            'from_session':str(bars.index.min()),'through_session':str(bars.index.max()),
            'price_adjustment_policy':'UNKNOWN_SOURCE_PROVIDER_DO_NOT_APPROVE_EXECUTABLE_FILLS',
            'no_holdout_scoring':True,'final_holdout_start':HOLDOUT_START,
            'research_dev_2020_2024':score,
            'market_descriptive':realized_market_diagnostics(bars),
            'next_gate':'Independent vendor validation, as-of corporate action policy, frozen holdout once, paper trading.'}
    (out_dir/'f6_report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    return report


def main()->None:
    parser=argparse.ArgumentParser(description='F6 pinned QQQ real research — does NOT place trades')
    parser.add_argument('--source-csv',type=Path,default=Path('data/real_qqq/QQQ_source_pinned.csv'))
    parser.add_argument('--output',type=Path,default=Path('data/f6_real_results'))
    parser.add_argument('--download',action='store_true')
    args=parser.parse_args()
    if args.download: download_pinned(args.source_csv)
    print(json.dumps(run(args.source_csv,args.output),ensure_ascii=False,indent=2))

if __name__=='__main__':main()

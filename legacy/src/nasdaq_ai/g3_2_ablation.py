"""G3.2 exact-source feature ablation: frozen 2020–2024 purged annual DEV.

No holdout labels, no final model promotion. Requires BOTH ORIGINAL pinned
source CSV byte files. Not replaceable by G3 CSV prediction/equity evidence.
"""
from __future__ import annotations
import argparse
import json
from hashlib import sha256
from pathlib import Path
import numpy as np
import pandas as pd
import yaml
from nasdaq_ai.dual_source_backtest import reconcile, simulate, buyhold
from nasdaq_ai.real_e2e import replay_ledger, _assert_same_ledger
from nasdaq_ai.executable_targets import make_execution_aligned_datasets
from nasdaq_ai.features import build_features, load_catalog
from nasdaq_ai.g3_metrics import risk_metrics, paired_return_bootstrap, benchmark_curve
from nasdaq_ai.real_research import (
    SOURCE_BLOB_SHA, git_blob_sha, FEATURES, HOLDOUT_START,
    model_probabilities, prediction_metrics, THRESHOLD,
)
from nasdaq_ai.dual_source_backtest import RAW_SOURCE_GIT_BLOB_SHA

HORIZONS=(1,3,5)
MODELS=('logistic','xgboost','lightgbm')
YEARS=(2020,2021,2022,2023,2024)
SET_NAMES=('full',)+tuple('drop_'+x for x in FEATURES)


def validate_spec(spec:dict)->None:
    if (spec.get('protocol')!='G3.2-DEV-ABLATION-FROZEN-v1'
        or tuple(spec['horizons'])!=HORIZONS
        or tuple(spec['base_models'])!=MODELS
        or tuple(spec['feature_subsets'])!=SET_NAMES
        or tuple(spec['test_years'])!=YEARS
        or spec['threshold']!=THRESHOLD
        or spec['holdout_first_session']!=HOLDOUT_START
        or spec['feature_ablation_gate']!='DIAGNOSTIC_ONLY_NEVER_PROMOTE'):
        raise ValueError('G3.2 preregistration mismatch: fail closed')


def subsets()->dict[str,tuple[str,...]]:
    return {'full':FEATURES,**{'drop_'+x:tuple(k for k in FEATURES if k!=x) for x in FEATURES}}


def train_oof(d:pd.DataFrame, h:int, model:str, feature_names:tuple[str,...], predict=None)->tuple[pd.DataFrame,list]:
    """Refit fresh at start of each year; labels fully matured pre-fold."""
    if h not in HORIZONS or model not in MODELS or not feature_names:
        raise ValueError('Unexpected model/feature/horizon')
    if not set(feature_names).issubset(FEATURES) or len(set(feature_names))!=len(feature_names):
        raise ValueError('Unknown or duplicate feature')
    if not d.index.is_monotonic_increasing or d.index.has_duplicates:
        raise ValueError('Unsorted or duplicated training dates')
    frame=d.copy()
    frame['target']=frame[f'target_up_{h}d'].astype(int)
    frame['maturity']=frame[f'target_end_session_{h}d']
    infer=model_probabilities if predict is None else predict
    out=[]; folds=[]
    for yr in YEARS:
        start=f'{yr}-01-01';end=f'{yr+1}-01-01'
        train=frame.loc[(frame.index<start)&(frame.maturity<start)]
        test=frame.loc[(frame.index>=start)&(frame.index<end)&(frame.maturity<HOLDOUT_START)]
        if len(train)<700 or len(test)<160:
            raise ValueError('Insufficient annual fold evidence')
        if train.maturity.max()>=test.index.min():
            raise ValueError('Leaky training label crosses test fold')
        probs=np.asarray(infer(train,test,model,features=feature_names),dtype=float)
        if (len(probs)!=len(test) or not np.isfinite(probs).all() or
            np.any((probs<0)|(probs>1))):
            raise ValueError('Invalid predicted probability')
        result=pd.DataFrame({'date':test.index.to_numpy(),
            'target':test.target.to_numpy(),
            'target_end_session':test.maturity.to_numpy(),
            'fold_year':yr,model:probs})
        out.append(result)
        folds.append({'year':yr,'train_rows':len(train),'test_rows':len(test),
                      'last_train_label_maturity':str(train.maturity.max()),
                      'first_test_session':str(test.index.min()),
                      'last_test_label_maturity':str(test.maturity.max())})
    result=pd.concat(out,ignore_index=True)
    if not result.date.lt(HOLDOUT_START).all() or not result.target_end_session.lt(HOLDOUT_START).all():
        raise ValueError('G3.2 test leak into holdout')
    return result,folds


def _hash(path:Path)->str:
    return sha256(path.read_bytes()).hexdigest()


def run(adjusted:Path,raw:Path,protocol:Path,output:Path,*,
        prior:Path|None=None, names:tuple[str,...]|None=None,
        model_names:tuple[str,...]|None=None)->dict:
    """Full research-only model re-training with immutable original input SHA."""
    spec=yaml.safe_load(protocol.read_text())
    validate_spec(spec)
    a=adjusted.read_bytes();b=raw.read_bytes()
    if git_blob_sha(a)!=SOURCE_BLOB_SHA or git_blob_sha(b)!=RAW_SOURCE_GIT_BLOB_SHA:
        raise ValueError('G3.2 refuses any modified/partial market input')
    adj,exec_,source_audit=reconcile(a,b)
    # This model's entire target frame and feature matrix are bounded to 2024.
    # Original source tail is hashed but never fed to training or evaluation.
    if adj.index.max()>='2025-01-01' or exec_.index.max()>='2025-01-01':
        raise ValueError('Holdout in adjusted or executable frames')
    labels=make_execution_aligned_datasets(adj,exec_)
    selected=subsets()
    if names is not None:
        if any(n not in selected for n in names):raise ValueError('Unknown feature ablation')
        selected={k:v for k,v in selected.items() if k in names}
    chosen=MODELS if model_names is None else model_names
    if any(m not in MODELS for m in chosen):raise ValueError('Unknown challenger model')
    prev={}
    if prior is not None and prior.exists():
        from nasdaq_ai.g3_2_economics import load_evidence
        _,prev=load_evidence(prior)
    output.mkdir(parents=True,exist_ok=True)
    report={'status':'G3_2_PINNED_SOURCE_DEV_ABLATION_EXECUTED_RESEARCH_ONLY',
            'protocol':spec['protocol'],'protocol_sha256':_hash(protocol),
            'source_adjusted_sha256':sha256(a).hexdigest(),
            'source_raw_sha256':sha256(b).hexdigest(),
            'source_git_blobs':[SOURCE_BLOB_SHA,RAW_SOURCE_GIT_BLOB_SHA],
            'source_bytes_verified_in_this_python_run':True,
            'source_reconciliation_audit':source_audit,
            'holdout_2025_plus_scored':False,'promoted_model':None,
            'continuous_learning_approved':False,
            'selective_inference_note':'72 possible model/horizon/feature-subset combinations; hypothesis generation on previously inspected DEV, not new external validation',
            'feature_subsets':{k:list(v) for k,v in selected.items()},
            'horizons':{},'artifacts_sha256':{}}
    for h in HORIZONS:
        horizons={}
        for model in chosen:
            score={}
            for subset,feature_names in selected.items():
                pred,folds=train_oof(labels[h],h,model,feature_names)
                path=output/f'predictions_h{h}_{model}_{subset}.csv'
                pred.to_csv(path,index=False,float_format='%.17g')
                initial=simulate(exec_,pred,model,h)
                transactions,equity,independent=replay_ledger(exec_,pred,model,h)
                _assert_same_ledger(initial,independent)
                m=risk_metrics(equity)
                if abs(m['end_capital_usd']-initial['capital_end'])>1e-6:
                    raise AssertionError('Ledger and risk metrics disagree')
                prior_parity=None
                if subset=='full' and h in prev:
                    old=prev[h]
                    if pred.date.tolist()!=old.date.tolist():
                        prior_parity=False
                    else:
                        prior_parity=bool(np.allclose(pred[model].to_numpy(float),old[model].to_numpy(float),atol=1e-6,rtol=1e-6))
                bh=benchmark_curve(exec_,pred)
                bootstrap=paired_return_bootstrap(equity,bh,resamples=int(spec['bootstrap_resamples']),
                    comparisons=72,seed=42,block_size=20)
                probabilities=prediction_metrics(pred,model)
                benchmark=buyhold(exec_,pred)
                score[subset]={'features':list(feature_names),'folds':folds,
                    'prediction':probabilities,
                    'economics':{'net_profit_usd':m['net_profit_usd'],
                                 'sharpe_rf0':m['annualized_sharpe_rf0'],
                                 'max_drawdown':m['max_drawdown'],
                                 'cagr':m['cagr'],
                                 'round_trips':int(len(transactions)),
                                 'buyhold_profit_usd':benchmark['net_profit'],
                                 'bonferroni_72_lower_daily_excess':bootstrap['lower_bonferroni_percentile'],
                                 'bootstrap_lower_exceeds_zero':bootstrap['lower_exceeds_zero']},
                    'full_model_original_run_parity':prior_parity,
                    'decision':'DIAGNOSTIC_ONLY_NO_PROMOTION'}
                for artifact in (path,):
                    report['artifacts_sha256'][artifact.name]=_hash(artifact)
            horizons[model]=score
        report['horizons'][f'h{h}']=horizons
    report['experiment_count']=sum(len(v) for row in report['horizons'].values() for v in row.values())
    (output/'g3_2_ablation.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    return report


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'))
    ap.add_argument('--paired-raw',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'))
    ap.add_argument('--protocol',type=Path,default=Path('configs/g3_2_protocol.yml'))
    ap.add_argument('--prior-run',type=Path,default=Path('reports/g3/run_20261017T212507_8119'))
    ap.add_argument('--output',type=Path,default=Path('reports/g3_2/real_source_feature_ablation'))
    args=ap.parse_args()
    result=run(args.adjusted,args.paired_raw,args.protocol,args.output,prior=args.prior_run)
    print(json.dumps({'status':result['status'],'experiments':result['experiment_count'],
                      'holdout_scored':result['holdout_2025_plus_scored'],
                      'output':str(args.output/'g3_2_ablation.json')}))
if __name__=='__main__':main()

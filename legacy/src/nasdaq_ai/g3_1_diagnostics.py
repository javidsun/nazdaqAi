"""G3.1 research: no retraining, no raw bars, no final holdout, no model promotion.

Prequential recalibration of the independently audited 2020-24 G3 development
predictions. Fits may see only prior fold forecasts with matured labels.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

HORIZONS=(1,3,5)
MODELS=('logistic','xgboost','lightgbm')
METHODS=('raw','platt_past_oof_logit_C1','isotonic_past_oof',
         'shrink_half_to_past_oof_prevalence','equal_weight_three_model_ensemble')
EPS=1e-8

def _digest(path:Path)->str:
    return sha256(path.read_bytes()).hexdigest()

def load_source_predictions(directory:Path, h:int, report:dict)->pd.DataFrame:
    if h not in HORIZONS: raise ValueError('Unsupported horizon')
    path=directory/f'predictions_h{h}.csv'
    expected=report.get('artifact_sha256',{}).get(path.name)
    if not expected or _digest(path)!=expected:
        raise ValueError(f'Pinned audited forecast output digest mismatch: {path.name}')
    d=pd.read_csv(path)
    required={'date','target','target_end_session','fold_year','unconditional',*MODELS}
    if not required.issubset(d): raise ValueError('Forecast columns missing')
    if len(d)<900 or d.date.duplicated().any() or not d.date.is_monotonic_increasing:
        raise ValueError('Out-of-fold predictions incomplete, duplicate or unordered')
    if not d.date.between('2020-01-01','2024-12-31').all():
        raise ValueError('Holdout/open period present in prediction dates')
    if not d.target_end_session.lt('2025-01-01').all():
        raise ValueError('Holdout label maturities cannot be scored')
    if set(d.fold_year.astype(int).unique())!={2020,2021,2022,2023,2024}:
        raise ValueError('Missing or extra development folds')
    if not (d.fold_year.astype(str)==d.date.str[:4]).all():
        raise ValueError('Incorrect fold provenance')
    if not d.target.isin([0,1]).all():raise ValueError('Invalid outcome')
    if not (d.target_end_session>=d.date).all(): raise ValueError('Outcome matured before signal')
    for col in (*MODELS,'unconditional'):
        if not (np.isfinite(d[col]).all() and d[col].between(0,1).all()):
            raise ValueError('Invalid probability')
    return d

def _logit(p):
    p=np.clip(np.asarray(p,dtype=float),EPS,1-EPS)
    return np.log(p/(1-p))

def prequential_predict(d:pd.DataFrame,kind:str,method:str)->pd.DataFrame:
    if kind not in MODELS or method not in METHODS:
        raise ValueError('Unknown preregistered model/method')
    pieces=[]
    for year in range(2021,2025):
        cut=f'{year}-01-01'
        train=d.loc[(d.fold_year<year)&(d.target_end_session<cut)].copy()
        test=d.loc[d.fold_year==year].copy()
        if len(train)<180 or len(test)<150:raise ValueError(f'Insufficient mature prior OOF history {year}')
        if not (train.date.lt(cut).all() and train.target_end_session.lt(cut).all() and test.date.ge(cut).all()):
            raise ValueError('Recalibration time leakage')
        p=test[kind].to_numpy(float)
        if method=='raw':cal=p
        elif method=='equal_weight_three_model_ensemble':
            cal=test[list(MODELS)].mean(axis=1).to_numpy(float)
        elif method=='shrink_half_to_past_oof_prevalence':
            cal=.5*p+.5*float(train.target.mean())
        elif method=='platt_past_oof_logit_C1':
            if len(train.target.unique())<2:raise ValueError('Degenerate calibration outcomes')
            fit=LogisticRegression(C=1.,max_iter=1000,random_state=42)
            fit.fit(_logit(train[kind].to_numpy()).reshape(-1,1),train.target.to_numpy(int))
            cal=fit.predict_proba(_logit(p).reshape(-1,1))[:,1]
        elif method=='isotonic_past_oof':
            if len(train.target.unique())<2:raise ValueError('Degenerate calibration outcomes')
            fit=IsotonicRegression(y_min=EPS,y_max=1-EPS,out_of_bounds='clip')
            fit.fit(train[kind].to_numpy(float),train.target.to_numpy(float))
            cal=fit.predict(p)
        else:raise AssertionError('unreachable')
        test=test[['date','target','target_end_session','fold_year','unconditional',kind]].copy()
        test['raw']=p
        test['probability']=np.clip(cal,EPS,1-EPS)
        test['method']=method
        test['model']=kind
        test['prior_oof_training_rows']=len(train)
        test['last_observed_calibration_maturity']=str(train.target_end_session.max())
        pieces.append(test)
    out=pd.concat(pieces,ignore_index=True)
    if not all(out.last_observed_calibration_maturity<out.fold_year.astype(str)+'-01-01'):
        raise ValueError('Calibration leakage after prediction')
    return out

def metrics(y,p)->dict:
    y=np.asarray(y,dtype=int);p=np.asarray(p,dtype=float)
    if not (len(y)>0 and np.isfinite(p).all() and ((p>=0)&(p<=1)).all()):
        raise ValueError('Invalid scoring input')
    bins=np.minimum((p*10).astype(int),9)
    ece=sum(np.sum(bins==i)/len(p)*abs(y[bins==i].mean()-p[bins==i].mean())
            for i in range(10) if (bins==i).any())
    return {'count':len(y),'brier':float(brier_score_loss(y,p)),
            'log_loss':float(log_loss(y,p,labels=[0,1])),
            'auc':float(roc_auc_score(y,p)) if len(np.unique(y))>1 else None,
            'ece_10':float(ece),'observed_positive_rate':float(y.mean()),
            'mean_probability':float(p.mean()),'mean_calibration_bias':float(p.mean()-y.mean()),
            'signals_ge_frozen_0_60':int((p>=.6).sum())}

def exploratory_paired_bootstrap_losses(y, candidate, baseline, *, seed=20261018,
                                        block_len=20,resamples=3000):
    """Exploratory paired block bootstrap; NOT multiple-comparison-certified."""
    y=np.asarray(y,float);a=np.asarray(candidate,float);b=np.asarray(baseline,float)
    delta=(a-y)**2-(b-y)**2
    n=len(y)
    if n<200:raise ValueError('Not enough development observations')
    rng=np.random.default_rng(seed)
    rets=np.empty(resamples)
    for k in range(resamples):
        starts=rng.integers(0,n,size=(n+block_len-1)//block_len)
        ix=(starts[:,None]+np.arange(block_len)[None,:])%n
        rets[k]=delta[ix.reshape(-1)[:n]].mean()
    return {'mean_brier_delta_candidate_minus_baseline':float(delta.mean()),
            'exploratory_95pct_ci':list(map(float,np.quantile(rets,[.025,.975]))),
            'confidence_not_adjusted_for_36_tests':True,
            'paired_block_length_sessions':block_len,'resamples':resamples}

def run(input_directory:Path,output_directory:Path,protocol:Path)->dict:
    spec=yaml.safe_load(protocol.read_text())
    if spec['protocol']!='G3.1-DEV-CALIBRATION-PREREG-v1':raise ValueError('Wrong preregistered protocol')
    if tuple(spec['horizons'])!=HORIZONS or tuple(spec['base_models'])!=MODELS or tuple(spec['methods'])!=METHODS:
        raise ValueError('Preregistration parameter mismatch')
    parent=input_directory/'python_real_e2e.json'
    report=json.loads(parent.read_text())
    if (report.get('status')!='EXECUTED_PINNED_PUBLIC_HISTORY_RESEARCH_ONLY' or
        report.get('holdout_2025_2026_scored') is not False or
        report.get('verified_python_on_pinned_original_csv') is not True):
        raise ValueError('Input is not approved real Python development evidence')
    out={'protocol':spec['protocol'],'source_run':spec['input_reference_run'],
         'source_report_sha256':_digest(parent),'protocol_sha256':_digest(protocol),
         'status':'EXECUTED_DEV_OOF_PROBABILITY_DIAGNOSTICS_ONLY',
         'holdout_2025_plus_loaded':False,'new_prices_loaded':False,
         'economic_backtest_replayed':False,'new_model_trained':False,
         'champion_selected':False,'continuous_learning_allowed':False,
         'comparison_years':[2021,2022,2023,2024],
         'multiple_testing_caution':'36 calibration comparisons plus prior G3 tests; 95pct CIs are exploratory, not familywise adjusted',
         'horizons':{}}
    result_frames=[]
    for horizon in HORIZONS:
        d=load_source_predictions(input_directory,horizon,report)
        by_year={}
        for year,sub in d.groupby('fold_year'):
            by_year[str(year)]={'outcomes_up':int(sub.target.sum()),'n':int(len(sub)),
                'observed_positive_rate':float(sub.target.mean()),
                'models':{model:{'mean_probability':float(sub[model].mean()),
                                 'brier':float(brier_score_loss(sub.target,sub[model])),
                                 'positive_signal_share_at_0_6':float((sub[model]>=.6).mean())}
                          for model in MODELS}}
        combos={}
        for model in MODELS:
            base_d=prequential_predict(d,model,'raw')
            base_prior=metrics(base_d.target,base_d.unconditional)
            per_method={}
            for method in METHODS:
                out_d=prequential_predict(d,model,method)
                assert out_d.date.equals(base_d.date)
                key=f'{model}__{method}'
                m=metrics(out_d.target,out_d.probability)
                yearly={str(year):metrics(x.target,x.probability)
                        for year,x in out_d.groupby('fold_year')}
                comp=exploratory_paired_bootstrap_losses(out_d.target,out_d.probability,
                    out_d.unconditional,seed=int(spec['bootstrap_seed'])+horizon)
                delta_raw=exploratory_paired_bootstrap_losses(out_d.target,out_d.probability,
                    out_d.raw,seed=int(spec['bootstrap_seed'])+horizon+100)
                per_method[method]={**m,'yearly':yearly,
                    'delta_vs_original_train_prevalence_baseline':comp,
                    'delta_vs_raw_model':delta_raw,
                    'brier_improves_original_baseline_descriptive':m['brier']<base_prior['brier'],
                    'not_final_model_promotion':True}
                out_d['horizon']=horizon
                result_frames.append(out_d)
            combos[model]={'original_unconditional_same_days':base_prior,
                           'methods':per_method}
        out['horizons'][f'h{horizon}']={'original_source_sha256':_digest(input_directory/f'predictions_h{horizon}.csv'),
                                     'yearly_root_cause_diagnostics':by_year,
                                     'models':combos}
    output_directory.mkdir(parents=True,exist_ok=True)
    detail=pd.concat(result_frames,ignore_index=True)
    detail.to_csv(output_directory/'prequential_predictions_dev_2021_2024.csv',index=False,float_format='%.17g')
    out['prediction_artifact_sha256']=_digest(output_directory/'prequential_predictions_dev_2021_2024.csv')
    path=output_directory/'g3_1_results.json'
    path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',type=Path,default=Path('reports/g3/run_20261017T212507_8119'))
    ap.add_argument('--output',type=Path,default=Path('reports/g3_1/prequential_calibration'))
    ap.add_argument('--protocol',type=Path,default=Path('configs/g3_1_protocol.yml'))
    args=ap.parse_args()
    r=run(args.input,args.output,args.protocol)
    print(json.dumps({'status':r['status'],'result':str(args.output/'g3_1_results.json'),
                      'holdout_scored':r['holdout_2025_plus_loaded'],
                      'promotion':r['champion_selected']}))
if __name__=='__main__':main()

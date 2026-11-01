"""G3.2 retrospective development-only execution-cost stress from SHA-sealed G3 ledgers.

IMPORTANT: Reconstructed opening prices/dividend proxies come from prior audited
trade/equity outputs, not original vendor bars; this is a dependent shadow replay.
It is NOT an independent source validation or a new ML model backtest.
"""
from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import pandas as pd
from nasdaq_ai.dual_source_backtest import simulate, buyhold
from nasdaq_ai.real_e2e import replay_ledger, _assert_same_ledger
from nasdaq_ai.g3_metrics import risk_metrics, paired_return_bootstrap, benchmark_curve, probability_metrics

HORIZONS=(1,3,5)
MODELS=('logistic','xgboost','lightgbm')
ALL=('always_up','unconditional')+MODELS
HOLDOUT='2025-01-01'
RUN_ID='run_20261017T212507_8119'


def digest(path:Path)->str:
    return sha256(path.read_bytes()).hexdigest()


def load_evidence(source:Path):
    path=source/'python_real_e2e.json'
    report=json.loads(path.read_text())
    if (report['status']!='EXECUTED_PINNED_PUBLIC_HISTORY_RESEARCH_ONLY'
        or report.get('holdout_2025_2026_scored') is not False
        or report.get('verified_python_on_pinned_original_csv') is not True):
        raise ValueError('Unverified or holdout-tainted original evidence')
    for name,checksum in report['artifact_sha256'].items():
        if '/' in name or name.startswith('.') or digest(source/name)!=checksum:
            raise ValueError('Historical evidence SHA-256 mismatch: '+name)
    preds={}
    for h in HORIZONS:
        p=pd.read_csv(source/f'predictions_h{h}.csv')
        if (p.empty or not p.date.is_monotonic_increasing or p.date.duplicated().any()
            or not p.date.lt(HOLDOUT).all() or not p.target_end_session.lt(HOLDOUT).all()):
            raise ValueError('Prediction dates invalid or holdout touched')
        preds[h]=p
    return report,preds


def recover_dev_bars(source:Path, report:dict, original_g3_eval:dict):
    """Infer only price/dividend proxy already latent in original sealed ledgers.

    Dividend on 2023-12-18 is not observable from any strategy position.
    Reconstruct that single event from the original benchmark's annual linked
    returns. This is a dependency/circularity, disclosed in all report outputs.
    Do NOT call this an independent market source or full model retraining.
    """
    reference=pd.read_csv(source/'equity_h1_always_up.csv')
    if len(reference)<1200 or reference.date.duplicated().any():
        raise ValueError('Invalid reference equity sessions')
    if not reference.date.lt(HOLDOUT).all():
        raise ValueError('Holdout present in historical ledger')
    dividend_observations=[]
    for h in HORIZONS:
        for kind in ALL+('logistic_gated',):
            cur=pd.read_csv(source/f'equity_h{h}_{kind}.csv')
            if not cur.date.equals(reference.date) or not np.allclose(cur.open_price,reference.open_price,atol=1e-7):
                raise ValueError('Source ledger prices/sessions inconsistent')
            previous_shares=cur.shares.shift(1)
            previously_held=previous_shares>0
            exit_cash=np.where((cur.shares==0)&previously_held,
                previous_shares*cur.open_price*(1-.0002)*(1-.0001),0.)
            implied=((cur.cash-cur.cash.shift(1)-exit_cash)/previous_shares).where(previously_held)
            dividend_observations.append(pd.DataFrame({'date':cur.date,'dividend':implied}).dropna())
    raw=pd.concat(dividend_observations,ignore_index=True)
    agg=raw.groupby('date').dividend.agg(['min','max','median','count'])
    if ((agg['max']-agg['min']).abs()>1e-7).any():
        raise ValueError('Conflicting dividend credits across independently audited ledgers')
    known=agg['median'].reindex(reference.date).fillna(0).to_numpy(float)
    if np.any(known<-1e-7):
        raise ValueError('Negative reconstructed dividends')
    known=np.where(known<1e-9,0,known)
    uncovered=sorted(set(reference.date)-set(raw.date))
    if uncovered != ['2020-01-03','2023-12-18','2024-12-31']:
        raise ValueError('Dividend coverage has changed: require exact original price CSVs')
    sh=10000/(float(reference.open_price.iloc[0])*(1+.0003))
    g3_h=original_g3_eval['horizons']['h5']['buyhold']
    if not np.isclose(g3_h['end_capital_usd'],report['results']['h5']['benchmark']['capital_end'],atol=1e-6):
        raise ValueError('G3 benchmark evidence disagree')
    # G3 cash/mark-to-market year-end records provide a scalar constraint per
    # calendar year; solve the unobserved ex-dividend 2023-12-18 without touching
    # external feed or inventing its amount.
    cumulative=0.;capital=10000.;implied_event=None;year_residuals={}
    for year,indices in reference.groupby(reference.date.str[:4]).groups.items():
        ys=list(indices)
        cumulative+=sh*float(np.sum(known[ys]))
        capital*=1+g3_h['annual_linked_returns'][year]['linked_return']
        mark=sh*float(reference.open_price.iloc[ys[-1]])*(.9997 if year=='2024' else 1.)
        residual=(capital-mark-cumulative)/sh
        year_residuals[year]=float(residual)
        if year=='2023':
            if not .1 < residual < 3:
                raise ValueError('Benchmark-implied 2023 dividend proxy implausible')
            pos=int(np.where(reference.date.to_numpy()=='2023-12-18')[0][0])
            known[pos]=residual
            cumulative+=sh*residual
            implied_event=float(residual)
        elif abs(residual)>1e-7:
            raise ValueError('Unknown benchmark dividend in another year; fail closed')
    prices=reference.rename(columns={'open_price':'open'}).set_index('date')[['open']]
    prices['dividend_estimated_at_ex_date']=known
    prices=pd.concat([pd.DataFrame({'open':[prices.open.iloc[0]],
        'dividend_estimated_at_ex_date':[0.]},index=['2020-01-02']),prices])
    prices.index.name='date'
    if (prices.index>=HOLDOUT).any():raise ValueError('Holdout accessed')
    audit={'underlying':'G3 original SHA-sealed equity ledgers, 2020-2024 only',
           'source_csv_bytes_loaded':False,'price_sessions':len(reference),
           'dividend_days_with_ledger_coverage':len(agg),
           'uncovered_overnight_sessions':uncovered,
           'inferred_dividend_proxy_from_prior_buyhold_2023_12_18_per_share':implied_event,
           'recover_2024_12_31_dividend_zero_supported_by_year_end_benchmark':True,
           'circularity':'One unobserved historical ex-date inferred from previously published buyhold yearly/economic result; not independent verification',
           'year_end_residuals_per_share_before_current_year_reconciliation':year_residuals}
    return prices,audit


def execute(source:Path, prior_eval:Path, dest:Path, *, cost_cases=None):
    if cost_cases is None:cost_cases=(('frozen_1_fee_2_slip',1.,2.),('stress_5_fee_5_slip',5.,5.),('stress_5_fee_10_slip',5.,10.))
    report,pred=load_evidence(source)
    previous=json.loads(prior_eval.read_text())
    if previous.get('final_holdout_2025_2026_scored') is not False:
        raise ValueError('Previously evaluated holdout')
    prices,audit=recover_dev_bars(source,report,previous)
    result={'status':'EXECUTED_G3_2_DEVELOPMENT_LEDGER_DERIVED_COST_STRESS_NOT_VENDOR_REPLAY',
            'source_run':RUN_ID,'source_sha256':digest(source/'python_real_e2e.json'),
            'prior_g3_evaluation_sha256':digest(prior_eval),
            'holdout_2025_plus_loaded':False,'vendor_original_source_bytes_loaded':False,
            'new_model_trained':False,'feature_ablation_trained':False,
            'model_promoted':False,'cash_dividends_are_estimated':True,
            'reconstruction_audit':audit,'prespecified_cases':[], 'horizons':{}}
    dest.mkdir(parents=True,exist_ok=True)
    for label,fee,slip in cost_cases:
        if fee<0 or slip<0:raise ValueError('Invalid cost stress')
        result['prespecified_cases'].append({'name':label,'fee_bps_each_side':fee,'slippage_bps_each_side':slip})
    for h in HORIZONS:
        models={}
        for label,fee,slip in cost_cases:
            benchmark=buyhold(prices,pred[h],fee_bps=fee,slippage_bps=slip)
            benchmark_path=benchmark_curve(prices,pred[h],fee_bps=fee,slippage_bps=slip)
            benchrisk=risk_metrics(benchmark_path)
            if abs(benchmark['capital_end']-benchrisk['end_capital_usd'])>1e-6:
                raise AssertionError('Independent benchmark ledger mismatch')
            rows={}
            for model in ALL:
                original=simulate(prices,pred[h],model,h,fee_bps=fee,slippage_bps=slip)
                trades,equity,independent=replay_ledger(prices,pred[h],model,h,fee_bps=fee,slippage_bps=slip)
                _assert_same_ledger(original,independent)
                metric=risk_metrics(equity)
                if abs(metric['net_profit_usd']-original['net_profit'])>1e-6:
                    raise AssertionError('Risk report disagrees with simulated net profit')
                if label=='frozen_1_fee_2_slip':
                    previous_model=report['results'][f'h{h}']['models'][model]['backtest']
                    if abs(metric['end_capital_usd']-previous_model['capital_end'])>1e-5:
                        raise AssertionError('FROZEN G3 PARITY FAILED')
                rows[model]={
                   'net_profit_usd':metric['net_profit_usd'],
                   'end_capital_usd':metric['end_capital_usd'],
                   'sharpe_rf0':metric['annualized_sharpe_rf0'],
                   'max_drawdown':metric['max_drawdown'],
                   'cagr':metric['cagr'],
                   'trades':len(trades),
                   'dividend_proxy_cash':original['dividend_proxy_cash'],
                   'better_profit_than_buyhold_descriptive':metric['end_capital_usd']>benchmark['capital_end'],
                }
                if model in MODELS:
                    paired=paired_return_bootstrap(equity,benchmark_path,comparisons=9,seed=42,resamples=1500,block_size=20)
                    rows[model]['bonferroni_lower_excess_daily']=paired['lower_bonferroni_percentile']
                    rows[model]['bootstrap_superiority_indicated']=paired['lower_exceeds_zero']
            if label=='frozen_1_fee_2_slip':
                prev_bench=report['results'][f'h{h}']['benchmark']
                if abs(benchmark['capital_end']-prev_bench['capital_end'])>1e-6:
                    raise AssertionError('Frozen buyhold parity failed')
            models[label]={'benchmark':benchmark,'models':rows}
        result['horizons'][f'h{h}']=models
    result['new_economic_experiment_count']=3*len(cost_cases)*len(MODELS)
    reportpath=dest/'g3_2_cost_stress.json'
    reportpath.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path,default=Path('reports/g3/'+RUN_ID))
    p.add_argument('--prior',type=Path,default=Path('reports/g3/g3_evaluation.json'))
    p.add_argument('--output',type=Path,default=Path('reports/g3_2/economic_stress'))
    a=p.parse_args();res=execute(a.source,a.prior,a.output)
    print(json.dumps({'status':res['status'],'output':str(a.output/'g3_2_cost_stress.json'),
                      'experiments':res['new_economic_experiment_count'],'holdout_loaded':False}))
if __name__=='__main__': main()


def replay_g3_1_changed_signals(source:Path, prior_eval:Path,
        previous_diagnostics:Path, output:Path, *, resamples:int=1500)->dict:
    """Re-evaluate 45 already-sealed G3.1 forecast variants economically on 2021–24.

    This closes G3.1's previous *economic* execution gap but is not a new,
    independent market source. Never trains or chooses an improved strategy.
    """
    input_report,preds=load_evidence(source)
    eval_json=json.loads(prior_eval.read_text())
    prices,audit=recover_dev_bars(source,input_report,eval_json)
    artifact=previous_diagnostics/'prequential_predictions_dev_2021_2024.csv'
    old=json.loads((previous_diagnostics/'g3_1_results.json').read_text())
    if (not old.get('holdout_2025_plus_loaded') is False or
        digest(artifact)!=old.get('prediction_artifact_sha256')):
        raise ValueError('G3.1 source predictions missing/modified or holdout accessed')
    all_preds=pd.read_csv(artifact)
    methods=('raw','platt_past_oof_logit_C1','isotonic_past_oof',
             'shrink_half_to_past_oof_prevalence','equal_weight_three_model_ensemble')
    result={'status':'EXECUTED_G3_2_G3_1_SAME_DATES_2021_2024_ECONOMIC_SHADOW_REPLAY',
        'source_run':RUN_ID,'original_g3_1_artifact_sha256':digest(artifact),
        'original_g3_1_report_sha256':digest(previous_diagnostics/'g3_1_results.json'),
        'development_only':True,'input_prices_vendor_verified_in_this_run':False,
        'economic_dividend_proxy_reconstructed_from_existing_ledgers':True,
        'holdout_scored':False,'promoted_model':None,
        'comparison_start_year':2021,'comparison_end_year':2024,
        'cost_cases':[{'name':'frozen_1_fee_2_slip','fee':1.,'slip':2.},
                      {'name':'stress_5_fee_5_slip','fee':5.,'slip':5.}],
        'models':{}}
    for h in HORIZONS:
        for model in MODELS:
            original_dev=preds[h]
            for method in methods:
                rows=all_preds[(all_preds.horizon==h)&(all_preds.model==model)&(all_preds.method==method)]
                if rows.empty or rows.date.duplicated().any() or not rows.date.is_monotonic_increasing:
                    raise ValueError('Invalid G3.1 changed forecast dates')
                if (rows.date.min()<'2021-01-01' or rows.date.max()>='2025-01-01'
                    or rows.target_end_session.max()>='2025-01-01'):
                    raise ValueError('G3.1 economic replay tried future or predeclared window')
                reference=original_dev.set_index('date').loc[rows.date]
                if (not np.array_equal(reference['target'].to_numpy(),rows.target.to_numpy())
                    or reference.target_end_session.to_numpy().tolist()!=rows.target_end_session.tolist()
                    or (method=='raw' and not np.allclose(reference[model].to_numpy(),rows.probability.to_numpy(),atol=1e-12))):
                    raise ValueError('G3.1 predictions do not match original G3 targets/features')
                p=rows[['date','target','target_end_session']].copy()
                p['candidate']=rows.probability.to_numpy(float)
                if (not np.isfinite(p.candidate).all() or not p.candidate.between(0,1).all()):
                    raise ValueError('Invalid changed forecast probability')
                k=f'h{h}__{model}__{method}'
                result['models'][k]={'horizon_sessions':h,'base_model':model,'method':method,
                                     'start':str(rows.date.min()),'end':str(rows.date.max()),
                                     'samples':len(rows),'cost_cases':{}}
                for condition in result['cost_cases']:
                    name,fee,slip=condition['name'],condition['fee'],condition['slip']
                    summary=simulate(prices,p,'candidate',h,fee_bps=fee,slippage_bps=slip)
                    trade,equity,indep=replay_ledger(prices,p,'candidate',h,fee_bps=fee,slippage_bps=slip)
                    _assert_same_ledger(summary,indep)
                    metrics=risk_metrics(equity)
                    benchmark=benchmark_curve(prices,p,fee_bps=fee,slippage_bps=slip)
                    bench=risk_metrics(benchmark)
                    ci=paired_return_bootstrap(equity,benchmark,comparisons=45,
                          resamples=resamples,block_size=20,seed=42+h)
                    result['models'][k]['cost_cases'][name]={
                        'net_profit_usd':metrics['net_profit_usd'],
                        'end_capital_usd':metrics['end_capital_usd'],
                        'cagr':metrics['cagr'],
                        'sharpe_rf0':metrics['annualized_sharpe_rf0'],
                        'max_drawdown':metrics['max_drawdown'],
                        'completed_trades':len(trade),
                        'buyhold_profit_usd_same_2021_2024_window':bench['net_profit_usd'],
                        'daily_excess_bootstrap_lower_bonferroni_45':ci['lower_bonferroni_percentile'],
                        'bootstrap_lower_positive':ci['lower_exceeds_zero'],
                        'brier_beats_prior_from_g3_1':old['horizons'][f'h{h}']['models'][model]['methods'][method]['brier_improves_original_baseline_descriptive'],
                        'candidate_approved':False}
    result['run_count']=len(result['models'])*len(result['cost_cases'])
    output.mkdir(parents=True,exist_ok=True)
    (output/'g3_2_g3_1_changed_signal_economics.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    return result

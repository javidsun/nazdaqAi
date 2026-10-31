#!/usr/bin/env python3
"""Independently inspect user-provided G3.2 forecast archive, not underlying PnL."""
import csv, io, json, math, hashlib, zipfile, argparse
from pathlib import Path
import numpy as np
from sklearn.metrics import roc_auc_score
BASELINES={'h1':0.2495481201496489,'h3':0.24648867732719668,'h5':0.24511996124063978}
SOURCE_SHA={'adjusted':'6ca2db3ccebbe659afc7216ccf2836a04134593a7e2e5d0daa779994213312e3','raw':'79a13f9d03c6b09842e0d6e1e01d802489560c86ae41451ec412d1c41e29fb0c'}

def audit(archive:Path):
    assert archive.is_file()
    original_sha=hashlib.sha256(archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('ZIP CRC failure')
        names=z.namelist()
        if len(names)!=len(set(names)): raise ValueError('duplicate paths')
        if any(n.startswith('/') or '..' in Path(n).parts or '\\' in n for n in names):raise ValueError('unsafe member')
        assert len(names)==74, len(names)
        root='reports/g3_2/real_source_feature_ablation/'
        report=json.loads(z.read(root+'g3_2_ablation.json'))
        if report['experiment_count']!=72 or len(report['artifacts_sha256'])!=72: raise ValueError('missing experiments')
        if report['source_adjusted_sha256']!=SOURCE_SHA['adjusted'] or report['source_raw_sha256']!=SOURCE_SHA['raw']:raise ValueError('source mismatch')
        if report['holdout_2025_plus_scored'] is not False or report['promoted_model'] is not None or report['continuous_learning_approved'] is not False:raise ValueError('holdout/promotion violation')
        if report['protocol_sha256']!=hashlib.sha256(z.read('configs/g3_2_protocol.yml')).hexdigest():raise ValueError('protocol mutated')
        if set(report['horizons'])!={'h1','h3','h5'}:raise ValueError('unexpected horizons')
        rec=[];rows_by_h={}
        for h, group in report['horizons'].items():
            assert set(group)=={'logistic','xgboost','lightgbm'}
            for model,subs in group.items():
                assert set(subs)==set(report['feature_subsets'])
                for subset,result in subs.items():
                    name=f'predictions_{h}_{model}_{subset}.csv'
                    raw=z.read(root+name)
                    if hashlib.sha256(raw).hexdigest()!=report['artifacts_sha256'][name]:raise ValueError('forecast hash mismatch '+name)
                    csv_rows=list(csv.DictReader(io.StringIO(raw.decode())))
                    if len(csv_rows)!=result['prediction']['samples']:raise ValueError('row count mismatch')
                    dates=[x['date'] for x in csv_rows];mat=[x['target_end_session'] for x in csv_rows]
                    if dates!=sorted(set(dates)) or dates[0]<'2020-01-01' or dates[-1]>='2025-01-01' or any(t>='2025-01-01' or t<d for t,d in zip(mat,dates)):
                        raise ValueError('date leakage or inconsistent date ordering')
                    if h in rows_by_h and rows_by_h[h][0] != dates:raise ValueError('different test date population')
                    if h in rows_by_h and rows_by_h[h][1] != [x['target'] for x in csv_rows]:raise ValueError('different label population')
                    rows_by_h.setdefault(h,(dates,[x['target'] for x in csv_rows]))
                    yy=np.asarray([int(x['target']) for x in csv_rows],dtype=float)
                    p=np.asarray([float(x[model]) for x in csv_rows],dtype=float)
                    if not np.isfinite(p).all() or ((p<0)|(p>1)).any() or not np.isin(yy,[0.,1.]).all():raise ValueError('invalid prediction')
                    brier=float(np.mean((p-yy)**2));auc=float(roc_auc_score(yy,p))
                    if abs(brier-result['prediction']['brier'])>1e-12 or abs(auc-result['prediction']['roc_auc'])>1e-12:
                        raise ValueError('prediction metric mismatch')
                    folds=result['folds']
                    if [f['year'] for f in folds]!=[2020,2021,2022,2023,2024]:raise ValueError('wrong folds')
                    if sum(f['test_rows'] for f in folds)!=len(csv_rows):raise ValueError('fold counts mismatch')
                    if any(f['last_train_label_maturity']>=f['first_test_session'] or f['last_test_label_maturity']>='2025-01-01' for f in folds):raise ValueError('fold leak')
                    if result['decision']!='DIAGNOSTIC_ONLY_NO_PROMOTION':raise ValueError('unexpected promotion')
                    economics=result['economics']
                    rec.append(dict(horizon=int(h[1:]),model=model,subset=subset,samples=len(csv_rows),brier=brier,roc_auc=auc,
                                    historical_baseline_brier=BASELINES[h],beats_historical_baseline_brier=brier<BASELINES[h],
                                    net_profit_usd=economics['net_profit_usd'],sharpe_rf0=economics['sharpe_rf0'],
                                    max_drawdown=economics['max_drawdown'],cagr=economics['cagr'],round_trips=economics['round_trips'],
                                    buyhold_profit_usd=economics['buyhold_profit_usd'],
                                    lower_daily_excess=economics['bonferroni_72_lower_daily_excess'],
                                    bootstrap_lower_exceeds_zero=economics['bootstrap_lower_exceeds_zero'],
                                    original_full_prediction_parity=result['full_model_original_run_parity'],
                                    predictions_file=root+name,sha256=report['artifacts_sha256'][name]))
        if len(rec)!=72:raise ValueError('run count wrong')
        if any(x['bootstrap_lower_exceeds_zero'] for x in rec):raise ValueError('unexpected positive bootstrap result')
        if any(x['original_full_prediction_parity'] is not True for x in rec if x['subset']=='full'):raise ValueError('original full parity missing')
        ordered=sorted(rec,key=lambda x:x['net_profit_usd'],reverse=True)
        best_auc=sorted(rec,key=lambda x:x['roc_auc'],reverse=True)
        improved=[x for x in rec if x['beats_historical_baseline_brier']]
        res={'audit_status':'OUTPUT_FORECAST_BYTES_AND_PROBABILITY_METRICS_VERIFIED_FINANCIAL_REPLAY_NOT_IN_ZIP',
             'archive_sha256':original_sha,'archive_bytes':archive.stat().st_size,'zip_members':len(names),
             'protocol':report['protocol'],'protocol_sha256':report['protocol_sha256'],
             'source_sha256_receipts':{'adjusted':report['source_adjusted_sha256'],'paired':report['source_raw_sha256']},
             'original_source_csv_bytes_in_evidence_zip':False,
             'trades_or_equity_for_ablations_in_evidence_zip':False,
             'holdout_2025_plus_scored':False,'models_promoted':0,
             'variants_reconciled':len(rec),'prediction_csv_sha256_verified':len(rec),
             'independently_recomputed_brier_auc_variants':len(rec),
             'all_full_prediction_parities_reported_true':True,
             'all_bootstrap_lower_bounds_nonpositive':True,
             'historical_baseline_brier_caveat':'G3 original unconditional baseline, matched horizon sample but not a new refit prequential comparator or adjusted for reusing DEV',
             'variants_with_brier_lower_than_historical_baseline':len(improved),
             'improved_probability_variants':[{'horizon':x['horizon'],'model':x['model'],'subset':x['subset'],'brier':x['brier'],'baseline_brier':x['historical_baseline_brier']} for x in improved],
             'positive_profit_over_buyhold_variants':sum(x['net_profit_usd']>x['buyhold_profit_usd'] for x in rec),
             'best_net_profit_variants':[{'horizon':x['horizon'],'model':x['model'],'subset':x['subset'],'net_profit_usd':x['net_profit_usd'],'sharpe_rf0':x['sharpe_rf0'],'brier':x['brier'],'auc':x['roc_auc'],'lower_daily_excess':x['lower_daily_excess']} for x in ordered[:8]],
             'max_auc_variant':{'horizon':best_auc[0]['horizon'],'model':best_auc[0]['model'],'subset':best_auc[0]['subset'],'auc':best_auc[0]['roc_auc']},
             'statistical_limitation':{'simultaneous_bonferroni_comparisons':72,'bootstrap_resamples':1500,'tail_probability':0.05/(2*72),
                 'expected_bootstrap_draws_per_tail':1500*0.05/(2*72),
                 'note':'Extreme two-sided Bonferroni tail below one empirical bootstrap observation; not precise for multiplicity-adjusted certification; and DEV has adaptive reuse.'},
             'rows':rec}
        return res

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('--output');args=p.parse_args();r=audit(Path(args.archive)); print('verified',len(r['rows']),'brier better',r['variants_with_brier_lower_than_historical_baseline'],'profit better',r['positive_profit_over_buyhold_variants']);
 if args.output:Path(args.output).write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')

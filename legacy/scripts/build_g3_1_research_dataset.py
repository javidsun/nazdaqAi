#!/usr/bin/env python3
"""Materialize a deterministic G3.1 research ledger from audited Python output.

Do not regenerate previous G3 evidence. Report only development probability
metrics, never altered trading/economic metrics from old equity curves.
"""
import hashlib, json
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1]
RES=ROOT/'reports/g3_1/prequential_calibration/g3_1_results.json'
DEST=ROOT/'knowledge/master/g3_1_experiments.yml'

def run():
    r=json.loads(RES.read_text())
    records=[];yearly=[]
    for h,values in r['horizons'].items():
        for model,comp in values['models'].items():
            base=comp['original_unconditional_same_days']
            for method,rep in comp['methods'].items():
                records.append({'experiment_id':f'G3.1-{h.upper()}-{model.upper()}-{method.upper()}',
                  'horizon_sessions':int(h[1:]),'base_model':model,'method':method,
                  'evaluation': 'previous-fold trained, 2021-2024 only (same dates as controls)',
                  'n':rep['count'],
                  'baseline_brier':base['brier'],
                  'candidate_brier':rep['brier'],
                  'candidate_log_loss':rep['log_loss'],'candidate_auc':rep['auc'],
                  'candidate_calibration_ece10':rep['ece_10'],
                  'mean_probability':rep['mean_probability'],
                  'observed_positive_rate':rep['observed_positive_rate'],
                  'bootstrap_exploratory_brier_delta':rep['delta_vs_original_train_prevalence_baseline'],
                  'baseline_outperformed_brier_descriptive':rep['brier']<base['brier'],
                  'fwer_significance_claim':False,'economic_replay_status':'NOT_RUN_OR_POSSIBLE_WITHOUT_VERIFIED_PRICE_BARS',
                  'promotion_status':'REJECTED_OR_RESEARCH_ONLY',
                  'source_report':'reports/g3_1/prequential_calibration/g3_1_results.json'})
                for year,score in rep['yearly'].items():
                    yearly.append({'horizon_sessions':int(h[1:]),'model':model,'method':method,
                                   'year':int(year),'metrics':score})
    data={'schema_version':'1.0.0','dataset_id':'NASDAQ-AI-G3.1-PREQUENTIAL-EXPERIMENTS',
          'release':'v1.1.0','as_of':'2026-10-18',
          'status':'DEVELOPMENT_ONLY_NO_EDGE_CERTIFICATION',
          'input_run':'run_20261017T212507_8119','input_json_sha256':r['source_report_sha256'],
          'precommitted_protocol':'configs/g3_1_protocol.yml','protocol_sha256':r['protocol_sha256'],
          'horizons':[1,3,5],
          'holdout_2025_plus_accessed':False,
          'economics_changed_signals_reevaluated':False,
          'feature_ablation_status':'DEFERRED_MISSING_ORIGINAL_PINNED_BAR_BYTES',
          'model_promotion':None,'statistical_significance':'NOT_DEMONSTRATED; 95pct bootstrap exploratory, not FWER corrected',
          'comparison_count':len(records), 'summary':
          'All 45 fixed original/alternative combinations across 3 horizons and 3 base models failed to beat unconditional baseline Brier on same 2021-24 dev dates.',
          'experiments':records,'by_year':yearly,
          'source_artifacts':{
             'input_dir':'reports/g3/run_20261017T212507_8119',
             'g3_1_predictions':'reports/g3_1/prequential_calibration/prequential_predictions_dev_2021_2024.csv',
             'g3_1_predictions_sha256':r['prediction_artifact_sha256']}}
    DEST.write_text(yaml.safe_dump(data,allow_unicode=True,sort_keys=False,width=120))
    return data
if __name__=='__main__':
    out=run();print(f"experiments={out['comparison_count']}, yearly_rows={len(out['by_year'])}")

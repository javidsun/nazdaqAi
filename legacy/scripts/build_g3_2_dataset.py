"""Materialize development-only research log from G3.2 evidence without rewriting predecessors."""
from pathlib import Path
from hashlib import sha256
import json,yaml
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'reports/g3_2/economic_stress'
DEST=ROOT/'knowledge/master/g3_2_experiments.yml'


def sha(path):return sha256(path.read_bytes()).hexdigest()

def run():
    a=BASE/'g3_2_cost_stress.json'
    b=BASE/'g3_2_g3_1_changed_signal_economics.json'
    old=ROOT/'configs/g3_2_protocol.yml'
    x=json.loads(a.read_text());y=json.loads(b.read_text())
    if (x['holdout_2025_plus_loaded'] is not False or y['holdout_scored'] is not False
         or x['model_promoted'] is not False or y['promoted_model'] is not None):
        raise ValueError('Unsafe stage status')
    main=[]
    for h,cases in x['horizons'].items():
        for case,obj in cases.items():
            for model in ('logistic','xgboost','lightgbm'):
                row=obj['models'][model]
                main.append({'experiment_id':f'G3_2_CSTRESS_{h.upper()}_{model.upper()}_{case.upper()}',
                    'status':'EXECUTED_LEDGER_DERIVED_DEV_ONLY','horizon':int(h[1:]),
                    'model':model,'cost_case':case,
                    'period':'2020-2024',
                    'net_profit_usd':row['net_profit_usd'],
                    'buyhold_net_profit_usd':obj['benchmark']['net_profit'],
                    'sharpe_rf0':row['sharpe_rf0'],
                    'max_drawdown':row['max_drawdown'],
                    'completed_round_trips':row['trades'],
                    'bootstrap_lower_excess_daily':row['bonferroni_lower_excess_daily'],
                    'model_accepted':False,
                    'source':str(a.relative_to(ROOT))})
    changed=[]
    for key,v in y['models'].items():
        for case,row in v['cost_cases'].items():
            changed.append({'experiment_id':f'G3_2_CAL_ECON_{key}_{case}',
                'status':'EXECUTED_LEDGER_DERIVED_DEV_ONLY',
                'period':'2021-2024',
                'horizon':v['horizon_sessions'],'model':v['base_model'],
                'calibration':v['method'],'cost_case':case,
                'net_profit_usd':row['net_profit_usd'],
                'buyhold_net_profit_usd':row['buyhold_profit_usd_same_2021_2024_window'],
                'sharpe_rf0':row['sharpe_rf0'],
                'max_drawdown':row['max_drawdown'],
                'completed_round_trips':row['completed_trades'],
                'bootstrap_lower_excess_daily':row['daily_excess_bootstrap_lower_bonferroni_45'],
                'model_accepted':False,'source':str(b.relative_to(ROOT))})
    planned=[]
    for h in [1,3,5]:
        for model in ('logistic','xgboost','lightgbm'):
            for subset in yaml.safe_load(old.read_text())['feature_subsets']:
                planned.append({'experiment_id':f'G3_2_ABL_H{h}_{model}_{subset}',
                     'horizon':h,'model':model,'feature_set':subset,
                     'status':'NOT_EXECUTED_MISSING_PINNED_2015_2024_BAR_BYTES',
                     'brier':None,'net_profit_usd':None,'source':None})
    obj={'schema_version':'1.0.0','dataset_id':'NASDAQ-AI-G3.2-DEV-ABLATION-AND-ECONOMICS',
       'release':'v1.2.0','as_of':'2026-10-18','stage':'G3_OPEN_G3_2_ECONOMIC_DIAGNOSTICS_COMPLETE_ABLATION_AWAITING_ORIGINAL_CSV',
       'originating_g3_python_run':'run_20261017T212507_8119',
       'parent_release':'v1.1.0','protocol_path':'configs/g3_2_protocol.yml',
       'protocol_sha256':sha(old),
       'evidence_checksums':{str(a.relative_to(ROOT)):sha(a),str(b.relative_to(ROOT)):sha(b)},
       'causality_guardrails':{'holdout_2025_plus_untouched':True,
                              'no_new_train_labels_from_source_in_this_environment':True,
                              'no_model_selected_or_promoted':True,
                              'source_vendor_cash_dividends_certified':False,
                              'historical_dev_reused_for_exploratory_hypothesis':True},
       'tradeoffs':[{'id':'TR-G3.2-001','question':'Re-run full feature ablation without vendor source?',
           'decision':'NO. Fail closed for new feature models; provide source-pinned Mac runner.',
           'reason':'Existing forecasts and equity cannot reconstruct causal 2015-2019 training OHLCV/features; no fake data.'},
         {'id':'TR-G3.2-002','question':'Can old verified equity ledgers support economic cost stress?',
           'decision':'YES, as dependent development shadow replay only.',
           'reason':'18 ledgers carry next-open prices and economic cash; one missing dividend proxy is solved from prior annual buyhold marks, disclosed as circular and not independent source.'},
         {'id':'TR-G3.2-003','question':'Use higher transaction costs as selection knobs?',
           'decision':'NO. Cases are predeclared stress tests, not optimised model parameters.'},
         {'id':'TR-G3.2-004','question':'Does positive historical net profit permit promotion?',
           'decision':'NO. Brier and multiple-comparison adjusted excess-return gates remain unpassed; repeated DEV exploration is not holdout.'},
         {'id':'TR-G3.2-005','question':'Include 2025-2026 to improve results?',
           'decision':'NO. Continue the untouched final holdout lock.'}],
       'cost_stress_experiments':main,'g3_1_calibrated_signal_economic_experiments':changed,
       'feature_ablation_planned_not_executed':planned,
       'experiment_counts':{'executed_original_model_cost_cases':len(main),
                            'executed_calibration_cost_cases':len(changed),
                            'awaiting_exact_raw_source_ablation_cases':len(planned)}}
    DEST.parent.mkdir(parents=True,exist_ok=True)
    DEST.write_text(yaml.safe_dump(obj,allow_unicode=True,sort_keys=False,width=120),encoding='utf-8')
    return obj
if __name__=='__main__':
    j=run();print(json.dumps(j['experiment_counts']))

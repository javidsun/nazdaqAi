#!/usr/bin/env python3
"""Recompute frozen no-go release decision from immutable G3.3 results; no holdout."""
import argparse, hashlib, json
from pathlib import Path
import yaml


def run(source:Path, config:Path, output:Path):
    raw=source.read_bytes();doc=json.loads(raw);policy=yaml.safe_load(config.read_text())
    if policy['decision']!='NO_GO_FOR_AUTONOMOUS_TRADING_AND_MODEL_PROMOTION':
        raise ValueError('Missing explicit NO-GO precondition')
    if doc.get('holdout_scored') is not False or doc.get('g3_2_portfolios_replayed')!=72:
        raise ValueError('Original research evidence incomplete/holdout state changed')
    tests=doc.get('simultaneous_bootstrap',{})
    # G3.3 JSON names must not be guessed or silently replaced with zero.
    if not tests:
        tests={str(x['block_size']):x for x in doc.get('statistical_results',[])}
    if not tests:
        for key,value in doc.items():
            if isinstance(value,dict) and {'10','20','40'}.issubset(value.keys()):
                tests=value
                break
    if not tests:raise ValueError('Cannot locate 10/20/40 session research bootstrap evidence')
    for k in ('10','20','40'):
        if tests[k]['positive_simultaneous_lower_count']!=0:
            raise ValueError('Model quality decision needs re-review')
    result={
       'run':'G3_4_RESEARCH_MODEL_DECISION_V1',
       'status':'NO_GO_CHAMPION_MODEL_PROMOTION',
       'stage':'G3_RESEARCH_SELECTION_CONCLUDED_NO_CONFIRMED_EDGE',
       'existing_g3_3_sha256':hashlib.sha256(raw).hexdigest(),
       'parent_report':str(source),
       'development_comparisons':72,
       'development_familywise_bootstrap_p20_exploratory':tests['20']['max_test_pvalue_exploratory'],
       'simultaneous_positive_lower_bounds':{k:tests[k]['positive_simultaneous_lower_count'] for k in ('10','20','40')},
       'holdout_2025_2026_scored':False,
       'promoted_champion':None,
       'conditional_shadow_hypothesis':policy['candidate']['id'],
       'shadow_is_approved_champion':False,
       'continuous_learning_state':'NO_SELF_TRAINING_NO_AUTOMATIC_MODEL_PROMOTION',
       'real_money_orders':'DISABLED',
       'prospective_forward_market_evidence_count':0,
       'not_verified':['future trading profitability','vendor dividends and market vintage',
                       'broker realistic fills','independent prospective model edge'],
       'scope':'final decision on already-collected 2020-24 DEV research; not proof of future absence of edge'
    }
    output.parent.mkdir(exist_ok=True,parents=True)
    output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    return result

if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('--report',type=Path,default=Path('reports/g3_3/g3_3_secondary_audit.json'))
 ap.add_argument('--config',type=Path,default=Path('configs/g3_4_shadow_protocol.yml'))
 ap.add_argument('--output',type=Path,default=Path('reports/g3_4/final_research_decision.json'))
 a=ap.parse_args();print(json.dumps(run(a.report,a.config,a.output),indent=2))

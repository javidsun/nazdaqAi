"""Explicit research integration. Four families remain required on all horizons."""
import argparse,hashlib,importlib,json,sys
from pathlib import Path
FAMILIES=('logistic_regression','xgboost','lightgbm','random_forest')
HORIZONS=(1,3,5)
def combine(baseline,sun):
    import math
    if set(baseline)!=set(FAMILIES):raise ValueError('all four baseline families required')
    for m in FAMILIES:
        if set(baseline[m])!={'1','3','5'}:raise ValueError('exact 1/3/5 required')
        if not all(isinstance(p,(int,float)) and math.isfinite(p) and 0<=p<=1 for p in baseline[m].values()):raise ValueError('invalid probability')
    if sun['mode']!='SHADOW_ONLY' or sun['ensemble_weight']!=0 or sun['execution_eligible']:raise ValueError('SUN promotion forbidden')
    if sorted(p['horizon_sessions'] for p in sun['predictions'])!=list(HORIZONS):raise ValueError('SUN horizons mismatch')
    for p in sun['predictions']:
        if not math.isfinite(p['p_up_raw']) or not 0<=p['p_up_raw']<=1:raise ValueError('SUN probability invalid')
    return {'mode':'RESEARCH_ONLY_NO_ORDERS','ensemble':{str(h):sum(baseline[m][str(h)] for m in FAMILIES)/4 for h in HORIZONS},'baseline_weights':dict.fromkeys(FAMILIES,.25),'sun_weight':0,'sun_shadow':sun,'target_comparability':'caller must supply matched target/cohort; Stage40 example is matched gross price proxy'}

def run(module_dir,checkpoint,expected_sha,request,baseline):
    if hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()!=expected_sha:raise ValueError('checkpoint checksum mismatch')
    sys.path.insert(0,str(Path(module_dir).resolve()));SUN=importlib.import_module('sun_model').SUN
    sun=SUN.load(checkpoint).infer(**request)
    return combine(baseline,sun)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--sun-module-dir',required=True);p.add_argument('--checkpoint',required=True);p.add_argument('--sha256',required=True);p.add_argument('--input',required=True);p.add_argument('--baseline',required=True);a=p.parse_args()
    print(json.dumps(run(a.sun_module_dir,a.checkpoint,a.sha256,json.loads(Path(a.input).read_text()),json.loads(Path(a.baseline).read_text())),indent=2))

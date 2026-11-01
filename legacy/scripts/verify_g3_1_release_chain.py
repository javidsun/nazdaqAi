#!/usr/bin/env python3
"""Verify historical provenance without trusting a summary-only status flag.

Run from inside the Master v1.1.0 folder, before release packaging.
Never accesses 2025+ bar files or scores any holdout dates.
"""
from pathlib import Path
from hashlib import sha256
import json, yaml
ROOT=Path(__file__).resolve().parents[1]
MASTER=ROOT.parent
RUN=ROOT/'reports/g3/run_20261017T212507_8119'
LEDGER=ROOT/'knowledge/master/predecessor_chain.yml'
def sha(p:Path):
    x=sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):x.update(chunk)
    return x.hexdigest()

def check():
    spec=yaml.safe_load(LEDGER.read_text())
    zipfile=MASTER/spec['previous_master_release']['path']
    if sha(zipfile)!=spec['previous_master_release']['sha256']:raise ValueError('PREVIOUS_MASTER_DIGEST_MISMATCH')
    old_zip=MASTER/spec['original_mac_g3_evidence']['path']
    if sha(old_zip)!=spec['original_mac_g3_evidence']['sha256']:raise ValueError('USER_G3_ZIP_DIGEST_MISMATCH')
    report=json.loads((RUN/'python_real_e2e.json').read_text())
    if report.get('holdout_2025_2026_scored') is not False:raise ValueError('INVALID_HOLDOUT_STATUS')
    verified=0
    for file,digest in report['artifact_sha256'].items():
        if sha(RUN/file)!=digest:raise ValueError('G3_OUTPUT_CHANGED:'+file)
        verified+=1
    if verified!=spec['g3_output_csv_count']:raise ValueError('G3_CSV_COUNT_CHANGED')
    for h in (1,3,5):
        import pandas as pd
        d=pd.read_csv(RUN/f'predictions_h{h}.csv')
        if not (d.date.lt('2025-01-01').all() and d.target_end_session.lt('2025-01-01').all()):
            raise ValueError('HOLDOUT_LEAK_IN_G3_INPUT')
    result=json.loads((ROOT/'reports/g3_1/prequential_calibration/g3_1_results.json').read_text())
    if result['holdout_2025_plus_loaded'] is not False or result['champion_selected'] is not False:
        raise ValueError('G3_1_STATUS_TAMPER')
    if sha(ROOT/'configs/g3_1_protocol.yml')!=result['protocol_sha256']:
        raise ValueError('G3_1_PROTOCOL_CHANGED')
    if sha(ROOT/'reports/g3_1/prequential_calibration/prequential_predictions_dev_2021_2024.csv')!=result['prediction_artifact_sha256']:
        raise ValueError('G3_1_OUTPUT_CHANGED')
    idx=yaml.safe_load((ROOT/'knowledge/master/master_index.yml').read_text())
    for record in idx['canonical_source_datasets']:
        if record.get('sha256') and record['path'].startswith('project/'):
            target=MASTER/record['path']
            if not target.exists() or sha(target)!=record['sha256']:
                raise ValueError('MASTER_CANONICAL_REFERENCE_STALE:'+record['path'])
    item=idx['g3_1_evidence']
    for pathfield,hashfield in [('dataset','dataset_sha256'),('g3_1_results','g3_1_results_sha256')]:
        if sha(MASTER/item[pathfield])!=item[hashfield]:
            raise ValueError('MASTER_G3_1_REFERENCE_STALE:'+pathfield)
    return {'status':'PASS','previous_master_verified':True,'user_original_evidence_verified':True,
            'g3_original_csv_artifacts_verified':verified,
            'g3_1_protocol_and_forecasts_verified':True,
            'holdout_scored':False,'champion_selected':False}
if __name__=='__main__':print(json.dumps(check(),indent=2))

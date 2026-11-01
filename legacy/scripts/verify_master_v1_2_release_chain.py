"""Verify append-only v1.2 release source chain and research status markers."""
from pathlib import Path
import yaml,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
MASTER=ROOT.parent

def sha(p):
    with p.open('rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def check():
    chain=yaml.safe_load((ROOT/'knowledge/master/predecessor_chain.yml').read_text())
    for key in ('previous_master_release','parent_master_v1_1','original_mac_g3_evidence'):
        v=chain[key]
        if sha(MASTER/v['path'])!=v['sha256']:
            raise AssertionError(f'PREDECESSOR_CHANGED:{key}')
    j=yaml.safe_load((ROOT/'knowledge/master/master_index.yml').read_text())
    if j['release']=='v1.2.1':
        parent=chain['parent_master_v1_2']
        if (parent['retention_mode']!='INDEPENDENT_PERSISTENT_CHATGPT_LIBRARY_RELEASE'
            or not parent['sha256_verified_pre_package']
            or len(parent['sha256'])!=64):
            raise AssertionError('PARENT_MASTER_V1_2_RECEIPT_MISSING')
        # This archive intentionally does NOT embed the parent ZIP again:
        # only receipt can be checked here; source and Git history are present.
    assert j['release'] in ('v1.2.0','v1.2.1','v1.3.0','v1.4.0','v1.5.0','v1.6.0')
    assert j['research_status']['promoted_champion'] is None
    assert j['research_status']['holdout_2025_plus_scored'] is False
    assert j['g3_2_evidence']['ablation_original_market_ml_retraining_executed'] is (j['release'] in ('v1.3.0','v1.4.0','v1.5.0','v1.6.0'))
    g3=json.loads((ROOT/'reports/g3/run_20261017T212507_8119/python_real_e2e.json').read_text())
    verified=0
    for name,digest in g3['artifact_sha256'].items():
        if sha(ROOT/'reports/g3/run_20261017T212507_8119'/name)!=digest:raise AssertionError('G3 artifact changed: '+name)
        verified+=1
    assert verified==40
    orig=json.loads((ROOT/'reports/g3_1/prequential_calibration/g3_1_results.json').read_text())
    assert orig['holdout_2025_plus_loaded'] is False
    p=ROOT/'reports/g3_1/prequential_calibration/prequential_predictions_dev_2021_2024.csv'
    assert sha(p)==orig['prediction_artifact_sha256']
    for tag in ('protocol','dataset','economic_cost_replay','g3_1_calibration_economic_replay'):
        ref=j['g3_2_evidence'][tag]
        if sha(MASTER/ref)!=j['g3_2_evidence'][tag+'_sha256']:
            raise AssertionError('G3.2 evidence changed: '+tag)
    import zipfile
    run_ledger=json.loads((ROOT/'knowledge/master/uploaded_run_ledger.json').read_text())
    for entry in run_ledger.get('runs',[]):
        candidate=ROOT/entry['file']
        if sha(candidate)!=entry['sha256']:raise AssertionError('G3 evidence ledger mismatch')
        with zipfile.ZipFile(candidate) as z:
            if z.testzip():raise AssertionError('G3 evidence ZIP CRC invalid')
    dataset=yaml.safe_load((ROOT/'knowledge/master/g3_2_experiments.yml').read_text())
    assert dataset['experiment_counts']=={'executed_original_model_cost_cases':27,
        'executed_calibration_cost_cases':90,
        'awaiting_exact_raw_source_ablation_cases':72}
    assert all(x['status'].startswith('NOT_EXECUTED') for x in dataset['feature_ablation_planned_not_executed'])
    for rel,digest in dataset['evidence_checksums'].items():
        assert sha(ROOT/rel)==digest
    for item in j['canonical_source_datasets']:
        if item.get('sha256') and item['path'].startswith('project/'):
            assert sha(MASTER/item['path'])==item['sha256'],item['path']
    if j['release'] in ('v1.3.0','v1.4.0','v1.5.0','v1.6.0'):
        new=json.loads((ROOT/'reports/g3_2/independent_file_audit.json').read_text())
        assert new['variants_reconciled']==72
        assert new['holdout_2025_plus_scored'] is False
        assert sha(MASTER/j['g3_2_evidence']['user_zip'])==j['g3_2_evidence']['user_zip_sha256']
        assert new['archive_sha256']==j['g3_2_evidence']['user_zip_sha256']
    return {'status':'PASS','parent_master_v1_1_unchanged':True,
        'g3_original_result_CSV_sha_verified':verified,
        'g3_1_immutable_forecast_verified':True,
        'g3_2_original_model_economic_scenarios':27,
        'g3_2_calibration_economic_scenarios':90,
        'g3_2_source_feature_ablation_scenarios_pending':(0 if j['release'] in ('v1.3.0','v1.4.0','v1.5.0','v1.6.0') else 72),
        'holdout_scored':False,'champion_promoted':False}
if __name__=='__main__':print(json.dumps(check(),indent=2))

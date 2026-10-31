"""One-time release metadata migration from canonical v1.0.0 master to G3.1 v1.1.0.
Never changes prior experiment files or original user uploaded evidence.
"""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import yaml
ROOT=Path(__file__).resolve().parents[1]
KN=ROOT/'knowledge'

def r(path):return yaml.safe_load(path.read_text(encoding='utf8'))
def w(path,data):path.write_text(yaml.safe_dump(data,sort_keys=False,allow_unicode=True,width=115),encoding='utf8')
def sha(path):return sha256(path.read_bytes()).hexdigest()

def run():
    k=r(KN/'knowledge.yml'); lg=r(KN/'event_log.yml')
    if len(k['records'])!=104 or len(lg['events'])!=100:raise ValueError('Require canonical v1.0 baseline; refuse accidental replay')
    if len(k['architecture_decisions'])!=39:raise ValueError('ADR baseline changed')
    k['architecture_decisions'].append({'id':'ADR-040','title':'Prior-fold matured-outcome calibration only; preserve G3 development evidence',
                                          'state':'ACCEPTED_G3_1_RESEARCH_NOT_MODEL_PROMOTION',
                                          'source_md':'docs/ADR_REGISTER.md#adr-040'})
    messages=[
      ('G3 canonical state correction after actual user Mac Python execution',
       'اجرای واقعی Python بر اساس خروجی مک با صحت ۴۰ فایل CSV و پروتکل G3 پایان یافته است؛ نگهبان‌های قدیمیِ BLOCKED_SSL یا BLOCKED_LIBOMP دیگر وضعیت جاری نیستند، اما هیچ مدل به عنوان Trading Edge پذیرفته نشده است.',
       'reports/g3/run_20261017T212507_8119/python_real_e2e.json','OBSERVED_IN_FILES'),
      ('G3.1 previous-fold calibration tests',
       'آزمایش‌های G3.1 فقط روی خروجی‌های Development سال‌های ۲۰۲۰–۲۰۲۴ انجام شد؛ برای ارزیابی ۲۰۲۱–۲۰۲۴، Platt، Isotonic، Shrinkage و Ensemble ساده در هیچ‌یک از ۹ ترکیب مدل و افق از Baseline پیشینه تاریخی در Brier بهتر نبودند؛ اجرای اقتصادی سیگنال‌های اصلاح‌شده انجام نشد و Holdout باز نشد.',
       'reports/g3_1/prequential_calibration/g3_1_results.json','DIRECTLY_TESTED')]
    for i,(topic,statement,ref,status) in enumerate(messages,start=105):
        key=f'NK-{i:04d}';eid=f'EVT-{i:04d}'
        k['records'].append({'id':key,'kind':'fact','topic':topic,'statement':statement,
          'source':{'medium':'local_artifact' if status=='OBSERVED_IN_FILES' else 'runtime_test',
                    'timestamp_start':'00:00:00','actor':'assistant',
                    'origin_type':'project_file_inspection','observed_on':'2026-10-18','reference':ref},
          'evidence_status':status,
          'rationale':'Original G3 remains immutable; G3.1 is development-only probability diagnostics without future holdout',
          'resolution_or_next_action':'Retain null result, secure verified raw price files for any new economic experiment',
          'related_adr_ids':['ADR-039' if i==105 else 'ADR-040'],
          'tags':['g3','g3_1','oof','calibration','no_promotion']})
        lg['events'].append({'event_id':eid,'at_source_time':'00:00:00',
          'event_type':'EVIDENCE_ANNOTATION','record_id':key,'summary':statement,
          'capture_method':'g3_1_development_only_research_evidence'})
    k['metadata']['version']='2.2.0';k['metadata']['as_of']='2026-10-18'
    k['current_guardrails'].update({
       'market_data_status':'USER_MAC_EXACT_PINNED_CSV_HASHES_VERIFIED_2026-10-17; G3_REAL_PYTHON_COMPLETED; SOURCE_BYTES_NOT_INCLUDED_IN_MASTER',
       'trained_model_status':'G3_REAL_PYTHON_OOF_2020_2024_EXECUTED; 9 CANDIDATES FAILED DEVELOPMENT_GATE; G3_1_ALL_CALIBRATION_VARIANTS_FAILED_BRIER_VS_BASELINE; NO_CHAMPION',
       'economic_backtest_status':'G3_2020_2024_INDEPENDENT_LEDGER_AND_USER_EVIDENCE_AUDITED; NO_CONFIRMED_TRADING_EDGE; G3_1_CHANGED_SIGNALS_NOT_BACKTESTED',
       'economic_profitability':'NOT_CERTIFIED_NO_STATISTICALLY_RELIABLE_EXCESS_RETURN',
       'phase_state':'G3_OPEN_G3_1_DEVELOPMENT_DIAGNOSTICS_COMPLETED_HOLDOUT_LOCKED_F8_DISABLED'})
    w(KN/'knowledge.yml',k);w(KN/'event_log.yml',lg)
    master=KN/'master/master_index.yml';idx=r(master)
    if idx['release']!='v1.0.0':raise ValueError('Bad prior release')
    idx['release']='v1.1.0';idx['as_of']='2026-10-18'
    idx['project_stage']='G3_1_DEV_DIAGNOSTICS_COMPLETED_NO_CANDIDATE_ACCEPTED_G3_OPEN'
    idx['research_status'].update({'g3_1_prequential_calibration':'EXECUTED_2021_2024_DEVELOPMENT_ONLY',
       'g3_1_calibration_experiments':45,'g3_1_calibration_brier_winners_vs_original_prior':0,
       'g3_1_changed_signal_economic_metrics':'NOT_EXECUTED',
       'feature_ablation':'DEFERRED_VERIFIED_PINNED_SOURCE_BARS_ABSENT',
       'holdout_2025_plus_scored':False,'continuous_learning_started':False,
       'candidate_dev_gate_pass_count':0,'promoted_champion':None})
    canonical=idx['canonical_source_datasets']
    for item in canonical:
        if item.get('path','').startswith('project/'):
            rel=item['path'].replace('project/','',1)
            path=ROOT/rel
            if path.is_file() and 'sha256' in item:item['sha256']=sha(path)
    idx['g3_1_evidence']={'stage':'G3.1_RESEARCH_NOT_MODEL_APPROVAL',
       'protocol':'project/configs/g3_1_protocol.yml',
       'report':'project/docs/G3_1_RESEARCH_REPORT.md',
       'dataset':'project/knowledge/master/g3_1_experiments.yml',
       'dataset_sha256':sha(KN/'master/g3_1_experiments.yml'),
       'g3_1_results':'project/reports/g3_1/prequential_calibration/g3_1_results.json',
       'g3_1_results_sha256':sha(ROOT/'reports/g3_1/prequential_calibration/g3_1_results.json'),
       'original_user_run_unchanged':True,
       'last_verified_market_source_csv_bytes_in_master':False,
       'new_actual_economic_PnL_computed':False,
       'holdout_status':'LOCKED'}
    idx['source_of_truth_note']='v1.1.0 append-only master: previous v1.0 full ZIP retained in history/master_releases; current stage status references immutable G3 and new G3.1 provenance separately'
    w(master,idx)
    journal=KN/'master/release_journal.yml';j=r(journal);j['schema_version']='1.1.0'
    j['release_events'].extend([
      {'event_id':'MASTER-0005','timestamp':'2026-10-18','type':'PRECOMMITTED_DEVELOPMENT_DIAGNOSTICS',
       'description':'Preregistered strict prior-fold calibration protocol and kept 2025+ holdout sealed',
       'evidence':'project/configs/g3_1_protocol.yml'},
      {'event_id':'MASTER-0006','timestamp':'2026-10-18','type':'NEGATIVE_CONTROLLED_RESEARCH_RESULT',
       'description':'45 calibration/model/horizon evaluations; none beat unconditional same-day historical prior Brier; no changed-signal economic backtest',
       'evidence':'project/knowledge/master/g3_1_experiments.yml'},
      {'event_id':'MASTER-0007','timestamp':'2026-10-18','type':'RELEASE_PROVENANCE',
       'description':'Preserved full original Master v1.0.0 ZIP, prior original G3 Mac evidence, and added standalone RFC-040, ADR-040, G3.1 data and tests',
       'evidence':'history/master_releases/NASDAQ_AI_MASTER_v1.0.0_COMPLETE.zip'}])
    w(journal,j)
    return len(k['records']),len(lg['events'])
if __name__=='__main__': print('updated',run())

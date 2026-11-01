from pathlib import Path
from scripts.verify_g3_1_release_chain import check
from scripts.update_report_index import ROOT

def test_master_history_raw_evidence_and_original_40_csvs_preserved():
    r=check()
    assert r['status']=='PASS'
    assert r['previous_master_verified']
    assert r['user_original_evidence_verified']
    assert r['g3_original_csv_artifacts_verified']==40
    assert not r['holdout_scored'] and not r['champion_selected']

def test_report_index_lists_every_current_report_with_sha():
    report=(ROOT/'docs/REPORT_INDEX.md').read_text()
    for p in (ROOT/'reports').rglob('*'):
        if p.is_file():
            assert f'[`{p.relative_to(ROOT).as_posix()}`]' in report

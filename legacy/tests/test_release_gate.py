"""The research evidence gate MUST fail on absent, fabricated and partial runs."""
from pathlib import Path
import json

from scripts.release_gate import check


def test_no_data_is_not_research_success(tmp_path):
    result = check(tmp_path/'fake.json', tmp_path/'missing-a.csv', tmp_path/'missing-b.csv')
    assert result['research_gate_status'] == 'BLOCKED'
    assert not result['real_python_run_approved']
    assert not result['production_trading_approved']
    assert 'missing_real_python_e2e_report' in result['issues']


def test_fake_report_is_rejected_even_if_it_says_verified(tmp_path):
    report = tmp_path/'python_real_e2e.json'
    report.write_text(json.dumps({'verified_python_on_pinned_original_csv':True,
                                 'status':'EXECUTED_PINNED_PUBLIC_HISTORY_RESEARCH_ONLY'}))
    outcome = check(report, tmp_path/'a', tmp_path/'b')
    assert outcome['research_gate_status'] == 'BLOCKED'
    assert 'report_adjusted_sha256_mismatch' in outcome['issues']
    assert 'insufficient_joined_sessions' in outcome['issues']


def test_invalid_integrity_is_rejected(tmp_path):
    a=tmp_path/'a.csv';b=tmp_path/'b.csv';a.write_bytes(b'not market');b.write_bytes(b'no market')
    outcome = check(tmp_path/'missing.json',a,b)
    assert 'bad_source_git_blob_sha_adjusted' in outcome['issues']
    assert 'bad_source_git_blob_sha_raw_close' in outcome['issues']

"""Attack the offline research evidence gate with plausible forged report files."""
from __future__ import annotations

from hashlib import sha256
import json

from nasdaq_ai.real_research import MODELS, git_blob_sha
from scripts import release_gate


def _evidence(tmp_path, monkeypatch):
    sources = tmp_path/'sources'
    sources.mkdir()
    a, b = sources/'source-a.csv', sources/'source-b.csv'
    a.write_bytes(b'source-A-fixture (NOT REAL QQQ)\n')
    b.write_bytes(b'source-B-fixture (NOT REAL QQQ)\n')
    # Fixture-only substitution allows testing verification logic WITHOUT
    # ever being able to satisfy real production/source SHA pins.
    a_sha, b_sha = git_blob_sha(a.read_bytes()), git_blob_sha(b.read_bytes())
    monkeypatch.setattr(release_gate, 'SOURCE_BLOB_SHA', a_sha)
    monkeypatch.setattr(release_gate, 'RAW_SOURCE_GIT_BLOB_SHA', b_sha)
    data = {
        'status': 'EXECUTED_PINNED_PUBLIC_HISTORY_RESEARCH_ONLY',
        'verified_python_on_pinned_original_csv': True,
        'holdout_2025_2026_scored': False,
        'trade_target_mismatch_still_open': False,
        'target_contract': 'close_t_signal__open_t_plus_1_entry__open_t_plus_h_plus_1_exit_net_of_fee_slippage',
        'live_trades': 0,
        'live_profitability_verified': False,
        'source': {'adjusted_git_blob_sha1': a_sha, 'raw_git_blob_sha1': b_sha,
                   'adjusted_sha256': sha256(a.read_bytes()).hexdigest(),
                   'raw_sha256': sha256(b.read_bytes()).hexdigest()},
        'audit': {'joined_sessions': 2516},
        'results': {},
        'artifact_sha256': {},
    }
    for horizon in (1, 3, 5):
        block = {'folds': {'folds': [{'year': 2020}]}, 'models': {},
                 'benchmark': {'capital_end': 12500.}}
        for model in MODELS:
            block['models'][model] = {
                'independent_ledger_verified': True,
                'forecast': {'brier': 0.24, 'log_loss': 0.62, 'accuracy_at_0_5': 0.55},
                'backtest': {'capital_end': 10100., 'net_profit': 100.,
                             'max_drawdown': -.15, 'round_trips': 12},
            }
        block['models']['logistic']['regime_gated_independent_ledger_verified'] = True
        data['results'][f'h{horizon}'] = block
    for name in release_gate._expected_artifacts():
        file = tmp_path/name
        file.write_text('date,equity\n2020-01-01,10000\n', encoding='utf-8')
        data['artifact_sha256'][name] = sha256(file.read_bytes()).hexdigest()
    report = tmp_path/'python_real_e2e.json'
    report.write_text(json.dumps(data), encoding='utf-8')
    return a,b,report


def test_valid_shape_can_pass_only_with_fixture_sha_substitution(tmp_path, monkeypatch):
    a,b,r = _evidence(tmp_path,monkeypatch)
    assert release_gate.check(r,a,b)['research_gate_status']=='PASS_PINNED_PUBLIC_RESEARCH_ONLY'
    assert release_gate.check(r,a,b)['production_trading_approved'] is False


def test_tampered_output_file_is_rejected(tmp_path, monkeypatch):
    a,b,r = _evidence(tmp_path, monkeypatch)
    (tmp_path/'equity_h5_logistic.csv').write_text('date,equity\n2020-01-01,100000000\n')
    outcome = release_gate.check(r,a,b)
    assert outcome['research_gate_status']=='BLOCKED'
    assert 'artifact_content_mismatch_equity_h5_logistic.csv' in outcome['issues']


def test_missing_output_is_rejected(tmp_path, monkeypatch):
    a,b,r = _evidence(tmp_path, monkeypatch)
    (tmp_path/'predictions_h1.csv').unlink()
    outcome=release_gate.check(r,a,b)
    assert 'on_disk_csv_file_set_mismatch' in outcome['issues']
    assert 'missing_or_empty_artifact_predictions_h1.csv' in outcome['issues']


def test_extra_uncommitted_artifact_is_rejected(tmp_path,monkeypatch):
    a,b,r = _evidence(tmp_path,monkeypatch)
    (tmp_path/'untracked_predictions.csv').write_text('bad')
    assert 'on_disk_csv_file_set_mismatch' in release_gate.check(r,a,b)['issues']


def test_manifest_omission_is_rejected(tmp_path,monkeypatch):
    a,b,r = _evidence(tmp_path,monkeypatch)
    data=json.loads(r.read_text())
    del data['artifact_sha256']['equity_h3_always_up.csv']
    r.write_text(json.dumps(data))
    issues=release_gate.check(r,a,b)['issues']
    assert 'artifact_manifest_file_set_mismatch' in issues


def test_nan_and_invalid_accounting_are_rejected(tmp_path,monkeypatch):
    a,b,r = _evidence(tmp_path,monkeypatch)
    data=json.loads(r.read_text())
    data['results']['h1']['models']['logistic']['forecast']['brier']=float('nan')
    data['results']['h3']['models']['lightgbm']['backtest']['net_profit']=2000
    r.write_text(json.dumps(data))
    issues=release_gate.check(r,a,b)['issues']
    assert any('invalid_report' in item for item in issues)


def test_offline_runner_missing_real_sources_generates_blocked_receipt(tmp_path):
    import subprocess
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    result = subprocess.run(['bash',str(repo/'scripts/run_g2.sh'),
                             '--adjusted',str(tmp_path/'NO_ADJUSTED.csv'),
                             '--raw',str(tmp_path/'NO_RAW.csv'),
                             '--output',str(tmp_path/'out')],
                            cwd=repo,capture_output=True,text=True,timeout=25)
    assert result.returncode != 0
    manifest=json.loads((tmp_path/'out'/'g2_gate.json').read_text())
    assert manifest['research_gate_status']=='BLOCKED'
    assert 'missing_real_python_e2e_report' in manifest['issues']


def test_runner_rejects_stale_output_directory_before_training(tmp_path):
    import subprocess
    from pathlib import Path
    repo=Path(__file__).resolve().parents[1]
    out=tmp_path/'out';out.mkdir()
    (out/'python_real_e2e.json').write_text('{"fake":true}')
    result=subprocess.run(['bash',str(repo/'scripts/run_g2.sh'),
                           '--adjusted',str(tmp_path/'missing1.csv'),
                           '--raw',str(tmp_path/'missing2.csv'),
                           '--output',str(out)], cwd=repo,capture_output=True,text=True,timeout=25)
    assert result.returncode == 2
    assert 'already contains files' in result.stderr
    assert not (out/'g2_gate.json').exists()

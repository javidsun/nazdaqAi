"""G3 native ML runtime imports must be checked prior to research execution."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'preflight_native_runtime.py'
spec = importlib.util.spec_from_file_location('preflight_native_runtime', SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_native_imports_pass_with_matching_runtime():
    result = mod.assess(lambda name: SimpleNamespace(__version__='test'), os_name='Darwin')
    assert result['status'] == 'PASS'
    assert set(result['checks']) == {'sklearn', 'xgboost', 'lightgbm'}
    assert all(r['status'] == 'PASS' for r in result['checks'].values())


def test_mac_openmp_error_is_actionable_and_fails_closed():
    def importer(name):
        if name == 'xgboost':
            raise RuntimeError('Library not loaded: @rpath/libomp.dylib; tried /opt/homebrew/opt/libomp/lib/libomp.dylib')
        return SimpleNamespace(__version__='test')
    result = mod.assess(importer, os_name='Darwin')
    assert result['status'] == 'BLOCKED_NATIVE_ML_DEPENDENCY'
    assert result['checks']['xgboost']['problem'] == 'MISSING_NATIVE_OPENMP'
    assert 'brew install libomp' in result['checks']['xgboost']['remediation']
    assert result['checks']['lightgbm']['status'] == 'PASS'


def test_unrelated_failure_is_not_misdiagnosed_as_openmp():
    def importer(name):
        if name == 'lightgbm':
            raise OSError('missing unrelated library')
        return SimpleNamespace(__version__='test')
    result = mod.assess(importer, os_name='Darwin')
    assert result['checks']['lightgbm']['problem'] == 'IMPORT_FAILED'
    assert 'brew install' not in result['checks']['lightgbm']['remediation']


def test_openmp_error_on_linux_does_not_offer_brew():
    def importer(name):
        if name == 'xgboost':
            raise OSError('libgomp.so.1 not found')
        return SimpleNamespace(__version__='test')
    result = mod.assess(importer, os_name='Linux')
    assert result['checks']['xgboost']['problem'] == 'MISSING_NATIVE_OPENMP'
    assert 'brew install' not in result['checks']['xgboost']['remediation']


def test_preflight_is_first_research_gate_in_one_command_runner():
    script=(ROOT/'scripts/one_command_g3.sh').read_text()
    assert script.index('scripts/preflight_native_runtime.py') < script.index('scripts/bootstrap_pinned_qqq.py')
    assert script.index('scripts/preflight_native_runtime.py') < script.index('scripts/run_g3.sh')


def test_cli_writes_evidence_with_real_native_dependencies(tmp_path):
    report=tmp_path/'preflight.json'
    code=mod.main(['--output',str(report)])
    data=json.loads(report.read_text())
    assert data['status'] in ('PASS','BLOCKED_NATIVE_ML_DEPENDENCY')
    assert code == (0 if data['status']=='PASS' else 2)
    assert set(data['checks']) == set(mod.REQUIRED)

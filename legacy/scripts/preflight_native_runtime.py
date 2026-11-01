#!/usr/bin/env python3
"""Fail closed before G3 if required native ML libraries cannot be loaded.

Purely diagnostic: no package installation, no dynamic library path rewriting,
no fallback to weaker models, and no interaction with the sealed holdout.
"""
from __future__ import annotations

import argparse
import importlib
import json
from pathlib import Path
import platform
import sys

REQUIRED = ('sklearn', 'xgboost', 'lightgbm')


def assess(importer=None, *, os_name: str | None = None) -> dict:
    importer = importlib.import_module if importer is None else importer
    os_name = platform.system() if os_name is None else os_name
    checks = {}
    for name in REQUIRED:
        try:
            module = importer(name)
            checks[name] = {'status': 'PASS', 'version': str(getattr(module, '__version__', 'unknown'))}
        except Exception as exc:
            detail = f'{type(exc).__name__}: {exc}'
            problem = 'MISSING_NATIVE_OPENMP' if any(s in detail.lower() for s in ('libomp.dylib', 'libgomp', 'openmp runtime')) else 'IMPORT_FAILED'
            action = (
                "brew install libomp; then verify: ./.venv-g3/bin/python -c 'import xgboost; import lightgbm'"
                if problem == 'MISSING_NATIVE_OPENMP' and os_name == 'Darwin'
                else 'Inspect the native package loader error and repair the environment; do not skip this dependency.'
            )
            checks[name] = {'status': 'BLOCKED', 'problem': problem, 'error': detail, 'remediation': action}
    return {
        'status': 'PASS' if all(item['status'] == 'PASS' for item in checks.values()) else 'BLOCKED_NATIVE_ML_DEPENDENCY',
        'platform': os_name,
        'python_version': platform.python_version(),
        'required': list(REQUIRED),
        'checks': checks,
        'policy': 'Do not drop required models or bypass native import failures to force G3 success',
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='Validate G3 native dependencies before market research')
    parser.add_argument('--output', type=Path, default=Path('reports/g3/native_preflight.json'))
    args = parser.parse_args(argv)
    result = assess()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    print(json.dumps({'status': result['status'], 'checks': result['checks'], 'report': str(args.output)}, indent=2))
    if result['status'] != 'PASS':
        print('G3 BLOCKED: install/repair the required native runtime, then rerun the SAME script.', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

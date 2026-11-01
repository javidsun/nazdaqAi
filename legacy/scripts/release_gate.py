"""Fail-closed evidence gate for pinned public-market RESEARCH only.

The research gate never certifies live tradability or vendor licensing.
Use after a genuine Python real_e2e.run; refuse fabricated or partial reports.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from nasdaq_ai.real_research import SOURCE_BLOB_SHA, MODELS, git_blob_sha
from nasdaq_ai.dual_source_backtest import RAW_SOURCE_GIT_BLOB_SHA

HORIZONS = (1, 3, 5)


def _finite_number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _finite_metrics(report: dict, problems: list[str]) -> None:
    for h in HORIZONS:
        key = f'h{h}'
        group = report.get('results', {}).get(key)
        if not isinstance(group, dict):
            problems.append(f'missing_{key}')
            continue
        folds = group.get('folds')
        if not isinstance(folds, dict) or not folds.get('folds'):
            problems.append(f'{key}_missing_folds')
        models = group.get('models', {})
        for model in MODELS:
            model_data = models.get(model) if isinstance(models, dict) else None
            if not isinstance(model_data, dict) or model_data.get('independent_ledger_verified') is not True:
                problems.append(f'{key}_{model}_missing_ledger_proof')
                continue
            metrics = model_data.get('forecast', {})
            bt = model_data.get('backtest', {})
            for field in ('brier', 'log_loss', 'accuracy_at_0_5'):
                val = metrics.get(field)
                if not _finite_number(val):
                    problems.append(f'{key}_{model}_bad_{field}')
            for field in ('capital_end', 'net_profit', 'max_drawdown', 'round_trips'):
                val = bt.get(field)
                if not _finite_number(val):
                    problems.append(f'{key}_{model}_bad_{field}')
            if (_finite_number(bt.get('capital_end')) and _finite_number(bt.get('net_profit'))
                    and abs(bt['capital_end'] - 10000.0 - bt['net_profit']) > 1e-5):
                problems.append(f'{key}_{model}_unbalanced_capital')
        benchmark = group.get('benchmark', {})
        if not isinstance(benchmark, dict) or not _finite_number(benchmark.get('capital_end')):
            problems.append(f'{key}_invalid_benchmark')
        logistic = models.get('logistic', {}) if isinstance(models, dict) else {}
        if not isinstance(logistic, dict) or logistic.get('regime_gated_independent_ledger_verified') is not True:
            problems.append(f'{key}_missing_regime_proof')


def _expected_artifacts() -> set[str]:
    expected = {'regime_states.csv'}
    for h in HORIZONS:
        expected.add(f'predictions_h{h}.csv')
        for model in (*MODELS, 'logistic_gated'):
            for prefix in ('trades', 'equity'):
                expected.add(f'{prefix}_h{h}_{model}.csv')
    return expected


def _verify_artifacts(report: dict, folder: Path, problems: list[str]) -> None:
    expected = _expected_artifacts()
    receipt = report.get('artifact_sha256')
    if not isinstance(receipt, dict):
        problems.append('missing_artifact_sha256_manifest')
        return
    if receipt.keys() != expected:
        problems.append('artifact_manifest_file_set_mismatch')
    actual_csv = {p.name for p in folder.glob('*.csv') if p.is_file()}
    if actual_csv != expected:
        problems.append('on_disk_csv_file_set_mismatch')
    for name in sorted(expected):
        path = folder / name
        digest = receipt.get(name)
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            problems.append(f'missing_or_bad_digest_{name}')
            continue
        if not path.is_file() or not path.stat().st_size:
            problems.append(f'missing_or_empty_artifact_{name}')
            continue
        if sha256(path.read_bytes()).hexdigest() != digest:
            problems.append(f'artifact_content_mismatch_{name}')


def check(report_path: Path, adjusted_path: Path, raw_path: Path) -> dict:
    problems: list[str] = []
    result: dict = {
        'gate': 'G2_PUBLIC_RESEARCH_ONLY',
        'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'source_data_scope': 'QQQ pinned third-party historical research',
        'real_python_run_approved': False,
        'production_trading_approved': False,
        'holdout_scored': False,
        'issues': problems,
    }
    for name, path, expected in (
        ('adjusted', adjusted_path, SOURCE_BLOB_SHA),
        ('raw_close', raw_path, RAW_SOURCE_GIT_BLOB_SHA),
    ):
        if not path.is_file():
            problems.append(f'missing_source_{name}')
            continue
        payload = path.read_bytes()
        sha = git_blob_sha(payload)
        result[f'{name}_sha256'] = sha256(payload).hexdigest()
        if sha != expected:
            problems.append(f'bad_source_git_blob_sha_{name}')
    if not report_path.is_file():
        problems.append('missing_real_python_e2e_report')
    else:
        try:
            report = json.loads(report_path.read_text(encoding='utf-8'), parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON constant: ' + value)))
            source = report.get('source', {})
            if (report.get('status') != 'EXECUTED_PINNED_PUBLIC_HISTORY_RESEARCH_ONLY'
                or report.get('verified_python_on_pinned_original_csv') is not True):
                problems.append('not_a_verified_python_report')
            if report.get('trade_target_mismatch_still_open') is not False or not str(report.get('target_contract', '')).startswith('close_t_signal__open_t_plus_1_entry'):
                problems.append('trade_target_not_aligned')
            if report.get('holdout_2025_2026_scored') is not False:
                problems.append('holdout_must_remain_locked')
            if report.get('live_trades') != 0 or report.get('live_profitability_verified') is not False:
                problems.append('unsafe_live_claim')
            if source.get('adjusted_git_blob_sha1') != SOURCE_BLOB_SHA:
                problems.append('report_adjusted_git_blob_mismatch')
            if source.get('raw_git_blob_sha1') != RAW_SOURCE_GIT_BLOB_SHA:
                problems.append('report_raw_git_blob_mismatch')
            if not result.get('adjusted_sha256') or source.get('adjusted_sha256') != result.get('adjusted_sha256'):
                problems.append('report_adjusted_sha256_mismatch')
            if not result.get('raw_close_sha256') or source.get('raw_sha256') != result.get('raw_close_sha256'):
                problems.append('report_raw_sha256_mismatch')
            if report.get('audit', {}).get('joined_sessions', 0) < 2400:
                problems.append('insufficient_joined_sessions')
            _finite_metrics(report, problems)
            _verify_artifacts(report, report_path.parent, problems)
        except (ValueError, TypeError, KeyError, OSError) as error:
            problems.append(f'invalid_report:{type(error).__name__}')
    result['real_python_run_approved'] = not problems
    result['research_gate_status'] = 'PASS_PINNED_PUBLIC_RESEARCH_ONLY' if not problems else 'BLOCKED'
    result['production_gate_status'] = 'BLOCKED_VENDOR_CORPORATE_ACTIONS_ASOF_PAPER_TRADING_NOT_VERIFIED'
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description='Evidence gate: success means research, never live trading')
    parser.add_argument('--report', type=Path, default=Path('reports/f8/real_run/python_real_e2e.json'))
    parser.add_argument('--adjusted', type=Path, default=Path('data/real/QQQ_adjusted.csv'))
    parser.add_argument('--raw-close', type=Path, default=Path('data/real/QQQ_raw_adj_close.csv'))
    parser.add_argument('--output', type=Path, default=Path('reports/g1/release_gate.json'))
    args = parser.parse_args()
    outcome = check(args.report, args.adjusted, args.raw_close)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(outcome, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({'gate': outcome['research_gate_status'], 'issue_count':len(outcome['issues']),
                      'report':str(args.output)}, ensure_ascii=False))
    return 0 if outcome['real_python_run_approved'] else 2


if __name__ == '__main__':
    sys.exit(main())

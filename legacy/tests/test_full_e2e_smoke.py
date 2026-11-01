"""FULL Python pipeline smoke test on generated synthetic data.

Never use these prices as real QQQ market evidence. The production checksum
policy remains unchanged outside monkeypatch context.
"""
from __future__ import annotations

from pathlib import Path
from hashlib import sha256
import numpy as np
import pandas as pd
import exchange_calendars as xcals

from nasdaq_ai import real_e2e, dual_source_backtest, real_research
from nasdaq_ai.real_research import git_blob_sha
from scripts import release_gate


def _build_deterministic_synthetic_sources():
    ix = xcals.get_calendar('XNYS').sessions_in_range('2015-01-02', '2024-12-31')
    raw_price = 102.94000244140625
    a = ['date,o,h,l,c,v']
    b = ['symbol,date,close,adj_close']
    for i, day in enumerate(ix):
        # Clearly invented trend with both rises and falls, no forward data use.
        if i:
            raw_price *= 1.0003 + 0.008 * np.sin(i * 0.67) + 0.003 * np.sin(i * 0.13)
        factor = 0.92 + 0.001 * (i // 160)
        open_p = raw_price * (1 + 0.003 * np.sin(i * 0.29))
        high_p = max(raw_price, open_p) * 1.005
        low_p = min(raw_price, open_p) * 0.995
        date = day.strftime('%Y-%m-%d')
        a.append(f'{date},{open_p * factor:.8f},{high_p * factor:.8f},'
                 f'{low_p * factor:.8f},{raw_price * factor:.8f},{1000000 + i * 120}')
        b.append(f'QQQ,{date},{raw_price:.12f},{raw_price * (factor + .0001):.8f}')
    return ('\n'.join(a) + '\n').encode(), ('\n'.join(b) + '\n').encode()


def test_complete_pipeline_and_research_gate_on_synthetic_only(monkeypatch, tmp_path):
    a, b = _build_deterministic_synthetic_sources()
    source_a, source_b = tmp_path / 'adjusted.csv', tmp_path / 'raw.csv'
    source_a.write_bytes(a)
    source_b.write_bytes(b)
    a_hash, b_hash = git_blob_sha(a), git_blob_sha(b)
    # Test-local, ephemeral pins. Production imports always use the real pins.
    monkeypatch.setattr(real_e2e, 'SOURCE_BLOB_SHA', a_hash)
    monkeypatch.setattr(real_e2e, 'RAW_SOURCE_GIT_BLOB_SHA', b_hash)
    monkeypatch.setattr(real_research, 'SOURCE_BLOB_SHA', a_hash)
    monkeypatch.setattr(dual_source_backtest, 'SOURCE_BLOB_SHA', a_hash)
    monkeypatch.setattr(dual_source_backtest, 'RAW_SOURCE_GIT_BLOB_SHA', b_hash)
    monkeypatch.setattr(release_gate, 'SOURCE_BLOB_SHA', a_hash)
    monkeypatch.setattr(release_gate, 'RAW_SOURCE_GIT_BLOB_SHA', b_hash)
    models = ('always_up', 'unconditional', 'logistic', 'xgboost', 'lightgbm')
    monkeypatch.setattr(real_e2e, 'MODELS', models)
    monkeypatch.setattr(real_research, 'MODELS', models)
    monkeypatch.setattr(release_gate, 'MODELS', models)

    out = tmp_path / 'results'
    report = real_e2e.run(source_a, source_b, out)
    assert report['audit']['joined_sessions'] >= 2400
    assert report['holdout_2025_2026_scored'] is False
    assert report['live_trades'] == 0
    for horizon in (1, 3, 5):
        group = report['results'][f'h{horizon}']
        assert len(group['folds']['folds']) == 5
        assert group['models']['logistic']['independent_ledger_verified'] is True
        assert group['models']['logistic']['regime_gated_independent_ledger_verified'] is True
        assert (out / f'predictions_h{horizon}.csv').is_file()

    gated = release_gate.check(out / 'python_real_e2e.json', source_a, source_b)
    assert gated['research_gate_status'] == 'PASS_PINNED_PUBLIC_RESEARCH_ONLY'
    assert gated['production_trading_approved'] is False
    # A changed source MUST invalidate proof, even if a JSON claims success.
    source_b.write_bytes(b + b'# appended unauthorized data\n')
    refused = release_gate.check(out / 'python_real_e2e.json', source_a, source_b)
    assert not refused['real_python_run_approved']
    assert 'bad_source_git_blob_sha_raw_close' in refused['issues']

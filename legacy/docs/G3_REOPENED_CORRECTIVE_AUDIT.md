# G3 — reopened: corrective release-state audit (2026-10-17)

**Authoritative phase:** `G3_OPEN_BLOCKED`.

This corrective note explicitly supersedes any phase-promotion implication of the naming **G4**. RFC-033 and the G4 external JavaScript computations are *G3 exploratory research appendices*, not a successful G3 release and not permission to begin F8 continuous learning.

## Observations repeated in this runtime

- `PYTHONPATH="$PWD/src" python -m pytest -q`: **167 passed**. These are source-code/controlled synthetic-fixture tests. **They DO NOT prove real-data model performance**.
- `PYTHONPATH="$PWD/src" python scripts/knowledge_cli.py validate`: **VALID**, previously 97 records and 93 events; mirror count changes when this note is included.
- `bash scripts/run_g3.sh --output reports/g3/recheck-20261017`: **exit code 2**, G2/G3 fail closed. Exact G3 status: `BLOCKED_SOURCE_OR_EVIDENCE`.
- Gate issues: `missing_source_adjusted`, `missing_source_raw_close`, `missing_real_python_e2e_report`.
- Direct `python -m nasdaq_ai.real_e2e`: `FileNotFoundError: data/real/QQQ_adjusted.csv`.
- Python `requests.get` of pinned GitHub files: DNS resolution fails in this runtime; attempted HTTPS connection with explicit raw.githubusercontent.com IP also failed. GitHub connector can *read source content* in its isolated environment; it does not supply original bytes to local Python automatically.
- A local run with market metrics and independent original-byte SHA verification **has not occurred**. The 2025+ holdout has not been scored.

## How to close the actual G3 (evidence required, not merely a green test suite)

1. Obtain **both entire original files** in a network-enabled Python environment or as authorized original-byte attachments. Preserve upstream commit URL and verify pinned Git blob SHA before parsing. Never reconstruct source files from samples or bypass source hashes.
2. Run `bash scripts/run_g3.sh --download --output reports/g3/frozen-real-run` in an isolated Python env, or `bash scripts/run_g3.sh --adjusted ORIGINAL1 --raw ORIGINAL2 --output reports/g3/frozen-real-run` if bytes are already locally available. Confirm real E2E/G3 outputs and independent trade-ledger parity; every CSV output must match its SHA-256 manifest.
3. Validate market conventions: open fill for t+1 and t+h+1, no-lookahead feature/label timestamps, realistic slippage/commission, explicit estimated-versus-issuer dividend evidence, corporate-action data vintage and provider license. A fully executable Python report is not yet independent proof of live tradability.
4. Development-period 2020–2024 must compare every pre-registered model and horizon to **same-period Buy & Hold, no-trade, unconditional prior, and always-up**; show year-by-year equity, CAGR, P&L, Sharpe (risk-free convention), Sortino, DD, trade count, and Brier/LogLoss/ROC-AUC/calibration.
5. Require paired block-bootstrap confidence intervals for daily excess return with *two-sided* familywise multiple-testing correction over the planned comparisons; assess block-length sensitivity, realistic higher fees and exposure comparability. This statistical test estimates uncertainty; it **cannot guarantee** a positive result. Development searches and any alternative feature tuning must be logged and controlled.
6. Only after a single champion and all decisions are frozen, evaluate the 2025+ holdout **once**, without using it to tune. An inconclusive/negative result is a valid outcome; do not reset the holdout or iterate on it to manufacture significance.
7. Verify against an independent, appropriately licensed price/corporate-action source and follow through with prospective paper trading before any Champion/F8 auto-retraining promotion. No live trading authorized by this research.

## Statistical diagnosis (exploratory only)

The separate JS h5 logistic preview on 2020–2024 was +$18,352.85 nominal net P&L versus Buy & Hold +$14,714.02, with Sharpe 1.0945 versus 0.8641. Its **Brier .24828 was worse than unconditional .24512**, ROC-AUC .4918, and a preliminary paired block-bootstrap daily-excess CI contained zero. At 10 bps execution cost per side its nominal P&L fell to +$11,883.70. These numbers are **not sklearn Python G3 results**. Reproducible Python outcomes could differ. A positive backtest alone cannot establish a predictive edge, statistical significance, future profitability, or capital suitability.

## Decision

`G3_OPEN_BLOCKED`; `G4_EXPLORATION_RECLASSIFIED_AS_G3_APPENDIX`; `F8_CONTINUOUS_LEARNING_NOT_STARTED`; `CHAMPION_NONE`.

The next task is **source materialization and canonical Python execution**, not a new numbered phase, not parameter-fishing, not unconditional promises of statistical superiority.

# RFC-042 — G3.2 reconciliation return-contract bugfix and native end-to-end regression

**Date:** 2026-10-18. **Status:** IMPLEMENTED / LOCAL SYNTHETIC INTEGRATION PASS / USER MAC PINNED-SOURCE RUN PENDING.

## Incident: real user execution

The user's macOS project `NASDAQ_AI_MASTER_v1.2.0/project`, Python 3.13, successfully installed required model packages and downloaded both original pinned QQQ CSVs with Git Blob SHA-1 and SHA-256 receipts. The actual `bash scripts/one_command_g3_2.sh` then failed before fitting any models:

```
ValueError: too many values to unpack (expected 2)
  at src/nasdaq_ai/g3_2_ablation.py:100
```

The imported `dual_source_backtest.reconcile` function has always returned **three** values: adjusted research bars, executable reconstructed raw bars, and a reconciliation audit dictionary. G3.2 incorrectly unpacked only two; the 210 older tests failed to cover the source-verified successful `run()` entry path. This is a confirmed **application interface contract** defect, not user setup, bad data, DNS, SSL, or OpenMP.

## Trade-offs and chosen remediation

| Option | Trade-off | Decision |
|---|---|---|
| Change `reconcile()` globally to return two values | Breaks existing G3 pipeline, F6 research, regimes, audit provenance and independent checks | Rejected |
| Slice return values with `reconcile(... )[:2]` | Works superficially but silently discards essential provenance and hides future contract changes | Rejected |
| Fix call site to unpack exactly three and record `source_reconciliation_audit` | Minimal scoped code change, preserves existing upstream API and adds traceable audit evidence | **Chosen** |
| Add only unit tests for missing sources | Would never reach the unpack call and repeat exact macOS failure | Rejected |
| End-to-end Python integration test with synthetic source bars, real feature computation, Logistic/XGBoost/LightGBM and all horizons | Exercises the previously missing path, but does not establish performance on QQQ | **Implemented** |

## Implemented source changes

- `src/nasdaq_ai/g3_2_ablation.py`: unpack `adjusted, executable, source_audit = reconcile(a,b)` and retain `source_reconciliation_audit` in JSON research report. Immutable Git SHA checking still happens first; dev-only evaluation, no 2025+ labels, and no promotion remain unchanged.
- `tests/test_g3_2_reconcile_integration_regression.py`: synthetic historical source generated inside test; test-only SHA anchors and reconciliation signature bypass for synthetic fixture; actual 3-way upstream contract tested; 9 real model/horizon fits across five purged annual folds using scikit-learn, XGBoost, and LightGBM; outputs and no-holdout status checked. No synthetic results are identified as genuine market evidence.
- Master release includes this incident, exact evidence classification and a standalone tiny hotfix patch for the already-working user Mac project.

## Acceptance evidence and boundaries

**Local sandbox:** Python synthetic integration PASS; full regression tests and knowledge dataset checks PASS. This is a **code-execution acceptance** only. The sandbox still lacks original QQQ CSV source bytes. The user Mac has those verified files but needs to rerun the corrected code and upload the resulting `g3_2_ablation_evidence_*.zip` before the 72 feature ablations are labeled executed and compared.

**Safety rules:** Do not open 2025+ holdout, do not claim a Champion, do not change prior G3 performance numbers, and do not silently rewrite original evidence or parent release archives.

## Release packaging trade-off (v1.2.1)

A fully nested copy of v1.2.0 COMPLETE inside v1.2.1 would cause approximately 458 MB of redundant ZIP payload and exceeded the available artifact-export channel. **Chosen:** keep all current source, Git history, historical research files, v1.0.0/v1.1.0 archives and SHA-sealed user evidence in the complete v1.2.1 ZIP, but reference the unchanged, independently preserved full v1.2.0 archive in ChatGPT Library via its SHA-256. No research record from v1.2.0 was deleted; only the redundant container archive was omitted. The parent ZIP's original bytes cannot be independently reverified from v1.2.1 alone, so the receipt is explicitly labelled **external archival reference**, not an internally verified predecessor ZIP.

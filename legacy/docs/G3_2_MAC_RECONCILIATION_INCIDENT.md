# G3.2 Mac — incident report, status and verification

User terminal: valid PINNED_REAL_SOURCE_BYTES_VERIFIED receipts in Master v1.2.0, then `ValueError: too many values to unpack (expected 2)` in `nasdaq_ai/g3_2_ablation.py`. Technical root: G3.2 code incorrectly received two of three results of `reconcile`; first successful-path integration attempt on the user's Mac exposed the latent defect.

**Fix:** Receive `adj,exec_,source_audit` and include `source_reconciliation_audit` in research report. See RFC-042 and ADR-042. **No re-download necessary.** Original user-verified `data/real/` CSVs and venv are unaffected by the patch.

**Acceptance proof currently available:** all integration tests on **synthetic** source bars including real Logistic/XGBoost/LightGBM library imports, feature and execution label generation, all three horizons, and five purged annual folds. Additionally full repository tests and knowledge validation pass. The original pinned-market-run has **not yet** been rerun after this fix. Do not declare 72 ablation results, real Sharpe/profits, holdout approval or continuous learning from this release.

## Rerun on macOS in existing project directory

```bash
cd ~/Documents/Progetti/NASDAQ_AI_MASTER_v1.2.0/project
# Apply the small patch from v1.2.1 (or use the full v1.2.1/project as replacement)
G3_PYTHON="$PWD/.venv-g3_2/bin/python" G3_SOURCE_DIR="$PWD" bash scripts/one_command_g3_2.sh
```

On success, upload `reports/g3_2/g3_2_ablation_evidence_*.zip`. Holdout from 2025 onward must remain untouched.

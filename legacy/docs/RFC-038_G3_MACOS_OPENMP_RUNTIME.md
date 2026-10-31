# RFC-038 — G3 macOS arm64 native OpenMP dependency gate

**Date:** 2026-10-17  
**Status:** CODE FIX IMPLEMENTED / LOCAL TESTS PASS / USER MAC RETEST PENDING  
**Scope:** unblock original-source Python G3; preserve the 2025+ holdout and frozen three-horizon research protocol.

## Evidence from the user's second Mac execution

1. Both exact, commit-pinned QQQ source files transferred via HTTPS and were verified by the user's Python bootstrap. Adjusted-source Git blob `abc978abc89bd0cda7f62fa57023e077be797c83`, 373235 bytes, 6945 rows, SHA256 `6ca2db3ccebbe659afc7216ccf2836a04134593a7e2e5d0daa779994213312e3`; paired raw/adjusted Git blob `9b6f7f329008cba6790efd1a66af81e866306322`, 345183 bytes, 6868 rows, SHA256 `79a13f9d03c6b09842e0d6e1e01d802489560c86ae41451ec412d1c41e29fb0c`.
2. During model training `xgboost` was imported, but macOS dyld could not find `/opt/homebrew/opt/libomp/lib/libomp.dylib`; `XGBoostError` explicitly recommends installing OpenMP with Homebrew. The G2/G3 gate then remained `BLOCKED` because the model run produced no valid full Python E2E report.
3. These are **user-supplied Mac console receipts**. The CSV bytes and full Python evaluation reports were not independently received in this assistant environment. Therefore **source acquisition on the user's Mac is user-reported successful; end-to-end Python ML execution remains blocked**.

## Root cause

`pip install xgboost` installed the Python package and `libxgboost.dylib`, but that Mach-O binary depends on the **system-native OpenMP shared library** `libomp.dylib`. Python packages and Python CA certificates are separate layers from this Apple Silicon dynamic linker dependency. Neither reinstalling pandas nor disabling HTTPS validation repairs the absent dynamic library.

## Options / trade-offs

| Option | Trade-off | Decision |
|---|---|---|
| `brew install libomp`, then verify actual `.venv-g3` XGBoost import | minimal intervention, matches the loader's exact expected prefix; requires Homebrew installation on user's Mac | **ACCEPT, immediate remediation** |
| Activate a Conda environment bundling OpenMP | can provide more controlled native toolchain; larger migration and environment/provenance changes | **CONTINGENCY only** |
| Export `DYLD_LIBRARY_PATH` or hand-symlink dylib into an arbitrary prefix | may mask missing packaging or break library/architecture compatibility | **REJECT default workaround** |
| Suppress xgboost errors or skip XGBoost | produces misleading “complete three-model evaluation” and changes frozen comparison family | **REJECT** |
| Use `pip install libomp` without checking dylib ABI | PyPI package identity does not guarantee the Homebrew ARM64 dylib required by this wheel | **REJECT as assumed system fix** |
| Preflight native imports before acquiring data or running G3, with JSON evidence and actionable errors | small fast fail-closed enhancement; requires a test and an extra CLI step | **IMPLEMENT** |

## Immediate user action (original existing ZIP is sufficient)

```bash
brew install libomp
./.venv-g3/bin/python -c 'import xgboost, lightgbm; print("XGBoost", xgboost.__version__, "LightGBM", lightgbm.__version__)'
SSL_CERT_FILE="$(./.venv-g3/bin/python -c 'import certifi; print(certifi.where())')" bash scripts/one_command_g3.sh
```

If `brew` is missing, install Homebrew via the official instructions at https://brew.sh/ or use the approved alternative managed environment. Do **not** use `sudo pip`, `DYLD_LIBRARY_PATH` hacks, `verify=False`, or overwrite pinned source CSVs. Data files in `data/real/` remain reusable and are re-hashed on rerun.

## Code changes and verification plan

- `scripts/preflight_native_runtime.py`: imports `sklearn`, `xgboost`, `lightgbm`; classifies loader issues; creates `reports/g3/native_preflight.json` and exits 2 on failure. No dependency is skipped automatically.
- `scripts/one_command_g3.sh`: native preflight occurs **before** original-source bootstrap and modeling; evidence ZIP also includes preflight result.
- Regression tests: simulated macOS `libomp.dylib` error; independent unrelated import failures; Linux-specific messaging; success imports; order of runner stages; file report semantics.
- Model's final confidence and profit are **not** inferred from imports passing. G3 release requires successful full Python economic report, independent ledger, source integrity, all candidate scores, and pre-registered statistics.

## Status / next gate

- [x] Mac source receipt shows successful original-byte verification (user-provided logs).
- [x] Native runtime preflight implemented and tested locally.
- [ ] User Mac `brew install libomp` and real XGBoost import verified.
- [ ] Complete Python G3 model evaluation produced and audited.
- [ ] Frozen statistical and economic model acceptance gates evaluated.

**Current phase remains G3 OPEN. No holdout release or F8 promotion.**

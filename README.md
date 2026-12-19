# NASDAQ AI

**Author** · [Javid Shamsi](https://github.com/javidsun)

Private research and engineering workspace for QQQ forecasting at **1, 3 and 5 trading-day horizons**.

## Current baseline

- Four original model families: Logistic Regression, XGBoost, LightGBM and Random Forest.
- Fifth model: SUN v0.1, **SHADOW_ONLY**, ensemble weight **0**.
- **No live trading permission.** Directional advantage is **not demonstrated**. Historical point-in-time and execution evidence remain incomplete.
- Canonical existing Master: `NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip` (ChatGPT Library). Selected source files are migrated under `legacy/`; raw data, checkpoints and complete historical artifacts remain outside Git.

## Repository purpose

This repository will contain source code, contracts, tests, integration logic, documentation and small manifests. **Do not commit** raw SIP market data, licensed datasets, checkpoints, credentials, original Master ZIPs or large binary artifacts.

This branch adds byte-preserved source and scoped engineering validation; it is not a restored trading platform. The independent research code and SUN experiments belong to [rift135-research](https://github.com/javidsun/rift135-research).

See `docs/MIGRATION_RUNBOOK.md` and `manifests/MASTER_RELEASES.json` in the bootstrap pull request.


See `docs/SOURCE_MIGRATION.md`, `docs/qa/RESULTS.json` and `manifests/SOURCE_MIGRATION.json` for the current migration evidence.

## Copyright

Copyright © 2026 [Javid Shamsi](https://github.com/javidsun). All rights reserved.

# NASDAQ AI

Private research and engineering workspace for QQQ forecasting at **1, 3 and 5 trading-day horizons**.

## Current baseline

- Four original model families: Logistic Regression, XGBoost, LightGBM and Random Forest.
- Fifth model: SUN v0.1, **SHADOW_ONLY**, ensemble weight **0**.
- **No live trading permission.** Directional advantage is **not demonstrated**. Historical point-in-time and execution evidence remain incomplete.
- Canonical existing Master: `NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip` (ChatGPT Library). Its contents **have not yet been migrated** to this GitHub repository.

## Repository purpose

This repository will contain source code, contracts, tests, integration logic, documentation and small manifests. **Do not commit** raw SIP market data, licensed datasets, checkpoints, credentials, original Master ZIPs or large binary artifacts.

This initial commit creates an auditable migration scaffold, **not** a restored or tested trading platform. The independent research code and SUN experiments belong to [rift135-research](https://github.com/javidsun/rift135-research).

See `docs/MIGRATION_RUNBOOK.md` and `manifests/MASTER_RELEASES.json` in the bootstrap pull request.

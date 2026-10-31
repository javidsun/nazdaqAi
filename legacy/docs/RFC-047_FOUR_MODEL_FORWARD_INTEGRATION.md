# RFC-047 — Four frozen ML families → prospective reward journal (2026-10-18)

**Status: Implemented in research-only code / no live market evidence.**

## Problem
Master v1.6.0 has a tested prospective `reward_router` but no four-model forecast producer. A model with a favorable development backtest is NOT an approved Champion.

## Chosen architecture
- One frozen dev-only registry for `logistic`, `xgboost`, `lightgbm`, `random_forest` at horizons 1/3/5 = 12 model snapshots.
- Execution-aligned labels; source bytes require original pinned Git blob integrity via `reconcile`.
- No label maturity after 2024-12-31 in the frozen training set; 2025-2026 holdout remains unscored.
- `forecast` CLI takes a separate *fresh* `date,o,h,l,c,v` feed; requires a fully completed XNYS session, monotone calendar and a date later than the frozen snapshot. The sender attests to market source provenance; no third-party feed certification is implied.
- Append canonical SHA-256 forecast journal. The existing reward router only ranks common *matured* settlements within each horizon, defaulting to equal weights until 30 observations.
- No broker orders, model promotion, live money, or cross-horizon averaging.

## Alternatives / trade-offs
1. **Automatic promotion on development profit** REJECTED: data snooping, inflated significance after 72 ablations.
2. **Hard-select one champion today** REJECTED: prior simultaneous bootstrap found no statistically demonstrable edge.
3. **Four independent model outputs with guarded allocation** ACCEPTED for Shadow research: auditable, diversified signals, but model output correlation may remain high.
4. **Reinforcement learning reward updates to weights** DEFERRED: rewards are delayed, biased by execution assumptions, and nonstationary; present router is bounded exponential score aggregation, not deep RL.
5. **Untrusted model snapshots / remote pickle loads** REJECTED: joblib/pickle is executable; snapshots are local trusted artifacts and SHA compared to trusted local manifest, not a cryptographic signing system. Do not load untrusted downloaded registries.
6. **Automatic external feed integration** DEFERRED: verified execution requires a separately validated forward daily market source and corporate-action policy.

## Risk controls and known gaps
- A hash chain cannot establish an independently trusted timestamp or protect a host with full write access.
- Historical vendor-adjusted prices can involve retrospective adjustments; separate point-in-time feed review required.
- Strategy mapping Momentum / Mean Reversion / Breakout / Regime-Adaptive is NOT implemented merely by providing four classifiers. Do not claim it is.
- Market settlement must be registered separately after true maturity; models are not rewarded on synthetic or retroactive observations.
- Equity curves and paper ledger for actual forward orders still require implementation and operational run.

## Reproduction
From `project/`, with a supported environment and the exact cached pinned original QQQ CSVs:

```sh
PYTHONPATH=src python -m nasdaq_ai.ensemble_forward freeze --output reports/g3_6/registry_001
```

After real trading session at a future date is complete and valid live OHLCV is supplied (no retroactive predictions):

```sh
PYTHONPATH=src python -m nasdaq_ai.ensemble_forward forecast --registry reports/g3_6/registry_001 --bars path/to/verified_fresh_qqq.csv --origin YYYY-MM-DD --horizon 3
```

Repeat for h=1,3,5. Only later register independently sourced post-maturity settlements with `nasdaq_ai.reward_router settle`. Never use archived 2025/2026 data to fabricate new prospective forecasts.

## Acceptance statement
Four classifiers smoke-tested, 243 tests succeeded with historical evidence mounted. This is **engineering evidence only**, not forward profit validation or proof of a trading advantage.

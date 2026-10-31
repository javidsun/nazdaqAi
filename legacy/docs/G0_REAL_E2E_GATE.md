# G0: Real-market End-to-End validation gate — 2026-10-17

## Scope and truthful current state

This is a prerequisite of F8 Continuous Learning, **not** evidence that F8 was implemented.

**Implemented and directly tested:** `src/nasdaq_ai/real_e2e.py` independently replays all simulated fills, carries a per-session equity ledger and enforces cash conservation; compares reconstructed P&L, drawdown, wins and round trips with the existing simulator. The off-line unit suite is not a real-market backtest.

**Not executed in this container:** full pinned **Python** training + F7R strategy comparison on actual source bytes. This container has network policy `NETWORK=caas_packages_only`, and `requests` fails DNS for `raw.githubusercontent.com`. The exact GitHub repository files were inspected via the connected GitHub resource service, not downloaded onto the Python filesystem. Do not call this a verified end-to-end real run.

## Source receipts / immutable commitments

| Source | GitHub commit | Git blob SHA-1 | Public available rows | End of public file |
|---|---|---|---:|---|
| riverfjs QQQ adjusted OHLCV | `f7e60d082b9bb1ff1532c9a467ec6a8aa8375680` | `abc978abc89bd0cda7f62fa57023e077be797c83` | 6,945 | 2026-10-16 |
| gitacoco raw and adjusted close | `aedf2e6b57367731959072e242ef22e205d2505b` | `9b6f7f329008cba6790efd1a66af81e866306322` | 6,868 | 2026-06-29 |

Anchors: [price bars](https://github.com/riverfjs/notification/blob/f7e60d082b9bb1ff1532c9a467ec6a8aa8375680/data/tickers/QQQ.csv) and [raw+adjusted closing prices](https://github.com/gitacoco/Allocast/blob/aedf2e6b57367731959072e242ef22e205d2505b/data/qqq_daily_adjusted.csv). Both sources are third-party mirrors, may share upstream data, and are not an independently licensed professional market-data feed. Do not redistribute the original CSV without rights review.

## What the new execution gate does

1. Read exact original upstream CSVs and independently verify Git blob SHA-1 before parsing; fail closed on any variation.
2. Join 2015–2024 trading sessions. Recover research-only raw OHLC execution-price proxies from the vendor raw vs adjusted closing-price ratios. Infer, but **do not certify**, dividend amounts from factor jumps.
3. Build point-in-time causal features and horizons 1, 3 and 5 sessions; purged expanding walk-forward testing during 2020–2024; never score locked 2025–2026 holdout.
4. Train Logistic Regression, XGBoost, LightGBM and trivial forecast comparators. Save dev predictions and metrics.
5. Backtest at next-session OPEN with configured fee/slippage; replay every fill and equity value independently for each strategy and for the F7R risk gate. Fail on any dollar/return/drawdown/count discrepancy.
6. Write JSON + YAML provenance/metrics and ledgers. This is research-only; never connect a broker or auto-promote a model.

## Run with internet-enabled Python

```bash
python -m pip install -e '.[dev,boosting,market]'
PYTHONPATH=src python -m nasdaq_ai.real_e2e --download --output reports/f8/real_run
python -m pytest -q
python scripts/knowledge_cli.py validate
```

If original CSVs are downloaded separately to `data/real/QQQ_adjusted.csv` and `data/real/QQQ_raw_adj_close.csv`, run the command without `--download`. No SHA bypass exists on this production research entry point. `scripts/run_verified_e2e.sh --download` is the convenience wrapper. The optional GitHub Actions workflow is `workflow_dispatch` only and has NOT been triggered/pushed to a remote repository.

## Open scientific issues / research acceptance

- The QQQ label is adjusted close `t` → `t+h`, whereas execution P&L is next `OPEN` → future `OPEN`. Evaluate trade-aligned target; preregister before opening final holdout.
- Adjusted history in a 2026 snapshot reflects retrospective action factors. An actual *as-of* 2020 data vintage is not preserved; test data-vintage sensitivity.
- Dividend credits here are ex-date economic proxies; official distributions / payable-date cash settlement, taxes, live spreads, overnight gaps and shortfall not validated.
- Baseline vs regime comparison on 2020–2024 is **exploratory development**, not independent alpha discovery; 2025–2026 holdout must be run only after all rules are frozen.
- No demonstrated financial superiority to buy-and-hold, no broker execution, no API deployment, no online model retraining.

## Prior exploratory dollar figures

The previously discussed USD 10,000 experiment (e.g. 5-session Logistic +$11,571.80 vs buy-and-hold +$14,714.02 during 2020–2024) was from an independent connector-side exploratory calculation, not this Python runner. This new gate must never copy those figures into `python_real_e2e.json` unless recomputed on exact source bytes.

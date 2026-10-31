# RFC-031 — G3 real-market benchmark, honest model selection, and evidence gate

Date: 2026-10-17  
Status: **Implemented offline and tested. Original-source Python G3 remains BLOCKED.**  
Owner: NASDAQ AI Research  
Scope: QQQ daily long/cash; horizons 1, 3, 5; no broker orders.

## Goal and definition of a satisfactory result

A positive dollar return in a chosen historical period is not sufficient. A satisfactory **research candidate** must, on pre-specified 2020–2024 walk-forward development folds, meet *all* of:

1. Executable-model Brier score better than unconditional class-prior probability.
2. Net terminal wealth greater than matched Buy & Hold after modeled costs/dividend proxy.
3. Conventional daily Sharpe exceeding matched Buy & Hold by **0.10**.
4. Maximum drawdown no worse (less negative) than matched Buy & Hold.
5. At least 30 closed, validated round trips.
6. Lower end of a 20-session circular-block bootstrap CI for *paired mean daily excess return* above zero. Nine fixed model-horizon candidate comparisons share family-wise alpha 0.05 (Bonferroni).

The six requirements are frozen in `configs/g3_protocol.yml`. A scientific candidate is still **not deployable**: after choosing on development data, a single untouched 2025+ holdout evaluation, correctly dated corporate actions, genuine execution cost/spread calibration and forward paper results must follow. Never iterate threshold/feature selection on final holdout until a preferred answer appears; that would invalidate the evidence. `development_candidate_pass` is only a research filter, never proof of positive returns in future markets.

## Implemented evaluation

- `src/nasdaq_ai/g3_metrics.py` — derived from cash/share/open-mark ledger: P&L USD, CAGR, linked yearly returns, zero-risk-free conventional Sharpe, Sortino, annualized realized volatility, MaxDD, Calmar, exposure, trade win rate / profit factor.
- Forecast diagnostics: Brier, log loss, ROC AUC (when both classes occur), accuracy, 10-bin calibration summary and ECE.
- Benchmark reconstructed from raw Open price and **estimated, not independently fund-certified** ex-date dividends, matching G2 fee/slippage and the prior-ex-date eligibility rule.
- Source and output receipt check **before reading a model result**, via the G2 original Git blob / independent ledger / file-SHA gate. Missing receipts result in `BLOCKED` JSON, no invented profitability.
- 2025–2026 holdout is explicitly unscored in this step.
- Risk-free rate convention for these metrics is zero for comparability; using a contemporaneous Treasury curve is future work. Conventional Sharpe annualization using √252 can be misleading if returns are serially correlated: see Lo (2002), `https://rpc.cfainstitute.org/research/financial-analysts-journal/2002/the-statistics-of-sharpe-ratios`.

## Attempts and trade-offs

| Alternative | What happened | Decision and evidence |
|---|---|---|
| A. Direct HTTPS (`requests`) on pinned public GitHub CSV | DNS lookup fails in this container | **Unavailable here**, not a reason to weaken source verification |
| B. Container download from GitHub/web | Download service rejected/fetch unavailable | **Unavailable here**, continue original-byte import alternative |
| C. Read whole published CSV through connected GitHub tool | Works for inspection, cannot mount exact payload into this Python runtime automatically | Use for secondary spot checks only; **does not satisfy original-byte E2E** |
| D. Copy original two CSVs into Python or run GitHub Actions | Shell/Git blob SHA pins and Python G2 gate already implemented; no authorized repo given | **Approved operational route**, not executed this turn |
| E. Make a 'profit-only' scoreboard from old synthetic reports | Would use previous target/version and mixed price basis | **Rejected:** invalid economic comparison |
| F. Grid search feature choices, thresholds and model hyperparameters until 2025–2026 looks positive | Statistical backtest overfitting and leakage | **Rejected:** set frozen development-only protocol first |
| G. Independent equity-curve, trade, probability and block-bootstrap metrics | Implemented in G3 and offline-tested | **Accepted**; release still blocked absent pinned real bytes |
| H. Move immediately to automatic Continuous Learning | Would automate an unvalidated strategy | **Deferred**; champion auto-promotion prohibited before evidentiary requirements |

## Data and economic caveats

The market sources are two third-party GitHub files; one source is a retrospective split/dividend-adjusted OHLCV snapshot, the other has raw and adjusted Close. Their common upstream is not proven independent; volume/adjusted-history vintages differ. Dividend event amounts are **estimated from factor jumps**, cash is credited at the event date rather than actual fund pay date, and real orders/spread/market impact/taxation have not been observed. Existing previous-turn P&L is explicitly NOT the revised open-to-open execution-label result.

## Execution and status

```bash
cd nasdaq-ai-g3-metrics
python -m pip install -e '.[dev,boosting,market]'
PYTHONPATH="$PWD/src:$PWD" python -m pytest -q
PYTHONPATH="$PWD/src:$PWD" python scripts/knowledge_cli.py validate
# On a network-enabled runner OR provide intact original CSVs:
bash scripts/run_g3.sh --download
# Alternative: bash scripts/run_g3.sh --adjusted /path/QQQ_adjusted.csv --raw /path/QQQ_raw_adj_close.csv
```

The local attempt `reports/g3/local_evaluation.json` has `BLOCKED_SOURCE_OR_EVIDENCE` with three exact missing-input reasons. That is a **correct** failure state, not an error that should be silenced. Remote CI on an authorized project repo and final untouched holdout have not run. See `knowledge/g3_experiments.yml` for machine-readable evidence and `configs/g3_protocol.yml` for the frozen contract.

## Separate public-source Buy & Hold spot-check — NOT the G3 model run

As an independent exploratory cross-check, the connected public GitHub data reader parsed adjusted QQQ OHLCV and a second raw-close history for 2015–2024. A separately implemented JavaScript benchmark (not Python G3) acquired QQQ at the **2020-01-03 open**, sold at **2024-12-31 open**, assumed 1 bp fee + 2 bp slippage each side, and credited estimated ex-date dividends to shares held overnight. It produced for a **hypothetical** $10,000 starting account:

| Metric | Exploratory benchmark value |
|---|---:|
| Ending capital | $24,714.02 |
| Net profit | +$14,714.02 |
| CAGR | +19.89% |
| Conventional Sharpe, risk-free 0 | 0.8641 |
| Annualized volatility | 24.48% |
| Maximum drawdown | −36.37% |
| Evaluated trading sessions | 1,257 |
| Estimated dividend cash (not verified pay dates) | $495.07 |
| 2020 / 2021 / 2022 / 2023 / 2024 linked returns | +47.27%, +28.16%, −33.25%, +55.88%, +25.85% |

Evidence classification: `THIRD_PARTY_HISTORICAL_JAVASCRIPT_EXPLORATORY`, **not** `PINNED_PYTHON_E2E_PASS`; source reuse rights and official dividend cash flows are unverified. This is a benchmark only and provides **no valid new G2-targeted Logistic/XGBoost/LightGBM Sharpe, calibration or net-alpha estimate**. Those remain null until the original-byte execution succeeds. Do not use this exploratory result for retroactive threshold tuning.

# F6-F7 Issue closure / research-only reconciliation — 2026-10-17

**Read this before reporting profits.** A clean software test does not prove a trading edge. As of this report, zero dollars have been invested or withdrawn from a brokerage account and the only financial results are simulations.

## Root causes and disposition

| ID | Problem | Engineering disposition | Remaining empirical risk |
|---|---|---|---|
| I-001 | Historical dividend-adjusted OHLC was used as if it were raw executable prices | **Fixed in code for development period**: join immutable adjusted OHLCV with independently published unadjusted closes by session; reconstruct raw OHLC with `raw_close/adjusted_close`; block session mismatch | Need full vendor/trade-tape audit |
| I-002 | Dividend drops could be mistaken for trade losses | **Partly mitigated**: derive dividend candidate events from changes in adjustment factors, credit existing holders and apply benchmark consistently | Ex-date and pay-date ledger from issuer still to validate |
| I-003 | Simulated same-close execution could cheat | **Tested**: signal at `t` close, enter `t+1` open, exit `t+h+1` open | Live fills/spreads/slippage not guaranteed |
| I-004 | Backtest versus Buy & Hold had different accounting | **Fixed in corrected module**: both use raw opening prices, cash dividend proxies and symmetrical 1bp commission + 2bp slippage per side; no leverage | Exposure profiles are still different; Buy & Hold accumulates dividends in cash |
| I-005 | Data from 2025-2026 could leak into model selection | **Guarded**: period before 2025 only used for development, train targets mature strictly before test starts, holdout not scored | Holdout only valid once policies frozen |
| I-006 | Source file could change without notice | **Fixed**: pinned SHA of each published public Git blob; fail closed on mismatch | Pinning cannot establish vendor accuracy or license |
| I-007 | `LightGBM` produced warnings about feature-name mismatch | **Fixed**: pass named numeric DataFrames for fit and inference; entire test suite now has no warnings | None observed in current suite |
| I-008 | Python could not download the full price CSV | **Runtime restriction confirmed**: outbound DNS/TCP is blocked in this environment; both files were independently read and processed with connected GitHub tools; `scripts/run_dual_source.sh` runs end-to-end on an HTTPS-enabled Python environment | Full real-source Python integration is **NOT verified here**, cannot claim fixed network or completed job |
| I-009 | Earlier adjusted-price profits were overstated as realistic executable returns | **Corrected status**: prior figures explicitly superseded by provisional dual-source study | Still independent exploratory JavaScript model, not certified brokerage backtest |
| I-010 | No defensible claim of positive trading edge | **Not resolved**: development results do not beat Buy & Hold, no final 2025-2026 evaluation and no paper-trading proof | Do not authorize live funds or 80% profit confidence claims |

## Evidence sources and exact pins

- Adjusted OHLCV and volume: `riverfjs/notification`, Git commit `f7e60d082b9bb1ff1532c9a467ec6a8aa8375680`, file `data/tickers/QQQ.csv`, Git blob SHA1 `abc978abc89bd0cda7f62fa57023e077be797c83`.
- Split-adjusted (not dividend-adjusted) historical Close plus adjusted Close: `gitacoco/Allocast`, Git commit `aedf2e6b57367731959072e242ef22e205d2505b`, file `data/qqq_daily_adjusted.csv`, Git blob SHA1 `9b6f7f329008cba6790efd1a66af81e866306322`.
- Matched 2,516 out of 2,516 daily rows for 2015-01-02 through 2024-12-31; no missing date between sources.
- 2015-01-02 adjusted close from first source = $94.4627; raw close from second source = $102.940002; their distinction is the original accounting bug.
- 40 *candidate* cash-dividend events extracted from discontinuities in raw-vs-adjusted factors; these are not independently reconciled to official Invesco distribution data.

## Corrected exploratory numbers (not from local full Python pipeline)

Initial hypothetical cash $10,000 USD; development window opening 2020-01-03 through 2024-12-31; non-leveraged long/cash; fractional units; next-open entry and exit, 1 basis point fee and 2 basis points slippage **each side**, dividend candidates accrued to holders. Logistic regression approximated with standardized 7 F2 features and a fixed 0.60 entry probability threshold; expanding-year folds. An independent connected-tool JavaScript routine produced these outputs, not a Python `run()` on entire historical CSV locally.

| Strategy | Ending hypothetical capital | Total net gain | Max observed drawdown | Number of round trips |
|---|---:|---:|---:|---:|
| Logistic, 1 session | $12,332.51 | +$2,332.51 | -14.06% | 123 |
| Logistic, 3 sessions | $17,276.79 | +$7,276.79 | -30.04% | 242 |
| Logistic, 5 sessions | $21,571.80 | +$11,571.80 | -42.57% | 197 |
| Buy & Hold, same period / cost model | $24,714.02 | +$14,714.02 | -36.37% | buy once, sell once |

Compared with Buy & Hold, the three Logistic strategies were behind by **$12,381.51**, **$7,437.23**, and **$3,142.22**, respectively, on the same $10,000 starting capital. Therefore they provide **no confirmed edge**. These figures remain **provisional research calculations**: two sources, dividends inferred, independent JS optimization not identical to sklearn, costs assumed, no validated timing-of-payments or broker fills, taxes excluded.

Probability assessment: Logistic Brier loss for h1 / h3 / h5 was 0.248996 / 0.248856 / 0.244469; a simple unconditional rate model had 0.247185 / 0.246351 / 0.242228. Lower is better: Logistic did **not** win calibration-quality ranking. Classification accuracy was 55.927% / 57.291% / 59.457%; accuracy alone does not establish positive expected return.

## What can be run immediately on a network-enabled workstation

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev,boosting,market]'
bash scripts/run_dual_source.sh
```

This downloads both files at pinned commits, validates both hashes, reconstructs actual split-adjusted historical OHLC from the paired raw close, computes dividend candidate payments, evaluates Logistic + XGBoost + LightGBM and the simple baselines with the Python F6 walk-forward, records costs and JSON report, then runs `pytest` and validates YAML documentation. All outputs remain **research** until independently audited. The Python results may **not exactly match** the provisional JS gradient-descent numbers above.

## Independent verification still required

1. Resolve public-source licensing and independent full-OHLC vendor comparison (not just 2015 and October 2026 anchors).
2. Verify all ex-dates, amounts and pay-dates against authoritative ETF distributions; model actual cash settlement.
3. Record broker-specific costs, tax model and spreads from a licensed execution source; rerun sensitivity.
4. Freeze strategy/risk acceptance criteria **before** scoring the 2025-2026 holdout exactly once.
5. Paper-trade forward with broker timestamps and no human interventions; require net-of-cost edge under strict risk limits.

These are missing *empirical facts*, not code exceptions that can be honestly erased by changing a test assertion.

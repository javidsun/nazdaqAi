# F6 additional data qualification — 2026-10-17

**Status: BLOCKED FOR TRADE EXECUTION.** Do not report these provisional backtests as verified profits.

## Independent audit finding

- The public GitHub QQQ file at commit `f7e60d082b9bb1ff1532c9a467ec6a8aa8375680` contains `2015-01-02 close=94.4627` and `2026-10-16 close=709.8000` according to connector reads. The source file is available at <https://github.com/riverfjs/notification/blob/f7e60d082b9bb1ff1532c9a467ec6a8aa8375680/data/tickers/QQQ.csv>.
- Independent Yahoo historical records specify `2015-01-02 close=102.94` and `Adj Close≈94.46`: <https://finance.yahoo.com/quote/QQQ/history/>. The third-party 2015 file therefore corresponds approximately to a historical **dividend-adjusted** basis, *not the raw quote*.
- On `2026-10-16`, independent StockAnalysis (S&P Global Market Intelligence) and Yahoo history display QQQ `open=725.52 high=725.96 low=707.23 close=709.80`: <https://stockanalysis.com/etf/qqq/history/>. The public GitHub row matches at two decimal places. This is a **spot check only**.
- Volume differs slightly across data services. Accuracy of all 2,965 bars, dividend history, corrections/as-of vintage and redistribution rights are NOT verified.

## Failure mode / architecture decision

**Critical correction:** Adjusted prices used for total-return modeling and feature engineering must not be silently interpreted as broker-executable historical open/close fills. We require two explicitly different series:

1. `adjusted_total_return_ohlc` for research signals (with a documented dividend/split policy, consistent vintage).
2. `raw_executable_ohlc` for historically tradable entry and exit prices, plus actual dividends and corporate actions where applicable.

This means previous development-only 2020–2024 P&L in `reports/real_capital_scenarios.yml` is **not verified executable profit**, even though it uses a public market-history series. The model/strategy selection gates remain **OPEN**. A reproducible code path is ready but cannot be executed end-to-end against downloaded bytes from within this container: outbound DNS/network to market hosts is blocked. Public source was accessed through an authenticated GitHub connector, not through Python.

## Frozen experimental numbers (not new Python results)

Hypothetical initial cash `$10,000`, development window `2020–2024`, exploratory simplified logistic optimizer, long/cash, no leverage. See `reports/real_capital_scenarios.yml` for full method and values.

| Model horizon | Hypothetical ending cash | Nominal profit | Gap vs. Buy & Hold | Worst observed drawdown |
|---|---:|---:|---:|---:|
| 1 day | $11,720.27 | +$1,720.27 | -$13,252.14 | -14.28% |
| 3 days | $13,517.87 | +$3,517.87 | -$11,454.54 | -30.46% |
| 5 days | $23,227.20 | +$13,227.20 | -$1,745.21 | -40.31% |
| Buy & Hold | $24,972.41 | +$14,972.41 | reference | risk varies |

**Interpretation:** No real-money account, no cash deposited, no realized gains or losses. A drawdown means a *temporary fall from a previous capital peak*, not that the account ended that far below $10,000. Strategy comparisons are not exposure- or volatility-matched, and adjusted prices invalidate claims of broker-realistic P&L.

## Execution commands (network-enabled runtime)

```bash
python -m pip install -e '.[dev,boosting,market]'
bash scripts/reproduce_pinned_real.sh
python scripts/knowledge_cli.py sync-docs
python scripts/knowledge_cli.py validate
```

`bash scripts/reproduce_pinned_real.sh` will fail closed on a pinned Git blob hash mismatch. Research results may be generated, but **never promote them to broker execution** until raw/adjusted reconciliation and licensed data provenance are complete.

## Current gate checklist

- [x] Pinned URL and Git blob checksum in code.
- [x] Independently corroborated two price anchor dates (NOT complete feed audit).
- [x] Software test demonstrates that an adjusted 2015 price is blocked from executable fills.
- [ ] Python successfully downloaded pinned bytes in a network-enabled runtime.
- [ ] F6 Python walk-forward was executed on the entire pinned real dataset.
- [ ] All historical O/H/L/C, dividends, volume, licensed source rights independently reconciled.
- [ ] Final 2025–2026 model holdout scored exactly once after policy frozen.
- [ ] Prospective paper trading demonstrates risk-adjusted, net-of-cost performance.

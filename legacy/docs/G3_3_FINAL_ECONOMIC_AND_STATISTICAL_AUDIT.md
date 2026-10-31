# G3.3 — Final *Development* financial audit (2026-10-18)

**Conclusion:** G3.3 engineering/economic **secondary replay passes** for all 72 variants; **zero validated Champions**. G3 model-selection gate **remains open** and the 2025–2026 Holdout was **not scored**. The audit is an economic consistency certification **conditional on the previously published G3 source price series and modeled dividends**; it is **not** a new independent certified broker or vendor price feed. No actual trades were executed.

## Inputs, limitations and validation

- Immutable original G3 user ZIP and original 74-member G3.2 user ZIP are preserved in `evidence/`. Each new forecast file was independently SHA-256 matched to the original macOS Python report; only dates before 2025 were read.
- The 18 prior G3 per-session equity curves expose a consistent raw-execution **Open** price per session across 2020–2024. Given prior-day portfolio holdings, sale cash and exact frozen 1bps fee plus 2bps slippage, portfolio cash transitions imply each modeled cash dividend. All overlaps were checked for agreement. Missing holding coverage is exactly 2020-01-03, **2023-12-18**, and 2024-12-31.
- Pinned public GitHub sources supplied exact original **DEV-only** adjusted/raw close anchors: 2023-12-15 adjusted 398.5453 and raw 405.3399963378906; 2023-12-18 adjusted 401.0556 and raw 407.0799865722656, implying a missing **estimated** 2023-12-18 dividend of **$0.8080177982/share**. Its omission would systematically under-credit 2023 variants held overnight. 2020-01-02 has pinned adjusted open 206.1798, adjusted close 207.8723 and raw close 216.16000366210938. The other missing dates have no substantive modeled ex-date dividend using the pinned nearby anchors.
- This reconstructs a **derived 2020–2024 executable series**, not the complete 2015–2024 original source CSVs. We retain vendor-vintage and true payable-dividend restrictions. Explicit file `reports/g3_3/reconstructed_dev_execution_evidence.csv` has this label; do **not** use as original market data for training, corporate-action verification or live trading.
- The historical G3 curve for each of 15 reference portfolios matches a fresh replay with **maximum numerical discrepancy below $0.000001**. For each of all 72 G3.2 variants, three economic calculation paths agree and the new profit/Sharpe calculations match the **original user's G3.2 JSON**. Trade ledgers and equity curves are saved for all 72.

## Quantitative findings ($10,000 hypothetical opening capital)

| Development strategy | Simulated P&L | Annual Sharpe (rf=0) | Maximum drawdown | Brier | ROC AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Buy & Hold 2020–2024 | +$14,714.02 | ≈0.864 | ≈−36.37% | n/a | n/a |
| XGBoost 5-day minus `return_3d` | +$23,307.38 | 1.228 | −29.81% | 0.249296 | 0.4758 |
| Logistic 3-day minus `return_5d` | +$19,644.65 | 1.284 | −16.36% | 0.247063 | 0.5102 |
| XGBoost 5-day minus `intraday_range` | +$18,405.78 | 1.063 | −31.19% | 0.248575 | 0.4840 |
| Logistic 5-day full | +$18,352.85 | 1.095 | −28.53% | 0.248279 | 0.4918 |

Only **5/72** variants have *nominal* development profit larger than Buy & Hold. None was promoted. Brier/AUC for the top-P&L XGBoost model are not evidence of good directional probability calibration (AUC is below 0.5). Plain Sharpe uses sqrt(252) and rf=0, not a HAC-corrected Sharpe confidence interval.

### Higher trading costs

The leading XGBoost 5-day minus `return_3d` drops from **+$23,307 (3bps per side)** to **+$15,528 (10bps per side)** and **+$11,111 (15bps per side)**. Logistic 3-day minus `return_5d`: **+$19,645 → +$11,695 → +$7,359**. Both strategies lose their nominal profit advantage vs baseline under the harsher 15bps/side scenario; uncertainty remains even when nominal returns are larger.

## Multiplicity-aware exploratory statistical recheck

We ran **10,000 circular-block bootstrap** resamples for *all 72 models together*, with one-sided max-of-72 centered statistic and block lengths 10, 20 and 40 trading days; seeds fixed at 42. This uses a familywise bound instead of trying to estimate an extreme 0.000347 Bonferroni tail from 1,500 draws. At block size 20, the maximum observed daily excess return over Buy & Hold was **0.00021051**; familywise one-sided 95%-critical centered bootstrap maximum **0.00087645**, exploratory max-test **p≈0.827**. All 72 simultaneous lower bounds are ≤0. Blocks 10 and 40 also yield zero positive simultaneous lower bounds.

**Interpretation:** No demonstrated superiority in this reused Development sample after controlling the 72 planned comparisons. These p-values are **not prospective evidence** because the same 2020–2024 data have been repeatedly inspected and selection/strategies have been adapted; a max bootstrap cannot erase historical data snooping or regime/nonstationarity. A non-significant test **does not prove no predictive signal**.

## Gate closure decision

- `G3.3_SECONDARY_FINANCIAL_AUDIT`: **PASS** (audit, ledger reproduction, all 72 cash/equity curves and stress tests).
- `G3_STATISTICALLY_CONFIRMED_EDGE`: **NOT_CONFIRMED**.
- `CHAMPION`: **NONE**. Do not change the 0.60 threshold or cherry-pick one of 72 after seeing DEV metrics.
- `2025_PLUS_HOLDOUT`: **SEALED / NOT SCORED**.
- `CONTINUOUS_LEARNING`: Implementation scaffolding possible, but automatic model promotion/trading remains **DISABLED**.

For a genuinely *new* confirmation, first freeze exactly one candidate and risk protocol **without reusing the sealed final holdout to choose among variants**, independently verify trade source/corporate actions, then conduct one authorized holdout assessment and prospective paper trading; stop and record failure if the gates reject. No fixed time nor guaranteed successful Champion exists.

See `reports/g3_3/g3_3_secondary_audit.json`, `reports/g3_3/g3_3_72_model_scorecard.csv`, `reports/g3_3/g3_3_cost_stress_216.csv` and all 72 `trades_*` and `equity_*` files. Source method: `scripts/g3_3_secondary_economic_audit.py`.

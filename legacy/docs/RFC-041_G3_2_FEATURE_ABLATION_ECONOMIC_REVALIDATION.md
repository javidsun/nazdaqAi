# RFC-041 — G3.2: real-market feature ablation and economic revalidation

**Status:** PARTIALLY EXECUTED / G3 STILL OPEN. Date: 2026-10-18.  
**Scope:** Only **2015–2024 training + development**; evaluation sessions 2020–2024 or 2021–2024 as stated. 2025+ final holdout remains sealed. All costs are illustrative historical simulations, no trading advice.

## Problem

G3.1 tested out-of-fold probability recalibration for 9 model/horizon pairs but lacked a revaluation of changed trades. New feature ablation additionally requires the exact full 2015–2024 adjusted OHLCV and paired raw/adjusted-close source bytes to retrain five purged annual folds. The G3 uploaded evidence archive and Master v1.1.0 have source hash receipts, 40 SHA-checked original result CSVs, and model forecasts, but **do not contain these two market CSV files**.

## Pre-registered experimental design

- Frozen 7 causal features: `return_1d`, `return_3d`, `return_5d`, `volatility_5d`, `ma5_gap`, `intraday_range`, `volume_ratio5`.
- Feature treatments: frozen full set and seven leave-one-out subsets; 3 models (Logistic Regression, XGBoost, LightGBM), 3 horizons, five expanding purged folds (2020, 2021, 2022, 2023, 2024). **72 experiment combinations**; no feature-selected Champion is allowed by this RFC.
- Training-only standardization and fully matured pre-fold labels. Frozen 0.60 probability trading threshold. After close-t signal, open-(t+1) entry and open-(t+h+1) exit.
- Economic sensitivity on unchanged original G3 forecasts: three separately fixed costs: 1bp fee+2bp slip; 5bp fee+5bp slip; 5bp fee+10bp slip, **per side**.
- Economic replay of five G3.1 calibration variants: 2021–2024 only, 1bp fee+2bp slip and 5bp fee+5bp slip, per side. These 45 forecast variants already existed in the sealed previous release.
- Probability Brier, Log Loss and AUC plus equity-driven net profit, CAGR, Sharpe, max drawdown, round trips. Block-bootstrap exploration with multiplicity declared at 9 (original families), 45 (recalibrated), 72 (ablation). **None of these re-used development intervals constitutes new unseen confirmation.**

## Alternatives and trade-offs

| Option | Advantage | Limitation | Decision |
|---|---|---|---|
| Invent or synthetically recreate 2015–2019 features from 2020+ equity | Apparent quick ML results | Cannot faithfully reproduce training labels, volume, highs/lows, or adjusted features | **Rejected** |
| Download vendor CSV directly into restricted Python sandbox | Full source test | Sandbox outbound DNS unavailable | Tried; blocked |
| Drop integrity/hash requirement to use substitute data | Convenient | Invalid reproducibility and data-vintage guarantee | **Rejected** |
| Re-run original CSV research on user's Mac via one command | Real feature ablation with pre-existing verified cached CSVs | External run/evidence needs user to transfer ZIP back | **Chosen for pending 72 experiments** |
| Reconstruct prices and ex-date dividend proxies *conditionally* from 18 sealed G3 equity ledgers, and compare economic reruns to original G3 output | Can diagnose sensitivity and changed trade paths without source upload | **Dependent** on earlier calculations; not independently verified source, one inferred proxy cash event | **Used only for executed G3.2 shadow stress** |
| Optimize threshold or choose model after viewing DEV results | Could improve in-sample profit | Multiple-testing bias, changing frozen gate | **Rejected** |
| Score 2025–2026 repeatedly to find significance | Apparent faster approval | Destroys holdout and claim validity | **Prohibited** |

## Exact provenance of economic replay

Inputs: `reports/g3/run_20261017T212507_8119` (40 CSVs sealed by `python_real_e2e.json` SHA-256), `reports/g3/g3_evaluation.json` and the G3.1 sealed prequential forecast CSV. `g3_2_economics.py` obtains 1257 historical session openings from equity ledgers and infers dividend credits from changes in cash for shares held overnight. **The 2023-12-18 dividend amount (~$0.80802/share) was not directly observable from any strategy ledger.** It is *inferred* from the 2023 annual linked Buy & Hold number already published in the original G3 evaluation, which is circular rather than independent source evidence. The zero remaining 2024 dividend is constrained by the 2024 original Buy & Hold linked annual mark. All 15 original strategies reproduce the reported historic capital to within $0.00001 and transaction counts match. This is a conditional correctness check, **not** a new independent market-source audit.

## Executed findings — same 2020–2024 period and initial $10,000

| Horizon/model | Frozen 1+2bps net profit | Stress 5+5bps net profit | Stress 5+10bps net profit |
|---|---:|---:|---:|
| 1-day Logistic | +$175 | −$632 | −$1,169 |
| 1-day XGBoost | +$224 | −$769 | −$1,419 |
| 1-day LightGBM | +$2,226 | +$249 | −$964 |
| 3-day Logistic | +$9,010 | +$3,796 | +$972 |
| 3-day XGBoost | +$3,990 | +$96 | −$2,002 |
| 3-day LightGBM | +$3,937 | +$86 | −$1,994 |
| 5-day Logistic | +$18,353 | +$11,884 | +$8,188 |
| 5-day XGBoost | +$9,512 | +$4,997 | +$2,427 |
| 5-day LightGBM | +$4,582 | +$1,239 | −$668 |

Buy & Hold reference: +$14,714 / +$14,680 / +$14,655 for the three equivalent cost scenarios. **No corrected bootstrap lower bound exceeded zero.** Under 5+5bps, the five-day Logistic no longer beats Buy & Hold on net profit.

## Executed G3.1 changed-signal economics — 2021–2024 only

The 45 original/raw/calibrated/model-ensemble variants were replayed under frozen and 5+5bp per-side costs; 90 runs executed and both economic ledgers reconciled. On the matched 2021–2024 window five-day Logistic **raw** produced about +$8,414 (not directly comparable to the five-year +$18,353). Platt-calibrated five-day Logistic produced about −$138 and Isotonic about +$1,946 with frozen costs. No adjusted excess-return bootstrap lower bound became positive; probability Brier gate from G3.1 also remained unmet. Detailed outcomes for all variants, including failures, in `reports/g3_2/economic_stress/g3_2_g3_1_changed_signal_economics.json`.

## Not executed; no fabricated result

All 72 retraining ablations remain `NOT_EXECUTED_MISSING_PINNED_2015_2024_BAR_BYTES` **in this sandbox**, while the actual original files were verified and cached on the user's Mac in the previous G3 run. Implementation and leak-safety tests exist, and a one-command Mac runner is provided. It must return a new SHA-protected ablation evidence ZIP; **do not label feature importance or statistically significant winners before that run.** Also note that the full model baseline should match the old original G3 forecasts when package versions match; any mismatch is recorded, not silently suppressed.

## Acceptance & failure gates

1. Original two source files match exact Git blob IDs before any model starts; refuse replacements.
2. No 2025+ features, target maturities, equity marks, labels or results used for development model selection.
3. Refit on each of five purged expanding folds; preserve all 72 experiment artifacts and 72-comparison multiplicity.
4. Independent replay parity plus source checksum manifest; no `PASS` if original files missing.
5. Positive P&L **does not imply** approved Champion; independent official dividend/venue-fill evidence, single pre-registered final holdout, and forward paper trading remain required.

## Decision

**Keep G3 OPEN and Champion NULL.** Accepted as a development research diagnostic, not a promoted model or G4/F8 transition. G3.2 economic stage has been executed conditionally; source-dependent ablation stage awaits the exact original CSVs already available on the user's Mac.

**Source artifacts:** `configs/g3_2_protocol.yml`; `src/nasdaq_ai/g3_2_economics.py`; `src/nasdaq_ai/g3_2_ablation.py`; `knowledge/master/g3_2_experiments.yml`; `reports/g3_2/economic_stress/*`; `scripts/one_command_g3_2.sh`.

# RFC-040 — G3.1 prequential calibration and regime diagnostics

**Status:** PRE-REGISTERED / DEVELOPMENT RESEARCH ONLY, G3 OPEN.

## Problem and provenance

The user's independently audited macOS G3 run `run_20261017T212507_8119` contains 2020–2024 out-of-fold forecasts for horizons 1/3/5. All nine ML candidates failed the frozen G3 candidate gate. A profitable historical equity curve for h5 logistic cannot alone establish a superior probabilistic classifier or statistically reliable excess return. The complete pinned input QQQ CSV bytes are **not included in the master**; current experiments must not claim fresh economic replays or feature retraining.

## Preregistered experiment contract

The immutable predeclared parameters are in `configs/g3_1_protocol.yml`. Evaluate original forecasts unchanged and exactly four fixed, low-complexity alternatives: (1) sigmoid/Platt mapping trained exclusively on **mature prior out-of-fold forecasts** with logit(p) input and sklearn logistic C=1; (2) isotonic mapping trained exclusively on mature prior out-of-fold; (3) 50:50 shrinkage toward *past out-of-fold* observed prevalence; (4) equal-weight three-model average, with no optimization. The uncalibrated raw and original unconditional prior remain controls. For scoring only 2021–2024, 2020 is used as earliest calibration source. No cross-validation fitting to a test year's own observations. 2025+ data or labels are never loaded. Compare Brier/Log loss/AUC, mean probability, ECE and by-year drift. Correctly account for overlapping 3-/5-day labels and multiple comparisons in any future selection claim.

## Alternatives and trade-offs

- Fit calibration on pooled 2020–2024 and report success: **REJECT** (same-year outcome leakage).
- Fit isotonic on all past maturities: **EXPERIMENT** (nonparametric flexibility but may overfit short history/market regime).
- Fit regularized sigmoid on prior OOF: **EXPERIMENT** (low variance but monotonic and cannot fix reversed predictive ranking).
- Shrink forecasts to prior OOF prevalence: **EXPERIMENT** (variance suppression vs loses discrimination).
- Simple equal-weight ensemble: **EXPERIMENT** (model-risk diversification vs near-perfectly correlated models).
- Change features / retrain GBDT or backtest altered signals in this environment: **DEFER** (exact verified original raw bars absent; old equity ledgers cannot be reused for changed signals).
- Unlock the 2025–2026 holdout to show improvement: **PROHIBITED** (research integrity).

## Interpretation

A calibration gain on 2021–2024 is **development evidence**, not new independent validation, because research decisions have seen this development interval. No automatic Champion or F8 Continuous Learning promotion. Any future economic evaluation uses fixed costs, unchanged 0.60 threshold, same pinned originals, independent cash/dividend ledger, and a separately precommitted statistical gate. New model-selection experiments must count toward multiple-testing and must not overwrite the previously frozen G3 decision.

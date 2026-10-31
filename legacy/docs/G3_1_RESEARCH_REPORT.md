# G3.1 — Controlled development diagnosis (2026-10-18)

**Status:** Executed on immutable G3 out-of-fold forecast CSVs. **NO holdout access; NO model promotion; NO changed-signal economic backtest.**

**Input:** user Mac pinned original-source Python `run_20261017T212507_8119`; forecast CSV digests rechecked against original run report. Exact two market-source CSVs remain absent from release. Forecast years 2020–2024 only. Original 2020 calibration data is past OOF; scoring restricted to 2021–2024.

## Root cause: probability levels vs yearly outcomes

The original G3 forecasts often overpredicted up-event frequency, especially in 2022. This is descriptive distribution shift, not causal proof that any single regime variable caused the errors. The numerical gap illustrates why low Sharpe/poor Brier can coexist with a profitable path-dependent, threshold-based position schedule.

| Horizon | 2022 actual positive | 2022 Logistic mean p | Gap (percentage points) |
|---|---:|---:|---:|
| 1 sessions | 46.22% | 55.88% | +9.66 pp |
| 3 sessions | 44.22% | 61.30% | +17.07 pp |
| 5 sessions | 44.62% | 64.03% | +19.41 pp |

## Prequential recalibration results (identical 2021–2024 days)

Lower Brier is better. The original frozen 2020–2024 scorecard uses a different period and must not be compared row-for-row with this table.

| Horizon | Model | Unconditional | Raw | Platt prior-OOF | Isotonic prior-OOF | Shrink 50% | 3-model mean |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | logistic | 0.250647 | 0.251284 | 0.252298 | 0.259967 | 0.250981 | 0.252476 |
| 1 | xgboost | 0.250647 | 0.252828 | 0.251634 | 0.261408 | 0.251565 | 0.252476 |
| 1 | lightgbm | 0.250647 | 0.254380 | 0.252151 | 0.261096 | 0.252140 | 0.252476 |
| 3 | logistic | 0.249307 | 0.250795 | 0.251598 | 0.254488 | 0.250516 | 0.251604 |
| 3 | xgboost | 0.249307 | 0.252160 | 0.251966 | 0.255671 | 0.251001 | 0.251604 |
| 3 | lightgbm | 0.249307 | 0.253613 | 0.251722 | 0.253655 | 0.251475 | 0.251604 |
| 5 | logistic | 0.248685 | 0.252111 | 0.251338 | 0.254766 | 0.250771 | 0.252152 |
| 5 | xgboost | 0.248685 | 0.252613 | 0.251795 | 0.254083 | 0.250965 | 0.252152 |
| 5 | lightgbm | 0.248685 | 0.253389 | 0.251461 | 0.255052 | 0.251101 | 0.252152 |

**Result:** Every evaluated combination shown in the table has a Brier score at least as high as its same-day unconditional prevalence control; none established a better probabilistic forecast. The three ensemble entries per horizon are numerically identical because the ensemble is the same fixed input for each base model. We retain them separately only to keep the factorial experiment ledger auditable.

## Trade-off conclusions

- **Platt:** sometimes reduces raw-model Brier, but monotone calibration cannot repair lack of AUC or raw ranking and did not beat unconditional same-day baseline.
- **Isotonic:** worsened Brier materially on these folds, consistent with excessive flexibility and shifting prevalence; not independently proof of overfitting.
- **50% shrinkage:** often improves over the raw model by reducing overconfident deviations, but none beats the unconditional comparator.
- **Naive ensemble:** no ranking/accuracy improvement sufficient to win the Brier comparison.
- **Unconditional prior:** remains the better forecast-probability reference for this locked Development experiment. It is *not* necessarily a profitable strategy.

## Statistical and economic limits

Brier difference uncertainty was measured with a **paired 20-session moving-block bootstrap** (3,000 repeats, fixed seed). Reported 95% intervals are exploratory and **not** Bonferroni/FWER adjusted for 36 planned alternative comparisons, overlapping horizons or older experiments. Therefore **no adjusted significance or superior trading edge is claimed**, regardless of any unadjusted interval. 2021–2024 is repeatedly inspected Development, not fresh holdout.

The new calibrated forecasts **change the probability >=0.60 decisions**, so old G3 equity and trade CSVs cannot legitimately provide their P&L. Original raw opens and corporate-action records are unavailable in this master. Full feature ablation, corrected cash-dividend reconciliation, altered-signal backtests, CAGR/Sharpe for new strategies, and deployment gates are **DEFERRED**, not PASSED.

## Next constrained action

Use original pinned source CSV bytes already verified on the user Mac for a separately registered development-only feature-ablation and independent ledger replay. Deliver the pinned bytes to research runtime or run a deterministic offline job on the Mac, freeze candidate proposals before final holdout, and keep the 2025–2026 locked period untouched. Alternative is close G3 with a documented null trading-edge result rather than indefinitely mining Development for significance.

### Reproducibility

`PYTHONPATH=src python -m nasdaq_ai.g3_1_diagnostics`

`python scripts/build_g3_1_research_dataset.py`

Datasets: `knowledge/master/g3_1_experiments.yml` (45 comparisons, 180 year-level measurements); `reports/g3_1/prequential_calibration/g3_1_results.json`; `prequential_predictions_dev_2021_2024.csv`. Provenance is SHA-256 bound to the original user evidence.

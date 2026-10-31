# G3.2 — user macOS pinned QQQ feature ablation audit — 2026-10-18

## Evidence and scope

Original user-supplied evidence SHA-256: `e8c15ae8922d28a5c926ad7a06d01fff420fbdb914199f5a06a223b5abee6404`. The archive has **74 entries**: one frozen protocol, one summary JSON and 72 prediction CSVs. 72/72 SHA-256 digests match summary metadata; 72/72 Brier Scores and ROC-AUC values were independently recomputed from the uploaded CSVs. Each forecast sequence has development-only dates **2020–2024**, mature targets before 2025, correct annual folds and no gaps in per-horizon label/date population. Original full-model predictions are flagged by the source run as matching the earlier G3 run for all nine model/horizon combinations (these parity flags were not independently refit from source).

The source file hashes in the user Python summary match the two originally pinned GitHub blobs; **the original two market-source CSV byte files are not included in this ZIP**, and the original Mac run's financial PnL computations are **not independently reproducible from this ZIP alone**: per-variant trade ledgers, complete execution price series and equity curves are missing. This review independently certifies output-file integrity and forecast metrics, **not** the economic execution engine's calculations for these 72 variants.

## Results (research-only; initial simulated capital $10,000)

| Model / horizon / feature removal | Reported net PnL | Reported Sharpe | Recomputed Brier | Recomputed AUC | Lower adjusted daily excess |
|---|---:|---:|---:|---:|---:|
| xgboost h5 drop_return_3d | $23,307.38 | 1.228 | 0.249296 | 0.4758 | -0.000353 |
| logistic h3 drop_return_5d | $19,644.65 | 1.284 | 0.247063 | 0.5102 | -0.000757 |
| xgboost h5 drop_intraday_range | $18,405.78 | 1.063 | 0.248575 | 0.4840 | -0.000456 |
| logistic h5 full | $18,352.85 | 1.095 | 0.248279 | 0.4918 | -0.000613 |
| logistic h5 drop_ma5_gap | $15,321.26 | 0.986 | 0.248287 | 0.4912 | -0.000679 |

Five out of 72 variants report nominal net PnL above the original 2020–2024 Buy & Hold comparator (~$14,714), but **zero** have a positive lower bound of the 72-comparison adjusted daily excess-return bootstrap interval. Profits reflect execution assumptions and dividend estimates, not actual trading.

Two Logistic h1 ablations have barely smaller Brier than the original h1 unconditional benchmark Brier of 0.2495481201: removing `volatility_5d` yields 0.2494655144 and removing `intraday_range` yields 0.2495219981. Neither magnitude nor re-used DEV evidence constitutes validated predictive improvement; this is an exploratory reference, not a formal multiple-testing-adjusted Brier test. Original unconditional comparison uses the matching horizon but not a newly refitted baseline.

## Statistical issue needing correction before formal inference

The protocol uses 1,500 circular block bootstrap samples and Bonferroni familywise adjustment across 72 comparisons. The requested **two-sided** per-tail probability is 0.05/(2·72) = **0.0003472222**. With 1,500 resamples, this corresponds to only **0.521 expected draws per tail**. This is insufficient resolution for reliable extreme-quantile-based certification. In addition, variants were examined on development years that have been repeatedly inspected; multiple-comparison correction does not erase adaptive-selection or data-vintage risk. Therefore, we **do not** treat any unadjusted or adjusted confidence interval as proof of Trading Edge. The observed lower bounds are all nonpositive even with the existing estimation.

## Architecture trade-offs

- **Promote XGBoost h5 `drop_return_3d` immediately:** rejected. The reported +$23,307 and Sharpe 1.228 are exploratory; AUC ≈ 0.476, Brier ≈ 0.24930 worse than the h5 unconditional baseline ≈ 0.24512, and statistical lower bound negative.
- **Promote Logistic h3 `drop_return_5d` immediately:** rejected. The reported +$19,645 and Sharpe 1.284 are exploratory; Brier 0.24706 worse than h3 historical baseline 0.24649 and lower bound negative.
- **Eliminate features solely because PnL increases:** rejected. Leave-one-feature-out interactions are noncausal attribution; results are unstable to temporal regimes and selection.
- **Publish a positive result by increasing bootstrap iterations on the same DEV:** rejected. Resolution improves, but adaptive search on observed development outcomes is not undone.
- **Preserve immutable original evidence + extract all predictions + run independent metrics audit:** chosen. Use versioned source-of-truth Master without overwriting prior releases.
- **Economic cross-check next:** require execution ledgers and equity files or independently sourced exact raw market inputs, with new preregistered prospective data for causal performance confirmation. Keep 2025+ final holdout unscored until a formally selected candidate is frozen.

## Status and integrity

G3.2 is **EXECUTED / OUTPUT INTEGRITY PASS / HYPOTHESIS-GENERATION ONLY**, not a financial sign-off. G3 is still open. No champion; no production-trading approval; no continuous learning; original 2025+ holdout remains sealed according to reported folds and uploaded CSVs.

Original evidence: `evidence/g3_2/run_20261018T000120Z/original_uploaded_g3_2_evidence.zip`.

Reproducible audit: `project/scripts/audit_g3_2_upload.py` (run in a Python environment with numpy and scikit-learn), outputs `project/reports/g3_2/independent_file_audit.json` and `project/reports/g3_2/independent_ablation_scorecard.csv`.

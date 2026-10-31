# RFC-033 — G4 Real-QQQ Explorer, uncertainty and fail-closed promotion

**Status: EXPERIMENTAL REAL-PUBLIC-SOURCE ANALYSIS; NO VERIFIED ORIGINAL-BYTE PYTHON G3 PASS; NO CHAMPION.**

## Problem / desired outcome
Previous G3 had 166 local Python fixture tests but no actual market-model results because HTTPS DNS prevents the Python runtime retrieving the original two pinned GitHub CSVs. Pursue executable alternatives without changing the frozen 2020–2024 DEV protocol or peeking at the 2025+ sealed holdout. Never optimize thresholds or model choices to force a green result.

## Trade-off / alternatives register

| Trial | What was tried | Evidence and result | Decision |
|---|---|---|---|
| G4-T001 | Python `requests.get` for both original pinned public CSV URLs | DNS name resolution fails in this environment | Keep original Git blob verification; environment BLOCKED |
| G4-T002 | `web.open` and container download as URL bridge | Web source cache miss; container download did not materialize approved URL | Do not claim source bytes locally |
| G4-T003 | Read original public texts via authorized GitHub connector | Both sources readable: 6945 OHLCV rows, 6868 paired close rows; 2516 joined 2015–2024 observations | Read-only exploratory analysis authorized; original-byte Python gate remains CLOSED |
| G4-T004 | Independent in-memory JavaScript expanding-year evaluation of execution-aligned logistic vs unconditional and always-up, three horizons, with 7 causal features | Produced real-history research PREVIEW metrics, not sklearn parity; 2025+ untouched | Use as screen for rejecting overclaims, NOT as Python-certified model |
| G4-T005 | Evaluate DEV h5 logistic against QQQ Buy & Hold | 10k initial: logistic ~28,352.85 ending vs B&H ~24,714.02; Sharpe 1.0945 vs 0.8641; DD -28.535% vs -36.371% | Looks interesting economically; **not** sufficient to promote |
| G4-T006 | Probability quality checks against unconditional base | h5 logistic Brier .24828 vs unconditional .24512; ROC AUC .4918 | Reject quality gate; trading PnL not equivalent to well-calibrated predictive skill |
| G4-T007 | Circular block bootstrap, 20 trading days, 1500 resamples, 9 comparisons | Mean excess daily ~0.00007876; exploratory *less conservative* interval [-0.00044629, 0.00057102] contains zero | No statistically supported excess; fully corrected two-sided Bonferroni interval is wider, also fails |
| G4-T008 | Cost stress: entry+exit fees/slippage from 3bp to 10bp per side (not a strategy refit) | h5 logistic end ~$21,883.70; Sharpe .8482; profit ~$11,883.70; below B&H original-modelled $24,714.02 | Execution friction material; no robust superiority |
| G4-T009 | Remove estimated dividend credits, hold strategy predictions frozen | h5 logistic end ~$27,763.76 vs base ~$28,352.85 | Proxy-dividend sensitivity quantified, not fund cash evidence |
| G4-T010 | Compare adjusted-close vintages between two public sources | Difference ~-0.00104093 relative (source1 vs paired adjusted) across all 2516 joined days; 2015-01-02 -0.00104112 | Distinct adjusted-data vintages; need primary corporate-action confirmation |
| G4-T011 | Correct two-sided Bonferroni bootstrap tail in Python G3 | `alpha/(2*m)` instead of `alpha/m`, regression test passes | **Code change accepted**; intervals conservative and explicit |

## Exploratory model scorecard (NOT G3 certified)

2020–2024, nominal USD 10k initial account, estimated ex-date dividends, fixed threshold p>=0.60, entry at next raw proxy OPEN, exit h sessions later, 1bp fee + 2bp slippage **per side**, no leverage, one position at a time. All data had 2015–2024 only in the evaluation. Independent in-memory JS logistic uses 420-step batch gradient + standardized feature scaling and *approximate* C=.1 penalty; **not exact scikit-learn LogisticRegression**, so do not substitute for Python.

| Method | End capital USD | Profit USD | Sharpe rf=0 | MaxDD | Round trips | Brier | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Buy & Hold (common start) | 24714.02 | +14714.02 | .864 | -36.371% | n/a | n/a | n/a |
| h1 logistic | 10174.72 | +174.72 | .083 | -14.558% | 59 | .24964 | .5211 |
| h3 logistic | 18316.28 | +8316.28 | .766 | -34.301% | 228 | .24752 | .5052 |
| h5 logistic | 28352.85 | +18352.85 | 1.095 | -28.535% | 185 | .24828 | .4918 |
| h5 always-up | 25655.89 | +15655.89 | .948 | -35.797% | 209 | .42013 | .5000 |
| h5 unconditional prior | 14087.48 | +4087.48 | .443 | -35.797% | 126 | .24512 | .4591 |

**Caveats:** Probabilities/metrics not cross-checked in pinned Python, no source-blob SHA on container files, dividend events inferred, exposure constraints matter, zero risk-free assumed, finite-period development outcomes cannot support future or live-profit claims. h5 unconditional classifier Brier is better (lower) than logistic; even the baseline has AUC <0.5 because its year-specific prior predicts relatively high values in years with relatively low observed positive rates.

### Annual h5 logistic versus Buy & Hold (exploratory)
2020: +52.93% versus +47.27%; 2021: +35.76% versus +28.16%; 2022: -20.73% versus -33.25%; 2023: +37.81% versus +55.88%; 2024: +25.01% versus +25.85%. These per-year linked estimates are not an independent confirmation of the original data bytes.

## Key scientific conclusion
A higher final backtest profit does **not** establish a positive trading edge. G4 h5 provisional logistic shows higher terminal wealth and uncorrected Sharpe but both **worse Brier than the unconditional model** and **bootstrap confidence interval containing zero**. Do not promote as Champion, do not peek at sealed holdout and do not launch automated Continuous Learning. The mathematical/experimental risk of false discovery outweighs the small development-sample apparent gain.

## Corrected bootstrap implementation
Two-sided simultaneous Bonferroni confidence intervals use lower tail `alpha/(2*comparisons)` and upper `1-alpha/(2*comparisons)`. Earlier G3 used `alpha/comparisons` for both tails (too narrow for nominal two-sided familywise 95%). Added `tail_probability`, `confidence_coverage_familywise` and a unit regression test. The G4 exploratory *old narrower* interval already includes zero; correcting it cannot make the lower bound positive.

## Release gate and further tasks
1. Obtain exact immutable original Git blob bytes for **both** source URLs inside Python via an approved HTTPS CI repository or authorized offline original-file upload (no SHA bypass).
2. Execute canonical `real_e2e.py` + `g3_metrics.evaluate` end-to-end in a clean Python environment; verify model parity, all output artifact digests, independent ledger, corporate actions, and report thresholds. Repeat independently in CI.
3. Before one-time holdout, freeze candidate/model, evaluation method, multiplicity correction, realistic cost stress and stopping rule. Until then use 2020–2024 DEV only, mark the 2025+ holdout **SEALED**.
4. If a candidate truly passes, run one-time 2025+ blind evaluation and prospective paper trading; only then consider F8 Registry/Champion/Challenger. Trading success remains uncertain.

**Reproducibility limit:** Source texts were examined/processed in GitHub connector's isolated JavaScript environment; there is not a transport of exact source bytes or the full JS executable script in the Python repository. Thus numeric previews are useful for prioritization but fail the strict reproducible research release gate. Full original data still required.

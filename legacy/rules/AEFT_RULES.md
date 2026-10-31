# NASDAQ AI Master / AEF-T v0.1 — User objective and research rules

Status: user-approved objective; all mathematical components **research hypotheses, not validated market predictors**. 2026-10-25.

1. Primary objective: implement and empirically test user's custom AEF-T forecasting formula. Data to research formula first, not to replace formula with off-the-shelf classifiers.
2. Exactly horizons **1, 3, 5 trading sessions**. Four classifiers **Logistic Regression, XGBoost, LightGBM, Random Forest** remain in parallel to compare, contribute to, or combine in a decision engine; no winner-take-all model requirement.
3. Historical empirical benchmarks from 2026-10-24 were conducted in a **separate** research branch/snapshot; they do NOT establish full AEF-T predictive efficacy. Neither reinterpret synthetic ablations nor promote a kernel on their basis.
4. Only use information available **at or before** each prediction cutoff (point-in-time). Filing date or fiscal period end is not an intraday availability timestamp. XBRL vintages must be retained, earliest eligible disclosure only.
5. Source FIRE data for labeled relation-extraction research, not supervised QQQ price direction. SEC filing indexes are **unscored inventory**, NOT 586 verified contracts/news events. Price targets require independently obtained verified QQQ calendar and total-return/adjustment policy.
6. Features without real observed underlying facts are **missing/blocked**, never a fabricated zero, guessed sentiment, or “known” relationship. Deduplicate by source ID before event aggregation.
7. AEF-T news proposal: q_j=C_j N_j R_j S_j; five-session **retrospective** event measure, candidate normalized immediate/delayed kernel, optional nonnegative reliability-based gates, signed downstream interactions. Evaluate one new family at a time and report results for all three horizons.
8. Chronological OOS with purging/embargo by horizon, maturity-gated labels, untouched holdout, data costs and trading costs. Software tests != efficacy. Maintain exact reproducibility, hashes, ADRs, RFCs and immutable research provenance.
9. Update ONE canonical consolidated Master release; no disjoint patch ZIPs. Preserve v1.7 historical evidence and policies. Do not auto-trade, auto-promote or auto-retrain.
10. This delivery adds the **strict causal formula primitives** and a local SEC audit command; it does not ingest actual user's Mac-only SEC JSONL or claim an end-to-end real-data training result. Those are next gated steps.

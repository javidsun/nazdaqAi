# ADR-048 — Independent RIFT-135 as a shadow fifth signal; four NASDAQ classifiers remain mandatory

- **Date:** 2026-10-29
- **Status:** Proposed for architecture / research shadow, NOT automatic production acceptance
- **Context:** NASDAQ AI Master v1.8 and RIFT-135 Master v0.44 are separately versioned projects. User requires all four base classifiers preserved and a new proprietary student–teacher / Financial SLM model joined to the NASDAQ multi-agent platform.

## Decision
Keep Logistic Regression, XGBoost, LightGBM and Random Forest **simultaneously** across 1,3,5 trading-day horizons. Connect RIFT via a versioned `ForecastSource` adapter as an independent fifth candidate, **zero ensemble weight until external forward qualification**. Maintain LLM teacher and SLM student as separate text-intelligence training components. Keep two source Masters distinct, preserving independent change histories, with integration governed by one architecture manifest under NASDAQ AI Master. Add per-model/per-horizon calibration, temporal leakage gates, immutable pre-outcome forecasts, and explicit paper-only RL admission. No single mandatory Champion, no implied profitable strategy, no backfilling a previously viewed holdout as fresh.

## Rationale and tradeoffs
- Retaining the four-model registry prevents regression in research policy and permits matched-cohort ablations; correlated classifiers are not necessarily independent evidence.
- A proprietary RIFT/SLM pipeline could add original event information but increases cost, maintenance and leakage risk. It must justify itself through incremental out-of-sample value.
- Teacher-generated labels improve throughput but introduce hallucination, hidden future knowledge and prompt/version drift. Use source-span evidence, gold review and disjoint test sets.
- RL does not replace probability calibration and may be useless without observed counterfactual action coverage, behavior propensities and real quotes.
- Do not physically copy the 448MB RIFT Master inside the 251MB NASDAQ Master; link each immutable release and datasets via manifests. Dataset licenses are not presumed portable.

## Consequences
- Research-only adapter and contracts can be implemented before broker integration.
- Paper decision engine fails closed when timestamps, source authenticity, calibration or quotes are missing.
- RIFT Stage35 already exposed 2025+ outcomes; global independent testing must start prospectively with a committed cohort.
- Independent production approval remains **NO-GO**.

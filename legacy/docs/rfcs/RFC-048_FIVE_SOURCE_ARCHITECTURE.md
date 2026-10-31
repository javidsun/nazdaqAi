# RFC-048 — NASDAQ AI five-source modular architecture, Financial SLM, Student–Teacher and forward validation

**Date:** 2026-10-29. **Status:** Proposed, design + deterministic input-contract tests only.

## Goals
1. Never drop or exclusively select one of the four original classifiers; preserve all 12 model/horizon cells.
2. Treat RIFT-135 as an independently versioned research model and Financial SLM as a grounded event extractor. Enable RIFT forecast admission only after independent prospective incremental proof.
3. Separate raw data availability, event availability, label maturity and actual execution. Strengthen bitemporal provenance.
4. Calibrate each model per horizon using training-disjoint chronological predictions; evaluate market risk separately from directional skill.
5. Let optional RL learn constrained action policies only when proven trajectories, propensities, NBBO and paper costs exist.

## Interfaces
- `DocumentIngest`: `{doc_id, issuer_cik, original_url, content_sha256, published_at, received_at, available_at, content_license}`.
- `TypedEvent`: `{event_id, document_id, citation_span, entity_id, relation, economic_quantity, valid_from, available_at, source_confidence, review_status, llm_version, slm_version}`. Missing economics must be null.
- `ForecastV1`: `{forecast_id, model_id, model_version_sha256, symbol, horizon_sessions, origin_session, decision_at, feature_cutoff_at, max_source_available_at, p_up_raw, calibrator_id, p_up_calibrated, source_receipt_sha256, experiment_id}`.
- `OutcomeV1`: original forecast ID, timestamped trade and quote receipt, label maturity time, total-return accounting, fees/spread/slippage, portfolio state, immutable hash.
- `RLTrajectory`: `{state_id, observation_available_at, behavior_policy_id, action, behavior_action_probability, constraints, reward_after_cost, next_state, terminated, source_sha256}`.

## Streaming runtime
Pre-close/09:35 ET decision windows are explicit and must use **fully observed** past bars; no lookahead from the current minute. Push validated feature snapshots to all four base classifiers and RIFT shadow; retain individual raw and calibrated signals, provenance, and disagreement. Ensemble accepts baseline four only until RIFT qualification. A policy/risk agent may abstain or veto but cannot alter the underlying predictions. Paper action proposals are recorded before real outcome maturity.

## Offline workflows
- LLM teacher creates structured, cited factual annotations; human-gold split and error review; SLM distillation and frozen inference snapshot.
- Market models learn on genuinely available information, purged/embargoed splits per overlapping 1/3/5-day target; calibration uses disjoint OOF/forward cohort.
- RIFT residual/graph features require typed legal-economic relation evidence and causal as-of timestamps; otherwise graph features quarantined.
- A controlled candidate registry stores immutable version, training sources, hyperparams, evaluation, code checksum, calibration, approval and rollback.

## Data and scientific risks
15,899,465 1-minute SIP bars are currently archived, across 105 monthly files and 11 symbols. This **does not** include 15.9M independent daily labels; it does not prove NBBO spreads, fill feasibility, a robust news impact corpus or trained RL. The historical 2025+ shared-market holdout has been consumed in RIFT and therefore cannot be claimed truly blind by integrated models. Current SEC/FIRE original 8-company raw coverage remains incomplete in this Master. Pre-publication consensus snapshots and weightable supply-chain relations are blocked.

## Measurements and acceptance
- Market data: source/checksum coverage, observed vs expected session-minute, exchange calendar, anomalies, exact provenance, dividend adjustment.
- Text: event/relation F1, evidence-span precision, abstention/OOD, time validity, teacher-vs-human disagreement.
- Probabilities: Brier, log loss, ECE, reliability, AUC, drift by annual regime, confidence intervals, matched baselines and multiple comparisons.
- Decision: executable net return after all costs, turnover, drawdown, max exposure, confidence intervals; robust no-trade and simple policies.
- RIFT admission: reproducible ablation and prospectively significant incremental utility under matched cohort and cost assumptions, plus operational safety review.
- RL admission: only with valid trajectories and logging propensities/action coverage; otherwise `BLOCKED`.
- Live trading: independent security, compliance, execution and research approval; **currently disabled**.

## Non-goals for this design-only release
No new market-source download, model train, genuine forward cohort, broker connector, actual RL, profit claim, RIFT Master mutation, or promotion. 16 synthetic deterministic contract tests check structure, **not financial validity**.

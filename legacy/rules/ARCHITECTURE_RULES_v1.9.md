# NASDAQ AI v1.9 architecture invariants (proposed)

- **4 retained parallel model families** = Logistic Regression + XGBoost + LightGBM + Random Forest; **exact horizons 1/3/5** per family. No mandatory sole Champion.
- **RIFT-135 is an independent fifth candidate** in SHADOW with weight zero until independent PIT/cost-aware forward qualification. LLM and SLM are support components, not automatic trading signals.
- Teacher predictions/LLM annotations are not historical ground truth; citations, available_at, prompt/version, human-gold set, review required.
- All individual model probabilities must be calibrated per model/horizon, with training-disjoint chronological calibration inputs.
- All features are timestamp checked. 09:35 labeled bar is not an executable 09:35 full bar.
- No cross-project 2025+ sealed holdout claims: RIFT consumed it in Stage35; fresh prospective holdout required.
- Immutable raw receipts; meaningful missingness and domain shifts must be reported.
- RL is independent experimental policy and disabled without executable quotes, behavior propensities and source-backed trajectories.
- No self-modifying deployed weights or promotion without reproducible frozen-version and independently evaluated gate.
- No net alpha or live-money claim before genuine cost-aware prospective paper/market proof.
- NASDAQ AI and RIFT keep **separate canonical Masters**, with this design linking RIFT v0.44, not embedding/altering it.

# ADR-049 — SUN v0.1 trained shadow integration without replacing four predictors
Date 2026-10-29. Accepted for user-authorized research only. Release 1.9.1.

The canonical requested architecture lineage is /NASDAQ_AI_Master/v1.9.0 dated October 29. A separately stored v2.3.0 dated October 18 exists in /NAZDAQ AI; it is NOT silently merged or overwritten. Its SHA256 is 38155db6d4b8ea32de6523e18a021c5f466dd5d973548174b9eebbe00ea2780a. Its README still says v2.1.0. This is a lineage/version conflict, not proof that semantic 2.3 supersedes the newer requested architecture. All files in both histories remain untouched; later reconciliation requires explicit member-level review. This release is additive to the user-named 1.9.0 architecture lineage.

SUN, the user-approved new name for the proprietary fifth model, is trained and stored in separate RIFT v0.46. Main Master contains a checksum-pinned adapter and cross-release references, not a copied RIFT dataset or merged archive. All 2,415 existing main members are retained exactly. Internal historical root NASDAQ_AI_MASTER_v1.8.0 is deliberately retained; current entrypoint is README_STAGE40_v1.9.1.md.

The adapter requires LogisticRegression, XGBoost, LightGBM and RandomForest for exactly 1/3/5, with 0.25 weights. SUN must remain SHADOW_ONLY, weight zero, execution_eligible false. Negative or nonfinite inputs and attempted SUN promotion are rejected. End-to-end test loads actual NPZ weights and matches retrospective same-target baseline outputs. This is NOT a fresh forward forecast or connected live broker.

New market experiment uses QQQ gross price return from 09:35-minute-open proxy to h-th session close. It must not be mixed with historical net-total-return forecasts without target alignment. The four-family comparative runs in RIFT are retrained small fixed comparators on the matched dataset, not assertions about every historical NASDAQ checkpoint.

Direction fails to beat fixed 0.5 Brier in all horizons; no promotion. Separate risk MAE improvement is exploratory only. SLM/teacher/graph remain interfaces. RL remains blocked. Raw vs calibrated probabilities are both audited; calibration is not a mandatory beneficial transform.

# ADR-047 — Four-model Registry and Reward Journal integration

Date: 2026-10-18
Status: Accepted for research shadow code; not approved for trade execution

Decision: introduce `ensemble_forward.py`, 12 frozen model snapshots, a dedicated 4-model reward policy, and write-only prospective forecasts into `reward_router` (same horizon, common mature settlement dates). All model families begin with equal model weights and safety caps. Existing NO-GO ruling for 2020–2024 models remains valid; no real-money broker connector or automatic model promotion.

Consequences: reproducible local training and new forecasts become possible, but data acquisition, trustworthy timestamping, forward settlements, paper portfolio accounting and statistical prospective acceptance remain required. Local joblib snapshots must never be loaded from untrusted locations.

Reference: RFC-047.

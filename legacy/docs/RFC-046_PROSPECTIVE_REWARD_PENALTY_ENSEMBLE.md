# RFC-046 — Prospective model rewards, penalties and priority-weighted research routing

**Status:** ACCEPTED FOR SHADOW RESEARCH ENGINEERING ONLY — no market-edge or trading approval. **Date:** 2026-10-18.

## User requirement / problem

Reward models for good predictions and economic decisions, penalize bad ones and give larger weight to demonstrably better performers. Use the existing three implemented model families (Logistic, XGBoost, LightGBM) without inventing an already trained fourth. Random Forest is planned, not implemented. Repeated 2020–2024 data use produced a G3 NO-GO; do not retrofit weights to pick a retrospectively winning Champion.

## Selected design

1. On a **new, post-freeze** trading session, every active member of a common-horizon cohort registers a probability of a net-positive QQQ long, `LONG`/`CASH` intent, and its **frozen model snapshot SHA-256** in a common immutable event. Require all active members to avoid missing-signal selection bias. Registration must be within five minutes of its declared local generation time and on the day after an origin session; local host time is not a trusted outside timestamp.
2. Outcome records are separate. A cohort can be rewarded **only after its entry/exit trading sessions** and settlement has matured, with entry/exit opening prices, per-share dividends and execution-cost proxy; original forecast hash and market-file reference hash are mandatory. The model predictions are never rewritten. The input session list is only user-declared; XNYS/calendar and vendor validity **are not independently attested by this module**.
3. One common cohort, one price/fee basis, **one forecast horizon**. Different 1/3/5-session horizons are **not pooled**, because their returns, overlapping outcomes and exposure patterns differ. No 2025–2026 retrospective outcomes are used.
4. For each matured session, define a bounded score:

   `score = 0.50*tanh((realized_strategy_net_return - market_total_return)/0.02) + 0.30*(0.25 - (p_up - realized_net_positive_label)^2) + 0.20*tanh(realized_strategy_net_return/0.02)`.

   A `CASH` decision has zero strategy return; a `LONG` decision pays both modeled entry and exit costs and includes the declared per-share dividends. Probability skill is relative to **fixed 0.50**, avoiding a model-provided, manipulable baseline. Positive values are *rewards*, negative values are *penalties*. Positive trading results **do not imply forecasting skill**.
5. Average scores across the most recent 120 **common, matured** sessions with exponential decay 0.98. Before 30 observations, weights are equal. After 30, use softmax temperature 0.12 and proportional capped-simplex projection to constrain each model weight to `[0.10, 0.55]` for the initial three-member cohort. A more rewarded member gets weakly higher priority; all weights sum to one. Thresholds are hypotheses, not optimized market parameters.
6. A separate `route` command combines next-shadow-signal LONG votes, requiring at least two LONG models and weighted LONG share ≥0.70. Output is `RESEARCH_CONSENSUS_LONG` or `RESEARCH_STAY_CASH`, **NEVER a broker order**. It uses weights as of the forecast's generation timestamp, to prevent reading later outcomes.

## Options and trade-offs

| Option | Advantages | Limitations | Decision |
|---|---|---|---|
| Winner-takes-all recent P&L | Easy to explain | High variance, reacts to luck, model flip-flop and overfitting | REJECT |
| Fixed equal voting | Robust cold start | Never learns which actually performed better | ACCEPT UNTIL 30 MATURED COMMON SESSIONS |
| Exp-decay bounded reward-weighted voting | Learns from new common outcomes without abandoning diversification | Tunable timescale and composite reward can still overfit; needs calibration and broker-independent data | ACCEPT SHADOW ONLY |
| RL / bandit exploration with live money | Can theoretically optimize realized reward | No validated reward environment; exploratory financial risk, poor auditability | REJECT FOR NOW |
| Compare rewards across mixed holding horizons | One global leaderboard | Incomparable return duration, overlap, turnover and risk | REJECT UNTIL NORMALIZED PROTOCOL |
| Automatic Champion promotion | Faster reaction | Previous G3 null result; uncontrolled feedback loop | REJECT |

## Known limitations and safety gates

- This release implements an **adaptive score/weight router**, not parameter-level model retraining, Random Forest, broker execution or completed Continuous Learning. It accepts only explicitly generated forecasts and later outcomes; **no real forward cohort has yet been observed**, and synthetic tests are not finance evidence.
- The forecast creation/observation timestamps and market hashes are local self-attestations, not an externally signed immutable market feed. No trusted WORM retention, verified exchange calendar or broker fill verification. They must be improved before using research weights in production.
- `LONG/CASH` score uses a 50% reference probability instead of a prior calibrated against class imbalance; the candidate's calibration must be separately reported with Brier, log loss and reliability metrics. Utility weights and probability accuracy are not interchangeable.
- Common 30-session threshold, decay 0.98, weights [0.10,0.55] and consensus 0.70 are **fixed engineering defaults** and must never be tuned using the previously exhausted DEV period.
- G3 development decision NO-GO and final 2025–2026 holdout lock remain unchanged. No automatic trading, model promotion, or claimed statistical edge.

## Files and validation

`src/nasdaq_ai/reward_router.py`, `configs/reward_protocol_v1.yml`, `tests/test_reward_router.py`, `knowledge/master/g3_5_reward_policy.yml`, `reports/g3_5/reward_engineering_qa.json`. See ADR-046. A future run should originate from new sourced bars, register all cohort predictions *before* the outcome and then settle only genuinely matured outcomes. Do not backfill an old trading period.

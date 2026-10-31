# NASDAQ AI — MASTER_HANDOFF.md

**Owner:** NASDAQ AI research project. **Last updated:** 2026-10-17. **Status:** MASTER PLAN, not delivered production software.

> این سند یک handoff عملی برای توسعه‌دهنده یا AI Agent بعدی است: زمینه تصمیم‌ها، نقشه پیاده‌سازی، قراردادها، تست‌ها، معیارهای خروج و موارد ممنوع. هیچ ادعایی درباره دانلود داده واقعی، مدل آموزش‌دیده، یا سود واقعی با استناد به وجود این سند مطرح نکنید.

## A. One-page executive brief

- **Objective:** Discover whether public/licensed QQQ data support a repeatable, net-profitable, risk-controlled trading strategy on horizons 1, 3, 5 **trading sessions**.
- **First task:** Verify existing Data Foundation end-to-end; previous conversation *reported* five passing offline tests, but real online data and generated parquet were not independently validated here.
- **Approach:** Build the least complex auditable quantitative baseline; pre-register evaluation; then test boosters, supplementary data, drift guards, regime routing, and research agents as explicit challengers.
- **Not a promise:** No guaranteed 80% profitability, no monotonic daily improvement, no guarantee drift is forecast before the fact.
- **Data:** research source yfinance candidate, daily QQQ (plus delayed VIX optional), immutable snapshot storage, exchange sessions, adjusted/unadjusted handling.
- **Analysis gate:** Purged/embargo-aware walk-forward and truly untouched final evaluation.
- **Economic gate:** Net-of-cost P&L, max drawdown, turnover, risk-adjusted comparison to buy-and-hold QQQ and cash; paper trade before live.
- **Regime gate:** Evaluate early-warning risk mitigation with no-trade; risk of false alarms measured.
- **Agent scope:** Research only. Deterministic risk/execution control.

## B. Nonnegotiable operating truths

1. Forecast probability is not probability of earning money.
2. Classification accuracy, trading win rate, expected return and confidence are distinct.
3. Every feature must have known `available_at` and publication vintage when relevant.
4. Signal generated after the close cannot execute at that close.
5. Never use future regime labels to select historical models.
6. For overlapping h-day labels, train/test purging must use label end times.
7. Repeated backtest experimentation silently consumes the validity of a holdout.
8. Daily retraining is only a candidate; new data may degrade performance.
9. Increased code complexity earns adoption only from measurable incremental advantage.
10. No live brokerage access in MVP; no model or agent can override Risk Engine.

## C. Project state: established vs not established

| Topic | State | Next action |
|---|---|---|
| Data Foundation sample project | Previously described/reported; offline tests reportedly passed | Retrieve actual archive, inspect code and run tests |
| Real QQQ download, parquet snapshots | NOT VERIFIED | Run real ingest against a provider |
| Full-scale feature pipeline | NOT IMPLEMENTED/VERIFIED | F1 |
| Baseline model trained | NOT VERIFIED | F2 |
| Walk-forward out-of-sample performance | NOT VERIFIED | F3 |
| Net trading profit | NOT DEMONSTRATED | F4–F6 |
| Regime early warnings | NOT DEMONSTRATED | F7 |
| Continuous-learning promotion | DESIGN ONLY | F8 |
| Agent research automation | DEFERRED | F9 |
| Live trading and real income | OUT OF SCOPE | Further independent review |

## D. Scope and metrics

### Forecasting task

At close of completed session t, produce forecasts for h in {1,3,5} sessions: `probability_up = P(adj_close[t+h] > adj_close[t] | info available t)`; additionally log binary truth when t+h matures. Distinguish research adjusted close from executable trading prices.

### Portfolio task

Start with long-only/cash, no leverage. Signal after close t; next eligible session price is entry; use a deterministic exit policy and account for costs, cash drag and turnover. Compare to buy-and-hold QQQ over the **same dates**, including dividends or total-return adjustment consistently.

### Success dimensions

- Prediction: log loss, Brier, calibration, AUC; accuracy only supplemental.
- Finance: cumulative net equity curve, annualized net return, max drawdown, Sharpe under explicitly recorded risk-free convention, turnover, gain/loss ratio, profit factor where meaningful.
- Reliability: run success rate, data completeness, feature parity, alert latency, drift false-positive/false-negative rates.
- Science: untampered holdout, confidence intervals / block bootstrap, ablations, multiple-comparison cautions.

## E. Reference architecture

```mermaid
flowchart TD
  A[Public/licensed market sources] --> B[Immutable raw snapshots]
  B --> C[Quality + availability policy]
  C --> D[Normalized point-in-time features]
  D --> E[Label-matured training sets 1/3/5]
  E --> F[Baseline + boosting challengers]
  F --> G[Purged walk-forward + holdout]
  G --> H[Model registry and promotion gate]
  H --> I[Forecast service or batch job]
  D --> R[Regime + drift monitoring]
  R --> J[Policy selector / abstain]
  I --> J
  J --> K[Deterministic risk veto]
  K --> L[Backtest / paper execution]
  L --> M[Journal + economic attribution]
  M --> N[Champion-challenger feedback]
  N -.candidate learning.-> F
  M -.research evidence.-> O[Bounded research agents]
  O -.reviewed suggestions.-> D
```

## F. Suggested code organization (target tree, not current filesystem)

```text
nasdaq-ai/
├── pyproject.toml
├── README.md
├── configs/
│   ├── providers.yaml
│   ├── sessions.yaml
│   ├── features.yaml
│   ├── targets.yaml
│   ├── training.yaml
│   ├── validation.yaml
│   ├── strategy.yaml
│   ├── risk.yaml
│   └── promotion.yaml
├── src/nasdaq_ai/
│   ├── cli.py
│   ├── core/clock.py
│   ├── core/calendar.py
│   ├── core/contracts.py
│   ├── core/hashing.py
│   ├── data/ingest.py
│   ├── data/normalize.py
│   ├── data/quality.py
│   ├── data/snapshots.py
│   ├── data/availability.py
│   ├── features/technical.py
│   ├── features/point_in_time.py
│   ├── features/versioning.py
│   ├── labels/horizons.py
│   ├── datasets/builder.py
│   ├── models/baselines.py
│   ├── models/boosting.py
│   ├── models/calibration.py
│   ├── training/runner.py
│   ├── validation/splits.py
│   ├── validation/metrics.py
│   ├── validation/protocol.py
│   ├── registry/manifests.py
│   ├── inference/forecaster.py
│   ├── regimes/measurements.py
│   ├── regimes/drift.py
│   ├── regimes/router.py
│   ├── strategy/policy.py
│   ├── strategy/execution_schedule.py
│   ├── risk/limits.py
│   ├── risk/kill_switch.py
│   ├── backtest/ledger.py
│   ├── backtest/fills.py
│   ├── backtest/engine.py
│   ├── monitoring/performance.py
│   ├── monitoring/alerts.py
│   ├── learning/candidates.py
│   ├── learning/promotion.py
│   └── agents/research.py       # future only
├── tests/unit/
├── tests/integration/
├── tests/invariants/
├── data/snapshots/
├── artifacts/models/
├── reports/
└── docs/
    ├── ADR_REGISTER.md
    ├── MASTER_HANDOFF.md
    └── runbooks/
```

## G. Typed interface and contract samples (illustrative, not tested code)

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Horizon = Literal[1, 3, 5]

@dataclass(frozen=True)
class Forecast:
    symbol: str
    horizon_sessions: Horizon
    asof_session: str
    generated_at: datetime
    signal_available_at: datetime
    model_version: str
    data_snapshot_id: str
    feature_schema_hash: str
    probability_up: float
    calibration_version: str

@dataclass(frozen=True)
class TradeProposal:
    policy_id: str
    forecast_id: str
    proposed_side: Literal["BUY", "SELL", "HOLD"]
    quantity: float
    earliest_execution_at: datetime

@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    reason_code: str
    checked_at: datetime
```

### Contract invariants

- `0 <= probability_up <= 1` and finite; horizon exactly 1/3/5.
- Data event `available_at <= prediction_cutoff` for each source feature.
- `forecast.generated_at >= signal_available_at` when appropriate; never travel backward in time.
- Signal and execution policy version frozen in backtest.
- Failed data validation => **no forecast**; not silent forward fill of missing present data.
- Two identical order keys => at most one broker intent (idempotency).
- All trade proposals require risk approval; no direct agent output to broker.

## H. Recommended manifest schemas

```json
{
  "snapshot_id": "qqq-YYYYMMDD-<content-hash>",
  "provider": "research_provider",
  "symbol": "QQQ",
  "schema_version": "1.0",
  "adjustment_policy": "specified-in-provider-contract",
  "calendar": "XNYS",
  "downloaded_at_utc": "ISO-8601",
  "data_last_session": "YYYY-MM-DD",
  "earliest_known_at_utc": "ISO-8601 or null",
  "raw_sha256": "hex",
  "clean_sha256": "hex",
  "record_count": 0,
  "quality_status": "PENDING/FAILED/PASSED",
  "notes": "Record Yahoo/other provider revisions"
}
```

```json
{
  "model_id": "qqq-h3-xgb-<run-id>",
  "training_snapshot_ids": [],
  "feature_schema_hash": "hex",
  "label_spec_id": "h3-close-to-close",
  "training_cutoff_utc": "ISO-8601",
  "split_manifest_id": "id",
  "git_commit": "commit",
  "seed": 42,
  "hyperparameters": {},
  "calibration_run_id": "id",
  "offline_metrics": {},
  "paper_metrics": null,
  "status": "CHALLENGER"
}
```

## I. Phased delivery road map

Each phase has inputs, implementation tasks, tests, evidence output, exit gate, and **stop condition**. Do not claim a phase complete from code presence alone.

### F0 — Repository and process baseline

**Purpose:** Recover any existing zip, run tests, lock dependencies, document actual source.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Reproducible dev install and test report.

**Stop / rollback condition:** No install or provenance → stop and repair.

**Handoff artifacts:** `reports/f0/result.md`, `reports/f0/metrics.json`, `reports/f0/config.yaml`, named tests and logs.

### F1 — Data Foundation e2e

**Purpose:** Fetch real QQQ sessions; calendar/timezones; raw-clean manifest; adjustments; quality report.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Verified snapshot and auditable failed-provider recovery.

**Stop / rollback condition:** Missing/unlicensed/stale or inaccurate data → stop.

**Handoff artifacts:** `reports/f1/result.md`, `reports/f1/metrics.json`, `reports/f1/config.yaml`, named tests and logs.

### F2 — Feature and target integrity

**Purpose:** Rolling feature functions; label maturity 1/3/5; time-aware joins and availability checks.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Toy examples and future-leakage property tests.

**Stop / rollback condition:** A single future-derived feature → stop.

**Handoff artifacts:** `reports/f2/result.md`, `reports/f2/metrics.json`, `reports/f2/config.yaml`, named tests and logs.

### F3 — Baselines and forecasting

**Purpose:** Always-up/down, empirical unconditional probability, logistic, calibrated probabilities.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Separate h1/h3/h5 metrics and reliability diagram.

**Stop / rollback condition:** Cannot beat trivially naive benchmark responsibly → reconsider scope.

**Handoff artifacts:** `reports/f3/result.md`, `reports/f3/metrics.json`, `reports/f3/config.yaml`, named tests and logs.

### F4 — Boosting challengers

**Purpose:** XGBoost/LightGBM tuned inside training folds only, controlled feature selection.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Reproducible walk-forward challenger vs champion report.

**Stop / rollback condition:** No robust incremental lift → do not add complexity.

**Handoff artifacts:** `reports/f4/result.md`, `reports/f4/metrics.json`, `reports/f4/config.yaml`, named tests and logs.

### F5 — Economic strategy backtest

**Purpose:** Specify next-eligible-entry execution, fees/slippage, long/cash sizing, holding, benchmark, drawdown.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Daily trades journal, cash/shares ledger, net result.

**Stop / rollback condition:** Economically uninteresting or unstable → no trade.

**Handoff artifacts:** `reports/f5/result.md`, `reports/f5/metrics.json`, `reports/f5/config.yaml`, named tests and logs.

### F6 — Prospective paper validation

**Purpose:** Freeze champions and policies; paper execution, reconcile quotes/fills, log real signals.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Time-stamped prospective evaluation at decision date.

**Stop / rollback condition:** Realized costs / gaps outside tolerance → halt.

**Handoff artifacts:** `reports/f6/result.md`, `reports/f6/metrics.json`, `reports/f6/config.yaml`, named tests and logs.

### F7 — Regime and drift research

**Purpose:** Historical event study and causality-aware signal availability; volatility regimes and ADWIN/HMM/BOCPD ablations.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Regime/no-regime OOS comparison and false alarm study.

**Stop / rollback condition:** No demonstrable net benefit → remain with static model.

**Handoff artifacts:** `reports/f7/result.md`, `reports/f7/metrics.json`, `reports/f7/config.yaml`, named tests and logs.

### F8 — Continuous learning gates

**Purpose:** Ingest matured labels, train challengers, shadow test, validate, promote/rollback audited.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Champion–challenger release records, no-data and rollback tests.

**Stop / rollback condition:** Frequent false promotions or holdout pollution → stop.

**Handoff artifacts:** `reports/f8/result.md`, `reports/f8/metrics.json`, `reports/f8/config.yaml`, named tests and logs.

### F9 — Controlled research agents

**Purpose:** Sandbox local/Claude-compatible research suggestions; human review; no broker credentials.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Experiment-reproducibility and agent uplift report.

**Stop / rollback condition:** Unsupported claims, security concern or cost > benefit → disable.

**Handoff artifacts:** `reports/f9/result.md`, `reports/f9/metrics.json`, `reports/f9/config.yaml`, named tests and logs.

### F10 — Live-readiness review only

**Purpose:** Security, licensing, compliance, broker agreement, capital risk, kill switch, operational on-call.

**Prerequisites:** Prior phase quality gates; recorded code commit and data lineage.

**Tasks:**
1. Write a versioned specification of inputs and outcomes.
2. Implement only the smallest runnable module needed for this phase.
3. Add unit tests, integration checks and error paths.
4. Run reproducible experiment with frozen configuration and artifact manifests.
5. Review against the previous stable champion or baseline.
6. Record timestamp, approver, risks, and rollback instructions.

**Acceptance evidence:** Independent risk approval package; separate user decision.

**Stop / rollback condition:** No explicit authorization → remain paper.

**Handoff artifacts:** `reports/f10/result.md`, `reports/f10/metrics.json`, `reports/f10/config.yaml`, named tests and logs.

## J. Experiments matrix and stop/go procedure

Every experiment must register a unique immutable run id; report confidence intervals where possible; describe distinct test periods; publish failures as well as wins.

| Test | Control | Challenger | Outcome |
|---|---|---|---|
| EXP-01 | Always-up / constant probability | Logistic | Calibration and net economics |
| EXP-02 | Logistic | XGBoost | OOS Brier/logloss, no-peek |
| EXP-03 | XGBoost | LightGBM | OOS and stability |
| EXP-04 | QQQ technical only | Technical + VIX | Incremental value |
| EXP-05 | Global champion | Volatility-aware stop/no-trade | Net risk-adjusted and missed profits |
| EXP-06 | No regime switch | HMM / changepoint probability gate | Lead time and false alarms |
| EXP-07 | Single model/horizon | Specialist/router | Net P&L and switching cost |
| EXP-08 | Scheduled retrain | Evidence-gated champion–challenger | Prospective stable uplift |
| EXP-09 | Manual quant research | Agent-suggested features | Reproducible delta net of research cost |
| EXP-10 | ML trading policy | Buy-and-hold QQQ / cash | Same-period benchmark and drawdown |

**Do not** optimize thresholds on the final holdout after looking at it. Choose costs and sizing ex ante, stress-test using plausible adverse fills and spread.

## K. Regime-change research specification

### Observable, non-overlapping conceptual axes

1. Directional trend: estimated from trailing returns/slope, with uncertainty; cannot label the future trend at time t.
2. Volatility: realized trailing range/variance and VIX as forward-looking options-implied proxy (not perfect crash probability).
3. Liquidity / cost: spread and trading volume where data licenses permit; daily volume is weak microstructure proxy.
4. Cross-asset/sector breadth: NDX/SPY ratio, breadth of constituents only with survivorship-aware historical membership.
5. Model deterioration: streaming error residuals after labels mature; ADWIN-type alerts.

### Questions to answer with historical data

- How many objectively defined regime changes from 2015 through last completed 2026 session, under each definition?
- How long did identified regimes last; how robust are dates to parameter changes?
- Which warning signals existed at t-1 or earlier; what detection latency and false-alert rate?
- Did stopping trading on warnings improve *net* expected utility after missed rally gains?
- Does a specialist router outperform a single globally trained model on truly future periods?

### Event-study anchors (illustrative, not yet computed)

- February–March 2020: COVID shock, abrupt volatility expansion.
- 2022: rising inflation / interest-rate regime and duration-sensitive equities.
- 2023: growth-heavy equity rally and changing policy expectations.

These are narrative anchors, not automatically correct regime labels. Historical metrics MUST be recomputed from verified provider snapshots.

### Regime service outputs

```json
{
  "asof_session": "YYYY-MM-DD",
  "detector_version": "id",
  "trend_state": "UP/DOWN/FLAT/UNKNOWN",
  "volatility_state": "NORMAL/ELEVATED/EXTREME/UNKNOWN",
  "transition_score": null,
  "transition_score_calibrated": false,
  "warning": false,
  "valid_until_utc": "ISO-8601",
  "evidence_snapshot_ids": []
}
```

Do not use hypothetical 30% / 70% alarm thresholds as production rules; calibrate and preregister using training-only historical periods.

## L. Feedback learning and model release state machine

```text
DATA_PENDING -> QUALITY_PASSED -> FEATURES_READY -> LABELS_PARTLY_MATURE
-> TRAIN_CANDIDATE -> OFFLINE_VALIDATION -> SHADOW
-> [PROMOTE | REJECT | MORE_EVIDENCE] -> CHAMPION
CHAMPION -> [MONITOR | REVERT | SUSPEND_NEW_TRADES]
```

- A forecast for t+h matures only after that session fully finishes and authoritative finalized price is ingested.
- Each candidate requires pinned training dataset, seed, feature schema, and validation manifest.
- Promotion must consider statistical uncertainty, economic relevance, turnover and implementation costs.
- Reuse of the same holdout by an unlimited search invalidates its confirmatory role.
- Drift alarm can trigger lower exposure or halt; it does not prove the next market direction.

## M. Metrics definitions and accounting rules

- `net_pnl = gross_pnl - commissions - fees - modeled_slippage - borrow/funding_if_any`.
- Record dividend/corporate actions and cash drag consistently; reconcile to total return benchmark.
- `max_drawdown` measured on total equity curve including idle cash, not on winning-only trades.
- `calibration` tracked on predictions actually issued at the time, with horizon-specific cohorts.
- For overlapping 5-day predictions, uncertainty requires block/bootstrap or suitable dependency handling.
- Position-level trade win rate does not measure confidence the system will be profitable.
- Risk budget, max drawdown, cost assumptions, and sample requirements should be agreed **before** test.

## N. Security and safety principles

- Research jobs should not receive broker credentials.
- Agents get minimal data access, no data-exfiltration to unintended vendors.
- Model artifacts signed or hashed, environment pinned, logs redact secrets.
- If data stale/missing or provider anomaly => fail closed for any trading action.
- Broker execution requires independent signed approval of order, reconciliation, idempotency key and manual kill switch.
- Assess local legal/tax/regulatory obligations before commercial or live operations; do not assume provider data free for resale.

## O. Initial implementation commands (illustrative; require actual repository)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
pytest -q
nasdaq-data --start 2015-01-01
```

Previously described CLI and command names need confirmation against the real project archive. Report provider license, actual fetched date range, row count, and manifest SHA checks before calling F1 complete.

## P. Reviewer checklist

- [ ] Does every forecast have a precisely declared timestamp and price target?
- [ ] Does every input record a time it became knowable?
- [ ] Does training omit labels not yet matured at cutoff?
- [ ] Does each fold purge overlap and fit scalers only on train data?
- [ ] Did strategies trade only at future executable prices?
- [ ] Are dividends, splits and QQQ benchmark represented consistently?
- [ ] Is profitability net of trading and implementation costs?
- [ ] Is the last evaluation period genuinely untouched?
- [ ] Are no-trade, rollback and fail-closed behavior tested?
- [ ] Can every number be reproduced from snapshots, source commit and configuration?
- [ ] Are regime alerts evaluated for both false positives and missed-loss outcomes?
- [ ] Are model additions justified by causal/time-safe ablation evidence?
- [ ] Do agents have no authority to override risk or execute brokerage trades?

## Q. Open questions for future review (do not block F0/F1)

- Exact trading-market timezone cutoff and end-of-day finalized bar guarantee.
- ETF vs index objective (research on QQQ is not identical to trading NDX futures).
- Long-only vs short approval and capital risk allocation.
- Expected liquidity and spread assumptions at actual account scale.
- Minimum sample and drawdown thresholds.
- Actual original zip/source location and whether previous tests still pass.
- License and costs of higher quality historical intraday, breadth, fundamental and alternative data.

## R. Session-to-session continuation protocol

At next session, the assistant/engineer must:

1. Read `ADR_REGISTER.md` and this file completely.
2. Inspect actual repository/zip and run baseline tests; do not infer file existence from prose.
3. Report current verified phase and exact failures, if any.
4. Complete the next smallest phase without unauthorized scope expansion.
5. Attach reproducible artifacts: code, test logs, manifests, evaluation report.
6. Update the ADR evidence, decision status and risks; no self-approval.
7. Preserve the user's priority: profitable system > beautiful architecture, but never promise profit or hide downside.

## S. Bibliography and references for implementation verification

- https://github.com/microsoft/qlib
- https://github.com/microsoft/RD-Agent
- https://github.com/AI4Finance-Foundation/FinRL
- https://github.com/AI4Finance-Foundation/FinGPT
- https://github.com/TauricResearch/TradingAgents
- https://github.com/QuantConnect/Lean
- https://github.com/online-ml/river
- https://scikit-learn.org/stable/modules/cross_validation.html
- https://scikit-learn.org/stable/modules/calibration.html
- https://mlflow.org/docs/latest/
- https://fred.stlouisfed.org/
- https://alfred.stlouisfed.org/

The links are research starting points, not proof of consistent live profitability.

## T.F0 — Implementation work package: Repository and process baseline

**Design objective:** Recover any existing zip, run tests, lock dependencies, document actual source.

**Phase output contract:** Reproducible dev install and test report.

**Failure budget:** No install or provenance → stop and repair.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F0
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F1 — Implementation work package: Data Foundation e2e

**Design objective:** Fetch real QQQ sessions; calendar/timezones; raw-clean manifest; adjustments; quality report.

**Phase output contract:** Verified snapshot and auditable failed-provider recovery.

**Failure budget:** Missing/unlicensed/stale or inaccurate data → stop.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F1
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F2 — Implementation work package: Feature and target integrity

**Design objective:** Rolling feature functions; label maturity 1/3/5; time-aware joins and availability checks.

**Phase output contract:** Toy examples and future-leakage property tests.

**Failure budget:** A single future-derived feature → stop.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F2
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F3 — Implementation work package: Baselines and forecasting

**Design objective:** Always-up/down, empirical unconditional probability, logistic, calibrated probabilities.

**Phase output contract:** Separate h1/h3/h5 metrics and reliability diagram.

**Failure budget:** Cannot beat trivially naive benchmark responsibly → reconsider scope.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F3
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F4 — Implementation work package: Boosting challengers

**Design objective:** XGBoost/LightGBM tuned inside training folds only, controlled feature selection.

**Phase output contract:** Reproducible walk-forward challenger vs champion report.

**Failure budget:** No robust incremental lift → do not add complexity.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F4
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F5 — Implementation work package: Economic strategy backtest

**Design objective:** Specify next-eligible-entry execution, fees/slippage, long/cash sizing, holding, benchmark, drawdown.

**Phase output contract:** Daily trades journal, cash/shares ledger, net result.

**Failure budget:** Economically uninteresting or unstable → no trade.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F5
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F6 — Implementation work package: Prospective paper validation

**Design objective:** Freeze champions and policies; paper execution, reconcile quotes/fills, log real signals.

**Phase output contract:** Time-stamped prospective evaluation at decision date.

**Failure budget:** Realized costs / gaps outside tolerance → halt.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F6
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F7 — Implementation work package: Regime and drift research

**Design objective:** Historical event study and causality-aware signal availability; volatility regimes and ADWIN/HMM/BOCPD ablations.

**Phase output contract:** Regime/no-regime OOS comparison and false alarm study.

**Failure budget:** No demonstrable net benefit → remain with static model.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F7
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F8 — Implementation work package: Continuous learning gates

**Design objective:** Ingest matured labels, train challengers, shadow test, validate, promote/rollback audited.

**Phase output contract:** Champion–challenger release records, no-data and rollback tests.

**Failure budget:** Frequent false promotions or holdout pollution → stop.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F8
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F9 — Implementation work package: Controlled research agents

**Design objective:** Sandbox local/Claude-compatible research suggestions; human review; no broker credentials.

**Phase output contract:** Experiment-reproducibility and agent uplift report.

**Failure budget:** Unsupported claims, security concern or cost > benefit → disable.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F9
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```

## T.F10 — Implementation work package: Live-readiness review only

**Design objective:** Security, licensing, compliance, broker agreement, capital risk, kill switch, operational on-call.

**Phase output contract:** Independent risk approval package; separate user decision.

**Failure budget:** No explicit authorization → remain paper.

**Sequence:**

1. Prepare a short RFC identifying input availability and output artifact type.
2. Define CLI flags/config schema and pinned default values; use explicit UTC timestamps.
3. Write a minimal pure function for the core behavior, then orchestration shell.
4. Write a happy-path test with known numeric input and expected exact output.
5. Write an adversarial test involving missing data, malformed schema or cutoff violation.
6. Add a replay fixture to detect non-deterministic changes.
7. Emit JSON metrics and Markdown human readable analysis.
8. Review whether adding complexity changed the economic objective, not just internal accuracy.
9. Record dependency hashes, sources and licensing.
10. Stop if evidence insufficient; do not silently accept a threshold.

**Evidence template:**

```yaml
phase: F10
status: NOT_STARTED
verified_at_utc: null
source_commit: null
raw_snapshot_ids: []
clean_snapshot_ids: []
artifact_paths: []
unit_tests_passed: null
integration_tests_passed: null
leakage_checks_passed: null
net_profitability_demonstrated: false
reviewer: null
notes: null
```


## U. Project memory and evidence dataset — required handoff contract

**Update 2026-10-17.** User requested project documentation in *both* human-readable Markdown and machine-readable `.yml`, including questions, misunderstandings, errors made by assistant, corrections, open doubts, evidence and ADR states.

The repo now includes:

```text
knowledge/
  knowledge.yml                 # curated claims, questions, issues, decisions, guardrails
  event_log.yml                 # retrospective + future append records
  doc_mirror.yml                # byte-faithful UTF-8 text mirror of 4 Markdown documents
  standards.yml                 # adopted vs proposed reference specifications
  schema/knowledge.schema.json  # JSON Schema 2020-12
scripts/knowledge_cli.py        # validate, sync-docs, search, append-record
docs/KNOWLEDGE_DATASET.md       # human-readable instructions and error policy
```

### How a future engineer/agent continues

1. Read `knowledge/knowledge.yml`: respect `current_guardrails` and evidence status.
2. Read `docs/ADR_REGISTER.md` for decisions; no Proposed becomes Accepted without empirical evidence.
3. Review unresolved and superseded records; do not silently treat old answers as approved facts.
4. Implement the next smallest user-authorized project milestone, update MD where needed.
5. Record new questions/corrections in YAML with source and status; never erase contradictory history.
6. Run `python scripts/knowledge_cli.py sync-docs` followed by `python scripts/knowledge_cli.py validate`. Commit `.md` and `.yml` together.

### Known observed implementation state at this handoff

- Reconstructed F0 repository is present. `PYTHONPATH=src python -m pytest -q`: **18 tests passed locally** (2026-10-17), using synthetic fixtures; these are not the **previously reported five tests** from the unavailable initial ZIP.
- Real provider download, market calendar XNYS, provider revisions and Parquet remain unverified; **F2 Feature Engineering is implemented and offline synthetic-tested only** (45 tests total, 2026-10-17).
- No trained production model or demonstrated net profit.
- Structured dataset records are knowledge/provenance, **not QQQ price training labels**.

### Integrity and scope limitations

The original full raw SRT/audio was not present as an independent file. Captured conversation knowledge is a source-attributed paraphrased representation of salient topics. Full accessible Markdown documents are losslessly mirrored. This dataset does **not** auto-update across future chats: the executor must ingest new turns and commit changes.

See ADR-019.


## V. F2 Feature Engineering — observed offline implementation (2026-10-17)

**Status:** `OFFLINE_SYNTHETIC_VALIDATED`, not complete F1 real market data. Active scope remains only QQQ, 1/3/5 trading sessions.

**Architecture/ownership**

```text
configs/feature_catalog.yml             # declarative definitions: 7 features, 3 target horizons
src/nasdaq_ai/features.py                # whitelist evaluator, mature-target creation, CSV export
tests/test_features.py                   # formula/temporal invariants and checksum tests
data/fixtures/qqq_f2_synthetic_82.csv   # deterministic 82-row weekday fixture
data/f2_synthetic_results/              # generated, synthetic, NOT investable market data
reports/f2_validation.yml               # validation report including catalog & test hashes
reports/f2_pytest.xml                    # saved JUnit test run
```

**Catalog SHA-256:** `31494ffd165deb742a30f9117b1856b47c7c32c0283838ba8c7dd5c7f1da49e7`.

**Features and formulas (all use data available by session t close):**

1. `return_1d`: `close[t] / close[t-1] - 1`.
2. `return_3d`: `close[t] / close[t-3] - 1`.
3. `return_5d`: `close[t] / close[t-5] - 1`.
4. `volatility_5d`: sample standard deviation of 1-day returns for latest 5 sessions (requires 6 closes).
5. `ma5_gap`: `close[t] / SMA(close,5)[t] - 1`.
6. `intraday_range`: `(high[t] - low[t]) / close[t]`.
7. `volume_ratio5`: `volume[t] / SMA(volume,5)[t]`.

**Training dataset contract:** `target_up_h` is 1 iff close at session `t+h` exceeds close at `t`, else 0. Tail rows whose `t+h` close is not observed are excluded, **not labeled negative**. `target_end_session_h` identifies label maturity. Weekday fixture has no holiday calendar; real session integrity must be checked by the next release gate.

**Test results:** 45 passing offline tests (2026-10-17). For 82 synthetic input rows, available labeled rows are 76 for `h1`, 74 for `h3`, 72 for `h5`; no trained models. The automated check appends a wildly different future bar and verifies that historical Feature values do not change. Formulas in YAML match independently calculated Python reference values.

**Run locally:**

```bash
PYTHONPATH=src python -m nasdaq_ai.features --input data/fixtures/qqq_f2_synthetic_82.csv --output data/f2_synthetic_results --price-basis synthetic
PYTHONPATH=src python -m pytest -q
python scripts/knowledge_cli.py sync-docs
python scripts/knowledge_cli.py validate
```

**Guardrails & next step:** Never claim QQQ market forecasting or profit from synthetic rows. Real provider acquisition F1 remains **OPEN**; explicit adjusted/unadjusted price basis is mandatory before using CSV from actual providers. After real source/calendar/price integrity is proven, begin leakage-safe walk-forward baseline modeling, measuring probabilistic calibration and net-of-cost economics.


## VI. F3 Baseline Forecasting — offline synthetic work package (2026-10-17)

**Status:** `OFFLINE_SYNTHETIC_BASELINES_ONLY` (F3 code and offline experiment validated; **no real QQQ training, backtest or profit evidence**).

**What is implemented**

```text
configs/f3_baselines.yml                 # versioned split/model/calibration policy
src/nasdaq_ai/baselines.py               # strict F2 import, folding, baselines, metrics, reliability SVG
src/nasdaq_ai/features.py                # unchanged seven-feature calculation
 tests/test_baselines.py                 # leakage, holdout isolation, calibration/fallback, schema, replay
 data/f3_synthetic_results/             # synthetic fold predictions/reliability/report
 reports/f3/result.md                    # source of truth: interpretation and blocking gates
 reports/f3/metrics.json                 # machine-readable result summaries
 reports/f3/f3_validation.yml            # checksums/test provenance and release restrictions
```

**Data contract:** Exactly the 7 `feature_catalog.yml` feature columns, date and three label-only metadata columns. Label and future return never enter `X`. Strict sorted daily sessions; per-horizon targets are binary and agree with future-return sign. Any schema extension without review causes a fail-closed error.

**Validation contract:** A chronological 20% final holdout is never scored; expanding development folds first train on observed labels that matured before the next test fold begins. The conservative h-row purge protects h-session future labels from crossing test boundaries. Each train fold standardizes within the training set only. Predictions from folds are pooled only for development diagnostics, **not market validation**.

**Models:** Always up, always down, smoothed unconditional frequency, Logistic Regression + `StandardScaler`; no boosting or trade strategy, no live account. Default calibration is `none`, with Brier/log loss/ROC-AUC and reliability charts reported. Optional guarded, inner-chronological `temporal_platt` can be tested without test leakage, but is not declared production-ready.

**Readiness gates:** (1) F1 real data provenance and official session calendar, (2) F2 run on verified QQQ data, (3) **pre-registered** F3 development policy and untouched final market holdout, (4) compare model against naïve probabilities, (5) F4 challenger only if evaluation justifies, (6) economic backtest in F5, (7) prospective paper trading after gates. Do not optimize against repeatedly opened holdout.

**Run:**

```bash
PYTHONPATH=src python -m nasdaq_ai.baselines --f2-dir data/f2_synthetic_results --output data/f3_synthetic_results
PYTHONPATH=src python -m pytest -q
python scripts/knowledge_cli.py sync-docs && python scripts/knowledge_cli.py validate
```

**Known limitations:** Synthetic 82-row weekday fixture, no official market calendar. Overlapping test-label horizons make naive iid standard errors invalid. Final holdout unopened as metrics, and metrics cannot be used to claim future profitability. Versioned model deployment/champion promotions are not yet implemented. Dataset knowledge YAML describes evidence/decisions, **not market-label training samples**.


### F3 documentation correction & test lesson (2026-10-17)

- The original early Data Foundation ZIP is now present in the working session (`/mnt/data/nasdaq-ai-data-foundation.zip`). F0 was reconstructed earlier when it was said to be unavailable; a side-by-side reconciliation remains **OPEN**. Do not silently claim the old artifact still cannot be accessed.
- A new adversarial holdout test initially compared file hashes after rewriting **all floating-point training features** with a CSV serializer, causing artificial minor input changes. The test now mutates only holdout target strings while preserving all development rows byte-for-byte, then confirms predictions remain unchanged. This is a test-fixture fidelity issue, not an observed market leak.

## VII. F4 boosted model research — technical handoff (2026-10-17)

**Scope:** QQQ only; forecast horizons 1/3/5 trading sessions. Candidate algorithms XGBoost 3.x and LightGBM 4.x using seven immutable F2 features. Offline integration evidence ONLY; no claim of investment profitability.

**Implementation paths:**

```text
src/nasdaq_ai/challengers.py              # preregistered F4 challengers and F3 one-to-one comparison
configs/f4_challengers.yml               # fixed hyperparameters and no-promotion policy
src/nasdaq_ai/fetch_qqq.py               # optional F1 online research downloader (not successfully run online)
tests/test_challengers.py                # provenance, chronology, holdout, determinism, invalid inputs
tests/test_fetch_qqq.py                 # provider schema/adjustment/XNYS calendar offline verification
data/f4_synthetic_results/f4_report.json # synthetic-only model metrics and SHA256 hashes
reports/f4/result.md                    # human interpretation and open gates
reports/f4/f4_validation.yml            # machine-readable test/artifact provenance
reports/f3/f3_validation_legacy_before_holdout_fix.yml  # previous result preserved
```

**Critical corrected F3 bug:** The previous F3 evaluation had a *feature-date* cutoff for final holdout but still scored developer labels ending up to h sessions inside the holdout. F3 and F4 now apply **label-maturity isolation at the dev/holdout boundary** as well as label-maturity purging between training and dev test folds. All F3 synthetic result outputs were regenerated. Prior F3 metric references are legacy/superseded, not current scores.

**Workflow:**

```text
F2 7 fixed features + target_end_session
  -> F3 expanding-window folds + 20% reserved holdout
     -> filter dev test labels whose maturity >= first holdout session
        -> F3 baseline predictions (validated SHA256)
        -> F4 XGBoost/LightGBM on identical folds/eligible dates
           -> Brier / Log Loss / ROC AUC / Accuracy on development only
              -> NO auto model promotion / NO strategy P&L
```

**F1 practical integration:** `fetch_qqq.py` uses yfinance historic daily raw OHLCV plus Adj Close with `auto_adjust=False`, verifies exact XNYS exchange sessions for an **explicit, completed** historical range, saves an immutable original CSV snapshot and separate adjusted-OHLCV research series (unadjusted volume). This is retrospective Yahoo data (revisions/corporate actions are not point-in-time), and **cannot** be equated with executable prices. The F1 CLI was **not run online here** because market-provider connection / yfinance was unavailable. Operational use additionally requires verified provider agreement, acceptable data rights, market timestamp protocol and explicit execution price convention.

**Current test and status:** Details and SHA256 tracked in `reports/f4/f4_validation.yml`. Executed locally with deterministic synthetic 82-session fixtures. No market-verified QQQ outputs, live signals, strategy backtest net costs, or regime-aware selection implemented.

**Next gating step, in order:**
1. Online F1 run on actual finalized XNYS market sessions and manual verification of vendor licensing/adjustments.
2. Re-run F2 F3 F4 on verified real historical QQQ snapshot, preserving a clean final holdout and freezing candidates/config in advance.
3. Use development-only evidence to decide if a challenger merits **holdout evaluation**, with explicit multiple-comparisons safeguards and calibrated probabilities.
4. Model realistic executable prices, fees, slippage and abstention; then paper-trade prospectively. Regressions and models remain unpromoted until evidence passes.


## F5 implementation evidence addendum — 2026-10-17 (OFFLINE SYNTHETIC, not market gate)

- A versioned next-session OPEN-to-OPEN execution simulator is built in `src/nasdaq_ai/backtesting.py`. Cash/share daily ledgers and net round-trip trade journals are emitted for all 3 horizons × 6 pre-existing development prediction methods. Fixed costs and transaction prices use `configs/f5_backtest.yml`.
- Every input's F2/F3/F4 lineage hash must match original reports; no unverified real-data CSV can masquerade as synthetic. For each horizon, all strategy fills, liquidation, and equity marks occur strictly before the first locked holdout session. Price changes inside the holdout cannot alter a past economic result (regression test).
- IMPORTANT: F2 predicts close[t]→close[t+h] direction; F5 evaluates entry at open[t+1] and exit at open[t+h+1]. These are different economic quantities. This mismatch must be revisited when training on verified market data, possibly with new executable-return targets.
- Tests added for fees, adverse slippage, drawdown, no-trade, position closure, open-only chronology, holdout tamper immunity, malformed prices, policy gate and report reproducibility. Check `reports/f5/f5_validation.yml` for the exact run count and hashes.
- F5 results are **only synthetic accounting smoke tests**, not proof of model quality or real economic profitability. No champion promoted; no paper brokerage execution. Real QQQ F1 download/validation remains BLOCKED by available internet and unresolved data provenance/legal terms.
- **Next essential work:** verify F1 real market data and replay F2/F3/F4, then run a preregistered F5 real-market study. F6 paper gate remains NOT READY. Continuous learning / market regime modules later in the roadmap are unchanged.

## VIII. F6 — Frozen real QQQ candidate + external evidence, 2026-10-17

- `src/nasdaq_ai/real_research.py` implements immutable GitHub commit/blob retrieval, strict XNYS/price checks, 7 features, expanding yearly 2020–2024 OOS development folds, and comparative scoring of historical-rate, always-up, logistic, XGBoost and LightGBM for 1/3/5 sessions. No 2025–2026 prediction/model selection; a descriptive 2026 market summary is permitted and separately labeled.
- The public GitHub connector exposed 2,965 candidate OHLCV bars from 2015-01-02 to 2026-10-16, and the day sequence matched the XNYS calendar fingerprint. **The actual candidate CSV was NOT downloaded into the Python runtime**, because network access is blocked. Consequently, only synthetic Python E2E tests, not real-market Python model runs, were executed here.
- A **separate, non-Python exploratory calculation** over the public connector's data tested yearly logistic + prior baselines, with results clearly labeled in `reports/f6/result.md`. These preliminary figures do not confirm economic edge. For every horizon the basic logistic's Brier exceeded the historical-rate baseline, and it also underperformed same-window Buy & Hold in raw development return.
- F6 Python results are reproducible only after pinned data retrieval on a network-enabled machine; records must be amended after that run. Do not launder the connector's computed figures into F6 Python output or live trading evidence.
- NEW pending ADR-021: pinned external market sources require documented vendor, license, adjustment policy, exchange-calendar completeness, training-as-of semantics, immutable lineage and independent spot checks. **Unverified third-party datasets cannot pass the economic gate.**
- NEXT: independently validate price/adjustment, run Python F6 on same frozen bytes, inspect stratified 2020/2022 periods, then only if merited proceed to F7 regime-change research; review broker paper trading and prevent automation from placing trades without explicit permissions.

**2026-10-16 recent price partial cross-check:** GitHub bar matches `stockanalysis.com/etf/qqq/history/` and `chartexchange.com/symbol/nasdaq-qqq/historical/` to cents for OHLC on this date. Reported volumes differ slightly. This resolves recent price-level plausibility partially, NOT long-term corporate actions or full licensed source status.

## F6 audit correction, independent price-basis sanity check — 2026-10-17

- Status: research reproducibility partially implemented; local Python outbound HTTPS/DNS blocked. Public data inspected through GitHub connector only, not loaded into local Python runtime.
- Hard blocker discovered: the pinned third-party 2015-01-02 close 94.4627 matches the **adjusted** historical close (~94.46), not the tradable raw close 102.94. This invalidates representing previous open-to-open strategy simulations as broker-executable cash flows.
- Introduced `scripts/market_source_audit.py` and regression tests; split feature-adjusted series from raw executable O/H/L/C plus distribution handling in the architecture (ADR-022).
- Added `scripts/reproduce_pinned_real.sh` for a machine with working HTTPS access, hash-locked at Git commit and blob SHA; no market CSV redistributions until license is validated.
- Paper/real trading and claim of positive net edge remain DISABLED until independent vendor data and audited actual execution P&L.
- Exploratory USD simulated capital equivalents and limitations: `reports/real_capital_scenarios.yml`, `docs/PRICE_DATA_BASIS_AUDIT.md`.


### F6-F7 dual-source price correction addendum — 2026-10-17

See `docs/ISSUE_CLOSURE_2026-10-17.md` and `src/nasdaq_ai/dual_source_backtest.py` for immutable source links, approved research-only trade accounting, exact numerical results and all remaining gates. New entry point: `bash scripts/run_dual_source.sh` on an HTTPS-enabled Python runtime. **Do not infer executed live trades, full Python real-source validation or any proven AI edge from tests.** This addendum supersedes earlier adjusted-price P&L interpretations.

## F7R — Causal Regime Detection / No-New-Entry Filter (2026-10-17)

- **Implementation:** `src/nasdaq_ai/regimes.py` with fixed `RegimeConfig`, `calculate_regimes`, `gated_signals`, `compare_on_existing_predictions`. `configs/f7r_regime.yml` captures thresholds, boundaries and no-trade policy. `scripts/run_f7r_regimes.sh` pins/downloads the exact two sources and runs Python comparisons on an internet-enabled machine.
- **Contract:** input is completed-session adjusted QQQ OHLCV and prior F6 prediction rows, output is an immutable original forecast and a separate gated signal for strategy execution. Labels, prices, trades after 2024 are never used for model/threshold selection. Warmup and missing detector state fail closed. Existing positions are never automatically liquidated solely because of the detector.
- **Independent exploratory result:** `reports/f7r/external_research_2020_2024.yml` shows risk-off flags concentrated in 2020 (41/253) and 2022 (130/251). A simple fixed policy reduced worst drawdowns but also sharply reduced 1/3/5-session net profit on 2020–2024 development. It is not certified Python E2E, nor evidence of foreknowledge of crashes.
- **Research decision:** **NOT PROMOTED / ADR-025 not accepted**. Data-provider adjustment vintages, corporate actions, real execution/cash timings, fairness of exposure comparisons and the locked holdout remain open gates. DO NOT silently substitute connector numbers for a reproducible Python report.
- **Next:** run the pinned F6+F7R comparison end-to-end on a network-enabled Python runtime; verify actual outputs and investigate predictive regime-warning value only if baseline and risk-adjusted advantage are demonstrated without retrospective tuning. Later F8 continuous-learning models must not auto-deploy or overfit holdout.

## G0 research validation gate (added 2026-10-17)

Before F8 continuous-learning development, `src/nasdaq_ai/real_e2e.py` defines a strict pinned-source, independently reconciled Python full research run. It verifies Git SHA-1 blobs, tests 2015–2024 dev using expanding walk-forward forecasts 1/3/5 sessions, saves detailed trade and equity ledgers and validates those outputs against the existing simulator, with F7R gate comparisons. No 2025–2026 final holdout is scored. Offline implementation and ledger parity tests passed, but **public-source Python E2E has not run in this environment** due outbound DNS policy. Manual GitHub Actions recipe was added, not triggered. See `docs/G0_REAL_E2E_GATE.md`. F8 remains **not implemented**.

## G1 operational handoff (2026-10-17; research run NOT yet approved)

- **Code gate:** 139 tests pass with the correct checkout imported, including a Python end-to-end *synthetic* run through Logistic, XGBoost, LightGBM, two baselines, all three horizons, strict XNYS calendar handling, regime filtering and independent trade ledgers. The regression suite specifically catches ex-date dividend entitlement and illegal forecast probabilities.
- **Real-data gate:** `scripts/release_gate.py` is fail-closed and currently emits `reports/g1/local_gate.json` with `BLOCKED` for missing genuine source bytes/report. Any modification to per-session output CSV after computation is detected via stored SHA-256 receipts. This is intended behavior, not proof of financial execution.
- **Manual network execution:** `.github/workflows/pinned-qqq-research.yml` (SHA-pinned actions; constrained dependencies; artifact summary-only). It must be committed/pushed to a user-authorized GitHub repo and manually dispatched, or the CLI should be executed on an internet-connected Python runner. Neither has happened yet here.
- **Scientific blockers:** provider rights, as-of corporate-action vintages, official issuer dividend values and payable dates, raw broker OHLCV, label-versus-execution mismatch, independent sealed 2025–2026 holdout, forward paper-trading costs. **No automatic model promotion or live capital.**
- **ADR:** see ADR-027, `docs/G1_RELEASE_GATE.md`. A GitHub CI green check alone cannot satisfy economic/product gate.

## G2 amendment — provenance and execution-aligned research protocol (2026-10-17)

- **Actual status:** software/E2E synthetic tests PASS, full pinned QQQ Python
  run still BLOCKED (original source bytes have not reached hosted Python).
- **Target contract in `real_e2e`:** features at completed close `t`; tradeable
  entry raw OPEN at `t+1`; exit raw OPEN at `t+h+1`; fees/slippage on both legs;
  dividend proxy for ex-dates after entry and on/before exit. The label matures
  at exit. Prior close-to-close development results are **superseded for G2 model
  comparison**, not retroactively valid outcomes of the new training objective.
- **Evidence contract:** exact SHA-256 checks for *every* expected CSV and no
  undeclared CSV outputs. No timestamped report or flag alone is accepted proof.
- **Reproduction:** `bash scripts/run_g2.sh --download` on HTTPS-capable Python;
  alternately `bash scripts/run_g2.sh --adjusted FILE --raw FILE` with original
  complete pinned upstream file bytes. Output folder must be fresh.
- **Remote:** `.github/workflows/pinned-qqq-research.yml` is implemented but not
  pushed to any user-approved project repository or executed.
- **Before any production use:** independent fund distributions, pay dates,
  source data rights, realistic fills and single-use frozen holdout, paper-trade
  validation, risk kill-switch. No live profit evidence.
- **RFC/ADRs:** `docs/RFC-028_G2_REAL_RESEARCH_REPRODUCIBILITY.md`, ADR-028/029/030.

## G3 evaluation and clean holdout handoff — 2026-10-17

- Research metric evaluator exists: `src/nasdaq_ai/g3_metrics.py`; CLI: `scripts/g3_cli.py`; launcher: `scripts/run_g3.sh`.
- Criteria are frozen in `configs/g3_protocol.yml`; DO NOT change by peeking at sealed 2025+ final holdout.
- Before any G3 metric is permitted to be labeled pinned-Python-market-derived, `scripts/release_gate.py` must verify the exact **original Git CSV blob bytes**, G2 independent trade-ledger parity and SHA of every result CSV.
- Compute equity P&L, CAGR, conventional Sharpe, Sortino, annual returns, max drawdown, profit factor, Brier, log loss, ROC AUC, calibration ECE, and circular block bootstrap mean daily edge against matched Buy & Hold. These diagnostics do not by themselves imply a real trading edge.
- At authoring time, hosted Python's HTTPS DNS is unavailable and **neither intact original source is locally available**; local G3 report is BLOCKED with exact missing inputs. Historical JS explorations and prior F7R profits cannot be substituted for the new G2 execution-aligned label experiment.
- F8 Continuous Learning / Champion promotion remains **DEFERRED** until source, scientific candidate, final sealed holdout and forward paper gates pass; do not claim phase 3 started.
- For actual tests and scientific limitations see `docs/RFC-031_G3_REAL_VALIDATION_AND_SELECTION.md`, `reports/g3/local_evaluation.json` and `knowledge/g3_experiments.yml`.

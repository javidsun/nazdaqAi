# NASDAQ AI — Architecture Decision Register (ADR)

> **Status:** DRAFT / PROPOSED — not approved.  **As of:** 2026-10-17.  **Language:** Persian (technical terms English).
>
> **Scope:** QQQ, trading-session horizons 1 / 3 / 5.  **Success:** net profitability subject to explicit risk limits, not merely classification accuracy. No profitability claims validated yet.

## 0. Governance and evidence legend

- **CONFIRMED-IN-CONVERSATION:** Design artifacts discussed; initial Data Foundation code and five offline tests were *reported* previously. No independently verified, end-to-end online dataset download or model training in this handoff.
- **PROPOSED:** Architectural preference; not formally accepted.
- **TO-EVALUATE:** Competing options require measured evidence.
- **DEFERRED:** Explicitly out of first MVP.
- **NEVER INFER:** 80% probability of future profitability; monotonic daily improvement; private trading strategies of named individuals; unseen live results.
- **Decision process:** RFC → experiments / review → ADR Accepted / Rejected / Superseded; each acceptance records test evidence, author, date, constraints and reversal trigger.
- **Conflict resolution:** Later user scope overrides prior scope. The active implementation scope is only 1, 3, 5 trading sessions, not monthly/quarterly/annual.

## 1. Operating assumptions

1. Post-market daily batch processing; use finalized exchange sessions and America/New_York timestamps.
2. Entry at first executable price after signal; never assume post-close predictions trade at already observed close.
3. Raw data immutable; adjusted research data distinct from executable prices, distributions and total returns.
4. Only public/licensed data in the initial research track. No claim that private discretionary trading data are required.
5. Continuous observation is not automatic deployment: new candidates must pass non-leaking prospective gates.
6. Agent suggestions cannot bypass a deterministic risk engine, approval workflow or data permissions.
7. No brokerage key or live capital in research stages. Paper trading only after independent validation.
8. Treat drift alerts as uncertain signals, not clairvoyant prediction of the next crash.

## 2. Decisions overview

| ID | Domain | Choice | Status | Evidence required |
|---|---|---|---|---|
| ADR-001 | Deployment architecture | Modular monolith; independently scheduled batch jobs | PROPOSED | Boundary tests, reproducible runs |
| ADR-002 | Market-data foundation | Immutable versioned raw + normalized parquet snapshots | PROPOSED | End-to-end ingest and quality audit |
| ADR-003 | Features | Point-in-time deterministic pipeline, no feature-store initially | PROPOSED | Offline/online parity test |
| ADR-004 | Forecasts | Independent 1-, 3-, 5-session experiments | PROPOSED | Horizon-specific backtest metrics |
| ADR-005 | Models | Simple baselines before boosting; DL challenger only | TO-EVALUATE | Held-out improvement and calibration |
| ADR-006 | Validation | Purged, embargo-aware walk-forward, untouched final period | PROPOSED | Leak tests and splits inspected |
| ADR-007 | Strategy | Forecast separated from trading policy | PROPOSED | Realistic execution P&L attribution |
| ADR-008 | Risk | Deterministic veto, size limits, kill switch, no-trade | PROPOSED | Risk invariant/property tests |
| ADR-009 | Backtesting | Auditable baseline, assess LEAN before paper-live | TO-EVALUATE | Reconciled broker/execution costs |
| ADR-020 | Simulation execution clock | Next open in, after h full sessions next open out; fail closed at holdout boundary | PROPOSED | Order ledger, cost tests, execution-label distinction |
| ADR-010 | Registry | Files/manifests → MLflow if scale justifies | PROPOSED | Exact model replay |
| ADR-011 | Learning | Daily feedback, labeled-maturity gating, champion-challenger | PROPOSED | Prospective uplift without repeated-test bias |
| ADR-012 | Regimes | Detect trend/volatility/drift; run ablations | TO-EVALUATE | Incremental value vs no regime layer |
| ADR-013 | Routing | Dynamic regime-aware specialist choice with abstention | DEFERRED | Router beats single model out of sample |
| ADR-014 | Agents | Research and experiments with bounded permissions | DEFERRED | Reproducible increment over non-agent process |
| ADR-015 | Profitability | Net-of-cost, risk-adjusted evidence is release gate | PROPOSED | Walk-forward + untouched holdout + paper |
| ADR-016 | External data | VIX/NDX/macro/news optional challenger datasets | TO-EVALUATE | Time-of-release integrity; added value |
| ADR-017 | Operational safety | Monitoring, stale data halt, idempotent orders | PROPOSED | Fault injection and recovery tests |
| ADR-018 | Horizons | 1, 3, 5 sessions only | SCOPE-AGREED | Explicit user instruction |
| ADR-019 | Project knowledge | Provenance-aware YAML+MD evidence dataset; corrections without deletion | PROPOSED | Schema validation, sync integrity, correction traceability |

---

## ADR-001 — Modular Monolith

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Deployable Python codebase with stable data/forecast contracts and separately scheduled commands.

### Considered alternatives
Single spaghetti script; immediate microservices + queue orchestration.

### Benefits
Low operations burden; strong boundaries; shared libraries.

### Costs / trade-offs
Resource contention; accidental module coupling; requires boundary discipline.

### Failure mode and mitigation
Parallel training contention: run a separate worker process and resource budgets.

### Evidence needed to accept
Boundary/unit tests, fresh-environment replay, no circular imports.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-002 — Immutable Point-in-Time Data

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Create source-preserving raw snapshots, normalized OHLCV parquet, manifests with SHA256, provider timestamps, revision and adjustment policy.

### Considered alternatives
CSV only; mutable Postgres-only warehouse; premature distributed lakehouse.

### Benefits
Auditable provenance and fast local analytics.

### Costs / trade-offs
Provider revisions and corporate actions require explicit policy; parquet not transactional.

### Failure mode and mitigation
Data revised retroactively: retain old snapshot, publish replacement version; never overwrite.

### Evidence needed to accept
QQQ ingest end-to-end, known-session checks, timezone and actions audits.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-003 — Deterministic Features

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Calculate rolling return/volatility/trend/volume via versioned pure functions; record earliest availability.

### Considered alternatives
Opaque black-box feature store; manual ad-hoc notebook features.

### Benefits
Debuggable, versioned, train/infer parity.

### Costs / trade-offs
Feature drift and missingness can break comparability.

### Failure mode and mitigation
Incomplete rolling windows: NaN and excluded samples; no look-ahead fill.

### Evidence needed to accept
Golden tests on toy sequences; zero future dependencies; train/inference parity.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-004 — Horizon-specific Targets

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Maintain datasets and evaluation reports for 1, 3, 5 sessions. Forecast close-to-close probability; trade separately on executable entry/exit.

### Considered alternatives
One opaque multi-output model for all horizons.

### Benefits
Independent labels/calibration, easy comparison and fallback.

### Costs / trade-offs
Multiple artifacts and increased experimental multiple testing.

### Failure mode and mitigation
Target horizons cross boundaries: purge observations with label end inside test.

### Evidence needed to accept
Each label maturity correct on exchange-session calendar; no close-to-execution conflation.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-005 — Baseline-to-Challenger Models

**Status:** TO-EVALUATE

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Historical-frequency/prior-return baseline, regularized logistic regression; XGBoost/LightGBM challengers; deep learning only on evidence.

### Considered alternatives
Start with transformer, multi-agent orchestrated direct forecasts.

### Benefits
Low latency, interpretability, realistic sample complexity.

### Costs / trade-offs
Boosters overfit noise; baselines may be weak; shifted distributions.

### Failure mode and mitigation
Complex model performance degrades: preserve baseline and promote only on gates.

### Evidence needed to accept
Calibrated Brier/log-loss and financial gains across regimes vs benchmarks.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-006 — Time-safe Validation

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Rolling/expanding walk-forward with purging, embargo if information spans require it, split-aware normalization; final holdout never tuned.

### Considered alternatives
Random train/test split, resplit until accuracy looks good.

### Benefits
Historically realistic and auditable.

### Costs / trade-offs
Fewer training observations, wider uncertainty.

### Failure mode and mitigation
Repeated holdout peeking: freeze selection before one-time evaluation.

### Evidence needed to accept
Audit trail of train maxima / test minima / label end timestamps / fit transformers.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-007 — Forecast vs Strategy

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Model estimates P(up); strategy maps calibrated distribution and execution costs to buy/cash/possibly sell decisions.

### Considered alternatives
Model emits broker orders directly.

### Benefits
Separates prediction error from execution/policy loss.

### Costs / trade-offs
Needs return magnitude / payoff distribution beyond directional probability.

### Failure mode and mitigation
High predicted P(up) but negative payoff: allow no-trade.

### Evidence needed to accept
Explain each order in terms of forecast, thresholds, costs, policy version.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-008 — Deterministic Risk Control

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Independent policy enforces loss, position, session, freshness, broker status and emergency stop.

### Considered alternatives
Unbounded LLM decides capital and overrides veto.

### Benefits
Auditability and predictable fail-closed behavior.

### Costs / trade-offs
Conservative gating can skip good opportunities.

### Failure mode and mitigation
Stale/missing or inconsistent inputs => decline new orders.

### Evidence needed to accept
Property tests: never exceed max exposure; no duplicate orders; kill switch tested.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-009 — Backtest and Execution

**Status:** TO-EVALUATE

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Start simple with explicit execution convention and costs; compare with LEAN once needs grow.

### Considered alternatives
Backtest on same close used for post-close inference; ideal frictionless fills.

### Benefits
Fast learning loop, later execution realism.

### Costs / trade-offs
Homemade engine can miss exchange mechanics.

### Failure mode and mitigation
Unexpected gap, halt, partial fill: realistic slippage/fill model.

### Evidence needed to accept
Transaction ledger reconciles cash, shares, splits, dividends and P&L.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-010 — Registry and Provenance

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Each run ties code commit, snapshot ID, feature schema, label spec, split ID, parameter hash, metrics and policy.

### Considered alternatives
Only keep best_model.pkl with no lineage.

### Benefits
Exact reproducibility and rollback.

### Costs / trade-offs
Artifact storage needs cleanup and retention.

### Failure mode and mitigation
Invalid artifact signatures: reject inference.

### Evidence needed to accept
Reproduce output probabilities from frozen artifact/snapshot.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-011 — Continuous Learning and Champion–Challenger

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Capture daily data; delayed true labels at session+1/3/5; train candidates on matured data; test before staged promotion.

### Considered alternatives
Auto-redeploy every day regardless of evidence.

### Benefits
Adapts while limiting regressions.

### Costs / trade-offs
Repeated selection induces overfitting, daily data add little information, regime shifts.

### Failure mode and mitigation
Champion degradation: disable live-new trades; evaluate challenger using prospective data.

### Evidence needed to accept
Pre-registered promotion rules, confidence intervals, minimum sample/turnover guardrails.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-012 — Regime/Drift Monitoring

**Status:** TO-EVALUATE

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Compute separate trend, volatility, liquidity proxies; evaluate HMM/BOCPD/ADWIN as challengers only.

### Considered alternatives
Hard-code bull/bear/sideways labels with future prices; perfect crash forecaster.

### Benefits
Can detect changing distributions and restrict exposures.

### Costs / trade-offs
False alarms, delayed detection, model instability; realized vs predictive labels.

### Failure mode and mitigation
Ambiguous/rapid shift: no-trade or reduced risk rather than forced switch.

### Evidence needed to accept
Event studies around 2020/2022/2023, out-of-sample ablation and false-positive rate.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-013 — Dynamic Model Router

**Status:** DEFERRED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Router chooses audited model/policy per horizon and current information; default global champion and abstain option.

### Considered alternatives
Train 12 experts immediately or route solely on future-known regime.

### Benefits
Potential conditional edge in heterogeneous regimes.

### Costs / trade-offs
Small per-regime sample and routing error compound.

### Failure mode and mitigation
Unknown regime: global champion or no-trade, not random expert.

### Evidence needed to accept
Beats global champion net-of-cost on untouched periods, including transition windows.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-014 — Agent Research Layer

**Status:** DEFERRED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Claude/local LLM may suggest hypotheses and draft experiments under sandbox restrictions; deterministic code executes evaluation.

### Considered alternatives
Autonomous agents trade directly and declare themselves successful.

### Benefits
Research automation; search over candidate features.

### Costs / trade-offs
Hallucination, non-reproducibility, data-exfiltration, experiment p-hacking.

### Failure mode and mitigation
Agents receive read-only data, budget caps, reviewed PRs and no live tokens.

### Evidence needed to accept
Reproducible experiment provenance; controlled comparison to human-created hypotheses.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-015 — Economic Success Gate

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Optimize net profit and risk-adjusted performance relative to long-only buy-and-hold QQQ and cash/risk-free benchmark.

### Considered alternatives
Accuracy-only release, cherry-picked annual return, 80% profit promise.

### Benefits
Aligns system with real income goal.

### Costs / trade-offs
A positive backtest may be sampling luck; returns fluctuate.

### Failure mode and mitigation
Weak edge / wide intervals: remain paper and no real capital.

### Evidence needed to accept
Pre-agreed min OOS samples, costs, drawdown, uncertainty, paper trading survival.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-016 — Data Expansion

**Status:** TO-EVALUATE

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Add VIX/NDX then macro vintages and timestamped news only if feature availability is correct and ablation adds value.

### Considered alternatives
Bulk ingest every provider or use revised future macro releases.

### Benefits
Potential extra signal.

### Costs / trade-offs
Licensing, release lag, survivorship and timestamp uncertainty.

### Failure mode and mitigation
Data late or backfilled: exclude until published availability can be established.

### Evidence needed to accept
Time-safe join test; source license review; controlled uplift.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-017 — Operations and Fail-safe

**Status:** PROPOSED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Job idempotency, structured logs, snapshots and quality alerts, inference expiry, controlled retry, audit logs and dry-run.

### Considered alternatives
Silent retries and duplicate live orders.

### Benefits
Safer deployment and easier incident analysis.

### Costs / trade-offs
Adds operational effort.

### Failure mode and mitigation
Broker uncertainty: halt and reconcile actual positions before proceeding.

### Evidence needed to accept
Fault-injection, replay/restart test, rollback runbook.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.

## ADR-018 — Active Scope

**Status:** SCOPE-AGREED

### Context / Problem
برای پیش‌بینی قابل‌تکرار QQQ در افق‌های ۱، ۳ و ۵ جلسه باید مسئولیت، زمان دسترسی و معیار موفقیت این تصمیم مشخص باشد. هدف سود خالص است، نه صرفاً دقت طبقه‌بندی.

### Proposed decision
Research/implementation restricted to 1/3/5 trading sessions QQQ; longer horizons only if user reopens scope.

### Considered alternatives
Implicit expansion to monthly, quarterly or annual models.

### Benefits
Focus; comparable experimental program.

### Costs / trade-offs
May miss longer-horizon opportunity (accepted current constraint).

### Failure mode and mitigation
Scope creep: file separate RFC before expanding.

### Evidence needed to accept
Training/evaluation configuration disallows unsupported horizons.

### Rollback trigger
اگر آزمون خارج از نمونه یا اجرای Paper Trading نسبت به baseline بدتر شود، این گزینه را غیرفعال و به آخرین نسخه تأییدشده بازگردانید؛ هر استثنا نیازمند RFC و گزارش ریسک است.


## ADR-019 — Evidence-Aware Knowledge Dataset (YAML + MD)

**Status:** PROPOSED — requirements requested by user, governance choice still requires review.

### Context / Problem

پرسش‌ها، برداشت‌های اشتباه، فرضیه‌های تأییدنشده، اصلاحات بعدی و تصمیم‌های معماری از طریق جلسات بلند فراموش یا مخلوط می‌شوند. مشکلِ محوری در این پروژه، اشتباه‌گرفتن ادعاهای پژوهشی، مثال آموزشی و سودآوری واقعی است.

### Proposed decision

Maintain a structured YAML knowledge base alongside readable Markdown. Every record uses stable ID, topic, source time and actor, explicit evidence status, references, rationale, next action, and supersedes links. Mirror complete available MD content into checksum-validated sectioned YAML. Treat corrections as new records; do not silently overwrite false claims.

### Alternatives considered

1. Only Markdown — readable, poor automated validation.
2. Only embeddings/vector database — useful retrieval, weak auditability for conflicting claims.
3. Immediate PostgreSQL/event-store service — premature operational complexity.

### Benefits

Prevents silent promotion of guesses to facts; supports future agents, tests and auditing; retains rejected/superseded ideas for context.

### Costs / trade-offs

Curating records takes time; document mirrors are redundant in storage; schema evolves and should be versioned. YAML alone does not create immutable records or guarantee autonomous future-session updates.

### Evidence required for acceptance

- All currently available MD docs mirror losslessly and pass SHA256 checks.
- JSON Schema Draft 2020-12 + semantic invariants pass.
- Questions, error corrections and user scope overrides have source and status.
- No unverified profitability or historical trader-system claim enters `DIRECTLY_TESTED`.
- Git commits preserve change history and failed sync is blocked in CI.

### Revisit trigger

Adopt DVC/OpenLineage or transactional event storage only after production-scale dataset lineage, cross-session ingestion or multi-writer editing makes plain Git YAML insufficient.

See `docs/KNOWLEDGE_DATASET.md` and `knowledge/knowledge.yml`.

## 3. Unresolved research and user decisions

1. Exchange/calendar feed and corporate-action-adjustment convention.
2. End-of-day cutoff, publication delay and precise signal availability clock.
3. Execution convention: next open vs next VWAP, with estimated costs.
4. Long-only/cash initial strategy vs short exposures, and account/capital risk budget.
5. Promotion thresholds pre-registered **before** viewing final test; no false claims of 80% win chance.
6. Duration/sample size for paper trading and allowable maximum drawdown.
7. Provider price-data licensing before any commercial/live deployment.

## 4. Source/project leads for later validation (not certifications of profitability)

- Qlib — https://github.com/microsoft/qlib
- RD-Agent — https://github.com/microsoft/RD-Agent
- FinRL — https://github.com/AI4Finance-Foundation/FinRL
- FinGPT — https://github.com/AI4Finance-Foundation/FinGPT
- TradingAgents — https://github.com/TauricResearch/TradingAgents
- LEAN — https://github.com/QuantConnect/Lean
- River — https://github.com/online-ml/river
- MLflow — https://mlflow.org/docs/latest/
- SEC EDGAR — https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- FRED / ALFRED — https://fred.stlouisfed.org/ / https://alfred.stlouisfed.org/

These are software/data research references, not independently verified live-trading profit records. External project maturity and license require re-check at implementation time.


## F2 implementation evidence addendum — 2026-10-17 (not an ADR acceptance)

- **ADR-003 remains PROPOSED.** A fixed 7-feature daily OHLCV catalog is implemented with a whitelisted interpreter and SHA-256 versioning: `31494ffd165deb742a30f9117b1856b47c7c32c0283838ba8c7dd5c7f1da49e7`. Input data validation is inherited from F0.
- Features are causal relative to the close of session `t`; appending later rows cannot alter past feature values (offline regression test).
- Separate 1-, 3-, 5-session future labels are emitted **only when matured**, along with the ending session. Tests cover correctness against independently calculated references, tail-label exclusion and a future-row perturbation test.
- Result: **45 passing offline tests**, 82 synthetic bars, 76/74/72 complete 1-/3-/5-session labeled rows. Evidence: `reports/f2_validation.yml` plus its recorded JUnit SHA-256.
- **Not proven:** actual provider OHLCV acquisition, adjustment policy verification, full official market calendar, point-in-time external data, trained predictive accuracy, profitability. These remain release blockers.
- **Next reviewer gate:** ingest a real immutable F0 snapshot and reconcile date/corporate-action/calendar semantics before F2 is promoted beyond offline synthetic validation.


## F3 implementation evidence addendum — 2026-10-17 (not ADR acceptance)

- **ADR-005 (models):** standardized Logistic Regression is now implemented as a **synthetic-only research baseline** alongside always-up, always-down, and Laplace-smoothed unconditional positive-rate. Boosting remains unimplemented pending F4.
- **ADR-006 (validation):** time-ordered expanding folds with **label-maturity purge** (for horizon h, train label end strictly before first test feature date, conservative h-row gap). Final 20% per horizon is reserved and **not scored**.
- **ADR-010 (reproducibility):** config, training CSVs, feature catalog and output predictions SHA-256 fingerprinted. No registered/deployed production model artifact.
- **Probability diagnostics:** Brier, log loss, ROC-AUC, accuracy, five-bin reliability SVG; default probabilities are raw logistic (not externally calibrated). Optional inner chronological Platt calibration is a guarded research experiment.
- **Status:** `OFFLINE_SYNTHETIC_BASELINES_ONLY`. High scores on synthetic toy data are intentionally **excluded from any market edge or profit assertion**. Real QQQ data, exchange sessions, market/corporate-action provenance, independent market holdout, economic backtesting and paper trading remain **OPEN**.
- **Evidence paths:** `src/nasdaq_ai/baselines.py`, `tests/test_baselines.py`, `configs/f3_baselines.yml`, `reports/f3/result.md`, `reports/f3/f3_validation.yml`.
- **Decision state remains PROPOSED / TO-EVALUATE**, not ACCEPTED.

## F4 experiment addendum — 2026-10-17 (NO ADR promoted)

- **ADR-005 stays TO_EVALUATE.** Preregistered candidates: XGBoost (shallow histogram trees) and LightGBM (shallow, restricted leaf sizes). Both were executed using the original seven F2 features and fixed fold-specific training data. Their probabilities are **not externally calibrated**. Synthetic-only Brier metrics and sample counts are recorded in `reports/f4/result.md`.
- **ADR-006 boundary correction:** Previously, F3 reserved the last 20% of **feature dates** as a final holdout but scored some development labels maturing inside that interval (1/3/5 rows, respectively, in the toy fixture). This could leak target-period information into model choice. Corrected F3 and F4 now **also** require the dev test's `target_end_session` to be strictly *before* the first holdout session. Old F3 development metrics are superseded; original validation manifest preserved with `_legacy_before_holdout_fix` suffix. F3/F4 test regressions verify this temporal boundary.
- **F4 comparison protocol:** F3 reference predictions are checksum-verified and joined one-to-one by date, label maturity, target, fold. Any mismatch fails closed. Config/feature catalog/input dataset snapshots and predictions are SHA256 fingerprinted. No testing against unseen **real** QQQ market history has been run.
- **ADR-002 data acquisition work:** A separate `nasdaq-fetch-qqq` CLI was implemented with explicit XNYS calendar validation, retention of raw versus adjusted market price series, and fail-closed provider schema checks. Tests run on synthetic vendor fixtures only, **not** verified online QQQ downloads or point-in-time revisions. No provider commercial license established.
- **Decision:** Keep all current model selections in research; do not automatically promote LightGBM, XGBoost or Logistic to live/paper execution based on synthetic scores. Profitability, risk-aware strategy and real data remain **OPEN**.


## ADR-020 — Backtest execution timing and cost-accounting policy (F5 addendum, Proposed)

**Problem:** Classification labels target `close[t]` to `close[t+h]` but forecasts are issued only AFTER `close[t]`; using `close[t]` as an executable buy would inject unrealizable fill prices. Trading return and statistical classification target are not equivalent.

**Options and trade-offs:**

1. Same-close entry: easiest but invalid without a pre-close executable order with appropriately timed signal. **Reject for this workflow.**
2. Next-open entry; next-open exit after h full sessions: conservative time-safe baseline; includes opening gaps and separates forecast accuracy from executable return. **Propose for research.**
3. Next-day VWAP or intraday execution: potentially closer to some brokers; requires verified intraday feeds, microstructure and price availability. **Defer.**
4. Closing auction/MOC: requires a decision before the submission cutoff using earlier-than-close inputs; would require a separate model and data contract. **Defer.**

**Research implementation:** F5 implements the next-open policy with fixed, symmetric fee/slippage on both sides; only long/cash, no leverage or short, fractional shares as an offline simplification. Invalid/corrupted F2/F3/F4 checksums and signals whose scheduled exit touches reserved final holdout fail closed or are skipped. Benchmark follows same execution interval and transaction-cost convention.

**Evidence:** `tests/test_backtesting.py`, `reports/f5/result.md`, `reports/f5/f5_validation.yml`. The simulation uses only fabricated OHLCV and artificial model predictions. **No real QQQ profitability demonstrated** and **no ADR approved**. Real-provider data, execution model validation, and independent economic evaluation remain prerequisites.

## ADR-021 — Pinned real-market research and source qualification

- **State:** PROPOSED / DATA QUALIFICATION OPEN
- **Context:** Artificial F2–F5 results are software smoke tests. Validating a real trading edge requires chronologically correct real QQQ market history, with audited corporate-action/adjustment conventions and data usage permissions.
- **Option A:** freely posted GitHub/Yahoo-derived data (research candidate, origin/adjustments unclear). **Option B:** independently verified licensed market vendor (stronger provenance, cost and onboarding overhead). **Option C:** multiple independently sourced price datasets (stronger error detection, provider reconciliation cost).
- **Proposal:** allow pinned, hash-checked GitHub CSV for hypothesis research, but block production and final financial promotion until source origin, commercial rights, adjusted-vs-unadjusted pricing, exact XNYS session set, and sampled quotes/dividends are independently verified. 2025–2026 remains final unscored prediction holdout while 2020–2024 development data is used to tune models.
- **Trade-off:** cheaper rapid model experiments vs serious uncertainties around price basis, data revision history and actual executable fills. Immutable GitHub bytes alone are not evidence of true point-in-time price history.
- **Evidence:** Public GitHub connector source at commit `f7e60d082b9bb1ff1532c9a467ec6a8aa8375680`, Git blob `abc978abc89bd0cda7f62fa57023e077be797c83`; 2,965 2015–2026 rows; calendar-date fingerprint matched independent XNYS. See `reports/f6/result.md`. Python full real-source F6 **NOT RUN** in this runtime due outbound networking block.
- **Acceptance:** real source obtained with matching hash, independent quote and adjustment checks, stable licensing, full Python run and separate walk-forward/holdout gating. No live brokerage execution.

## ADR-022 — Separation of adjusted research history from executable trade quotes (2026-10-17)

- **State:** PROPOSED / BLOCKER IDENTIFIED.
- **Observation:** Pinned public QQQ 2015-01-02 close `94.4627` reconciles with Yahoo *adjusted* close around `94.46`, not historical raw trading close `102.94`. Latest 2026-10-16 close `709.80` spot-checks against Yahoo and StockAnalysis. Historical adjustment convention remains partly unknown.
- **Options:** (A) trade at adjusted OHLC (REJECT as realistic execution); (B) use adjusted history for model signals, independent unadjusted OHLC plus dividends and fees for fills (PREFERRED); (C) request licensed total-return + raw-price feeds before any return reporting (PREFERRED for production).
- **Gate:** research-only backtests may be recorded with `NON_EXECUTABLE_PRICE_BASIS`. Claims of real trade profitability require verified executable quotes and audit. No live broker orders.
- **Evidence:** `scripts/market_source_audit.py`, `tests/test_market_source_audit.py`, `docs/PRICE_DATA_BASIS_AUDIT.md`, `reports/real_capital_scenarios.yml`.

## ADR-023 — Dual-source QQQ price reconciliation and cash-flow approximation

**Status:** PROPOSED / software mechanics tested; economic accuracy requires vendor audit.

- **Context:** a publicly published QQQ price file reflects dividend-adjusted history; using it as actual fill prices causes false broker-accounting claims.
- **Option A:** use adjusted OHLC for both signals and fills — **REJECTED for trade P&L**.
- **Option B:** reconstruct raw OHLC from same-date independently published raw close and adjusted close, infer dividend candidates — **CHOSEN FOR RESEARCH ONLY**.
- **Option C:** audited issuer distributions plus licensed raw price and trade-tape data — **REQUIRED BEFORE PAPER/LIVE PROMOTION**.
- **Implementation:** `src/nasdaq_ai/dual_source_backtest.py`. Immutable two-source Git blob pins, 2,516 date matches during 2015-2024, raw adjusted conversion, next-open trading, fee/slippage, candidate dividends and independent Buy & Hold.
- **Evidence:** `tests/test_dual_source_backtest.py`, `docs/ISSUE_CLOSURE_2026-10-17.md`. Earlier adjusted-price financial numbers are superseded.

## ADR-024 — Explicit infrastructure and validation gates

**Status:** PROPOSED. Outbound Python HTTPS is blocked in this hosted runtime; GitHub connector data reads are possible but do not write bytes into the local runtime.

- **Rejected:** label connected-tool data reads as a successfully executed local Python experiment.
- **Selected:** fail-closed pinned network downloader in a self-contained offline/online dual-source Python CLI and manifest, local synthetic test coverage, provenance-labeled connected-tool research reports.
- **Gates still open:** full Python real-source execution, issuer dividend reconciliation, external feed licensing, 2025-2026 final holdout, real forward paper trading.

## ADR-025 — Causal market-regime entry gate (F7R) — RESEARCH / NOT ACCEPTED

### Context
The user requires the system to adapt to changing market conditions, sometimes refraining from a trade rather than trusting a stale model. A warning cannot be guaranteed before a market change; retroactively labeled crash regimes must not be used for real-time decisions.

### Proposed policy and contract
- `RegimeDetector` consumes only adjusted returns and close prices available at the completed session `t`.
- Fixed warmup, 20/60-day realized volatility ratio, 20-day momentum and 60-day drawdown with versioned thresholds, under a frozen config (`configs/f7r_regime.yml`).
- `RiskOff` prevents *new entries* at next open; it does not rewrite model probabilities, change already-open positions or send broker orders.
- Missing regime or immature features fail closed. `2025-01-01` onward is locked for training/evaluation decisions.
- Alternative candidates for *future, separated* evaluation: HMM, Bayesian online changepoint, ADWIN/River, market-breadth and implied volatility VIX. None proven superior for QQQ by this task.

### Trade-offs
**Benefit sought:** lower drawdowns when a regime is unstable. **Cost:** missed rebound/uptrend entries and a potentially false sense of security. Detection is trailing and can react *after* an event. More detector complexity increases leakage/tuning risk.

### Evidence & decision
`reports/f7r/README.md` and `reports/f7r/external_research_2020_2024.yml`: independent GitHub-connected exploratory 2020–2024 study reduced drawdown by ~2–4 percentage points but reduced development hypothetical net profits for **all three horizons**. No proof that this adds risk-adjusted alpha. `src/nasdaq_ai/regimes.py` and synthetic tests demonstrate interface, chronology and fail-closed behavior, not real profitable operation.

**STATUS: NOT PROMOTED.** Review only after a full pinned Python run, audited vendor dividends, aligned prediction/trading targets, comparative risk-adjusted metrics and a frozen untouched holdout evaluation. Agent selection must not depend on this developmental result as validated edge.

## ADR-026 — Independent economic ledger as research release gate

**State:** PROPOSED / CODE_TESTED_OFFLINE / PUBLIC_SOURCE_RUN_PENDING (not accepted for live trading).

**Context:** Realistic dollar metrics were previously computed outside the Python codebase and mistaken for verified Python E2E runs. Adjusted OHLC must never silently substitute raw broker-executable OPEN prices. Backtest conclusions also need independent accounting verification.

**Decision:** Require exact pinned upstream files, temporal label purging and a second replay of every modeled fill, per-session equity, dividends, commissions and slippage. Reject any mismatch. Preserve a locked holdout. Write machine-readable evidence, explicitly separating offline synthetic tests from actual market-source execution.

**Trade-offs:** Additional duplicate research accounting code and IO increase maintenance cost, but detect independent cash/round-trip errors and clarify provenance. Requires upstream market data access and further official corporate-action audit; no claims of commercial vendor license or live fill accuracy.

**Implementation:** `src/nasdaq_ai/real_e2e.py`, `tests/test_real_e2e_ledger.py`, `scripts/run_verified_e2e.sh`, `.github/workflows/pinned-qqq-research.yml`. See `docs/G0_REAL_E2E_GATE.md`. No real-source Python report was produced in this sandbox.

## ADR-027 — Research evidence gates separated from production approval (G1)

**Status:** PROPOSED; code and synthetic integration tests passed; real public-market source run still blocked locally.

**Context:** 129 offline tests gave justified code confidence but not reproducible Python research results on genuine QQQ data. Old editable installations could import stale code, and a successful fake manifest could be confused with original-source evidence. Dividend ex-date accounting in the benchmark also contained an entitlement defect.

**Decision / scope:** Add `scripts/release_gate.py` which refuses a research release unless (a) the two complete original source files match immutably pinned Git blobs, (b) an actual Python-generated manifest includes unchanged SHA-256 and holdout/live exclusions, (c) all 1/3/5-session model forecast/economic results and ledgers exist, and (d) independent ledger reconciliation passed. It always marks production/live unapproved. A manual, SHA-pinned GitHub Actions runner runs unit tests, data download, E2E and gate in order; it publishes summary evidence only. Use the correct installed source checkout. Regression-test dividend entitlement and illegal signals. Preserve development versus frozen holdout separation.

**Alternatives:** Mark unit tests as equivalent to a real-market run (**rejected**); bypass data hashes or accept network-copied snippets (**rejected**); publish all public raw vendor CSVs as artifact (**rejected pending license review**); directly promote a trading model after a research PASS (**rejected**).

**Evidence:** `docs/G1_RELEASE_GATE.md`, `tests/test_full_e2e_smoke.py`, `tests/test_g1_regressions.py`, `tests/test_release_gate.py`, `reports/g1/local_gate.json`, `requirements/research-constraints.txt` and `.github/workflows/pinned-qqq-research.yml`. The passed full-pipeline fixture is **explicitly synthetic**; local gate status on real data is **BLOCKED**. Real public-market E2E cannot be claimed complete until the remote workflow actually runs and produces independently checkable hashes and financial evidence.

## ADR-028 — Verify every output artifact against the completed research manifest

**State:** ACCEPTED FOR RESEARCH CODE; tested locally; real-source research report still unavailable.

**Context:** In G1 the `real_e2e` writer stored SHA-256 digests for predictions,
trades, equity curves and regime states. But `release_gate.py` checked most files'
**existence**, not their content. A post-run edited P&L CSV could escape detection.

**Alternatives:** (A) trust the JSON `verified` flag (**rejected**); (B) check only
original input Git blob pins (**insufficient**); (C) check a closed-world set of
all expected CSVs, their sizes and their exact SHA-256 digests (**accepted**).

**Trade-off:** Adds disk reads to the release step and requires an explicit
artifact schema. Research artifact sizes are small; security and auditability
outweigh the cost. Extra/untracked files reject release rather than being hidden.

**Evidence:** `scripts/release_gate.py`, `tests/test_g2_artifact_integrity.py`,
full synthetic pipeline test. Deliberately mutated, deleted and added files were rejected.

## ADR-029 — Use after-close decision / next-open fill aligned economic target

**State:** ACCEPTED FOR G2 RESEARCH PROTOCOL, not evaluated for profitable real trading.

**Context:** F3–G1 trained `close[t] → close[t+h]` probability while the strategy
entered `open[t+1]` and exited `open[t+h+1]`. This made classification metrics
poorly aligned with economic return and made apparent model improvement unreliable.

**Options:** (A) change fill assumptions to same close (**rejected as noncausal**);
(B) keep close-to-close classifier and separately model overnight gap (**deferred**);
(C) train an execution-aligned classifier with post-cost net economic outcome
on raw opens, inferred ex-date dividends and fully matured labels (**accepted**).

**Implementation:** `src/nasdaq_ai/executable_targets.py` creates labels from
entry `open(t+1)` and exit `open(t+h+1)` with per-side fees/slippage and
inferred dividends only for overnight-entitled shares. Seven technical features
are computed exclusively from observed adjusted bars through `close(t)`.
`real_e2e.run` uses this new contract. Walk-forward trains only after label
maturity and the 2025+ final holdout remains locked. Previous financial estimates
must not be reused as outcomes of this changed protocol.

**Trade-off:** Future opens and distributions are not predictable at close(t),
so label variance can increase; this is expected economic uncertainty, not
feature leakage. Dividend candidates remain a proxy. Need point-in-time issuer
corporate actions for the next gate.

**Evidence:** `tests/test_g2_execution_target.py` plus entire offline integration suite.

## ADR-030 — Two-channel market input: immutable original-byte transfer or isolated CI

**State:** ACCEPTED AS OPERATIONAL DESIGN; GitHub CI remote run remains BLOCKED until user-approved repository exists.

**Context:** This hosted Python runtime fails raw GitHub/Yahoo HTTPS DNS. GitHub
connector can read the source in a separate tool, but cannot place those original
bytes into Python. No honest local Python research-PASS can be claimed.

**Alternatives examined:** direct `requests` (failed DNS); container download
(failed); text through the GitHub connector (works for analysis but not original
binary source materialization); loosen hashes / allow snippets (**rejected**);
accept original bytes from a legitimate offline transfer with immutable Git blob
verification (**accepted**); run existing manual SHA-pinned GitHub Actions on
user-authorized repository (**preferred**). Licensed vendor feed required later.

**Trade-offs:** Remote GitHub CI requires repository authorization and outbound
HTTPS; local original-byte import requires manual provision but works offline.
Both verify the **same exact pinned source SHA** and run the **same E2E**.
No external network or broker action is claimed. Reference:
`docs/RFC-028_G2_REAL_RESEARCH_REPRODUCIBILITY.md` and `scripts/run_g2.sh`.

## ADR-031 — Pre-registered, risk-adjusted G3 development selection (not historical-profit chasing)

**State:** ACCEPTED RESEARCH PROTOCOL / REAL-SOURCE EXECUTION BLOCKED.

**Context:** G2 had a correct deterministic research gate but did not produce risk- and probability-calibrated evidence sufficient to choose a champion. Optimizing until a backtest wins, especially over 2025+ holdout, introduces selection bias and can invalidate all reported Sharpe and return results.

**Considered:** A) optimize on final holdout until profitable (**rejected, leakage**); B) promote best ending wealth alone (**rejected, ignores risk/cost and Brier**); C) freeze six conjunctive criteria, evaluate 2020–2024 walk-forward only, use block-bootstrap multiple-comparison adjustment (**accepted research protocol**); D) declare all historical positive results commercially deployable (**rejected**).

**Implementation:** `configs/g3_protocol.yml`, `src/nasdaq_ai/g3_metrics.py`, `scripts/g3_cli.py`, tests and machine-readable `knowledge/g3_experiments.yml`. Records annual results, conventional Sharpe/Sortino, ECE/ROC-AUC/Brier, trade profit-factor, evidence gates and candidate pass/fail. **No model is approved for capital.**

**Trade-off:** This conservative protocol may reject some strategies that could have been profitable. That is preferable to false discovery; validation uncertainty and changing market regimes remain unresolved.

## ADR-032 — Continuous learning remains proposal-only until real-sourced candidate and holdout/paper gates

**State:** PROPOSED / IMPLEMENTATION NOT AUTHORIZED.

**Decision:** Do not call a model 'Champion' or enable automated retraining/promotion until a verified real-source evaluation, a one-time sealed 2025+ holdout and forward paper trading pass criteria. Future versioned registry may use local append-only YAML or MLflow; require dataset/feature/model hashes, mature labels, rollback and manual approval. MLflow aliases can support versioned Champion/Challenger after the evidence foundation is ready. See `https://mlflow.org/docs/latest/registry/`.

**Trade-off:** Slower path to automated agents versus durable evaluation integrity. Phase F8 is NOT started merely because an interface for candidate criteria exists.

## ADR-033 — No model promotion from unverified cross-runtime backtest previews

**Status: ACCEPTED RESEARCH SAFETY RULE / NO FINANCIAL APPROVAL.**

**Context:** Original-byte-pinned Python G3 remains blocked by unavailable files. A separate GitHub-connector JS exploratory model showed h5 logistic development net PnL above B&H, but weak ROC-AUC, inferior Brier and non-significant bootstrap superiority.

**Decision:** Store results with explicit `EXPLORATORY_NOT_PINNED_PYTHON` provenance; reject candidate, preserve sealed 2025+ holdout. No Champion, paper trade, autonomous retraining or financial PnL validation follows from this analysis alone.

**Trade-off:** Faster suggestive research versus absence of byte-identical sklearn reproduction; prefer reject/iterate on *data integrity and evidence*, not repeatedly search for a profitable backtest. See RFC-033.

## ADR-034 — Correct two-sided familywise Bonferroni interval in G3 bootstrap

**Status: ACCEPTED CODE CHANGE; PYTHON SYNTHETIC QA PASSED.**

**Context:** The interval reported as two-sided familywise 95% had used `alpha/comparisons` on each tail, under-correcting for two-sided multiplicity.

**Decision:** Use `alpha/(2*comparisons)` per tail. Return explicit `tail_probability`, `confidence_coverage_familywise`; exercise regression tests. Do not retroactively relabel uncorrected JS intervals as final.

**Trade-off:** Wider confidence intervals and fewer false-positive promotions at expense of reduced power. This is consistent with a conservative release protocol.


## ADR-035 — Strict phase promotion: G3 remains open until market evidence passes

**Status: ACCEPTED PROCESS CORRECTION / G3_OPEN_BLOCKED.**

**Problem:** The project used the label G4 for supplementary JS market exploration while G3 original-byte Python execution had not passed. A count of unit/synthetic tests was presented too closely to evidence of a validated real-market strategy.

**Decision:** Treat all G4-labeled research artifacts as *G3 exploratory appendices*; never infer G3 completion, statistical advantage, a model Champion, or F8 authorization from synthetic software tests or source reads within a separate JavaScript runtime. Require the exact G3 original-byte Python and statistical release gates. Record failed results without outcome chasing or repeated use of the sealed holdout.

**Alternatives:** (a) treat each new experiment as a new phase (rejected: inaccurate milestones); (b) waive exact input hashes and assume JS/Python parity (rejected: irreproducible); (c) maintain G3 OPEN, keep all exploratory evidence labeled and test runtime failure as an explicit blocker (accepted).

**Trade-off:** Slower apparent progress versus auditability, honest evidence and less selection bias. Statistical significance cannot be guaranteed by engineering effort or repeated testing.

**Evidence:** `docs/G3_REOPENED_CORRECTIVE_AUDIT.md`; `reports/g3/g3_evaluation.json` and the exit-code-2 negative-control run.

## ADR-036 — Verified source acquisition at the data boundary

**Status:** PROPOSED / LOCALLY_TESTED; G3 DATA GATE NOT PASSED

### Context

The Python sandbox blocks outbound DNS to GitHub, while the linked GitHub connector can read immutable repositories but cannot transfer the full original CSV byte files to the sandbox. Unit tests alone cannot prove real market data execution.

### Decision

Use immutable Git commit URLs and Git blob SHA-1 verification for both original sources, with two transport implementations (raw HTTPS and GitHub REST contents/base64), atomic persistence, SHA-256 receipts, and an isolated one-command internet-host runner. Fail closed on missing, truncated, changed or stale data and prevent automatic promotion to later phases.

### Alternatives / trade-offs

Direct sandbox Python HTTPS is blocked; connector-only JS avoids network but does not certify Python execution; relaxing SHA or substituting synthetic CSV would invalidate the gate; moving the job to an internet-connected computer preserves source identity but requires that environment.

### Acceptance evidence

Six new hermetic data bootstrap tests, 173 tests total, verified upstream blob SHA values from connector. **External download and complete real Python G3 have not yet run successfully.** See RFC-036.
## ADR-037 — Explicit trusted CA roots without relaxing pinned-source integrity

**Status:** IMPLEMENTED / HERMETIC TESTED; LIVE MAC DOWNLOAD USER-REPORTED SUCCESS.

**Context:** macOS Python 3.13 successfully installed dependencies but its stdlib HTTPS GitHub downloads failed with `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate` for raw and REST API. Prior sandbox DNS failure is a different issue.

**Decision:** Declare `certifi` dependency and pass `ssl.create_default_context(cafile=trusted_ca_bundle())` to stdlib `urlopen`, with mandatory certificate and hostname verification. Permit only explicitly approved PEM overrides via `G3_CA_BUNDLE` or `SSL_CERT_FILE`. Preserve full-source Git blob SHA and persisted SHA-256 checks, no synthetic replacements.

**Alternatives / trade-offs:** Environment-only `SSL_CERT_FILE` is the simplest immediate workaround; code default avoids recurring per-command configuration; python.org `Install Certificates.command` is interpreter-specific; custom corporate CA supports inspected networks when approved; disabling TLS verification is rejected categorically.

**Evidence / gate:** original macOS SSL failure followed by a user-supplied successful two-source SHA receipt, negative/positive TLS tests and full repository regression tests. Mac Python subsequently blocked at missing `libomp.dylib`, not TLS. Does not imply G3 financial validation. See RFC-037 and RFC-038.

## ADR-038 — Preflight required native boosting runtimes on the target host

**Status:** ACCEPTED RESEARCH ENGINEERING / USER MAC EXECUTION PENDING.

**Context:** After exact pinned QQQ data sources passed SHA verification on the user's Apple Silicon Mac, G3 failed at `import xgboost` because `/opt/homebrew/opt/libomp/lib/libomp.dylib` was missing. The Python package had been installed successfully, but macOS's native OpenMP library was not. The downstream release gate correctly remained blocked, but only after starting the research workload.

**Decision:** Keep all three frozen model candidates mandatory; introduce an explicit `sklearn`, `xgboost`, `lightgbm` native-loader preflight into `scripts/one_command_g3.sh` before data and model steps. Record the result as `reports/g3/native_preflight.json`. Recommend `brew install libomp` on macOS arm64 as the correct missing system dependency; never silently skip XGBoost, downgrade evaluation, mutate linker paths or turn a failed import into a green G3 gate.

**Trade-off:** An explicit platform dependency is less portable than a pure-Python installation, but earlier diagnostics, a stable model comparison family, and consistent evidence outweigh that drawback. A pinned Conda toolchain may be evaluated separately if Homebrew is unavailable.

**Evidence:** user-provided actual macOS XGBoost dyld error, regression coverage in `tests/test_native_preflight.py`, and RFC-038. Original-byte market evaluation and statistical superiority remain **NOT VERIFIED**.

## ADR-039 — Versioned full-project research master with immutable evidence

**Status:** ACCEPTED DOCUMENTATION ARCHITECTURE / GIT REMOTE NOT CONFIGURED.  
**Date:** 2026-10-17.

**Context:** NASDAQ AI software, original model experiments, research-source receipts, Python runs and decision history have previously been handed off in fragmented archives. Risk: irreversible loss, overwrites, stale synthetic-vs-real status, and source/profit provenance mismatch.

**Decision:** Deliver each handoff as a complete standalone versioned release containing the executable Git project, the canonical `knowledge/master/` dataset, append-only research results, separate actual Python evidence files and independent audit, all recovered previous release archives/reports, and SHA-256 manifest. Future releases must preserve past artifacts verbatim and append a new release event. Current model Champion remains unselected.

**Trade-offs:** Package is larger and requires explicit archival maintenance, but is inspectable without access to the original assistant runtime. Git version-control works for code/docs; large binary artifacts should eventually use Git LFS or release assets, not mandatory tracked blobs. No automatic updates across ChatGPT sessions without a persisted destination or reuploading the latest master ZIP.

**Evidence:** `docs/RFC-039_CANONICAL_MASTER_RESEARCH_RELEASE.md`, `knowledge/master/master_index.yml`, `knowledge/master/development_model_scorecard.yml`, and uploaded user G3 ZIP. The original input source CSVs are absent and are not claimed present.
## ADR-040 — Matured prior-fold probability calibration with immutable G3 evidence

**Status:** ACCEPTED FOR G3.1 RESEARCH ONLY; NO MODEL PROMOTION. 2026-10-18.

**Problem:** The frozen G3 2020–2024 Python research run has valid original-byte provenance and outputs but all nine model/forecast combinations failed candidate gates. Post-hoc pooled calibration could leak current-test-year outcomes. The original two market source CSVs are absent from the master and cannot be assumed present when doing new trade execution research.

**Decision:** Preserve the exact original G3 run and its frozen decisions. For G3.1 only, preregister a *prequential*, annually advancing probability diagnostic: fit Platt/Isotonic/shrinkage on strictly prior out-of-fold 2020 onward forecasts whose targets matured **before** the test year; evaluate 2021–2024 on identical sessions against original raw and unconditional control. Include an untrained equal-weight ensemble comparator. Keep original fee/slippage threshold frozen; do not claim any changed-signal economic metrics without a new replay on original pinned raw bar data. Do not load 2025+.

**Trade-offs:** Annual adaptation reacts more slowly than within-year retraining but eliminates same-year outcome leakage. Isotonic is flexible yet data-hungry. Sigmoid is constrained but cannot create signal ranking. Shrinkage trades discrimination for stability. Preserving a negative result (no calibration method beat the unconditional baseline on Brier) is more honest than selecting a winning metric after the fact. Repeated development exploration is not new unseen confirmation.

**Alternatives rejected:** Pooled same-year calibration; relabeling expected returns after seeing test outcomes; generating hypothetical P&L from original model's historical trades after modifying signals; scanning 2025–2026 holdout for a positive result; changing the frozen G3 protocol retrospectively.

**Evidence:** `docs/RFC-040_G3_1_PREQUENTIAL_CALIBRATION.md`, `docs/G3_1_RESEARCH_REPORT.md`, `configs/g3_1_protocol.yml`, `reports/g3_1/prequential_calibration/g3_1_results.json`, `knowledge/master/g3_1_experiments.yml`, `tests/test_g3_1_diagnostics.py`.

## ADR-041 — Separate executable-ledger economic shadow replay from source-pinned feature ablation

**Status: ACCEPTED RESEARCH ENGINEERING / NO MODEL PROMOTION.** 2026-10-18.

**Context:** G3.1 left re-calibrated probabilities without execution-based trading economics; Master v1.1.0 lacks original 2015–2024 vendor CSV bytes needed for new ML feature ablations. Reusing 2020–2024 G3 development outcomes creates selection bias if framed as unseen confirmation.

**Decision:** Keep G3 open. Freeze an eight-subset/three-model/three-horizon purged five-fold feature ablation and provide an exact-original-byte Mac runner that fails closed without verified hashes. In this environment, use only independently double-replayed *historical economic shadow checks*, backed by SHA-sealed pre-existing G3 equity ledgers and G3.1 forecasts. Preserve original forecasts and reports unchanged, make any dividend residual inferred from prior Buy & Hold marks explicit, tag all runs `DEVELOPMENT_ONLY`, and never promote a Champion from reused Development results.

**Trade-offs:** Reconstructing an economic price/estimated-dividend series from earlier results allows valid **conditional** stress analysis but is not independent vendor-source verification; insisting on original files for feature training slows apparent progress but prevents unverifiable ablation claims. Increased fees/slippage may reveal fragile historical gains but do not eliminate selection bias. Five annual folds and frozen feature groups offer causal evaluation with high runtime on macOS.

**Rejected:** Synthetic data reported as real feature importance; unconstrained threshold search; bypassing source SHA; opening 2025+ holdout; starting Continuous Learning before an evidence-qualified model.

**Evidence:** RFC-041; `configs/g3_2_protocol.yml`; `reports/g3_2/economic_stress/`; `knowledge/master/g3_2_experiments.yml`; Mac runner `scripts/one_command_g3_2.sh`.
## ADR-042 — Require exact reconciliation contract and E2E successful-path coverage

**Status:** ACCEPTED (engineering hotfix only); G3 still OPEN. **Date:** 2026-10-18.

**Context:** After authenticated user-side original QQQ downloads succeeded, G3.2 crashed on `adj,exec_=reconcile(a,b)`: `reconcile()` returns three items. Previous tests checked fail-closed missing data but did not invoke real `run()` on valid parsed source shapes.

**Decision:** Preserve the mature three-result reconciliation interface. Unpack the adjusted data, executable data **and audit metadata** at G3.2's call site; include the audit in the JSON output. Add a first-class synthetic E2E runner regression verifying feature engineering, five purged annual folds, three mandatory model families and three session horizons. Keep Git SHA verification on unmodified source inputs, no holdout access and model promotion disabled.

**Trade-offs:** Larger integration tests are slower and synthetic prices cannot prove model quality or market-source correctness. They are necessary to catch contract drift that unit-only missing-input tests miss. Do not hide the audit by slicing the result, or modify the mature upstream API because a downstream call-site is wrong.

**Alternatives rejected:** mutate `reconcile` to two values; ignore third return; mock entire G3.2 run; disable pinned hashes in production; turn a synthetic passing test into a real financial claim.

**Evidence:** RFC-042, `tests/test_g3_2_reconcile_integration_regression.py`, user's `ValueError` log, local test results. User's corrected pinned-QQQ G3.2 run remains **PENDING**.

**Release format note:** For v1.2.1, the separately preserved v1.2.0 full ZIP is referenced by external Library path and verified SHA receipt rather than included again as an entire nested ZIP. All project source, research reports, knowledge files and Git history remain present in v1.2.1.
## ADR-043 — Keep G3.2 feature-ablation findings exploratory and evidence-addressable

**Status:** ACCEPTED FOR EVIDENCE HANDLING, NOT MODEL APPROVAL.

### Context

72 fully source-verified QQQ development ablations were run on the user's Mac. The uploaded file supports independent forecast metrics but omits detailed per-variant ledgers and equity curves. Historical DEV has already been inspected. The reported 1,500-sample block bootstrap cannot accurately estimate the required 72-test extreme familywise quantiles.

### Decision

Preserve the immutable original ZIP, all 72 prediction files, recomputed metric audit, complete variant scorecard and parent master evidence. Treat all ablation results as hypothesis generation only. Do not nominate a production champion, do not access the 2025+ holdout, and do not activate Continuous Learning based on this result. Future economic certification requires trade/equity ledgers, exact execution data and preferably prospectively collected data.

### Trade-offs

More conservative promotion and extra validation effort, but minimizes false discovery, retrospective cherry-picking and unverifiable financial claims.

### Follow-up

Add release-time evidence contract requiring all ledgers/equity, improve statistical inference capacity/design, verify raw-vs-adjusted price and dividend vintage. See RFC-043.
## ADR-044 — Approve secondary G3.3 economic consistency audit, not market-edge promotion

- **Date:** 2026-10-18
- **Status:** ACCEPTED — RESEARCH AUDIT; NOT CHAMPION CERTIFICATION

## Decision

For 72 frozen user-mac development ablation forecasts, require original forecast SHA agreement, derived executable 2020–2024 opening prices and estimated dividend proxies recovered from previously audited 18 G3 portfolios, explicit public pinned-source ex-date anchors for uncovered 2023-12-18, and three separate portfolio-accounting calculations. Export complete per-variant ledgers and mark/equity curves for further audit. Perform a simultaneous 72-way resampling uncertainty screen (10,000 reps, 10/20/40 session blocks) but **never promote a Champion based on repeatedly analyzed Development data**. Keep 2025+ holdout closed.

## Why and alternatives

Prior G3.2 evidence lacked per-variant transaction ledgers and could not be independently audited. Original source bytes are still absent from Master, so secondary price derivation is explicitly *not* raw market-data verification. Using missing-date dividends=0 was rejected after discovering a ~$0.808/share 2023-12-18 event in pinned source data. An enormous Bonferroni quantile estimated from 1,500 resamples was rejected as numerically weak. Selecting the apparent best of 72 was rejected due to selection bias.

## Implementation and verification

See `docs/RFC-044_G3_3_SECONDARY_REPLAY_MULTIPLICITY.md`, `docs/G3_3_FINAL_ECONOMIC_AND_STATISTICAL_AUDIT.md`, `scripts/g3_3_secondary_economic_audit.py`, `reports/g3_3/g3_3_secondary_audit.json`, and `tests/test_g3_3_secondary_economic_audit.py`. G3 engineering audit is completed but statistical Edge remains NOT CONFIRMED; no Champion, no final holdout, no live orders and no automated self-training.
## ADR-045 — End retrospective Champion search, use frozen prospectively logged shadow challenger

**Date:** 2026-10-18. **Status:** ACCEPTED FOR RESEARCH INFRASTRUCTURE, NOT MODEL APPROVAL.

**Context:** 72 development variants, cost sensitivity and 72-way familywise tests failed to support positive selection; repeated reuse of the same DEV cannot provide independent evidence. Historical 2025–2026 holdout remains sealed by previous authorization.

**Decision:** Declare an evidence-backed **NO-GO** for model promotion on the existing record; freeze exactly one `logistic/h3/drop_return_5d` as `SHADOW_CHALLENGER` trained only on SHA-verified pre-2025 labels, and require a new after-freeze trading-session market data feed for any prospective prediction. Write immutable local hash-chain JSON prediction events. Disable auto-trades, automatic model promotion, and automatic retraining. Keep the old economic reports, forecasts, RFCs and ADRs unchanged, and add a machine-readable release gate.

**Trade-offs:** High clarity and prevention of retrospective cherry-picking, at the expense of waiting for prospective evidence; using a model selected from heavily reused DEV is permitted only as an *explicitly biased hypothesis*, not certification. New supplier data can have adjustment-vintage differences; the shadow code is no broker fill engine. This release only establishes the research workflow.

**Rejected:** Claim statistical success from p≈0.827, retrospective backfill as “forward” validation, bypass pinned source hashes, or replace old datasets.

**References:** RFC-045, G3.3 financial audit, config G3.4, shadow-forward source and tests.
## ADR-046 — Prospective reward/penalty model priority without automatic promotion

**Status:** ACCEPTED FOR RESEARCH INFRASTRUCTURE ONLY, NOT TRADING APPROVAL. 2026-10-18.

**Context:** User requires models to earn rewards for useful forecasts/decisions and penalties for poor outcomes, with priority granted to models with higher verified rewards. Current models are Logistic, XGBoost and LightGBM; future Random Forest is not yet implemented.

**Decision:** Implement per-horizon, forward-only, settled-result scorekeeping with probability quality and net-economic opportunity reward; bounded exponentially-decayed weights; equal weight until 30 common matured sessions; immutable SHA-sealed local observations; broker orders and automatic promotion disabled.

**Trade-offs / rejected alternatives:** Winner-takes-all P&L and same-period retrospective rewards risk overfitting; comparing 1/3/5-day reward directly is invalid; bandit/RL with live money and auto-promotion are postponed until independent evidence. See [ADR-046](adrs/ADR-046.md), [RFC-046](RFC-046_PROSPECTIVE_REWARD_PENALTY_ENSEMBLE.md), synthetic tests and `knowledge/master/g3_5_reward_policy.yml`.

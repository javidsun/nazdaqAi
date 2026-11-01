# RFC-045 — Close the DEV research decision and enable safe prospective shadow evidence

**State:** DECIDED — engineering accepted, trading/model promotion not approved. 2026-10-18.

## Problem and evidence

G3.0–G3.3 includes 9 source-pinned Python model/horizon reports, 45 probability calibration contrasts, 72 historical feature-ablation trials, 72 secondary independent ledger/equity replays, and 10,000-resample simultaneous bootstrap across 72 trials (block sizes 10, 20, 40). The same DEV 2020–2024 data were inspected repeatedly. At block 20, exploratory familywise max-test p≈0.8267 and 0 of 72 candidate lower bounds exceed 0. There is **no eligible Champion** under the frozen development rules; this is the final **NO-GO** promotion decision for the currently observed evidence. This statistical result does NOT imply no possible QQQ predictability in future.

## Real options and trade-offs

| Option | Benefit | Cost / bias | Decision |
|---|---|---|---|
| Continue 72+ tweaks and thresholds on 2020–2024 | May improve apparent in-sample returns | Adaptive multiple-testing/data snooping; no fresh confirmation | REJECT |
| Declare best +$23,307 XGBoost a winner | Fast dashboard success | Unproved calibration, familywise p and cost-vintage concerns | REJECT |
| Score final 2025–2026 holdout now with repeatedly selected strategies | Immediate extra historical numbers | Spends single-use unbiased benchmark on a nonqualifying adaptively selected strategy, contrary to locked holdout policy | DEFER — explicitly remains SEALED |
| Automatically retrain and promote | Software automation | Self-reinforcing selection bias; no qualified Champion | REJECT |
| Freeze ONE transparent shadow challenger, record ONLY new future signals | Supplies genuinely prospective audit trail and reproducibility while keeping all prior datasets | Needs real future observations and trustworthy execution/fee/dividend audit; no immediate profits | ACCEPT RESEARCH INFRA |

## Model and cutoff

Single **shadow-only** candidate: Logistic Regression, 3 trading sessions, excluding `return_5d`, fixed threshold 0.60 and C=0.1; selection explicitly admits earlier 72-way exploratory inspection. Training **only** on original SHA-verified data with *matured labels no later than 2024-12-31*. Model scaler parameters and logistic weights serialized in human-readable canonical JSON with SHA-256. Forward predictions cannot be recorded retroactively; first permissible date 2026-10-19 (not necessarily first actual usable observation). A fresh adjusted OHLCV market CSV with XNYS calendar verification and provenance is a mandatory input. Journal events are immutable by convention and chained by SHA-256. Hash chain is tamper-evident in casual/local settings but not a cryptographic external timestamp or an independent service signature; an adversary with full filesystem write access can rewrite the chain and inputs. Use git remote/object storage with retention/WORM controls to strengthen it.

## Software contract and risks

The `shadow_forward.py` module does **not** place orders, call a broker, score 2025–2026 historical strategy returns, auto-promote or auto-learn. Existing G3.3 secondary financial audit remains valid **conditional** on estimated cash dividends and price-vintage differences. A fresh live feed is not available in the current isolated assistant runtime. The code is testable with synthetic future sessions; that is not forward performance evidence. Authentic prospective shadow P&L requires a future-run data capture, a separate execution/market-event journal, and predeclared economic-statistical acceptance. The freeze script runs on the Mac where pinned original source files exist.

## Evidence / implementation

`src/nasdaq_ai/shadow_forward.py`; `configs/g3_4_shadow_protocol.yml`; `scripts/one_command_g3_4_shadow_freeze.sh`; `tests/test_g3_4_shadow_forward.py`; `reports/g3_4/final_research_decision.json`; `knowledge/master/g3_4_experiments.yml`; `docs/ADR_REGISTER.md#adr-045`.

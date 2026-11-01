# RFC-028 — G2 trustworthy real-market execution evidence

**Date:** 2026-10-17  
**Status:** Implemented for local software integrity; **real pinned-market run NOT EXECUTED**.  
**Scope:** Research-only QQQ, horizons 1/3/5 sessions, 2015–2024 development, 2025+ reserved holdout.

## Problem and source of disagreement

Earlier reports treated several distinct statements as equivalent:

1. GitHub connector can read publicly published QQQ CSV text.
2. Python in the hosted container can download those source **bytes**.
3. Full Python model pipeline has trained and replayed on **those bytes**.
4. Simulated gains prove economically realizable, live profitable trades.

Only (1) has been demonstrated via connected research tools. Python `requests`
failed with `NameResolutionError` for pinned GitHub raw CSV and Yahoo endpoints.
A separate container download attempt also failed. **None of those failures is
proof that the sources do not exist.** No local source CSV is available and the
research gate must remain `BLOCKED` until the actual source bytes arrive.

## Solutions attempted and trade-offs

| Choice | Attempt / evaluation | Advantages | Risk / decision |
|---|---|---|---|
| A. `requests` to raw GitHub / Yahoo inside Python | Attempted, DNS refused | Direct and simple | **Unavailable in this runtime**; do not invent successful execution |
| B. Download tool against viewed GitHub URLs | Attempted, failed or disallowed | Could save original bytes | **Unavailable**, not evidence of completed data ingestion |
| C. GitHub connector `fetch` / `fetch_file` | Verified accessible in chat; both CSVs publicly readable | Read-only provenance and independent price spot-checks | Tool text cannot be automatically mounted as original container bytes; cannot satisfy SHA gate |
| D. Local file transfer (`--adjusted`, `--raw`) | Implemented, original full Git blob pins unchanged | Air-gapped, portable, highest integrity if original bytes provided | Requires original files from external environment; **still pending** |
| E. User-authorized GitHub Actions runner | Workflow implemented, GitHub actions pinned to commit SHAs | Internet, isolated runner, reproducible E2E report with source hash checks | No project repository supplied, not pushed or executed. `workflow_dispatch` file must first be on default branch per GitHub docs |
| F. Loosen hashes, use truncated samples or synthetic sources as "real" | Rejected | Would appear to make Gate green | **Destroys provenance** and permits misleading financial claims |
| G. Licenced vendor data with point-in-time corporate actions | Future preferred for capital-sensitive decisions | Audited fills, dividends, corporate-action policy, contractual provenance | Cost and integration time; not equivalent to third-party GitHub data |

## Correctness defects found and changes

### 1. Output file digest verification gap — fixed

G1 wrote `artifact_sha256` receipts but Gate only checked CSV *presence*.
G2 requires the exact declared set of all per-horizon predictions, trades,
equity and regime-state CSVs, and recomputes SHA-256 from the actual file bytes.
A missing, additional, modified or wrong-digest output fails closed.
It also rejects NaN/Infinity and materially inconsistent capital arithmetic.

### 2. Prediction horizon versus trading fill — fixed in G2 research path

Legacy supervision predicted `close(t+h) > close(t)` while buying at
`open(t+1)` and selling at `open(t+1+h)`. The model's loss did not represent
an economically executable target. G2 trains with a new **execution-aligned** label:

- **features:** only bars completed at `close(t)` and prior;
- **entry:** raw market `open(t+1)` including fee/slippage;
- **exit:** raw `open(t+1+h)` net of exit fee/slippage;
- **dividend entitlement proxy:** ex-dates `t+2` through `t+1+h` (held overnight), NOT the entry open;
- **target availability:** at/after completion of `open(t+1+h)`, and fold training includes only labels with `maturity < fold_start`;
- **2025 onward remains untouched and unscored**.

We do NOT silently rewrite earlier exploratory dollar values with these new
labels: all models must be retrained and economically replayed before comparison.
The dividends remain estimated from third-party adjustment ratios and not fund-audited.

## Accepted scope versus remaining science

The offline Python E2E test runs all five model implementations and three horizons,
with pinned *synthetic-test* overrides that never alter production source constants.
This establishes module interoperability, never an edge on real QQQ.

The real Research Gate may become `PASS_PINNED_PUBLIC_RESEARCH_ONLY` only with
original two CSV byte streams, a freshly trained Python E2E report, verified
artifacts and ledger, and untouched holdout. It is **not** production approval.
For production/paper: need independently verified dividend dates and actual
pay-date cash timing, licensed or appropriately permissioned raw quotes,
contract-appropriate spread/slippage, point-in-time data and forward evaluation.

## Running the same Gate in either environment

```bash
python -m pip install -e '.[dev,boosting,market]'
# On an HTTPS-enabled runner:
bash scripts/run_g2.sh --download
# Or if original pinned files were securely copied into this machine:
bash scripts/run_g2.sh --adjusted /path/to/QQQ_adjusted.csv --raw /path/to/QQQ_raw_adj_close.csv
```

These are implementation instructions, not claims that a remote run occurred.
For GitHub Actions manual trigger, push the source to the user-approved repo's
default branch and run `.github/workflows/pinned-qqq-research.yml` in Actions.
Source citation: [GitHub Actions: manually run a workflow](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

## Locally reproduced G2 QA result

In the current Python runtime **156 of 156 offline tests pass** (including the
full synthetic E2E, failure diagnostics and edited-CSV attack). Independent
knowledge YAML/mirror validation passes. The attempt with unavailable source
files exited code `2` and emitted `reports/g2/local_attempt/g2_gate.json`
with `BLOCKED`, `missing_source_adjusted`, `missing_source_raw_close`,
and `missing_real_python_e2e_report`. This is the **correct** result, not a
market-data PASS. No original pinned sources, full real Python model P&L,
GitHub remote workflow run or economic profitability proof are present.

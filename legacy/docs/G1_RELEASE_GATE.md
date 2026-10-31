# G1 — Fail-closed research execution gate (2026-10-17)

## Scope and current verdict

This is a **public-data RESEARCH release gate**, not approval of a trading strategy, broker connectivity, licensed-market-data use, financial return reproducibility, or production deployment.

- `G1 code/integration`: **PASS** on this machine, using deterministic generated OHLCV. All three horizons, all five forecast methods, next-open simulation, regime gating, two independent ledgers and evidence-checking code actually ran in Python.
- `G1 pinned public-market E2E`: **BLOCKED** in this machine. Neither of the **original** immutable upstream market CSV files has been mounted. The Python process cannot resolve raw.githubusercontent.com because the environment allows only controlled package network traffic. The connected GitHub read capability is not equivalent to saving exact bytes in this Python process.
- `Live/production`: **BLOCKED** irrespective of a research gate PASS. Commercial market data rights, point-in-time vintage, actual unadjusted broker OHLCV, issuer corporate actions/pay dates, walk-forward out-of-sample edge, broker costs, and forward paper trading have not been proven.

The release manifest is `reports/g1/local_gate.json`. `scripts/release_gate.py` intentionally returns **exit code 2** when the real pinned sources or independent audit evidence are missing. The manual `.github/workflows/pinned-qqq-research.yml` is **committed locally only**, not pushed to a repository or executed remotely.

## Evidence levels (do not collapse them)

| Gate | Acceptance | Current |
|---|---|---|
| Unit | `python -m pytest -q` with package installed from the correct checkout | PASS; 139 tests |
| Integration | Two synthetic CSVs; full `real_e2e.run` exercising all 5 models × all 3 horizons, 2020–2024 expanding folds; compare independent ledgers | PASS, synthetic only |
| Tamper | Change vendor file after report; G1 checks Git blob and SHA-256, refuses publication | PASS on synthetic fixture |
| Calendar | Full input dates checked against exchange `XNYS` before real Python run | IMPLEMENTED / synthetic test PASS |
| Vendor source | Original complete CSV bytes downloaded by runner and pinned SHA-1/SHA-256 verified | **NOT EXECUTED IN THIS ENV** |
| Python research E2E | Original sources plus full model runs, forecasts, transaction ledgers, audit and report | **NOT EXECUTED IN THIS ENV** |
| Economic audit | Verified official dividends, execution fills, bid-ask spreads, total-return methodology | OPEN |
| Holdout | 2025–2026 predictions scored only after final strategy preregistration | LOCKED / NOT SCORED |
| Live trading | Broker, credentials, risk limits and forward paper | NOT IMPLEMENTED |

## Reproduce on network-enabled Python (from the project root)

Requirements: Python 3.11+, outward HTTPS to pinned public GitHub raw URLs, pip packages; do not add broker secrets. The version commitments in `requirements/research-constraints.txt` pin direct dependencies but are **not** a hash-locked transitive lockfile; the CI step additionally archives `pip freeze`.

```bash
python -m pip install -c requirements/research-constraints.txt -e '.[dev,boosting]' requests exchange-calendars
python -m pip check
python -m pytest -q
python scripts/knowledge_cli.py validate
python -m nasdaq_ai.real_e2e --download --output reports/f8/real_run
python scripts/release_gate.py --report reports/f8/real_run/python_real_e2e.json --output reports/g1/release_gate.json
```

The E2E command checks both upstream Git blob SHA-1s **before** parsing; G1 re-reads sources from disk and verifies their Git blob IDs and SHA-256 against the JSON run. It checks complete result folders for every model/horizon, verifies SHA-256 receipts of EVERY generated CSV, and insists on accounting-agreement flags. Tests tamper with both an input and an output CSV and confirm release refusal. The manual workflow performs the same sequence and uploads **only** the summary, not raw third-party prices or full transaction CSVs.

**Do not open the holdout simply because the automated test suite passes.** Target alignment remains unresolved: label `close[t] → close[t+h]` versus economically executable transaction `open[t+1] → open[t+h+1]`. A new trade-aligned label and cost/benefit controls must be specified and frozen before the single independent holdout run.

## Corrected failure modes in G1

1. `buyhold` previously credited dividend on the **same ex-date opening** on which the holding was first purchased. Fixed: economic entitlement applies only to shares held from *before* the ex-date; new unit regression verifies this. Historical provider dividend inference remains a proxy.
2. Simulated strategies formerly accepted `NaN`, infinite, out-of-range probabilities or unordered forecast rows. Both principal and independent ledgers now reject them rather than defaulting to a misleading position.
3. Missing a trading day in both data sources would not be caught by pairwise equality alone. The real E2E now explicitly validates the full adjusted feed against XNYS before joining.
4. An editable install from a previous checkout can cause false green/red test reports. Tests must run against an installed/current checkout; locally reinstalled the current code and confirmed its module path. GitHub CI checks out and installs the same commit.
5. A JSON containing `verified=true` is **not** standalone proof. The release gate revalidates local source bytes, report source fingerprints, exact output inventory and independent-replay flags. A test artificially edits the file and confirms fail-closed behavior.

## What G1 does NOT demonstrate

No actual real-market Python capital outcome was produced here; prior development return estimates stay exploratory and must not be relabeled. The new `buyhold` ex-date correction can change reported benchmark dollars, so all prior dollar values are **superseded for final reporting** until a pinned-source Python rerun. No profit guarantee is possible. Distinct public GitHub repositories may still share a price vendor, and historical adjusted OHLCV is retrospective rather than a true as-of snapshot.

## Remote operational dependency

User must identify the **target GitHub repository** (and authorize connecting/creating a branch there) or run the commands on an internet-enabled computer. Merely creating a local Git commit does not push or execute GitHub Actions; do not claim remote CI PASS without a run URL and summary artifact.

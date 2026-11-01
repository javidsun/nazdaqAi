# RFC-036 — Unblock pinned QQQ byte acquisition before G3 (OPEN)

**Date:** 2026-10-17  
**Status:** IMPLEMENTED_AND_HERMETIC_TESTED; INTERNET_EXECUTION_NOT_YET_VERIFIED  
**Gate:** G3 remains BLOCKED until exact source bytes + actual Python run succeed.

## 1. Problem / definition of done

The Python sandbox cannot resolve `raw.githubusercontent.com` or `github.com` (DNS error). The GitHub connector can read both original source CSVs, and independently returned their expected Git blob SHA-1s. However, the connector does not expose a destination file in the Python sandbox. Do not mislabel connector-side calculations or synthetic tests as an authenticated Python G3 run.

G3 data bootstrap is complete **only when** BOTH complete historical vendor files exist on disk and Git blob hashes match exactly:

| Input | Upstream immutable ref | Expected Git blob SHA-1 |
|---|---|---|
| Adjusted OHLCV | `riverfjs/notification@f7e60d082b9bb1ff1532c9a467ec6a8aa8375680` | `abc978abc89bd0cda7f62fa57023e077be797c83` |
| Raw and adjusted close | `gitacoco/Allocast@aedf2e6b57367731959072e242ef22e205d2505b` | `9b6f7f329008cba6790efd1a66af81e866306322` |

Byte verification here establishes *repository immutability*, **not** correctness, vendor licensing, point-in-time vintage, or audited fund distributions.

## 2. Attempt log and trade-offs

| Strategy attempted | Actual observed outcome | Trade-off / decision |
|---|---|---|
| Python `requests` HTTPS | `socket.gaierror` from DNS disabled in the Sandbox | REJECT as current transport; do not retry endlessly |
| Python `urllib` DNS | same network restriction | REJECT in current sandbox |
| Container-managed direct download | rejected because file was not indexed as a viewed resource; linked web open was cache miss | NOT AVAILABLE here; do not claim successful |
| GitHub connector `fetch_file` at pinned SHA | SUCCESS retrieving both entire UTF-8 contents and exact expected Git blob SHA-1 | ACCEPT for external source identity evidence; does *not* mount into Python |
| JavaScript exploratory backtest over connector content | computed, but not original Python evaluator or source receipt | HOLD AS RESEARCH ONLY, never G3 gate |
| Raw pinned HTTPS plus REST contents fallback (stdlib Python) | eight hermetic tests passed; network route untested here | IMPLEMENT as recommended internet-host bootstrap |
| Single-command local host wrapper + clean output | implemented; G3 Python execution not demonstrated in this sandbox | RECOMMENDED NEXT EXECUTION; no phase promotion yet |

## 3. Decision

Keep strict SHA verification in `real_e2e.py` and *never* disable it to make a demo pass. Introduce `scripts/bootstrap_pinned_qqq.py` (stdlib only):

1. If both files already exist, validate exact original Git blob bytes offline.
2. Otherwise fetch missing files from immutable `raw.githubusercontent.com` Git SHA URLs.
3. On transport failure, try `api.github.com/repos/.../contents/...?...` and validate its `sha` AND the locally re-computed Git SHA.
4. Validate both files before publication; atomic write with `fsync` and `os.replace`; re-read and verify persisted SHA-256 and blob SHA.
5. Produce `data/real/source_receipts.json` only after both succeeded; fail closed on any mismatch, with **no synthetic fallbacks**.
6. `scripts/one_command_g3.sh` installs isolated dependencies where Internet works, downloads, and executes the **same** Python G3 runner with unique output directory. Scoring 2025+ holdout remains disallowed.

## 4. Local evidence / honest status

- The Python installation in this sandbox passed **175/175** tests after new bootstrap tests.
- GitHub connector reported expected blob SHA-1s for both full files; bytes were **not materialized into the Python working directory**.
- This sandbox has `NETWORK=caas_packages_only`: the live HTTPS download path cannot be verified here.
- Test suites use synthetic CSV bytes to confirm downloader control flow; none claim to measure QQQ trading profit.

## 5. How to actually execute on an internet-connected Mac/Linux host

From project root:

```bash
bash scripts/one_command_g3.sh
```

The script creates `.venv-g3` (unless `G3_SKIP_VENV=1`), installs necessary Python packages, fetches and hashes both complete original CSVs, runs original G3 without scoring holdout, and stores a fresh development report under `reports/g3/run_*`. It also generates `reports/g3/g3_evidence_*.zip` (report/evidence only, excluding third-party original source CSVs).

To validate cached bytes without network:

```bash
python3 scripts/bootstrap_pinned_qqq.py --offline
```

If a verified source is already there but corrupted, stop and investigate; do not auto-overwrite a failed hash. No new G4 or Continuous Learning approval follows automatically from a successful download.

## 6. Acceptance checklist (not completed)

- [ ] Run `bash scripts/one_command_g3.sh` on a network-capable host.
- [ ] Both original vendor files' Git blob SHA-1 match exact pins on disk.
- [ ] A fresh G3 `python_real_e2e.json`, ledger CSV files and `g3_evaluation.json` are generated.
- [ ] Independent accounting and artifact hashes pass real-market gate.
- [ ] Evaluate model metrics and financial claims separately from merely correct data ingestion.

**Conclusion:** Source byte provenance is established on GitHub; a portable automatic downloader is built and hermetically tested. The current sandbox's external network restriction was **not** bypassed, and G3 is STILL BLOCKED here.

# RFC-037 — macOS Python TLS certificate trust repair for pinned QQQ bootstrap

**Date:** 2026-10-17  
**Status:** IMPLEMENTED / LIVE MAC SOURCE DOWNLOAD REPORTED SUCCESS / G3 NATIVE OPENMP BLOCKED  
**Gate:** G3 remains OPEN until *both* SHA-verified original CSVs and the full Python economic evaluator pass.

## New evidence: actual user Mac execution

The user executed `bash scripts/one_command_g3.sh` on a macOS arm64 Python 3.13 venv. `pip install -e '.[boosting,market]'` completed, including `certifi`, `scikit-learn`, `xgboost`, and `lightgbm`. The bootstrap then failed on BOTH GitHub transports with:

```text
URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED]
certificate verify failed: unable to get local issuer certificate>
```

This is a TLS *CA trust-chain* error on the Mac's Python, **not** the earlier network DNS failure in the assistant's sandbox, and not evidence that the Git blob pin is wrong.

## Alternatives and trade-offs

| Choice | Security | Portability | Decision |
|---|---|---|---|
| Run original script with `SSL_CERT_FILE=$(python -c 'import certifi; print(certifi.where())')` | certificate + hostname verification remain on | low-friction immediate remediation | ACCEPT immediate user action |
| Make `urlopen` use `ssl.create_default_context(cafile=certifi.where())` | certificate + hostname verification enforced | works on CPython macOS if public CA path missing | IMPLEMENT recommended default |
| `G3_CA_BUNDLE=/absolute/path/approved.pem` on TLS-inspection networks | accepts explicitly approved CA roots without disabling verification | requires security-approved PEM | ACCEPT conditional fallback |
| Run Python.org **Install Certificates.command** | configures default cert trust for some python.org macOS installers | varies by Python distribution and environment | OPTIONAL host remediation |
| `ssl._create_unverified_context`, `verify=False`, `PYTHONHTTPSVERIFY=0` | removes chain verification; MITM possible | trivially appears to work | REJECT |
| Skip SHA-1 Git blob or substitute recent source CSV | hides source changes and damages reproducibility | fast but non-auditable | REJECT |

## Implementation

1. Declare `certifi` as a direct Python project dependency.
2. Build an explicit verified TLS context using `ssl.create_default_context(cafile=...)` in `scripts/bootstrap_pinned_qqq.py`.
3. Honor explicit trusted `G3_CA_BUNDLE` or `SSL_CERT_FILE` PEM paths for approved corporate CAs.
4. Reject invalid CA paths, non-HTTPS and non-GitHub transport hosts; do not silently disable SSL verification.
5. Retain original Git blob SHA pinning and persisted-byte SHA-256 receipts, with no synthetic fallback.
6. Add regressions asserting TLS certificate/hostname verification and custom-CA validation.
7. Log the user's failed attempt as **real Mac environmental evidence**, not as synthetic QA.

## Safe immediate retry on the existing installed project

From the project root, WITHOUT downloading a new ZIP:

```bash
SSL_CERT_FILE="$(./.venv-g3/bin/python -c 'import certifi; print(certifi.where())')" bash scripts/one_command_g3.sh
```

If successful, the user should upload `reports/g3/g3_evidence_*.zip` for financial/statistical audit (not market CSV redistribution). If the same TLS error persists, investigate macOS date/time, VPN or HTTPS inspection, and approved local CA, and send the updated `data/real/bootstrap_blocked.json` log. If G3 fails later for a **different** reason, report and fix that separately; do not conflate source acquisition with financial model validation.

## Acceptance

- [x] Source code modified to supply verified CA roots explicitly.
- [x] Hermetic tests cover TLS invariants and fallback conditions.
- [x] Original Git SHA source pins unchanged.
- [x] Mac user log reports both original source blobs downloaded and SHA-verified; original bytes not independently available here. See RFC-038.
- [ ] Official G3 end-to-end Python runner completes on those sources.
- [ ] Economic validity / statistical superiority proven according to locked selection protocol.

**Current status:** Mac TLS download reported successful by user on retry; G3 moved to a separate native dependency blocker (missing `libomp.dylib`). Real-market model evaluation not declared PASSED. See RFC-038.

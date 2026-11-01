# Source config recovery: original bytes only

## Problem and evidence
The first source-only export excluded `NASDAQ_AI_MASTER_v1.8.0/project/configs/` and `project/pyproject.toml`. The NASDAQ execution-target tests read `legacy/configs/feature_catalog.yml`, so **seven tests failed before being skipped in the restricted source-only CI runner**. This is a migration packaging omission, not evidence of an algorithm defect.

## Recovery path — local or ChatGPT Work execution
Use the original canonical **NASDAQ AI Master v1.9.1**. Never invent a replacement feature catalog.

1. Acquire the original `NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip` from the authorized Library.
2. From a local clone of `javidsun/nazdaqAi` on branch `chore/source-migration-20261031`, run:
   ```bash
   python3 tools/restore_verified_configs.py --master "/secure/path/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip"
   ```
3. The script compares the complete ZIP to the immutable expected SHA-256, verifies **13 exact archive members**, rejects oversized/symlinked/non-text/credential-pattern content, refuses unexpected overwrite, copies exact UTF-8 bytes into `legacy/configs/` and `legacy/pyproject.toml`, and records a SHA-256 receipt in `docs/qa/CONFIG_RESTORATION_RECEIPT.json`.
4. Review all extracted text for secrets and licensing before a Git commit. The automatic pattern scan is not exhaustive.
5. Commit only the verified 13 text files plus their receipt to the existing source-migration PR branch; NEVER commit the source ZIP or raw market data.
6. Run `python tools/validate_migration.py`, `python -m pytest -q tests/test_verified_config_restore.py` and `python tools/run_source_tests.py`. **This last command must run the seven NASDAQ tests normally**; record their real PASS/FAIL results, do not suppress new failures.
7. Verify remote GitHub CI on the exact final commit and update QA reports, keeping the historical failed run on record.

### Remaining blockers
The attached source-only export also omitted some historical reports and schema/data material. Restoring these 13 files is intended to resolve the missing feature-catalog test blocker, **not** establish full archive coverage, complete historical tests, real market-data training, point-in-time correctness or SUN model advantage. The RIFT Stage40 market-data/checkpoint tests remain BLOCKED until an authorized, isolated restoration and scientific rerun.

### Status
The restoration **tool and contract tests have been committed**, but **the original configuration contents have not yet been recovered or committed** from this chat environment. Do not mark the missing-config incident resolved until the restored files exist at GitHub PR head and the seven previously skipped cases pass.

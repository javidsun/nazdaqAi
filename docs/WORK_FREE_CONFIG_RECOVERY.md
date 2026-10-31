# Restore original NASDAQ configs without ChatGPT Work

**Status:** implementation committed; synthetic tests in CI. The actual 13 source files remain UNRESTORED until the original canonical NASDAQ ZIP is read by this command.

This recovery is intended for the Mac where the original archives were previously downloaded. It needs **no Work tokens, Alpaca access, CUDA, market re-training, or new datasets**.

## One-time execution

If the GitHub repo is already cloned locally, switch to its existing migration branch:

```bash
cd /path/to/your/nazdaqAi
git fetch origin
git switch chore/source-migration-20261031 || git switch --track origin/chore/source-migration-20261031
python3 tools/finish_preservation_without_work.py --push
```

If there is no local clone, use your preconfigured GitHub authentication:

```bash
git clone git@github.com:javidsun/nazdaqAi.git ~/nazdaq-preservation
cd ~/nazdaq-preservation
git fetch origin chore/source-migration-20261031
git switch --track origin/chore/source-migration-20261031
python3 tools/finish_preservation_without_work.py --push
```

**No Python packages are needed for this command.** It uses only the standard library and Git. The tool searches `~/Downloads`, `~/Desktop`, `~/Documents` and one nested directory within each for ZIP names beginning with the canonical Master filename stem. Browser suffixes such as ` (1).zip` are accepted only if **byte size and full SHA-256** match.

If your originals are stored elsewhere, specify both paths:

```bash
python3 tools/finish_preservation_without_work.py \
  --nasdaq "/secure/path/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip" \
  --rift "/secure/path/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip" \
  --push
```

If NASDAQ is available but RIFT is not, the tool can still restore NASDAQ's 13 original files; RIFT verification is explicitly recorded as NOT_FOUND rather than faked. All ZIPs are opened **read-only**; no raw SIP data or model weights are extracted.

## What the tool does

1. Hashes the entire original ZIP and compares the **known immutable canonical SHA-256**; rejects wrong bytes.
2. Verifies ZIP safety and critical archive members, and checks the optional RIFT master independently when found.
3. Invokes `tools/restore_verified_configs.py` to recover 12 original YAML/JSON configs and `pyproject.toml` from the NASDAQ Master, **without modifying their bytes**.
4. Writes `docs/qa/CONFIG_RESTORATION_RECEIPT.json` with per-file original source name, byte count, SHA-256 and verified Master hash.
5. Writes `docs/qa/MASTER_PRESERVATION_VERIFICATION.json` with both Master verification outcomes, no local paths/credentials.
6. With `--push` only, checks the current branch, clean worktree and exact `github.com/javidsun/nazdaqAi` remote; stages exactly these 15 files, commits and pushes to **draft PR #2's branch**, not `main`.
7. GitHub Actions then runs the historical seven affected source tests **without the missing-config skip**, and reports any actual failures. If they still fail, do not merge; investigate the real failure.

The original Archive and historical RIFT data **never enter Git**.

## Independent backup (a separate physical-storage requirement)

The tool above does **not** create an encrypted independent backup. Once the complete original ZIPs are verified, follow `docs/OFFLINE_BACKUP_STEPS.md` and use `tools/create_verified_local_backup.py` on an already encrypted, physically independent drive. The operator must confirm copying is authorized under the data provider's terms.

## Proof required before closing NASDAQ issue #3

- 13 original files + SHA receipt visible on [private source PR #2](https://github.com/javidsun/nazdaqAi/pull/2).
- Remote CI passes on the new commit; seven previously skipped cases execute rather than Skip.
- No licensed raw market ZIP, checkpoint weights, secrets, or canonical Master committed.
- Both repositories remain private. No PRs merge automatically.

**If the local original Masters cannot be found, stop with NOT_FOUND.** Do not manufacture the catalog or replace missing original files with guesses.

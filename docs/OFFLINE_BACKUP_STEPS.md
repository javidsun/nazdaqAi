# Offline, byte-verified backup of the two original research Masters

**Status:** Tool tested with synthetic fixtures; NO real full-Master backup has been executed by this GitHub PR.

The research code and documentation are already preserved in two PRIVATE repositories. That is **not equivalent to backing up the original 251 MB NASDAQ and 452 MB RIFT Master archives**, the licensed Alpaca SIP raw data and SUN historical checkpoint inside RIFT.

## 1. Secure storage prerequisite

Prepare an already-mounted, encrypted, authorized external disk or storage volume **separate from your Mac and the original archives**. On macOS, an APFS (Encrypted) external volume is one acceptable option. Keep the recovery password/key in a separate password manager. Validate any licensing/contract restrictions for SIP copying and **do not send the Masters, annual market data, model weights, passwords, or keys to GitHub or CI**.

The script does not create/encrypt storage; encryption is an operator responsibility. An `--encrypted-destination-confirmed` flag is only an operator attestation, not proof of encryption or physical independence.

## 2. Original integrity preflight

From the NASDAQ Git source-migration branch in a local checkout, with Python 3.12+ and a trusted local copy of both original Masters:

```bash
python3 tools/create_verified_local_backup.py \
  --nasdaq "/secure/local/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip" \
  --rift "/secure/local/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip" \
  --destination "/Volumes/ENCRYPTED_RESEARCH_BACKUP" \
  --full-crc
```

Default is **dry-run**. It checks exact original filenames, byte sizes, SHA-256, ZIP paths, key required members, and optionally CRC of every member. It does not write or move any source files.

Expected SHA-256:
- NASDAQ: `fc14e40d4e473c113a20a19531cc8f9df6d6e88599885f893a643f04b92d08a7`
- RIFT: `0d380991e864078db73662c8bb4a379f37bf01bdc977e733d75a2e80ee441b10`

## 3. Create backup (only if preflight PASS)

Add the **three opt-in flags** after checking permissions and storage encryption:

```bash
python3 tools/create_verified_local_backup.py \
  --nasdaq "/secure/local/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip" \
  --rift "/secure/local/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip" \
  --destination "/Volumes/ENCRYPTED_RESEARCH_BACKUP" \
  --full-crc --execute --authorized-copy --encrypted-destination-confirmed
```

This copies both archives using streamed reads and writes; computes SHA-256 after writing the copies; refuses to overwrite preexisting backup files, partial files or the existing receipt; leaves original sources unchanged; and writes a local-only `PRESERVATION_BACKUP_RECEIPT.json`.

On failure, **do not mark the checklist complete**. Preserve evidence safely, investigate the cause, and verify any incomplete copies. The tool does not establish that the destination is a different physical disk or that encryption is active; those require independent inspection.

## 4. Recovery verification

Use `tools/audit_preservation.py` to compare originals and backups with `--backup-nasdaq`, `--backup-rift`, `--full-crc` and a receipt stored outside Git. Independently check that the encrypted volume is mountable after being disconnected, that its contents can be read after authenticating, and that the decryption key is recoverable.

**Do not commit restricted bytes to a GitHub branch**, including PR drafts and Actions artifacts. If full SHA or ZIP CRC fails, report FAIL and stop.

## 5. What stays unverified

No GitHub action can honestly validate encrypted external storage, legal entitlement to redistribute market data, original Master SHA-256 or off-platform backup existence without accessing the original bytes and the real storage destination. Synthetic unit tests only prove the backup *tool's* checks and refusal behavior.

SUN is still `SHADOW_ONLY`, ensemble weight zero and live trading disabled. This preservation procedure does not train or evaluate the model.

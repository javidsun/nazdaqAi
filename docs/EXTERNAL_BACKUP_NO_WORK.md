# External encrypted backup — safe next step (no Work tokens)

**Current scope**: long-term preservation of NASDAQ v1.9.1 and RIFT-135 v0.46 canonical Masters. Both originals and the SUN Stage40 checkpoint were already SHA-verified on the user's Mac. There is **no claim that an independent backup has been created**.

### A. Discover external disks and recheck original Master hashes (read-only)

```bash
cd ~/nasdaq-preservation
git pull --ff-only
python3 tools/backup_verified_external.py
```

The script automatically finds both SHA-verified original Master ZIPs in Downloads, Desktop or Documents, including browser-suffixed names such as ` (1).zip`. It verifies full SHA-256 and required ZIP paths, lists externally mounted volumes reported by macOS `diskutil`, and **never copies, extracts, commits or uploads anything** in this mode.

If `external_volumes` is empty, connect and mount an independently encrypted external disk (e.g. APFS Encrypted). Merely copying to another folder, another APFS volume on the *same internal Mac SSD*, or ChatGPT Library is not an independent offline backup. Keep the volume password/recovery key in a separate password manager.

### B. Check the intended target before writing (read-only)

After confirming a separate **externally connected** encrypted drive is mounted:

```bash
python3 tools/backup_verified_external.py --destination "/Volumes/YOUR_ENCRYPTED_DRIVE"
```

The command refuses a disk reported as internal by `diskutil`, a destination that is not the root of a mounted external disk, a filesystem on the same device ID as either original, insufficient free space, or an existing `NASDAQ_AI_MASTER_BACKUP_2026-10-31` directory. It also rechecks both original whole-archive SHA-256 hashes.

`diskutil` confirming EXTERNAL and the script checking source/destination device separation **DO NOT independently prove encryption**. Check macOS Disk Utility > external volume > Info / filesystem and encryption status yourself. Verify that the Alpaca/vendor license and any contractual obligations permit this private backup before copying.

### C. Make the verified copy (explicit operator-only action)

Only if the volume is independently encrypted, mounted and under your control, and copying is authorized under the source-data terms:

```bash
python3 tools/backup_verified_external.py \
  --destination "/Volumes/YOUR_ENCRYPTED_DRIVE" \
  --execute --authorized-copy --encrypted-confirmed
```

The script then creates the **new** `NASDAQ_AI_MASTER_BACKUP_2026-10-31` directory on the external disk and streams the two Masters there with canonical names. It compares SHA-256 of each copied file to the pinned original and tests *all ZIP members* via CRC-32 before considering the copy verified. Both original archives are left untouched. No historical data or checkpoint is extracted or uploaded.

A private local `PRESERVATION_BACKUP_RECEIPT.json` records the result. Both opt-in flags represent operator attestations: `volume_encryption_independently_verified=false` correctly remains false until encryption is verified independently.

If any command returns `BACKUP_GATE_BLOCKED`, preserve the error. Do **not** bypass the volume checks, remove the original archives, or automatically retry an existing backup directory.

### D. Recovery drill — necessary before closing the backup gate

Unmount the external volume safely, reconnect/reopen it with its encryption key and verify the copies are readable:

```bash
python3 tools/audit_preservation.py \
  --nasdaq "/Volumes/YOUR_ENCRYPTED_DRIVE/NASDAQ_AI_MASTER_BACKUP_2026-10-31/NASDAQ_AI_MASTER_v1.9.1_SUN_SHADOW_COMPLETE.zip" \
  --rift "/Volumes/YOUR_ENCRYPTED_DRIVE/NASDAQ_AI_MASTER_BACKUP_2026-10-31/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip" \
  --full-crc
```

Passing confirms independent copied ZIP byte integrity and CRC; also retain evidence of independent media and encryption capability, and verify you know the recovery key. **Do not add the Master ZIPs or raw data to GitHub.**

### Preservation status

The above procedure is a safe **tool and guide**, not evidence that the operator has actually connected an encrypted external drive or completed a backup. Mark the remaining backup items in [preservation checklist #4](https://github.com/javidsun/nazdaqAi/issues/4) only after the external commands succeed and their independent-media/encryption prerequisites are checked. The scientific SUN remains SHADOW_ONLY with zero ensemble weight.

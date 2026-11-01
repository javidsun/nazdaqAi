# Preservation gate: SUN checkpoint and Stage40 asset inventory

**Scope:** Inventory only. No model training, trading, raw data export, or checkpoint extraction.

## Locally run (macOS, no Work tokens, Python standard library)

In the already authenticated, private NASDAQ Git checkout:

```bash
cd ~/nasdaq-preservation
git pull --ff-only
python3 tools/inventory_preservation_assets.py
```

This discovers the original RIFT Master ZIP in Downloads, Desktop or Documents and verifies its entire canonical v0.46 SHA-256 again, required safe ZIP paths, the **exact original SUN v0.1 checkpoint SHA-256** (`bcd501e9a6734b2c63ac4b064b8af9222fe9a09071272d18e2b6ee4be30f9750`), five nonempty nested Alpaca SIP annual archives (2020–2024), and the five principal historical derived-data outputs.

If no archive is found, use an explicit local path (quote spaces):

```bash
python3 tools/inventory_preservation_assets.py --rift "/local/private/path/to/RIFT135_Independent_Research_Master_v0.46_2026-10-29_SUN_MARKET.zip"
```

Optional: `--receipt "$HOME/Documents/RIFT_STAGE40_INVENTORY_RECEIPT.json"` stores a non-sensitive report **outside Git**, refusing overwrite.

Report PASS means the **specified historical assets and checkpoint hash exist in the Master**. It does NOT assert verified inner ZIP contents, legally permitted independent copies of licensed vendor data, point-in-time integrity, model reproducibility, or alpha. No file inside the original ZIP is extracted; checkpoint and annual SIP data are never uploaded or committed.

## Next gate: second encrypted independent backup

If and only if data provider licensing permits an independent personal copy, mount a separately encrypted external disk (not the same physical Mac SSD) and follow `docs/OFFLINE_BACKUP_STEPS.md`. Never set `--authorized-copy` or `--encrypted-destination-confirmed` without actually confirming those facts. A copy to a second folder on the Mac is **not** an independent backup. Store passwords and decryption recovery material separately and run the readback/hash/CRC verification.

The original ZIP master inventory is a **preservation** task. RIFT Stage40 replay and actual model performance belong to a separate independent research gate.

# RFC-039 — Canonical, Append-Only Research Master and Full-Project Releases

**Status:** ACCEPTED RESEARCH DOCUMENTATION POLICY; external Git synchronization not yet configured.  
**Date:** 2026-10-17. **Owner:** NASDAQ AI research. **Current phase:** G3.

## Problem
NASDAQ AI evidence is distributed across historical ZIPs, `knowledge.yml`, event logs, RFC/ADR registers, and the independent user-Mac G3 Python-evaluation evidence. A partial handoff can silently discard prior research or mislabel synthetic QA as market confirmation.

## Alternatives and trade-offs

| Approach | Benefit | Cost/Risk | Decision |
|---|---|---|---|
| Latest source ZIP only | Small and simple | Loses older releases, auditor artifacts, original evidence | Rejected |
| Single overwritten YAML | Easy to read | Destroys provenance, cannot preserve immutable original reports | Rejected |
| Full ZIP containing current Git project, prior archives, original evidence, typed master indexes and file hashes | Portable, auditable, no dependency on user's local laptop | Larger output and deliberate versioning required | **Accepted** |
| Store everything as one Git commit incl. huge CSV/ZIP | One Git URL | Large Git blobs, cumbersome diff/history; licensing risk | Rejected |
| Git source/docs + Git LFS or versioned release assets for large archives | Git-native collaboration and reproducible releases | Requires configuring repository and LFS/release storage | Planned next |

## Canonical layout

`project/` is the executable source tree (with `.git` history), `project/knowledge/master/` holds cross-source master indices and immutable experiment scorecards, `project/research_evidence/` holds the independently audited research package, `evidence/` holds the exact uploaded G3 evidence and extracted bytes, `history/` preserves prior releases and reports, `catalog/` holds hashes and searchable indexes. `README_START_HERE_FA.md` explains provenance and access.

## Strict integrity and promotion policy

1. Never change or delete a prior evidence ZIP. Never change a model acceptance decision because profits appear attractive.
2. Each historical source and report is linked by original path, run ID, and SHA-256. Archived original report files are immutable; new conclusions append a new event and report.
3. Validate input ZIP CRC, disallow path traversal/symlink entries, check duplicate run IDs against SHA, write atomically when practical.
4. Generate a complete file inventory and manifest on each release, and validate it before delivery. The release ZIP preserves `project/.git`; large evidence may later move to Git LFS or release assets.
5. Preserve raw input gaps. The uploaded G3 ZIP has hashes/receipts but **not the original market input CSV bytes**. Source byte-level reconstruction is therefore not independently achieved from this release alone.
6. The frozen dev gates rejected all nine candidate/model horizons. 2025+ final holdout remains untouched. No Champion, deployed bot, continuous learning or profitable market edge is certified.

## How to update

For a new independent G3 (or later) evidence ZIP, run `python scripts/master_evidence.py add /path/to/evidence.zip --run-id RUN_ID` from `project/`, run `python scripts/knowledge_cli.py sync-docs && python scripts/knowledge_cli.py validate`, regenerate the top-level manifest and release ZIP using the handoff builder, run integrity tests, and publish a **new version** retaining the old ZIP. If updating from another chat, upload the latest MASTER ZIP first.

## Acceptance evidence

Successful Python QA of release updater/validator; checksum verification of the original G3 uploaded ZIP, all cataloged files, project regression and knowledge schema; portable archives extracted without absolute local paths. User-Mac run is user-provided and independently audited from published artifacts, not rerun on this host.

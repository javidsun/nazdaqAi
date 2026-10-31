# RFC-047 — AEF-T Strict-Availability Research Pipeline

Status: RESEARCH PROPOSAL AND PARTIALLY IMPLEMENTED. 2026-10-25.

## Implemented now
- `nasdaq_ai.aeft_formula.ScoredEvent`: requires UTC-convertible `published_at`, `available_at` and bounded C,N,R,S; negative score permitted.
- `event_memory_strict`: six verified consecutively-ordered exchange closes to delimit exactly five trading sessions; strict `old_cutoff < available_at <= T` inclusion; duplicated source IDs are errors; signed normalized kernel supports immediate/delayed alternative ablation.
- `dynamic_fusion`: prototype stable sigmoid, reliability-weighted softmax over **present** features, optional pairwise interactions; not a trained/calibrated conditional probability.
- `nasdaq_ai.aeft_sec_inventory`: classify MAC-downloaded SEC JSONL as metadata-only, reconcile counts with manifest and write hashes. It expressly scores **zero approved event features** pending document extraction and time validation.

## Needed for next empirical experiment
1. Link user-local `aeft_research_data` with repo (do not blindly publish private data). Inventory and verify manifest; record SHA256 for all normalized source files.
2. Download filing primary-document **text** with real verifiable archive accession, URL, content hash, SEC acceptance timestamp and a safety-lag definition. Extract positive, negative, neutral and unknown events with evidence spans; maintain relation-extraction validation against FIRE but do not conflate FIRE labels with QQQ forecasts.
3. Obtain verified historical QQQ OHLCV and exchange closing-calendar; attach reliable adjustment/corporate-action policy and prices as-of research date; settle h=1/3/5 labels only after maturity.
4. Build per-session point-in-time feature rows. Start with market-only A0; add *verified scored event* signal A1; flat A2; immediate A3; delayed A4. Compare on identical chronological OOS splits with purging by h, uncertainty, Brier/logloss/calibration, then cost-aware paper trading. Freeze parameters before untouched holdout.
5. Only after event-level testing: SEC account vintages, verified contract economics, graph edges, macro surprises, flows and interaction/dynamic gates. Record per-addition ablation and dataset availability coverage. All four parallel models remain evaluated independently and via Ensemble/Decision Engine.

## Explicit gates
- Unknown SEC event text or uncertain availability -> quarantine, not a scored event.
- No directly observed positive/negative economic materiality -> `missing`, not 0 or 1.
- No calibrated output or OOS validation -> no claim of predictive edge.
- No previous evaluation holdout re-use for model selection.

## Known limits
This is not yet a real SEC+FIRE+QQQ end-to-end inference model; current data on user's Mac are not in the supplied file and cannot be asserted present in this generated release.

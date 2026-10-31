# RFC-044 — G3.3 72-strategy economic secondary replay and familywise testing

**Status:** executed diagnostic research, no promotion; 2026-10-18.

## Design question

Can all 72 user-mac ablation results be economically re-audited now, despite missing original source CSV bytes and per-variant ledgers in the uploaded ZIP, without improperly declaring a winning model?

## Trials, trade-offs and decisions

1. **Do nothing until the original source CSVs are uploaded.** Strongest provenance but unnecessarily blocks cross-checking existing G3 data. **Retain as requirement for vendor-level market-source certification, not secondary replay.**
2. **Trust the submitted G3.2 JSON alone.** Immediate but no independent economic check. **Rejected.**
3. **Infer cash dividend estimates from previously audited G3 cash/shares transitions.** Feasible for most 2020–2024 dates and strictly bounded to Development. **Selected with explicit derived-source label.** Inference alone has a coverage hole 2023-12-18.
4. **Treat missing cash-dividend dates as zero.** Would under-credit eligible portfolio holdings; source actually contains a ~$0.808/share adjustment-ratio event. **Rejected.** Repair using 2023-12-15 / 2023-12-18 raw+adjusted DEV-only pinned-source anchors, then test all overlapping G3 portfolio cash inferences.
5. **Re-run 72 variants using two existing backtest engines + one independently written transaction-event engine.** More computational cost and additional exported ledger files; catches cash/entry/exit divergence. **Selected.** 72/72 agree and original user Python P&L and Sharpe are reproduced.
6. **Keep 1,500× 72-way Bonferroni tail as certification.** Tail resolution below one draw; **rejected.** Use 10,000-sample simultaneous max-of-72 one-sided circular-block exploratory recheck over block 10/20/40; this is more numerically stable for the selected family but cannot fix adaptive earlier research.
7. **Select the best historical P&L model as Champion.** 5/72 nominally outperform buy-hold, winner's AUC ~0.476 and costs/repeated selection reduce credibility. **Rejected; Champion remains null.**
8. **Open final holdout until winner found.** Converts holdout into another tuning set. **Rejected; no 2025+ labels used.**

## Implemented artifacts

`project/scripts/g3_3_secondary_economic_audit.py` verifies the historical G3 ledgers, SHA-addressed original 72 forecast CSVs, both existing economic engines and a third independent reconstruction, produces 144 per-variant trade/equity ledgers, a 72-row full risk/forecast table, 216 cost scenarios, and a 10,000-resample 72-family simultaneous confidence screen. Outputs and decisions are recorded under `reports/g3_3/`, `knowledge/master/g3_3_experiments.yml`, and `docs/G3_3_FINAL_ECONOMIC_AND_STATISTICAL_AUDIT.md`.

**Evidence limit:** reconstructed public-source-referenced cash/price history is not raw vendor original bytes, dividend cash dates are proxies, and reused Development cannot certify live trading edge.

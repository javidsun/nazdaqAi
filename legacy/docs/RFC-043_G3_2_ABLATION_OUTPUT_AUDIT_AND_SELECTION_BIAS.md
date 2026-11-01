# RFC-043 — Audit, preserve and interpret 72 QQQ feature-ablation variants

**Status: EXECUTED EVIDENCE ARCHIVE / NO CHAMPION PROMOTION.** Date: 2026-10-18.

The actual macOS Python run succeeded after fixing the `reconcile()` three-value return contract. The user provided 74-file evidence ZIP. See `G3_2_PINNED_ABLATION_USER_EVIDENCE_AUDIT.md` and `knowledge/master/g3_2_real_ablation_experiments.yml` for exact metrics, provenance, trade-offs and every path.

## Decisions / trade-offs

1. Preserve full uploaded ZIP unaltered and store all 72 predictions + machine-readable audit. **Chosen:** append only; source output and independent re-analysis distinguished.
2. Trust PnL solely from uploaded JSON? **No independent re-certification.** Economics reported by real Mac Python run, but this ZIP has neither detailed ledger nor per-variant equity curves. Require them in future acceptance evidence.
3. Select best nominal PnL over 72 trials? **Rejected:** data snooping and repeated development inspection. Do not promote a model even if nominal PnL beats Buy & Hold.
4. Infer stable causal feature importance from leave-one-out results? **Rejected:** nonstationary and collinear features confound attribution.
5. Use 1,500 bootstrap samples for extreme Bonferroni quantile over 72? **Rejected for certification:** expected half an observation per tail; use better inference design and a new prospective evaluation sample.
6. Score 2025+ now? **Rejected:** holdout protected; selection protocol and independent data-quality gates not complete.

## Resolution

Evidence import is approved, financial model promotion remains prohibited. New experiments must preserve a provenance chain, prospective controls and realistic economic accounting. Holdout still unscored.

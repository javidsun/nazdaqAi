# RFC-049 — External trained SUN model bridge
Implemented for offline research, 2026-10-29.

`project/sun_stage40/shadow_bridge.py` verifies external checkpoint SHA256, invokes the separate SUN inference interface and requires all four model families over all three horizons. SUN has zero arithmetic contribution. Four-model raw and calibrated experiments remain separately reported. No automatic replacement, promotion, broker action, forward commitment or scheduler is added.

Input: SUN module directory, checkpoint, expected checksum, exact feature record with decision/cutoff timestamps, matched baseline 4x3 probabilities. Output: four-model equally weighted ensemble, independent SUN shadow forecast, explicit no-order status. Historical data availability is unverified, so the bridge never emits execution eligibility.

The retrospective worked example uses the final-2024 checkpoint and same-date final comparator forecasts; it is a real inference integration test but not an independent performance sample. Stage41 adds source-verified Financial SLM extraction only after gold-data and timestamp/rights gates. See RIFT RFC-0046.

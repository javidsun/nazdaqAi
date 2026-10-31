#!/usr/bin/env bash
# G2 fail-closed real-market research evidence runner; NEVER sends broker orders.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src:$PWD"

usage() {
  echo 'Usage: scripts/run_g2.sh [--download | --adjusted FILE --raw FILE] [--output DIR]' >&2
  exit 64
}

MODE='local'
ADJUSTED='data/real/QQQ_adjusted.csv'
RAW='data/real/QQQ_raw_adj_close.csv'
OUT='reports/g2/real_run'
while [[ $# -gt 0 ]]; do
  case "$1" in
    --download) MODE='download'; shift ;;
    --adjusted) [[ $# -ge 2 ]] || usage; ADJUSTED="$2"; shift 2 ;;
    --raw) [[ $# -ge 2 ]] || usage; RAW="$2"; shift 2 ;;
    --output) [[ $# -ge 2 ]] || usage; OUT="$2"; shift 2 ;;
    *) usage ;;
  esac
done

# Prevent ambiguous, stale result artifacts from earlier attempts.
if [[ -d "$OUT" ]] && find "$OUT" -maxdepth 1 -type f | grep -q .; then
  echo "G2 BLOCKED: output directory already contains files; choose a fresh --output" >&2
  exit 2
fi
model_status=0
if [[ "$MODE" = download ]]; then
  python -m nasdaq_ai.real_e2e --download --adjusted "$ADJUSTED" --paired-raw "$RAW" --output "$OUT" || model_status=$?
else
  # The input bytes may be transferred via USB, saved by a verified HTTPS job,
  # or uploaded by the user. The SAME immutable upstream Git blob pins apply.
  python -m nasdaq_ai.real_e2e --adjusted "$ADJUSTED" --paired-raw "$RAW" --output "$OUT" || model_status=$?
fi
# Run the gate even when the research runner fails, so CI always produces
# machine-readable evidence for diagnostics. A failed E2E can NEVER be green.
gate_status=0
python scripts/release_gate.py --adjusted "$ADJUSTED" --raw-close "$RAW" \
  --report "$OUT/python_real_e2e.json" --output "$OUT/g2_gate.json" || gate_status=$?
if [[ "$model_status" -ne 0 || "$gate_status" -ne 0 ]]; then
  echo "G2 BLOCKED: model_status=$model_status gate_status=$gate_status" >&2
  exit 2
fi

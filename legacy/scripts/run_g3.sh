#!/usr/bin/env bash
# G3 fail-closed; no automatic trading or final holdout evaluation.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src:$PWD"
MODE=local
ADJUSTED=data/real/QQQ_adjusted.csv
RAW=data/real/QQQ_raw_adj_close.csv
OUT="${G3_RUN_DIR:-reports/g3/real_run}"
usage() { echo 'Usage: scripts/run_g3.sh [--download | --adjusted FILE --raw FILE] [--output DIR]' >&2; exit 64; }
while [[ $# -gt 0 ]]; do
  case "$1" in
    --download) MODE=download; shift ;;
    --adjusted) [[ $# -ge 2 ]] || usage; ADJUSTED="$2"; shift 2 ;;
    --raw) [[ $# -ge 2 ]] || usage; RAW="$2"; shift 2 ;;
    --output) [[ $# -ge 2 ]] || usage; OUT="$2"; shift 2 ;;
    *) usage ;;
  esac
done
args=(--adjusted "$ADJUSTED" --raw "$RAW" --output "$OUT")
if [[ "$MODE" == download ]]; then args=(--download "${args[@]}"); fi
g2=0
bash scripts/run_g2.sh "${args[@]}" || g2=$?
g3=0
python scripts/g3_cli.py --adjusted "$ADJUSTED" --raw "$RAW" \
  --report "$OUT/python_real_e2e.json" --output reports/g3/g3_evaluation.json || g3=$?
if [[ "$g2" -ne 0 || "$g3" -ne 0 ]]; then
    echo "G3 BLOCKED (G2=$g2, evaluator=$g3); no holdout access, no model promotion" >&2
    exit 2
fi
echo 'G3 development metrics complete; final holdout and forward paper remain separate research gates.'

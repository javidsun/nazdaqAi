#!/usr/bin/env bash
# Runs on user's Mac with previously verified two original CSVs. No broker writes.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${G3_PYTHON:-$PWD/.venv-g3_2/bin/python}"
if [[ ! -x "$PY" ]];then
  echo "BLOCKED: install project Python environment, set G3_PYTHON to executable" >&2
  exit 2
fi
export PYTHONPATH="$PWD/src:$PWD" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
"$PY" -c "import sklearn, exchange_calendars;print('READY: sklearn and XNYS trading calendar')"
"$PY" -m nasdaq_ai.shadow_forward freeze \
  --adjusted data/real/QQQ_adjusted.csv \
  --paired data/real/QQQ_raw_adj_close.csv \
  --snapshot reports/g3_4/shadow_frozen_snapshot.json
"$PY" -m nasdaq_ai.shadow_forward check --journal reports/g3_4/forward_events
printf '\nFROZEN RESEARCH ONLY. To generate a NEW prospective signal provide a completed independently checked adjusted market CSV: date,o,h,l,c,v. No past 2025-2026 backtesting is allowed.\n'

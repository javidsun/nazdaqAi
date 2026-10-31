#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${G3_PYTHON:-python3}"
"$PYTHON" -c 'import sklearn, xgboost, lightgbm, joblib; print("Four-model native dependencies loaded")'
PYTHONPATH="$(pwd)/src${PYTHONPATH:+:$PYTHONPATH}" "$PYTHON" -m nasdaq_ai.ensemble_forward freeze \
  --adjusted data/real/QQQ_adjusted.csv \
  --paired data/real/QQQ_raw_adj_close.csv \
  --output "${G3_6_REGISTRY:-reports/g3_6/registry_001}"

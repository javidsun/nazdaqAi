#!/usr/bin/env bash
# Exact byte-gated development-only G3.2 feature ablation on user's Mac.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${G3_PYTHON:-./.venv-g3/bin/python}"
if [[ ! -x "$PY" ]]; then
  echo "Missing $PY. Set G3_PYTHON or use the environment from the successful G3 run." >&2
  exit 2
fi
export PYTHONPATH="$PWD/src:$PWD"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
# The exact cached bytes are mandatory; no attempt to silently fetch a new vintage.
SOURCE_DIR="${G3_SOURCE_DIR:-$PWD}"
ADJUSTED="$SOURCE_DIR/data/real/QQQ_adjusted.csv"
PAIRED="$SOURCE_DIR/data/real/QQQ_raw_adj_close.csv"
if [[ ! -f "$ADJUSTED" || ! -f "$PAIRED" ]]; then
  echo "BLOCKED_MISSING_PINNED_SOURCE_BARS: set G3_SOURCE_DIR to the old successful nasdaq-ai-g3 folder, or put both verified CSVs in project/data/real/." >&2
  exit 2
fi
"$PY" -m nasdaq_ai.g3_2_ablation \
  --adjusted "$ADJUSTED" \
  --paired-raw "$PAIRED" \
  --prior-run reports/g3/run_20261017T212507_8119 \
  --protocol configs/g3_2_protocol.yml \
  --output reports/g3_2/real_source_feature_ablation
"$PY" -m pip freeze > reports/g3_2/real_source_feature_ablation/python_dependencies_freeze.txt
"$PY" scripts/package_g3_2_evidence.py

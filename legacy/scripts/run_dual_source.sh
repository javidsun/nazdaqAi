#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src"
python -m nasdaq_ai.dual_source_backtest --download --output reports/corrected_f6
python -m pytest -q
python scripts/knowledge_cli.py validate

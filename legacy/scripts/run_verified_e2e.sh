#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src"
python -m nasdaq_ai.real_e2e "$@"
python -m pytest -q
python scripts/knowledge_cli.py validate

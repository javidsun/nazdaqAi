#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src"
python - <<'PY'
from pathlib import Path
from nasdaq_ai.dual_source_backtest import download_source, SOURCE_URL, SOURCE_BLOB_SHA, RAW_SOURCE_URL, RAW_SOURCE_GIT_BLOB_SHA
p=Path('data/real')
for name,url,sha in [('QQQ_adjusted.csv',SOURCE_URL,SOURCE_BLOB_SHA),('QQQ_raw_adj_close.csv',RAW_SOURCE_URL,RAW_SOURCE_GIT_BLOB_SHA)]:
  dest=p/name
  if dest.exists():
    from nasdaq_ai.real_research import git_blob_sha
    if git_blob_sha(dest.read_bytes())!=sha:raise SystemExit(f'BAD source: {dest}')
  else:download_source(url,dest,sha)
PY
python -m nasdaq_ai.regimes --adjusted data/real/QQQ_adjusted.csv --raw-close data/real/QQQ_raw_adj_close.csv --output reports/f7r_real
python -m pytest -q
python scripts/knowledge_cli.py validate

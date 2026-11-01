#!/usr/bin/env bash
set -euo pipefail
# Run on a machine with permission and actual HTTPS network access.
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD/src"
mkdir -p data/real reports/real_run
python - <<'PY'
from pathlib import Path
from nasdaq_ai.real_research import download_pinned,git_blob_sha,SOURCE_BLOB_SHA
file=download_pinned(Path('data/real/QQQ_source_pinned.csv'))
assert git_blob_sha(file.read_bytes())==SOURCE_BLOB_SHA
print('Pinned source verified:',file)
PY
python scripts/market_source_audit.py --source-csv data/real/QQQ_source_pinned.csv --output reports/real_run/price_basis_audit.json
# Research only: the publicly posted file has adjusted historical OHLCV.
# In future real fills must use a separately vetted *unadjusted* executable price feed.
python -m nasdaq_ai.real_research --source-csv data/real/QQQ_source_pinned.csv --output reports/real_run/f6
python -m pytest -q

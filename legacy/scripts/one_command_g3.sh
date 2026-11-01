#!/usr/bin/env bash
# Internet-capable host: fetch exactly pinned public data and execute Python G3.
# Research only; no broker order and no holdout scoring.
set -euo pipefail
cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
if [[ "${G3_SKIP_VENV:-0}" != "1" ]]; then
  VENV="$PWD/.venv-g3"
  if [[ ! -f "$VENV/pyvenv.cfg" ]]; then
    "$PYTHON" -m venv "$VENV"
  fi
  PYTHON="$VENV/bin/python"
  # Ensure a re-run refreshes declared optional dependencies if pyproject changes.
  PROJECT_SHA="$(shasum -a 256 pyproject.toml | cut -d ' ' -f 1)"
  if [[ ! -f "$VENV/.g3-project-sha" ]] || [[ "$(cat "$VENV/.g3-project-sha")" != "$PROJECT_SHA" ]]; then
    "$PYTHON" -m pip install -e '.[boosting,market]'
    printf '%s\n' "$PROJECT_SHA" > "$VENV/.g3-project-sha"
  fi
fi
export PYTHONPATH="$PWD/src:$PWD"
"$PYTHON" scripts/preflight_native_runtime.py --output reports/g3/native_preflight.json
"$PYTHON" scripts/bootstrap_pinned_qqq.py --output-dir data/real
# New unique output; never mix a stale report with a new dataset.
OUT="${G3_RUN_DIR:-reports/g3/run_$(date -u +%Y%m%dT%H%M%S)_$$}"
if [[ -e "$OUT" ]]; then
  echo "BLOCKED: output already exists: $OUT" >&2
  exit 2
fi
mkdir -p "$(dirname "$OUT")"
# run_g2 and g3_cli resolve 'python' through PATH; ensure both use the same venv.
if [[ "${G3_SKIP_VENV:-0}" != "1" ]]; then
  export PATH="$VENV/bin:$PATH"
fi
bash scripts/run_g3.sh --adjusted data/real/QQQ_adjusted.csv \
  --raw data/real/QQQ_raw_adj_close.csv --output "$OUT"
"$PYTHON" -m pip freeze > "$OUT/python_dependencies_freeze.txt" 2>/dev/null || true
# Portable evidence archive (NO original third-party market source CSV redistribution).
"$PYTHON" - "$OUT" <<'PYZIP'
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
out = Path(sys.argv[1])
evidence = Path('reports/g3') / ('g3_evidence_' + out.name + '.zip')
with ZipFile(evidence, 'w', compression=ZIP_DEFLATED, compresslevel=7) as z:
    for p in sorted(out.rglob('*')):
        if p.is_file():
            z.write(p, p.as_posix())
    for p in (Path('data/real/source_receipts.json'),
              Path('reports/g3/native_preflight.json'),
              Path('reports/g3/g3_evaluation.json')):
        if p.is_file():
            z.write(p, p.as_posix())
print('Uploadable G3 evidence archive:', evidence)
PYZIP
printf '\nG3 development research artifacts: %s\n' "$OUT"
printf 'Raw vendor files: data/real/QQQ_adjusted.csv and data/real/QQQ_raw_adj_close.csv\n'

#!/usr/bin/env python3
"""Regenerate auditable all-current-reports inventory, with SHA of every file."""
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[1]
REPORTS=ROOT/'reports'
OUTPUT=ROOT/'docs/REPORT_INDEX.md'
def generate():
    lines=['# Current NASDAQ AI report index — all versions, all outcomes',
           '', 'Every file currently under `project/reports/` is listed with its SHA-256. This includes original historical negative attempts and the verified user Mac G3 research evidence; neither label implies trading profitability.',
           '', '| Current report path | SHA-256 |','|---|---|']
    files=sorted(p for p in REPORTS.rglob('*') if p.is_file())
    for p in files:
        path=p.relative_to(ROOT).as_posix()
        dig=sha256(p.read_bytes()).hexdigest()
        lines.append(f'| [`{path}`](../{path}) | `{dig}` |')
    lines.extend(['','**Total files indexed:** '+str(len(files))+'.',''])
    OUTPUT.write_text('\n'.join(lines),encoding='utf8')
    return len(files)
if __name__=='__main__':print('report index entries',generate())

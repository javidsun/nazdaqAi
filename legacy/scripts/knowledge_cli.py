#!/usr/bin/env python3
"""NASDAQ AI: audited YAML knowledge store + lossless Markdown mirror.

Commands:
  python scripts/knowledge_cli.py sync-docs
  python scripts/knowledge_cli.py validate
  python scripts/knowledge_cli.py search --kind question --status OPEN
  python scripts/knowledge_cli.py append-record --json /path/to/new-record.json

A structured knowledge note is NOT a numerical market training example.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import os

ROOT = Path(__file__).resolve().parents[1]
KN = ROOT / 'knowledge'
DOCS = ['README.md', 'README_REALRUN.md', 'docs/PRICE_DATA_BASIS_AUDIT.md', 'docs/ISSUE_CLOSURE_2026-10-17.md', 'docs/ADR_REGISTER.md', 'docs/MASTER_HANDOFF.md', 'docs/KNOWLEDGE_DATASET.md', 'reports/f3/result.md', 'reports/f4/result.md', 'reports/f5/result.md', 'reports/f6/result.md', 'reports/f7r/README.md', 'docs/G0_REAL_E2E_GATE.md', 'docs/G1_RELEASE_GATE.md', 'docs/RFC-028_G2_REAL_RESEARCH_REPRODUCIBILITY.md', 'docs/RFC-031_G3_REAL_VALIDATION_AND_SELECTION.md', 'docs/RFC-033_G4_REAL_MARKET_EXPLORATORY_ROBUSTNESS.md', 'docs/G3_REOPENED_CORRECTIVE_AUDIT.md', 'docs/RFC-036_G3_PINNED_SOURCE_BOOTSTRAP.md']

# Include all standalone ADR/RFC documents and indexes, rather than only curated legacy references.
DOCS = list(dict.fromkeys(DOCS + [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "docs").rglob("*.md"))] + [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "reports").rglob("*.md"))]))

try:
    import yaml
except ImportError:
    raise SystemExit('Requires PyYAML: python -m pip install PyYAML>=6,<7')


def read_yaml(path: Path):
    with path.open('r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def sha256(s: str):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def write_yaml_atomic(path: Path, obj):
    s = yaml.safe_dump(obj, sort_keys=False, allow_unicode=True, width=115)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', delete=False) as tmp:
        tmp.write(s)
        name = tmp.name
    os.replace(name, path)


def split_document(content: str):
    """Sections partition entire source bytes decoded as text, preserving headings and blank lines."""
    lines = content.splitlines(keepends=True)
    starts = [0] + [i for i, line in enumerate(lines) if i and re.match(r'^#{1,6} +\S', line)]
    starts = sorted(set(starts))
    chunks = []
    for j, start in enumerate(starts):
        end = starts[j+1] if j+1 < len(starts) else len(lines)
        part = ''.join(lines[start:end])
        if not part:
            continue
        title = lines[start].strip() if lines[start].lstrip().startswith('#') else '_preamble'
        chunks.append({'section_id': f'S{j+1:04d}', 'title': title, 'start_line': start+1,
                       'end_line': end, 'sha256': sha256(part), 'content': part})
    return chunks


def docs_payload():
    records = []
    for doc in DOCS:
        full = (ROOT / doc).read_text(encoding='utf-8')
        sections = split_document(full)
        assert ''.join(x['content'] for x in sections) == full
        records.append({'path': doc, 'sha256': sha256(full), 'char_count': len(full),
                        'line_count': len(full.splitlines()), 'sections': sections})
    return {'metadata': {'dataset_id': 'nasdaq-ai-document-mirror',
             'version': '1.0.0', 'source_kind': 'local_markdown',
             'integrity': 'Lossless, sectioned Unicode copy of listed Markdown files with SHA256 hash.'},
            'documents': records}


def validate():
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        raise RuntimeError('Install jsonschema>=4 to validate parsed YAML against Draft 2020-12')
    dataset = read_yaml(KN/'knowledge.yml')
    spec = json.loads((KN/'schema'/'knowledge.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator.check_schema(spec)
    Draft202012Validator(spec).validate(dataset)
    ids = [rec['id'] for rec in dataset['records']]
    assert len(ids) == len(set(ids)), 'Duplicate record IDs'
    valid_ids=set(ids)
    valid_adrs={d['id'] for d in dataset['architecture_decisions']}
    assert len(valid_adrs) == len(dataset['architecture_decisions']), 'Duplicate ADR IDs'
    assert dataset['current_guardrails']['horizons'] == [1,3,5], 'Wrong active project scope'
    for rec in dataset['records']:
        for link in rec.get('supersedes', []):
            assert link in valid_ids and link != rec['id'], f'Broken supersedes: {rec["id"]}'
        for link in rec['related_adr_ids']:
            assert link in valid_adrs, f'Unknown ADR: {link}'
        # Auditability: unverified statements must never be counted as verified observations.
        if rec['evidence_status'] == 'DIRECTLY_TESTED':
            assert rec['source']['origin_type'] == 'project_file_inspection', f'Improper test provenance: {rec["id"]}'
    log = read_yaml(KN/'event_log.yml')
    event_ids=[event['event_id'] for event in log['events']]
    assert len(event_ids) == len(set(event_ids)), 'Duplicate event IDs'
    assert all(event['record_id'] in valid_ids for event in log['events']), 'Unlinked events'
    by_id={r['id']:r for r in dataset['records']}
    assert all(e['summary'] == by_id[e['record_id']]['statement'] for e in log['events']), 'Event summary differs from linked record'
    assert all(e['event_type'] == ('USER_INPUT' if by_id[e['record_id']]['source']['actor']=='user' else 'EVIDENCE_ANNOTATION') for e in log['events']), 'Wrong event attribution'
    mirror = read_yaml(KN/'doc_mirror.yml')
    expected=docs_payload()
    assert mirror == expected, 'Markdown mirror is stale: run sync-docs and commit both files'
    for doc in mirror['documents']:
        assert sha256(''.join(s['content'] for s in doc['sections'])) == doc['sha256'], 'Bad section hash'
    register=(ROOT/'docs'/'ADR_REGISTER.md').read_text(encoding='utf-8')
    assert 'ADR-019' in register, 'Missing decision register entry'
    return len(ids),len(event_ids),len(mirror['documents']),sum(len(x['sections']) for x in mirror['documents'])


def append_record(record_path: Path):
    # Designed for future use; all curated records must include source and explicit evidence status.
    record=json.loads(record_path.read_text(encoding='utf-8'))
    obj=read_yaml(KN/'knowledge.yml')
    next_num=max(int(r['id'].split('-')[1]) for r in obj['records']) + 1
    new_id=f'NK-{next_num:04d}'
    record.pop('id',None)
    record['id']=new_id
    obj['records'].append(record)
    from jsonschema import Draft202012Validator
    spec=json.loads((KN/'schema'/'knowledge.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator(spec).validate(obj)
    known_ids={r['id'] for r in obj['records']}
    for link in record.get('supersedes',[]):
        assert link in known_ids and link!=new_id
    known_adrs={a['id'] for a in obj['architecture_decisions']}
    assert all(k in known_adrs for k in record['related_adr_ids'])
    log=read_yaml(KN/'event_log.yml')
    next_event=max((int(e['event_id'].split('-')[1]) for e in log['events']),default=0)+1
    log['events'].append({'event_id':f'EVT-{next_event:04d}',
      'at_source_time':record['source']['timestamp_start'],
      'event_type':'USER_INPUT' if record['source']['actor']=='user' else 'EVIDENCE_ANNOTATION',
      'record_id':new_id,'summary':record['statement'],
      'capture_method':'user_supplied_structured_record'})
    write_yaml_atomic(KN/'knowledge.yml',obj)
    write_yaml_atomic(KN/'event_log.yml',log)
    print(f'Appended {new_id} with source; update Markdown if architectural and run sync-docs/validate.')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='command',required=True)
    sub.add_parser('sync-docs')
    sub.add_parser('validate')
    s=sub.add_parser('search')
    s.add_argument('--kind')
    s.add_argument('--status')
    a=sub.add_parser('append-record')
    a.add_argument('--json',required=True,type=Path)
    opts=ap.parse_args()
    if opts.command == 'sync-docs':
        obj=docs_payload()
        write_yaml_atomic(KN/'doc_mirror.yml',obj)
        print(f'Synced {len(obj["documents"])} Markdown files, {sum(len(d["sections"]) for d in obj["documents"])} sections.')
    elif opts.command == 'validate':
        try:
            stats=validate()
        except Exception as exc:
            print(f'INVALID: {type(exc).__name__}: {exc}',file=sys.stderr)
            raise SystemExit(1)
        print('VALID:',stats[0],'records;',stats[1],'events;',stats[2],'mirrored MDs;',stats[3],'sections.')
    elif opts.command == 'search':
        dataset=read_yaml(KN/'knowledge.yml')
        rows=[x for x in dataset['records'] if (not opts.kind or x['kind']==opts.kind) and (not opts.status or x['evidence_status']==opts.status)]
        for x in rows:
            print(f"{x['id']} [{x['kind']}, {x['evidence_status']}] {x['statement']}")
        print(f'Total: {len(rows)}')
    elif opts.command == 'append-record':
        append_record(opts.json)


if __name__ == '__main__':
    main()

"""Inventory SEC bootstrap artifacts. Fails closed: metadata != scored event signal.

Run: PYTHONPATH=src python -m nasdaq_ai.aeft_sec_inventory \
 --data /path/to/aeft_research_data --out reports/aeft_sec_inventory.json
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

FAMILIES = ('sec_filings', 'sec_8k_candidates', 'sec_financial_facts')


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inventory(data: Path) -> dict:
    if not (data / 'download_manifest.json').is_file():
        raise FileNotFoundError('SEC download manifest missing')
    manifest = json.loads((data / 'download_manifest.json').read_text())
    actual = {}
    invalid = []
    for family in FAMILIES:
        actual[family] = {}
        for p in sorted((data / 'normalized' / family).glob('*.jsonl')):
            lines = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
            if any(not isinstance(x, dict) for x in lines):
                raise ValueError(f'Invalid SEC JSONL: {p}')
            # SEC index alone is not a contract disclosure/verified signed sentiment.
            actual[family][p.stem] = {'records': len(lines), 'sha256': sha256(p)}
    for record in manifest.get('records', []):
        if 'status' in record and record.get('status') not in ('downloaded', 'skipped'):
            invalid.append({'source': record.get('target'), 'status': record.get('status')})
        if 'artifact' in record:
            info = actual.get(record['artifact'], {}).get(record.get('ticker'))
            if not info or info['records'] != record.get('records'):
                invalid.append({'ticker': record.get('ticker'), 'artifact':record.get('artifact'), 'reason':'count_or_file_mismatch'})
    # Original manifest target paths are relative to user shell working dir,
    # not always relative to the dataset root. Do not fabricate hash validation.
    return {'dataset':str(data), 'inventory':actual, 'errors':invalid,
            'event_features_approved':0, 'contract_relationships_verified':0,
            'reason':'No verified content-level extraction/polarity or safe intraday availability in SEC index metadata.',
            'download_manifest_sha256':sha256(data / 'download_manifest.json'),
            'status':'INVENTORY_ONLY_NO_AEFT_TRAINING'}


def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path, required=True)
    p.add_argument('--out',type=Path,default=Path('reports/aeft_sec_inventory.json'))
    args=p.parse_args(); result=inventory(args.data)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({'counts':{k:sum(v['records'] for v in d.values()) for k,d in result['inventory'].items()},'errors':result['errors'],'status':result['status']},ensure_ascii=False))
    if result['errors']:raise SystemExit(1)

if __name__=='__main__':main()

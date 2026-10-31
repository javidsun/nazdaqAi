#!/usr/bin/env python3
"""Append immutable research evidence ZIP to a NASDAQ AI project and ledger.

Usage: python scripts/master_evidence.py add FILE.zip --run-id g3_run_YYYY... 
       python scripts/master_evidence.py check
Does NOT modify old runs or claim statistical/market approval. The top-level release ZIP is produced separately.
"""
from __future__ import annotations
import argparse, hashlib, json, zipfile, shutil, os, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ROOT_EVID=ROOT/'research_evidence'/'uploaded_runs'
JOURNAL=ROOT/'knowledge'/'master'/'uploaded_run_ledger.json'

def digest(data): return hashlib.sha256(data).hexdigest()
def read_ledger():
    return json.loads(JOURNAL.read_text(encoding='utf-8')) if JOURNAL.exists() else {'schema_version':'1.0.0','runs':[]}
def validate_zip(path):
    with zipfile.ZipFile(path) as z:
        bad=z.testzip()
        if bad: raise ValueError('Bad ZIP CRC member: '+bad)
        names=set()
        for m in z.infolist():
            parts=Path(m.filename).parts
            if m.filename.startswith('/') or '..' in parts or '\\' in m.filename:
                raise ValueError('Unsafe archive path: '+m.filename)
            if (m.external_attr >> 16)&0o170000 == 0o120000:
                raise ValueError('Refusing symlink: '+m.filename)
            if m.filename in names: raise ValueError('Duplicate archive member: '+m.filename)
            names.add(m.filename)
        return len(names)
def append(path,run_id):
    if not __import__('re').fullmatch(r'[A-Za-z0-9_-]{4,100}',run_id):raise ValueError('Bad run ID')
    if not path.is_file():raise FileNotFoundError(path)
    n=validate_zip(path)
    payload=path.read_bytes();key=digest(payload)
    data=read_ledger();existing=next((r for r in data['runs'] if r['run_id']==run_id),None)
    if existing:
        if existing['sha256']==key:return {'status':'ALREADY_PRESENT_IDENTICAL','run_id':run_id,'sha256':key}
        raise ValueError('Run ID exists with different bytes: refuse overwrite')
    ROOT_EVID.mkdir(parents=True,exist_ok=True)
    target=ROOT_EVID/(run_id+'.zip')
    if target.exists():raise ValueError('Unexpected existing archive path')
    with tempfile.NamedTemporaryFile(mode='wb',dir=ROOT_EVID,delete=False) as tmp:
        tmp.write(payload);temp=Path(tmp.name)
    os.replace(temp,target)
    data['runs'].append({'run_id':run_id,'sha256':key,'bytes':len(payload),'members':n,'file':target.relative_to(ROOT).as_posix(),'status':'RAW_EVIDENCE_ARCHIVED_NOT_AUTOMATICALLY_APPROVED'})
    JOURNAL.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=JOURNAL.parent,delete=False) as tmp:
        json.dump(data,tmp,indent=2);t=Path(tmp.name)
    os.replace(t,JOURNAL)
    return {'status':'IMPORTED_IMMUTABLE_PENDING_AUDIT','run_id':run_id,'sha256':key}
def check():
    runs=read_ledger()['runs'];ids=[]
    for r in runs:
        ids.append(r['run_id']);path=ROOT/r['file']
        if not path.is_file() or digest(path.read_bytes())!=r['sha256']:raise ValueError('Missing or changed evidence: '+str(path))
        validate_zip(path)
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate run ids')
    return {'status':'PASS','runs':len(runs)}
if __name__=='__main__':
    ap=argparse.ArgumentParser(); sub=ap.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('add');a.add_argument('zip_file',type=Path);a.add_argument('--run-id',required=True)
    sub.add_parser('check')
    v=ap.parse_args()
    print(json.dumps(append(v.zip_file,v.run_id) if v.cmd=='add' else check(),ensure_ascii=False,indent=2))

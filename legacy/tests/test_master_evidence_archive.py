from __future__ import annotations
import importlib.util, io, zipfile, json
from pathlib import Path
import pytest

SRC = Path(__file__).resolve().parents[1] / 'scripts' / 'master_evidence.py'
spec=importlib.util.spec_from_file_location('master_evidence', SRC)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def make_zip(p,name='a.txt',payload=b'abc'):
    with zipfile.ZipFile(p,'w') as z:z.writestr(name,payload)

def test_import_is_append_only_and_idempotent(tmp_path,monkeypatch):
    monkeypatch.setattr(module,'ROOT',tmp_path)
    monkeypatch.setattr(module,'ROOT_EVID',tmp_path/'research_evidence'/'uploaded_runs')
    monkeypatch.setattr(module,'JOURNAL',tmp_path/'knowledge'/'master'/'uploaded_run_ledger.json')
    z=tmp_path/'src.zip';make_zip(z)
    assert module.append(z,'new_0001')['status']=='IMPORTED_IMMUTABLE_PENDING_AUDIT'
    assert module.append(z,'new_0001')['status']=='ALREADY_PRESENT_IDENTICAL'
    assert module.check()['runs']==1
    make_zip(z,payload=b'tampered')
    with pytest.raises(ValueError,match='exists with different bytes'):module.append(z,'new_0001')
    with pytest.raises(ValueError,match='Bad run ID'):module.append(z,'../evil')

def test_missing_or_tampered_evidence_is_rejected(tmp_path,monkeypatch):
    monkeypatch.setattr(module,'ROOT',tmp_path)
    monkeypatch.setattr(module,'ROOT_EVID',tmp_path/'raw')
    monkeypatch.setattr(module,'JOURNAL',tmp_path/'index.json')
    z=tmp_path/'src.zip';make_zip(z);module.append(z,'new_0002')
    (tmp_path/'raw'/'new_0002.zip').write_bytes(b'evil')
    with pytest.raises(ValueError,match='changed'):module.check()

def test_zip_slip_and_duplicate_members_are_rejected(tmp_path):
    z=tmp_path/'bad.zip';make_zip(z,'../outside.txt')
    with pytest.raises(ValueError,match='Unsafe'):module.validate_zip(z)
    with zipfile.ZipFile(z,'w') as obj:
        obj.writestr('repeated.txt','1');obj.writestr('repeated.txt','2')
    with pytest.raises(ValueError,match='Duplicate'):module.validate_zip(z)

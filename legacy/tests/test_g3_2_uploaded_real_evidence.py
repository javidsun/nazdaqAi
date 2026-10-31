"""G3.2 development evidence import: exact provenance and probability arithmetic."""
import importlib.util
from pathlib import Path
import json
import struct
import zipfile
import pytest

ROOT=Path(__file__).resolve().parents[1]
MASTER=ROOT.parent
SPEC=importlib.util.spec_from_file_location('audit_g32_zip',ROOT/'scripts/audit_g3_2_upload.py')
MOD=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)
SOURCE=MASTER/'evidence/g3_2/run_20261018T000120Z/original_uploaded_g3_2_evidence.zip'

def test_uploaded_original_ablation_bundle_72_probabilities_and_no_holdout():
    out=MOD.audit(SOURCE)
    assert out['variants_reconciled']==72
    assert out['independently_recomputed_brier_auc_variants']==72
    assert out['all_bootstrap_lower_bounds_nonpositive']
    assert not out['holdout_2025_plus_scored'] and not out['models_promoted']
    assert out['archive_sha256']==json.loads((ROOT/'reports/g3_2/independent_file_audit.json').read_text())['archive_sha256']

def test_mutated_user_zip_fails_closed(tmp_path):
    b=bytearray(SOURCE.read_bytes())
    with zipfile.ZipFile(SOURCE) as z:
        info=z.getinfo('reports/g3_2/real_source_feature_ablation/predictions_h5_xgboost_full.csv')
        ofs=info.header_offset
        name_len,extra_len=struct.unpack_from('<HH', b, ofs+26)
        data_start=ofs+30+name_len+extra_len
    b[data_start+17]^=16  # change compressed CSV payload, not an unrelated ZIP trailer
    p=tmp_path/'mutated.zip';p.write_bytes(b)
    with pytest.raises(Exception):
        MOD.audit(p)

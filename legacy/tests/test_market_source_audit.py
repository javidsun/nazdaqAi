import csv
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from market_source_audit import classify,analyze_csv

def test_adjusted_price_rejected():
    assert classify(94.4627,'2015-01-02')['execution_gate']=='BLOCK_ADJUSTED_PRICE_AS_FILL'

def test_raw_price_not_vendor_certified():
    assert classify(102.94,'2015-01-02')['execution_gate']=='STILL_REQUIRES_VENDOR_AUDIT'

def test_modern_anchor():
    assert classify(709.80,'2026-10-16')['basis']=='matches_raw_close'

def test_missing_anchor_prevents_approval(tmp_path):
    p=tmp_path/'short.csv'
    p.write_text('date,c\n2026-10-16,709.80\n')
    report=analyze_csv(p)
    assert report['status']=='BLOCK_LIVE_EXECUTION'
    assert report['missing_anchors']==['2015-01-02']

def test_bad_historical_basis_blocks(tmp_path):
    p=tmp_path/'bad.csv'
    p.write_text('date,c\n2015-01-02,94.4627\n2026-10-16,709.80\n')
    report=analyze_csv(p)
    assert report['status']=='BLOCK_LIVE_EXECUTION'

"""Auditable independent price-basis gate for prospective QQQ market datasets.

Two reference anchors are manual transcriptions from public history pages.
These are for a provenance *sanity check*, not a licensed data-feed audit.
"""
import argparse
import csv
import json
from pathlib import Path

ANCHORS = {
    '2015-01-02': {
        'raw_close': 102.94,
        'published_adjusted_close': 94.46,
        'source': 'https://finance.yahoo.com/quote/QQQ/history/',
    },
    '2026-10-16': {
        'raw_close': 709.80,
        'source': 'https://stockanalysis.com/etf/qqq/history/',
    },
}

def classify(observed_close, date, tolerance=0.08):
    reference = ANCHORS[date]
    raw_delta = abs(observed_close - reference['raw_close'])
    if raw_delta <= tolerance:
        return {'date':date,'observed_close':observed_close,'basis':'matches_raw_close',
                'delta_from_raw':round(raw_delta,4),'execution_gate':'STILL_REQUIRES_VENDOR_AUDIT'}
    if 'published_adjusted_close' in reference:
        adj_delta=abs(observed_close-reference['published_adjusted_close'])
        if adj_delta <= tolerance:
            return {'date':date,'observed_close':observed_close,'basis':'matches_dividend_adjusted_close',
                    'delta_from_raw':round(raw_delta,4),'execution_gate':'BLOCK_ADJUSTED_PRICE_AS_FILL'}
    return {'date':date,'observed_close':observed_close,'basis':'unreconciled',
            'delta_from_raw':round(raw_delta,4),'execution_gate':'BLOCK_UNRECONCILED_PRICE'}

def analyze_csv(path):
    prices={}
    with Path(path).open(newline='',encoding='utf8') as f:
        reader=csv.DictReader(f)
        if not {'date','c'}.issubset(reader.fieldnames or []):
            raise ValueError('Expected date,c columns')
        for row in reader:
            if row['date'] in ANCHORS:
                if row['date'] in prices:raise ValueError('Duplicate audit anchor')
                prices[row['date']]=float(row['c'])
    missing=sorted(set(ANCHORS)-set(prices))
    checks=[classify(prices[dt],dt) for dt in sorted(prices)]
    return {'anchor_checks':checks,'missing_anchors':missing,
            'status':'BLOCK_LIVE_EXECUTION' if missing or any(c['execution_gate']!='STILL_REQUIRES_VENDOR_AUDIT' for c in checks) else 'AUDIT_REQUIRED',
            'interpretation':'Adjustments create research-only synthetic price levels; never use as historical broker fills.'}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source-csv',type=Path,required=True)
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    report=analyze_csv(args.source_csv)
    value=json.dumps(report,indent=2)+'\n'
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(value)
    print(value)

if __name__=='__main__':main()

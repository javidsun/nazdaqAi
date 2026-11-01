"""Calculate complete G3 metrics only when G2 pinned-data gate passes."""
import argparse
import json
from pathlib import Path
from nasdaq_ai.g3_metrics import evaluate


def main():
    a=argparse.ArgumentParser()
    a.add_argument('--report',type=Path,default=Path('reports/g3/real_run/python_real_e2e.json'))
    a.add_argument('--adjusted',type=Path,default=Path('data/real/QQQ_adjusted.csv'))
    a.add_argument('--raw',type=Path,default=Path('data/real/QQQ_raw_adj_close.csv'))
    a.add_argument('--output',type=Path,default=Path('reports/g3/g3_evaluation.json'))
    q=a.parse_args()
    report=evaluate(q.report,q.adjusted,q.raw,q.output)
    print(json.dumps({'status':report['status'],'output':str(q.output),'issues':report['issues']}))
    return 2 if report['status'].startswith('BLOCKED') else 0

if __name__=='__main__':
    raise SystemExit(main())

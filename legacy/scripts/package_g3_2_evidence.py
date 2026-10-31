from pathlib import Path
from datetime import datetime,timezone
import zipfile,json,hashlib
root=Path(__file__).resolve().parents[1]
report=root/'reports/g3_2/real_source_feature_ablation/g3_2_ablation.json'
if not report.is_file():raise SystemExit('G3.2 result is missing; refuse to package')
spec=json.loads(report.read_text())
if (spec.get('status')!='G3_2_PINNED_SOURCE_DEV_ABLATION_EXECUTED_RESEARCH_ONLY'
   or spec.get('holdout_2025_plus_scored') is not False
   or spec.get('source_bytes_verified_in_this_python_run') is not True):
    raise SystemExit('G3.2 result has not passed its basic evidence gate')
output=root/'reports/g3_2'
paths=[root/'configs/g3_2_protocol.yml', report, report.parent/'python_dependencies_freeze.txt']
if not paths[-1].is_file():raise SystemExit('Missing frozen dependency manifest')
for fname,digest in spec['artifacts_sha256'].items():
    path=report.parent/fname
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise SystemExit('G3.2 output altered: '+fname)
    paths.append(path)
archive=output/('g3_2_ablation_evidence_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.zip')
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for path in paths:z.write(path,path.relative_to(root))
with zipfile.ZipFile(archive) as z:
    if z.testzip():raise SystemExit('Corrupt evidence ZIP')
print(json.dumps({'status':'G3_2_UPLOADABLE_DEVELOPMENT_RESEARCH_EVIDENCE',
                  'archive':str(archive.relative_to(root)), 'members':len(paths),
                  'sha256':hashlib.sha256(archive.read_bytes()).hexdigest()},indent=2))

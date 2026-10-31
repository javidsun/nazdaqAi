"""Fail closed on tracked artifacts and verify every imported legacy byte."""
import hashlib,json,re,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'manifests/SOURCE_MIGRATION.json').read_text())
assert manifest['status']=='SOURCE_ONLY_MIGRATED'
files=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
allowed={'.py','.md','.json','.yaml','.yml','.txt','.sh','.toml','.gitignore'}
secret=re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[0-9A-Z]{16}')
for name in filter(None,files):
 p=root/name
 assert not p.is_symlink(),name
 assert p.suffix.lower() in allowed or p.name=='.gitignore',name
 assert not any(x in {'.git','07_DATA','08_DERIVED','checkpoints','secrets','credentials'} for x in Path(name).parts),name
 assert not p.name.startswith('.env'),name
 data=p.read_bytes();data.decode('utf8')
 assert not data.startswith((b'PK\x03\x04',b'\x1f\x8b')),name
 assert not secret.search(data),f'Credential pattern in {name}'
 if p.suffix=='.py':compile(data,name,'exec')
 if p.suffix=='.sh':subprocess.run(['bash','-n',str(p)],check=True)
for row in manifest['records']:
 data=(root/row['destination']).read_bytes()
 assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256'],row['destination']
assert len(manifest['records'])==manifest['migrated']
original_legacy = {x['destination'] for x in manifest['records']}
restored_legacy = set()
receipt_path = root / 'docs/qa/CONFIG_RESTORATION_RECEIPT.json'
if receipt_path.exists():
 receipt = json.loads(receipt_path.read_text())
 assert receipt['status'] == 'RESTORED_FROM_VERIFIED_MASTER_NOT_COMMITTED'
 assert receipt['master_sha256'] == 'fc14e40d4e473c113a20a19531cc8f9df6d6e88599885f893a643f04b92d08a7'
 assert len(receipt['restored']) == 13, 'Expected exact 12 config files plus pyproject'
 expected_restore_names = {
  'legacy/configs/' + file_name for file_name in (
   'f0.json', 'f3_baselines.yml', 'f4_challengers.yml', 'f5_backtest.yml',
   'f7r_regime.yml', 'feature_catalog.yml', 'g3_1_protocol.yml',
   'g3_2_protocol.yml', 'g3_4_shadow_protocol.yml', 'g3_protocol.yml',
   'reward_protocol_four_models_v1.yml', 'reward_protocol_v1.yml'
  )
 } | {'legacy/pyproject.toml'}
 assert {x['destination'] for x in receipt['restored']} == expected_restore_names
 for restored in receipt['restored']:
  destination = restored['destination']
  assert destination.startswith('legacy/configs/') or destination == 'legacy/pyproject.toml'
  assert restored['original_member'] == 'NASDAQ_AI_MASTER_v1.8.0/project/' + destination[len('legacy/'):]
  assert destination not in restored_legacy and destination not in original_legacy
  contents = (root / destination).read_bytes()
  assert len(contents) == restored['bytes'] and hashlib.sha256(contents).hexdigest() == restored['sha256']
  restored_legacy.add(destination)
 assert 'legacy/configs/feature_catalog.yml' in restored_legacy
assert {n for n in files if n.startswith('legacy/')} == original_legacy | restored_legacy
m=json.loads((root/'manifests/MASTER_RELEASES.json').read_text())
assert m['sun']['mode']=='SHADOW_ONLY' and m['sun']['ensemble_weight']==0
print(f"PASS tracked-file safety, syntax and byte identity: {manifest['migrated']} legacy files")

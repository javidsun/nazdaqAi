"""The full catalog must never silently omit ADR/RFC files or current report markdown."""
from pathlib import Path
import importlib.util
import re
ROOT = Path(__file__).resolve().parents[1]

def test_all_adr_sections_split_losslessly():
    reg=(ROOT/'docs/ADR_REGISTER.md').read_text(encoding='utf8')
    starts=list(re.finditer(r'^## ADR-(\d{3})\b',reg,flags=re.M))
    ids=[]
    for i,m in enumerate(starts):
        adr_id='ADR-'+m.group(1)
        ids.append(adr_id)
        actual=(ROOT/'docs/adrs'/f'{adr_id}.md').read_text(encoding='utf8')
        expected=reg[m.start():starts[i+1].start() if i+1<len(starts) else len(reg)]
        assert actual==expected
    assert len(ids)==len(set(ids))==len(list((ROOT/'docs/adrs').glob('ADR-*.md')))

def test_all_docs_and_report_markdown_mirrored():
    spec=importlib.util.spec_from_file_location('knowledge_cli',ROOT/'scripts/knowledge_cli.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    paths=set(mod.DOCS)
    for part in ('docs','reports'):
        for path in (ROOT/part).rglob('*.md'):
            assert path.relative_to(ROOT).as_posix() in paths
    assert len({p for p in paths if p.startswith('docs/RFC-')})==len(list((ROOT/'docs').glob('RFC-*.md')))

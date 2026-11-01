"""Evidence and handoff guardrail tests; no market data required."""
from pathlib import Path
import importlib.util
import json
import subprocess
import sys

import pytest
import yaml
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1]


def cli_module():
    spec = importlib.util.spec_from_file_location('knowledge_cli', ROOT / 'scripts' / 'knowledge_cli.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_yaml_schema_and_integrity():
    m=cli_module()
    records, events, docs, sections=m.validate()
    assert records >= 40
    assert events >= 30
    assert docs >= 8
    assert sections > 100


def test_mirror_is_lossless_and_bound_to_markdown():
    m=cli_module()
    mirrors=m.read_yaml(ROOT/'knowledge'/'doc_mirror.yml')
    for row in mirrors['documents']:
        text=''.join(chunk['content'] for chunk in row['sections'])
        assert text == (ROOT / row['path']).read_text(encoding='utf-8')
        assert row['sha256'] == m.sha256(text)


def test_schema_blocks_unsupported_evidence_state():
    spec=json.loads((ROOT/'knowledge/schema/knowledge.schema.json').read_text(encoding='utf-8'))
    dataset=yaml.safe_load((ROOT/'knowledge/knowledge.yml').read_text(encoding='utf-8'))
    dataset['records'][0]['evidence_status']='ALWAYS_PROFITABLE'
    with pytest.raises(ValidationError):
        Draft202012Validator(spec).validate(dataset)


def test_active_scope_and_status_are_not_confused():
    d=yaml.safe_load((ROOT/'knowledge/knowledge.yml').read_text(encoding='utf-8'))
    assert d['current_guardrails']['horizons'] == [1,3,5]
    assert d['current_guardrails']['economic_profitability'] == 'NOT_DEMONSTRATED'
    assert 'G3_REAL_PYTHON_COMPLETED' in d['current_guardrails']['market_data_status']
    assert 'SOURCE_BYTES_NOT_INCLUDED_IN_MASTER' in d['current_guardrails']['market_data_status']
    assert 'G3_1' in d['current_guardrails']['trained_model_status']
    assert 'NO_CHAMPION' in d['current_guardrails']['trained_model_status']
    assert any(r['evidence_status']=='SUPERSEDED' for r in d['records'])
    assert any(r['evidence_status']=='ILLUSTRATIVE' for r in d['records'])


def test_validator_rejects_stale_markdown_mirror(monkeypatch, tmp_path):
    m=cli_module()
    altered=tmp_path/'example.md'
    altered.write_text('# Test\nchanged\n', encoding='utf-8')
    mirror=m.docs_payload()
    assert mirror == m.read_yaml(ROOT/'knowledge/doc_mirror.yml')
    original=list(m.DOCS)
    monkeypatch.setattr(m, 'DOCS', [str(altered)])
    with pytest.raises(AssertionError):
        assert m.docs_payload() == mirror
    monkeypatch.setattr(m, 'DOCS', original)

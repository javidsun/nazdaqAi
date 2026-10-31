"""Hermetic tests of the G3 network-to-Python byte bootstrap protocol."""
from __future__ import annotations

import base64
from dataclasses import replace
from hashlib import sha1
import json
from pathlib import Path
import pytest
import scripts.bootstrap_pinned_qqq as b


def _source(name, path, raw):
    return b.Source(name, 'owner/repo', 'deadbeef', path, f'{name}.csv',
                    b.git_blob_sha(raw), raw.split(b'\n')[0] + b'\n', 2)


def _inputs(monkeypatch):
    one = b'first,second\n1,2\n3,4\n'
    two = b'key,value\na,b\nc,d\n'
    sources = (_source('one','a.csv',one), _source('two','b.csv',two))
    monkeypatch.setattr(b,'SOURCES',sources)
    return sources, (one,two)


def test_two_pinned_sources_are_saved_and_offline_reverified(tmp_path,monkeypatch):
    sources,data=_inputs(monkeypatch)
    calls=[]
    def get(url):
        calls.append(url)
        return dict(zip((s.raw_url for s in sources),data))[url]
    receipt=b.bootstrap(tmp_path,getter=get)
    assert receipt['status']=='PINNED_REAL_SOURCE_BYTES_VERIFIED'
    assert [(tmp_path/s.file).read_bytes() for s in sources]==list(data)
    assert len(calls)==2
    receipt2=b.bootstrap(tmp_path, offline=True, getter=lambda u: pytest.fail('no network permitted'))
    assert all(v['transfer_method']=='verified_local_cache' for v in receipt2['sources'].values())
    assert json.loads((tmp_path/'source_receipts.json').read_text())['status']==receipt2['status']


def test_rest_fallback_after_network_failure(tmp_path,monkeypatch):
    sources,data=_inputs(monkeypatch)
    def get(url):
        for src,blob in zip(sources,data):
            if url==src.raw_url: raise OSError('network blocked')
            if url==src.api_url:
                return json.dumps({'type':'file','encoding':'base64',
                   'sha':src.blob_sha,'content':base64.b64encode(blob).decode()}).encode()
        raise AssertionError(url)
    report=b.bootstrap(tmp_path,getter=get)
    assert set(v['transfer_method'] for v in report['sources'].values())=={'github_rest_contents'}


def test_bad_data_on_both_transports_fails_without_partial_write(tmp_path,monkeypatch):
    sources,data=_inputs(monkeypatch)
    def get(url):
        if url==sources[0].raw_url: return data[0]
        return b'INVALID DATA'
    with pytest.raises(RuntimeError,match='all verified download methods failed'):
        b.bootstrap(tmp_path,getter=get)
    assert not any(p.is_file() for p in tmp_path.iterdir())


def test_existing_corrupted_file_fails_closed_without_overwrite(tmp_path,monkeypatch):
    sources,data=_inputs(monkeypatch)
    p=tmp_path/sources[0].file
    p.write_bytes(b'CORRUPTED')
    with pytest.raises(ValueError,match='CSV header'):
        b.bootstrap(tmp_path,getter=lambda _:pytest.fail('must not fetch'))
    assert p.read_bytes()==b'CORRUPTED'


def test_invalid_git_rest_sha_rejected(tmp_path,monkeypatch):
    sources,data=_inputs(monkeypatch)
    def get(url):
        if url==sources[0].api_url:
            return json.dumps({'type':'file','encoding':'base64','sha':'0'*40,
                'content':base64.b64encode(data[0]).decode()}).encode()
        raise OSError('no raw')
    with pytest.raises(RuntimeError, match='GitHub API SHA disagrees'):
        b.download_and_verify(sources[0],getter=get)


def test_staged_existing_valid_is_untouched_if_second_source_fails(tmp_path,monkeypatch):
    sources,data=_inputs(monkeypatch)
    (tmp_path/sources[0].file).write_bytes(data[0])
    with pytest.raises(RuntimeError):
        b.bootstrap(tmp_path,getter=lambda _: (_ for _ in ()).throw(OSError('DNS blocked')))
    assert (tmp_path/sources[0].file).read_bytes()==data[0]
    assert not (tmp_path/sources[1].file).exists()


def test_bootstrap_cli_network_failure_writes_machine_readable_blocked_status(tmp_path,monkeypatch,capsys):
    import sys
    monkeypatch.setattr(sys,'argv',['bootstrap_pinned_qqq.py','--output-dir',str(tmp_path)])
    monkeypatch.setattr(b,'bootstrap',lambda *a,**kw: (_ for _ in ()).throw(RuntimeError('all transports down')))
    with pytest.raises(SystemExit) as e:
        b.main()
    assert e.value.code == 2
    report=json.loads((tmp_path/'bootstrap_blocked.json').read_text())
    assert report['source_bytes_verified_in_python'] is False
    assert report['status']=='BLOCKED_SOURCE_NETWORK_OR_INTEGRITY'
    assert 'all transports down' in capsys.readouterr().err


def test_original_source_pins_are_the_declared_full_github_blobs():
    assert b.SOURCES[0].blob_sha == 'abc978abc89bd0cda7f62fa57023e077be797c83'
    assert b.SOURCES[1].blob_sha == '9b6f7f329008cba6790efd1a66af81e866306322'
    assert '/f7e60d082b9bb1ff1532c9a467ec6a8aa8375680/' in b.SOURCES[0].raw_url
    assert '/aedf2e6b57367731959072e242ef22e205d2505b/' in b.SOURCES[1].raw_url


def test_https_transport_uses_certifi_with_verification_enabled(monkeypatch):
    import ssl

    seen = {}

    class Response:
        headers = {'Content-Length': '3'}

        def read(self, size):
            assert size == b.MAX_RESPONSE + 1
            return b'abc'

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def fake_urlopen(req, *, timeout, context):
        seen['url'] = req.full_url
        seen['timeout'] = timeout
        seen['context'] = context
        return Response()

    monkeypatch.delenv('G3_CA_BUNDLE', raising=False)
    monkeypatch.delenv('SSL_CERT_FILE', raising=False)
    monkeypatch.setattr(b, 'urlopen', fake_urlopen)
    assert b.http_get('https://raw.githubusercontent.com/test/file.csv') == b'abc'
    assert seen['timeout'] == 40
    assert seen['context'].verify_mode == ssl.CERT_REQUIRED
    assert seen['context'].check_hostname is True
    assert b.trusted_ca_bundle().resolve() == Path(b.certifi.where()).resolve()


def test_https_transport_allows_explicit_approved_ca_bundle(monkeypatch):
    import ssl

    monkeypatch.setenv('G3_CA_BUNDLE', b.certifi.where())
    monkeypatch.setenv('SSL_CERT_FILE', '/not/the/chosen/one.pem')
    assert b.trusted_ca_bundle() == Path(b.certifi.where())
    context = b.tls_context()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True


def test_https_transport_rejects_missing_private_ca(monkeypatch, tmp_path):
    monkeypatch.setenv('G3_CA_BUNDLE', str(tmp_path / 'nonexistent.pem'))
    with pytest.raises(FileNotFoundError, match='CA bundle does not exist'):
        b.tls_context()


def test_https_transport_rejects_non_github_or_non_https(monkeypatch):
    with pytest.raises(ValueError, match='Only pinned GitHub HTTPS'):
        b.http_get('http://raw.githubusercontent.com/a/b')
    with pytest.raises(ValueError, match='Only pinned GitHub HTTPS'):
        b.http_get('https://example.org/data.csv')

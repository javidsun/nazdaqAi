#!/usr/bin/env python3
"""G3 source bootstrap: immutable, atomic, independently verifiable real CSV inputs.

Uses stdlib HTTP/SSL with an explicit certifi trusted CA bundle; NEVER uses synthetic market history.
This fixes setup on a host with internet; a sandbox with disabled DNS fails loudly.
"""
from __future__ import annotations

import argparse
import base64
from dataclasses import dataclass
from hashlib import sha1, sha256
import json
import os
import ssl
import sys
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi


@dataclass(frozen=True)
class Source:
    name: str
    repo: str
    ref: str
    path: str
    file: str
    blob_sha: str
    header: bytes
    min_lines: int

    @property
    def raw_url(self) -> str:
        return f"https://raw.githubusercontent.com/{self.repo}/{self.ref}/{self.path}"

    @property
    def api_url(self) -> str:
        return f"https://api.github.com/repos/{self.repo}/contents/{self.path}?ref={self.ref}"


SOURCES = (
    Source('adjusted_ohlcv', 'riverfjs/notification',
           'f7e60d082b9bb1ff1532c9a467ec6a8aa8375680', 'data/tickers/QQQ.csv',
           'QQQ_adjusted.csv', 'abc978abc89bd0cda7f62fa57023e077be797c83',
           b'date,o,h,l,c,v\n', 6900),
    Source('paired_raw_adjusted_closes', 'gitacoco/Allocast',
           'aedf2e6b57367731959072e242ef22e205d2505b', 'data/qqq_daily_adjusted.csv',
           'QQQ_raw_adj_close.csv', '9b6f7f329008cba6790efd1a66af81e866306322',
           b'symbol,date,close,adj_close\n', 6800),
)

MAX_RESPONSE = 8 * 1024 * 1024


def git_blob_sha(data: bytes) -> str:
    return sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()


def verify(data: bytes, source: Source) -> dict:
    if not data.startswith(source.header):
        raise ValueError(f'{source.name}: unexpected CSV header')
    if data.count(b'\n') < source.min_lines or not data.endswith(b'\n'):
        raise ValueError(f'{source.name}: truncated or noncanonical CSV')
    digest = git_blob_sha(data)
    if digest != source.blob_sha:
        raise ValueError(f'{source.name}: Git blob hash mismatch: {digest} != {source.blob_sha}')
    return {'source': source.name, 'git_blob_sha1': digest,
            'sha256': sha256(data).hexdigest(), 'bytes': len(data),
            'data_rows': data.count(b'\n') - 1, 'url': source.raw_url}


def trusted_ca_bundle() -> Path:
    """Explicit HTTPS trust roots for Python installations with missing macOS CA paths.

    Private TLS-inspection proxies require an administrator-approved PEM bundle;
    do not disable TLS verification or accept arbitrary server certificates.
    """
    custom = os.environ.get('G3_CA_BUNDLE') or os.environ.get('SSL_CERT_FILE')
    path = Path(custom).expanduser() if custom else Path(certifi.where())
    if not path.is_file():
        raise FileNotFoundError(f'CA bundle does not exist: {path}')
    return path


def tls_context() -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=str(trusted_ca_bundle()))
    if context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname:
        raise RuntimeError('TLS certificate and hostname verification must remain enabled')
    return context


def http_get(url: str) -> bytes:
    if not url.startswith(('https://raw.githubusercontent.com/', 'https://api.github.com/')):
        raise ValueError('Only pinned GitHub HTTPS transport hosts are allowed')
    req = Request(url, headers={
        'User-Agent': 'nasdaq-ai-research-pinned-source-bootstrap/1.1',
        'Accept': 'application/vnd.github+json' if 'api.github.com' in url else 'text/csv',
    })
    with urlopen(req, timeout=40, context=tls_context()) as response:
        length = response.headers.get('Content-Length')
        if length and int(length) > MAX_RESPONSE:
            raise ValueError('Source response exceeds permitted size')
        data = response.read(MAX_RESPONSE + 1)
    if len(data) > MAX_RESPONSE:
        raise ValueError('Source response exceeds permitted size')
    return data


def download_and_verify(source: Source, *, getter=http_get) -> tuple[bytes, dict]:
    failures = []
    for kind, url in [('raw', source.raw_url), ('github_rest_contents', source.api_url)]:
        try:
            response = getter(url)
            if kind == 'github_rest_contents':
                payload = json.loads(response)
                if payload.get('type') != 'file' or payload.get('encoding') != 'base64':
                    raise ValueError('GitHub contents API returned unexpected payload')
                if payload.get('sha') != source.blob_sha:
                    raise ValueError('GitHub API SHA disagrees with pinned source')
                response = base64.b64decode(payload['content'], validate=False)
            receipt = verify(response, source)
            receipt['transfer_method'] = kind
            return response, receipt
        except (OSError, HTTPError, URLError, ValueError, KeyError, TypeError) as exc:
            failures.append({'method': kind, 'error': f'{type(exc).__name__}: {exc}'})
    raise RuntimeError(f'{source.name}: all verified download methods failed: {json.dumps(failures)}')


def atomic_write(dest: Path, content: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, prefix='.qqq-pinned-', delete=False) as fp:
            temp_path = Path(fp.name)
            fp.write(content)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(temp_path, dest)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def bootstrap(out_dir: Path, *, offline: bool = False, getter=http_get) -> dict:
    # Validate and stage ALL data sources before writing either source; no partial
    # source publication on a failed second download. Existing verified files need
    # no network and cannot silently be replaced by an unpinned updated release.
    pending = {}
    receipts = {}
    for src in SOURCES:
        dest = out_dir / src.file
        if dest.is_file():
            current = dest.read_bytes()
            receipt = verify(current, src)  # fail closed even when internet exists
            receipt['transfer_method'] = 'verified_local_cache'
            receipts[src.name] = receipt
        else:
            if offline:
                raise FileNotFoundError(f'{src.name}: no valid local source at {dest}')
            content, receipt = download_and_verify(src, getter=getter)
            pending[dest] = content
            receipts[src.name] = receipt
    for dest, content in pending.items():
        atomic_write(dest, content)
    # End-to-end persisted-byte comparison, not just download-response comparison.
    for src in SOURCES:
        verified = verify((out_dir / src.file).read_bytes(), src)
        if verified['sha256'] != receipts[src.name]['sha256']:
            raise AssertionError('Persisted bytes changed during atomic write')
    manifest = {'status': 'PINNED_REAL_SOURCE_BYTES_VERIFIED',
                'purpose': 'G3 research data bootstrap, not broker feed certification',
                'holdout_access_policy': 'pipeline_must_not_score_2025_plus',
                'sources': receipts}
    atomic_write(out_dir / 'source_receipts.json', (json.dumps(manifest, indent=2) + '\n').encode())
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description='Acquire or verify the two immutable original QQQ CSVs.')
    parser.add_argument('--output-dir', type=Path, default=Path('data/real'))
    parser.add_argument('--offline', action='store_true', help='Check already downloaded data without network')
    args = parser.parse_args()
    try:
        manifest = bootstrap(args.output_dir, offline=args.offline)
    except (RuntimeError, ValueError, OSError, AssertionError) as exc:
        report = {'status': 'BLOCKED_SOURCE_NETWORK_OR_INTEGRITY',
                  'source_bytes_verified_in_python': False,
                  'error_class': type(exc).__name__, 'reason': str(exc),
                  'next_action': ('For Mac TLS errors, retry with the certifi trusted CA bundle or an approved G3_CA_BUNDLE; '
                                 'never disable certificate verification. For DNS errors, use an internet-enabled host.')}
        atomic_write(args.output_dir / 'bootstrap_blocked.json',
                     (json.dumps(report, indent=2) + '\n').encode())
        print(json.dumps(report, indent=2), file=sys.stderr)
        raise SystemExit(2)
    (args.output_dir / 'bootstrap_blocked.json').unlink(missing_ok=True)
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()

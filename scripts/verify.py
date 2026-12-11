#!/usr/bin/env python3
"""Validate generated Release hashes, compressed indexes and package downloads."""
import bz2
import gzip
import hashlib
import json
import lzma
from pathlib import Path
import sys


def verify(root):
    root = root.resolve()
    packages = (root / 'Packages').read_bytes()
    for suffix, decompress in (('gz', gzip.decompress), ('bz2', bz2.decompress), ('xz', lzma.decompress)):
        if decompress((root / ('Packages.' + suffix)).read_bytes()) != packages:
            raise ValueError('Compressed index does not match Packages: ' + suffix)
    current = None
    checked = 0
    for line in (root / 'Release').read_text(encoding='utf-8').splitlines():
        if line in ('MD5Sum:', 'SHA1:', 'SHA256:', 'SHA512:'):
            current = {'MD5Sum:': 'md5', 'SHA1:': 'sha1', 'SHA256:': 'sha256', 'SHA512:': 'sha512'}[line]
        elif line.startswith(' ') and current:
            digest, size, name = line.split()
            if name not in ('Packages', 'Packages.gz', 'Packages.bz2', 'Packages.xz'):
                raise ValueError('Unexpected Release entry: ' + name)
            contents = (root / name).read_bytes()
            if len(contents) != int(size) or hashlib.new(current, contents).hexdigest() != digest:
                raise ValueError('Release checksum mismatch: ' + name)
            checked += 1
        else:
            current = None
    if checked != 16:
        raise ValueError('Incomplete Release hash sections')
    data = json.loads((root / 'repo-data.json').read_text(encoding='utf-8'))
    for pkg in data['packages']:
        path = (root / pkg['filename']).resolve()
        if root not in path.parents or not path.is_file():
            raise ValueError('Invalid package path')
        if path.stat().st_size != pkg['size']:
            raise ValueError('Package size mismatch: ' + pkg['id'])
        h = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(block)
        if h.hexdigest() != pkg['sha256']:
            raise ValueError('Package SHA256 mismatch: ' + pkg['id'])
    if data['repo']['packageCount'] != len(data['packages']):
        raise ValueError('Incorrect package count')
    required = ('index.html', 'package.html', 'app.js', 'style.css', 'CydiaIcon.png')
    for name in required:
        if not (root / name).is_file():
            raise ValueError('Missing website asset: ' + name)
    if data['repo'].get('signed'):
        for name in ('InRelease', 'Release.gpg', 'repo-key.asc', 'repo-key.gpg'):
            if not (root / name).is_file():
                raise ValueError('Missing signature asset: ' + name)
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('Pages artifact must not include symlinks')
    print(f'PASS: compressed indexes, 16 Release hashes, {len(data["packages"])} package hash(es), website assets')


if __name__ == '__main__':
    try:
        verify(Path(sys.argv[1] if len(sys.argv) > 1 else 'public'))
    except (ValueError, OSError) as exc:
        raise SystemExit('Verification failed: ' + str(exc))

#!/usr/bin/env python3
"""Optionally sign a generated repository. Private keys are never published."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def sign(output):
    secret = os.environ.get('APT_SIGNING_KEY', '').strip()
    if not secret:
        print('APT_SIGNING_KEY not set: publishing an unsigned Release.')
        return
    if '-----BEGIN PGP PRIVATE KEY BLOCK-----' not in secret:
        raise RuntimeError('APT_SIGNING_KEY must contain an ASCII-armored private key')
    if not shutil.which('gpg'):
        raise RuntimeError('Install gnupg to sign Release')
    with tempfile.TemporaryDirectory(prefix='jibo-gpg-') as home:
        os.chmod(home, 0o700)
        base = ['gpg', '--homedir', home, '--batch', '--yes', '--no-tty']

        def run(args, data=None):
            result = subprocess.run(base + args, input=data, capture_output=True)
            if result.returncode:
                # GPG stderr can contain key details; keep diagnostics non-sensitive.
                raise RuntimeError('GPG operation failed: ' + args[0])
            return result.stdout

        try:
            run(['--import'], secret.encode())
            listing = run(['--with-colons', '--list-secret-keys']).decode()
            fingerprints = []
            awaiting_primary = False
            for line in listing.splitlines():
                values = line.split(':')
                if values[0] == 'sec':
                    awaiting_primary = True
                elif values[0] == 'fpr' and awaiting_primary:
                    fingerprints.append(values[9])
                    awaiting_primary = False
            if len(fingerprints) != 1:
                raise RuntimeError('Provide exactly one primary APT signing key')
            fingerprint = fingerprints[0]
            phrase = Path(home) / 'passphrase'
            phrase.write_text(os.environ.get('APT_SIGNING_PASSPHRASE', '') + '\n')
            os.chmod(phrase, 0o600)
            signing = ['--pinentry-mode', 'loopback', '--passphrase-file', str(phrase),
                       '--local-user', fingerprint, '--digest-algo', 'SHA256']
            run(signing + ['--clearsign', '--output', str(output / 'InRelease'), str(output / 'Release')])
            run(signing + ['--armor', '--detach-sign', '--output', str(output / 'Release.gpg'),
                           str(output / 'Release')])
            public = run(['--armor', '--export', fingerprint])
            (output / 'repo-key.asc').write_bytes(public)
            (output / 'repo-key.gpg').write_bytes(run(['--export', fingerprint]))
            run(['--verify', str(output / 'Release.gpg'), str(output / 'Release')])
            run(['--verify', str(output / 'InRelease')])
            path = output / 'repo-data.json'
            data = json.loads(path.read_text(encoding='utf-8'))
            data['repo'].update({'signed': True, 'keyFingerprint': fingerprint})
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            print('Signed Release and InRelease. Public key fingerprint: ' + fingerprint)
        finally:
            if shutil.which('gpgconf'):
                subprocess.run(['gpgconf', '--homedir', home, '--kill', 'gpg-agent'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', nargs='?', default='public')
    args = parser.parse_args()
    try:
        sign(Path(args.output).absolute())
    except (RuntimeError, OSError) as exc:
        parser.exit(1, str(exc) + '\n')

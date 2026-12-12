import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'scripts'))
import build
import verify


@unittest.skipUnless(shutil.which('dpkg-deb') and shutil.which('dpkg'), 'dpkg is required')
class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / 'project'
        self.root.mkdir()
        (self.root / 'debs').mkdir()
        shutil.copytree(PROJECT / 'site', self.root / 'site')
        config = json.loads((PROJECT / 'repo.json').read_text(encoding='utf-8'))
        config['url'] = ''  # fixtures exercise an unconfigured local preview
        config['hideDepictions'] = False  # also test the original link-enabled behavior
        (self.root / 'repo.json').write_text(json.dumps(config), encoding='utf-8')
        self.old_root = build.ROOT
        build.ROOT = self.root
        self.out = self.root / 'public'

    def tearDown(self):
        build.ROOT = self.old_root
        self.temp.cleanup()

    def fixture(self, filename='demo.deb', package='com.jibo.test', architecture='iphoneos-arm64', version='1.0', extra_fields=''):
        source = self.root / ('fixture-' + filename)
        (source / 'DEBIAN').mkdir(parents=True)
        (source / 'DEBIAN' / 'control').write_text(
            f'Package: {package}\nVersion: {version}\nArchitecture: {architecture}\n'
            'Maintainer: Repository Test <test@example.invalid>\nName: 测试插件\n'
            'Description: 测试软件包，不发布\n Extended description.\n .\n Second paragraph.\n'
            'Section: Tweaks\nDepends: firmware (>= 15.0)\n' + extra_fields, encoding='utf-8')
        script = source / 'DEBIAN' / 'postinst'
        script.write_text('#!/bin/sh\ntouch ' + str(self.root / 'EXECUTED') + '\n')
        script.chmod(0o755)
        result = subprocess.run(['dpkg-deb', '--build', '--root-owner-group', str(source),
                                 str(self.root / 'debs' / filename)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return self.root / 'debs' / filename

    def test_empty_repository_is_valid(self):
        build.build(self.out)
        verify.verify(self.out)
        self.assertEqual((self.out / 'Packages').read_bytes(), b'')
        data = json.loads((self.out / 'repo-data.json').read_text())
        self.assertFalse(data['repo']['configured'])
        self.assertEqual(data['repo']['packageCount'], 0)

    def test_architectures_metadata_and_hashes(self):
        for i, arch in enumerate(('iphoneos-arm', 'iphoneos-arm64', 'iphoneos-arm64e', 'all')):
            self.fixture(f'demo-{i}.deb', architecture=arch)
        build.build(self.out, 'https://example.github.io/jibo-repo')
        verify.verify(self.out)
        text = (self.out / 'Packages').read_text()
        self.assertEqual(text.count('Package: com.jibo.test'), 4)
        self.assertIn('Depiction: https://example.github.io/jibo-repo/package.html?id=com.jibo.test', text)
        self.assertNotIn('EXECUTED', [p.name for p in self.root.iterdir()])
        data = json.loads((self.out / 'repo-data.json').read_text())
        self.assertEqual(data['repo']['url'], 'https://example.github.io/jibo-repo/')
        self.assertEqual(len(data['packages']), 4)
        self.assertIn('Second paragraph.', data['packages'][0]['description'])
        for pkg in data['packages']:
            self.assertIn('SHA256: ' + pkg['sha256'], text)
            self.assertEqual(hashlib.sha256((self.out / pkg['filename']).read_bytes()).hexdigest(), pkg['sha256'])

    def test_hidden_depictions_not_generated(self):
        package = self.fixture()
        before = package.read_bytes()
        config = json.loads((self.root / 'repo.json').read_text())
        config['hideDepictions'] = True
        (self.root / 'repo.json').write_text(json.dumps(config))
        for base in ('', 'https://example.github.io/jibo-repo/'):
            with self.subTest(base=base):
                build.build(self.out, base)
                verify.verify(self.out)
                fields = build.read_control((self.out / 'Packages').read_text())
                self.assertFalse(build.DEPICTION_FIELDS.intersection(k.lower() for k in fields))
                self.assertEqual((self.out / 'debs' / package.name).read_bytes(), before)
                self.assertEqual(fields['Description'].splitlines()[0], '测试软件包，不发布')
                if base:
                    self.assertIn('Icon', fields)

    def test_hidden_depictions_strip_package_fields(self):
        self.fixture(extra_fields='dEpIcTiOn: https://example.invalid/detail\n continuation\n'
                     'SileoDepiction: https://example.invalid/native.json\n'
                     'NativeDepiction: https://example.invalid/other.json\n')
        config = json.loads((self.root / 'repo.json').read_text())
        config['hideDepictions'] = True
        (self.root / 'repo.json').write_text(json.dumps(config))
        for base in ('', 'https://example.github.io/jibo-repo/'):
            with self.subTest(base=base):
                build.build(self.out, base)
                text = (self.out / 'Packages').read_text()
                self.assertNotIn('https://example.invalid', text)
                self.assertNotIn(' continuation', text)
                self.assertNotIn('depiction:', text.lower())

    def test_visible_depictions_preserve_package_fields(self):
        self.fixture(extra_fields='Depiction: https://example.invalid/detail\n'
                     'SileoDepiction: https://example.invalid/native.json\n')
        build.build(self.out, 'https://example.github.io/jibo-repo/')
        text = (self.out / 'Packages').read_text()
        self.assertIn('Depiction: https://example.invalid/detail\n', text)
        self.assertIn('SileoDepiction: https://example.invalid/native.json\n', text)
        self.assertNotIn('package.html?id=', text)

    def test_depiction_setting_requires_boolean(self):
        config = json.loads((self.root / 'repo.json').read_text())
        config['hideDepictions'] = 'true'
        with self.assertRaisesRegex(ValueError, 'hideDepictions'):
            build.validate_config(config)

    def test_duplicate_identity_rejected(self):
        self.fixture('one.deb')
        self.fixture('two.deb')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            build.build(self.out)

    def test_multiple_versions_preserved(self):
        self.fixture('one.deb', version='1:1.0~beta1-1')
        self.fixture('two.deb', version='1:1.0-1')
        build.build(self.out)
        self.assertEqual((self.out / 'Packages').read_text().count('Package: com.jibo.test'), 2)

    def test_non_ascii_filename_rejected(self):
        package = self.fixture()
        package.rename(package.with_name('插件.deb'))
        with self.assertRaisesRegex(ValueError, 'ASCII'):
            build.build(self.out)

    def test_package_symlink_rejected(self):
        package = self.fixture()
        (package.parent / 'linked.deb').symlink_to(package)
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            build.build(self.out)

    def test_invalid_archive_rejected(self):
        (self.root / 'debs' / 'broken.deb').write_bytes(b'not a deb')
        with self.assertRaisesRegex(ValueError, 'Invalid .deb'):
            build.build(self.out)

    def test_never_overwrite_project(self):
        with self.assertRaisesRegex(ValueError, 'Unsafe output'):
            build.build(self.root)
        self.assertTrue((self.root / 'repo.json').is_file())

    def test_never_delete_existing_non_generated_directory(self):
        self.out.mkdir()
        marker = self.out / 'my-important-file'
        marker.write_text('keep')
        with self.assertRaisesRegex(ValueError, 'non-generated'):
            build.build(self.out)
        self.assertEqual(marker.read_text(), 'keep')

    def test_repeat_build_succeeds(self):
        build.build(self.out)
        build.build(self.out)
        verify.verify(self.out)

    def test_tampered_index_detected(self):
        build.build(self.out)
        (self.out / 'Packages.gz').write_bytes(b'broken')
        with self.assertRaises((ValueError, OSError, EOFError)):
            verify.verify(self.out)

    def test_tampered_deb_detected(self):
        self.fixture()
        build.build(self.out)
        (self.out / 'debs' / 'demo.deb').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'size mismatch'):
            verify.verify(self.out)

    def test_url_validation(self):
        for url in ('http://example.com', 'https://user:pass@example.com', 'https://example.com/?x=1',
                    'javascript:alert(1)', 'https://example.com/#fragment'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                build.normalize_url(url)
        self.assertEqual(build.normalize_url('https://a.github.io/repo'), 'https://a.github.io/repo/')

    def test_malformed_control_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Orphan'):
            build.read_control(' continuation\n')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            build.read_control('Package: a\npackage: b\n')


if __name__ == '__main__':
    unittest.main()

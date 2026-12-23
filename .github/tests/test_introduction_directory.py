"""Replay a portable introduction through both publication passes."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest

from test_introduction_format import FIXTURE, HTML_FEATURE, INDEX, unpack
from extract_science import project_verified

DIRECTORY_FEATURE = 'attachment-introduction-directory-v1'


def directory_package(fmt='html', asset='icons/图标 #1.png', *, damage=False, nested=False, extra=None, data=b'Methods', assets=None, declared=True):
    with tarfile.open(FIXTURE) as archive:
        members = {item.name: archive.extractfile(item).read() for item in archive
                   if item.isfile() and not item.name.startswith('attachment/')}
        index = json.loads(archive.extractfile(INDEX).read())
    manifest = json.loads(members['manifest.json'])
    features = ['attachment']
    if declared:
        features.append(DIRECTORY_FEATURE)
    if fmt == 'html':
        features.append(HTML_FEATURE)
    manifest['requiredFeatures'] = features
    members['manifest.json'] = json.dumps(manifest).encode()
    entry = 'introduction.' + fmt
    row = dict(index['files'][0], name=entry, originalName=entry, size=len(data),
               sha256=hashlib.sha256(data).hexdigest(), mimeType='text/html' if fmt == 'html' else 'text/markdown')
    index.update(introductionFormat=fmt, categories=[], files=[row], resourceReferences=[])
    members[('attachment/introduction/' if nested else 'attachment/') + entry] = b'!' * len(data) if damage else data
    if asset:
        members['attachment/introduction/' + asset] = b'png data'
    members.update({'attachment/introduction/' + path: value for path, value in (assets or {}).items()})
    if extra:
        members[extra] = b'extra'
    members[INDEX] = json.dumps(index).encode()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz') as archive:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class IntroductionDirectoryTests(unittest.TestCase):
    def test_directory_assets_have_no_introduction_specific_count_or_depth_limit(self):
        assets = {f'assets/{i}/image.png': b'image' for i in range(300)}
        assets['assets/' + '/'.join(f'level{i}' for i in range(10)) + '/字体.woff2'] = b'font'
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.science'
            path.write_bytes(directory_package(assets=assets))
            target = Path(tmp) / 'out'
            target.mkdir()
            files = unpack(path, target, verify_only=True)
            self.assertEqual(sum(f['path'].startswith('attachment/introduction/') for f in files), 303)

    def test_discovery_projection_preserves_utf8_and_respects_manifest_limit(self):
        verified = [{'path': 'manifest.json'}]
        manifest = {'title': '文' * 1_400_000}
        result = project_verified(verified, {'manifest.json': manifest})
        self.assertLess(result[0]['bytes'], 8 * 1024 ** 2)
        manifest['title'] *= 2
        with self.assertRaisesRegex(ValueError, 'size limit'):
            project_verified(verified, {'manifest.json': manifest})

    def test_rejects_invalid_nested_html_before_projection(self):
        for data in (bytes([255]), b'a' * (8 * 1024 ** 2 + 1)):
            with TemporaryDirectory() as tmp:
                path = Path(tmp) / 'test.science'
                path.write_bytes(directory_package(nested=True, data=data))
                target = Path(tmp) / 'out'
                target.mkdir()
                for audit in (True, False):
                    with self.assertRaises(ValueError):
                        unpack(path, target, verify_only=audit)
                    self.assertFalse(list(target.iterdir()))

    def test_mirror_alone_requires_the_directory_feature(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'test.science'
            target = Path(tmp) / 'out'
            target.mkdir()
            for nested, declared in [(False, True), (True, False)]:
                source.write_bytes(directory_package(nested=nested, asset=None, declared=declared))
                for audit in (True, False):
                    with self.assertRaisesRegex(ValueError, 'directory feature'):
                        unpack(source, target, verify_only=audit)
            source.write_bytes(directory_package(nested=True, asset=None))
            self.assertEqual(unpack(source, target, verify_only=True), unpack(source, target))

    def test_directory_only_round_trip(self):
        for fmt in ('md', 'html'):
            with self.subTest(fmt=fmt), TemporaryDirectory() as tmp:
                root = Path(tmp)
                source = root / 'test.science'
                source.write_bytes(directory_package(fmt, nested=fmt == 'html'))
                target = root / 'out'
                target.mkdir()
                audit = unpack(source, target, verify_only=True)
                self.assertEqual(unpack(source, target), audit)
                self.assertEqual((target / 'attachment/introduction/icons/图标 #1.png').read_bytes(), b'png data')
                self.assertFalse((target / ('attachment/introduction.' + fmt)).exists())
                self.assertEqual((target / ('attachment/introduction/introduction.' + fmt)).read_bytes(), b'Methods')
                index = json.loads((target / INDEX).read_bytes())
                self.assertEqual(index['schemaVersion'], 1)
                self.assertEqual([row['name'] for row in index['files']], ['introduction.' + fmt])

    def test_legacy_copies_are_both_verified_and_only_the_nested_entry_is_published(self):
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'test.science'
            target = Path(tmp) / 'out'
            target.mkdir()
            for root, nested in [(True, b'Methods'), (False, b'corrupt'), (False, b'Methods')]:
                source.write_bytes(directory_package(damage=root, asset=None, assets={'introduction.html': nested}))
                if root or nested != b'Methods':
                    for audit in (True, False):
                        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                            unpack(source, target, verify_only=audit)
            audit = unpack(source, target, verify_only=True)
            self.assertEqual(audit, unpack(source, target))
            self.assertFalse((target / 'attachment/introduction.html').exists())
            self.assertEqual((target / 'attachment/introduction/introduction.html').read_bytes(), b'Methods')

    def test_rejects_invalid_or_unverified_members(self):
        for options in [dict(damage=True), dict(extra='attachment/other.png'), dict(asset='logo.png'),
                        dict(asset='attachment/logo.png'), dict(asset='.resources/logo.png'),
                        dict(fmt='md', asset='assets/a.js'), dict(extra='attachment/introduction/ICONS/a.png'),
                        dict(asset='assets/%252e%252e/x.png'), dict(asset='assets/CON.png'),
                        dict(asset='assets/.hidden/logo.png'), dict(asset='assets/e\u0301.png'),
                        dict(extra='attachment/introduction/introduction.html'), dict(asset='assets/../logo.png')]:
            with self.subTest(**options), TemporaryDirectory() as tmp:
                root = Path(tmp)
                source = root / 'test.science'
                source.write_bytes(directory_package(**options))
                target = root / 'out'
                target.mkdir()
                for audit in (True, False):
                    with self.assertRaises(ValueError):
                        unpack(source, target, verify_only=audit)
                    self.assertFalse(list(target.iterdir()))

    def test_all_introduction_members_are_download_only(self):
        from science_attachments import upload_headers
        for name in ('introduction.html', 'scripts/main.js', 'icons/logo.svg',
                     'data/attachment/attachment.json'):
            with self.subTest(name=name):
                headers = upload_headers('study/attachment/introduction/' + name)
                self.assertEqual(headers['ContentType'], 'application/octet-stream')
                self.assertTrue(headers['ContentDisposition'].startswith('attachment;'))
        self.assertEqual(upload_headers('study/attachment/attachment.json'),
                         {'ContentType': 'application/json'})

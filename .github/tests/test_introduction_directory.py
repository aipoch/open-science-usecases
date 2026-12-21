"""Replay a portable introduction through both publication passes."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest

from test_introduction_format import FIXTURE, HTML_FEATURE, INDEX, unpack
from science_attachments import validate_introduction

DIRECTORY = 'attachment-introduction-directory-v1'


def directory_package(fmt='html', asset='icons/图标.png', *, damage=False, declare=True):
    with tarfile.open(FIXTURE) as archive:
        members = {item.name: archive.extractfile(item).read() for item in archive
                   if item.isfile() and not item.name.startswith('attachment/')}
        index = json.loads(archive.extractfile(INDEX).read())
    manifest = json.loads(members['manifest.json'])
    features = ['attachment']
    if declare:
        features.append(DIRECTORY)
    if fmt == 'html':
        features.append(HTML_FEATURE)
    manifest['requiredFeatures'] = features
    members['manifest.json'] = json.dumps(manifest).encode()
    entry = 'introduction.' + fmt
    rows = []
    for name, data, mime in [(entry, b'Methods', 'text/html' if fmt == 'html' else 'text/markdown'),
                             (asset, b'png data', 'image/png')]:
        rows.append(dict(path=name, size=len(data), sha256=hashlib.sha256(data).hexdigest(), mimeType=mime))
        members['attachment/introduction/' + name] = b'!' * len(data) if damage and asset == name else data
    index.update(schemaVersion=2, categories=[], files=[], resourceReferences=[],
                 introduction=dict(format=fmt, entry=entry, files=rows))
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
        entry = dict(path='introduction.html', size=7, sha256='a' * 64, mimeType='text/html')
        assets = [
            dict(path=f'assets/{index}/image.png', size=1, sha256='b' * 64, mimeType='image/png')
            for index in range(300)
        ]
        deep = dict(
            path='assets/' + '/'.join(f'level{index}' for index in range(10)) + '/font.woff2',
            size=1,
            sha256='c' * 64,
            mimeType='font/woff2'
        )
        self.assertEqual(validate_introduction({
            'format': 'html', 'entry': 'introduction.html', 'files': [entry, *assets, deep]
        }), 'html')

    def test_directory_only_round_trip(self):
        for fmt in ('md', 'html'):
            with self.subTest(fmt=fmt), TemporaryDirectory() as tmp:
                root = Path(tmp)
                source = root / 'test.science'
                source.write_bytes(directory_package(fmt))
                target = root / 'out'
                target.mkdir()
                audit = unpack(source, target, verify_only=True)
                self.assertEqual(unpack(source, target), audit)
                self.assertEqual((target / 'attachment/introduction/icons/图标.png').read_bytes(), b'png data')
                self.assertIn(DIRECTORY, json.loads((target / 'manifest.json').read_bytes())['requiredFeatures'])

    def test_rejects_invalid_or_unverified_members(self):
        for options in [dict(damage=True), dict(declare=False), dict(asset='logo.png'),
                        dict(asset='attachment/logo.png'), dict(asset='.resources/logo.png'),
                        dict(asset='assets/a.js'), dict(asset='assets/../logo.png')]:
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

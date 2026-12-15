"""Exercise both publication passes against real package members and hashes."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from extract_science import unpack

FIXTURE = Path(__file__).parent / 'fixtures/attachments/canonical-v1.science'
INDEX = 'attachment/attachment.json'
HTML_FEATURE = 'attachment-introduction-html-v1'


def introduction_package(path, fmt, *, damage=False, only_html=False, html=b'<p>Methods</p>', declare=None):
    with tarfile.open(FIXTURE) as archive:
        members = {item.name: archive.extractfile(item).read() for item in archive if item.isfile()}
    index = json.loads(members[INDEX])
    note = index['files'][0]
    if only_html:
        for row in index['files']:
            del members['attachment/' + row['name']]
        index.update(files=[], categories=[], resourceReferences=[])
        manifest = json.loads(members['manifest.json'])
        manifest['requiredFeatures'] = ['attachment']
        members['manifest.json'] = json.dumps(manifest).encode()
    # JSON metadata can carry an escaped, unpaired UTF-16 surrogate from its original producer.
    if len(index['files']) > 1:
        index['files'][1]['originalName'] = 'legacy' + chr(0xd800)
    if html is not None:
        index['files'].append(dict(note, id='att_html', name='introduction.html', originalName='Methods.html',
                                   size=len(html), mimeType='text/html', sha256=hashlib.sha256(html).hexdigest()))
        members['attachment/introduction.html'] = b'!' * len(html) if damage else html
    if declare is None:
        declare = fmt == 'html' and html is not None
    if declare:
        manifest = json.loads(members['manifest.json'])
        manifest['requiredFeatures'].append(HTML_FEATURE)
        members['manifest.json'] = json.dumps(manifest).encode()
    if fmt != 'absent':
        index['introductionFormat'] = fmt
    members[INDEX] = json.dumps(index).encode()
    with tarfile.open(path, 'w:gz') as archive:
        for key, data in members.items():
            entry = tarfile.TarInfo(key)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))


class IntroductionFormatTests(unittest.TestCase):
    def test_projection_and_audit_agree(self):
        for fmt, expected in [('absent', 'md'), ('md', 'md'), ('html', 'html')]:
            with self.subTest(fmt=fmt), TemporaryDirectory() as tmp:
                root = Path(tmp)
                package = root / 'case.science'
                introduction_package(package, fmt)
                out = root / 'extract'
                out.mkdir()
                audit = unpack(package, out, verify_only=True)
                self.assertEqual(unpack(package, out), audit)
                files = json.loads((out / INDEX).read_bytes())['files']
                names = [f['name'] for f in files if f['name'].startswith('introduction.')]
                self.assertEqual(names, ['introduction.' + expected])
                features = json.loads((out / 'manifest.json').read_bytes())['requiredFeatures']
                self.assertEqual(HTML_FEATURE in features, expected == 'html')
                self.assertEqual(sorted(p.name for p in (out / 'attachment').glob('introduction.*')), names)
                for item in audit:
                    data = (out / item['path']).read_bytes()
                    self.assertEqual((len(data), hashlib.sha256(data).hexdigest()),
                                     (item['bytes'], item['sha256']))

    def test_html_feature_must_match_the_selected_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / 'case.science'
            out = root / 'extract'
            out.mkdir()
            for fmt, declare, body in [('html', False, b'HTML'), ('absent', True, b'HTML'),
                                       ('md', True, b'HTML'), ('html', True, None)]:
                introduction_package(package, fmt, declare=declare, html=body)
                for verify_only in (False, True):
                    with self.subTest(fmt=fmt, declare=declare, verify_only=verify_only), TemporaryDirectory() as target:
                        with self.assertRaisesRegex(ValueError, 'HTML introduction'):
                            unpack(package, Path(target), verify_only=verify_only)
            introduction_package(package, 'html', html=None)
            unpack(package, out)
            self.assertNotIn(HTML_FEATURE, json.loads((out / 'manifest.json').read_bytes())['requiredFeatures'])

    def test_only_unselected_legacy_note_has_no_attachment_discovery(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / 'case.science'
            introduction_package(package, 'absent', only_html=True)
            out = root / 'extract'
            out.mkdir()
            unpack(package, out)
            self.assertFalse((out / INDEX).exists())
            self.assertNotIn('attachment', json.loads((out / 'manifest.json').read_bytes())['requiredFeatures'])

    def test_damaged_hidden_file_and_invalid_format_are_rejected(self):
        for fmt, damage in [('absent', True), (None, False), ('pdf', False)]:
            with self.subTest(fmt=fmt), TemporaryDirectory() as tmp:
                root = Path(tmp)
                package = root / 'case.science'
                introduction_package(package, fmt, damage=damage)
                out = root / 'extract'
                out.mkdir()
                for verify_only in (False, True):
                    with self.assertRaises(ValueError):
                        unpack(package, out, verify_only=verify_only)

"""Byte-preserving restoration and hostile archive fixtures, without network access."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from extract_science import unpack

ATTACHMENT_FIXTURES = Path(__file__).with_name('fixtures') / 'attachments'
ATTACHMENT_INDEX = 'attachment/attachment.json'


def declaration(path, data, **fields):
    return dict(path=path, sizeBytes=len(data), checksum=hashlib.sha256(data).hexdigest(), **fields)


def valid_files():
    files = {
        'session.json': b'{ "version": 2, "session": {"id":"old-id", "path":"$DATA/uploads/id",'
                        b'"history":"$DATA/uploads/id in prose"}}\r\n',
        'records.json': b'{ "id": "old-id", "filename":"plot.svg", "mimeType":"image/svg+xml" }\n',
        'README.md': b'# Original metadata\r\n',
        'ro-crate-metadata.json': b'{ "@context": "https://w3id.org/ro/crate/1.2/context" }\n',
    }
    inventory = [declaration(name, data) for name, data in files.items()]
    return files, inventory


def archive_bytes(files, inventory, extra=(), features=(), source=None):
    files = dict(files)
    manifest = dict(format='open-science-session', schemaVersion=1,
                    inventory=inventory, requiredFeatures=list(features))
    if source is not None:
        manifest['source'] = source
    files['manifest.json'] = json.dumps(manifest, indent=2).encode() + b'\r\n'
    result = io.BytesIO()
    with tarfile.open(fileobj=result, mode='w:gz') as archive:
        for name, data in files.items():
            member = tarfile.TarInfo(name); member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        for member, data in extra:
            archive.addfile(member, io.BytesIO(data))
    return result.getvalue()


class UnpackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package = self.root / 'fixture.science'
        self.output = self.root / 'extracted'
        self.output.mkdir()
        self.files, self.inventory = valid_files()

    def restore(self, **kwargs):
        self.package.write_bytes(archive_bytes(self.files, self.inventory, **kwargs))
        unpack(self.package, self.output)

    def add_object(self, path='objects/not-derived-from-key', key='uploads/id', data=b'<svg/>'):
        self.files[path] = data
        self.inventory.append(declaration(path, data, storageKey=key))

    def test_restores_storage_keys_hidden_files_and_preserves_all_metadata_bytes(self):
        self.add_object(key='artifacts/p/s/.provenance/v/content')
        notebook = b'{ "id":"old", "path":"$DATA/uploads/id" }\r\n'
        self.add_object('objects/notebook', 'notebooks/p/s/document', notebook)
        self.restore()
        self.assertEqual((self.output / 'artifacts/p/s/.provenance/v/content').read_bytes(), b'<svg/>')
        self.assertEqual((self.output / 'notebooks/p/s/document').read_bytes(), notebook)
        with tarfile.open(self.package) as archive:
            for name in (*valid_files()[0], 'manifest.json'):
                self.assertEqual((self.output / name).read_bytes(), archive.extractfile(name).read())
        self.assertFalse((self.output / 'objects').exists())
        self.assertFalse((self.output / 'data').exists())

    def test_content_dedupe_restores_each_key_from_one_archive_object(self):
        self.add_object()
        self.inventory.append({**self.inventory[-1], 'storageKey': 'artifacts/p/.hidden/content'})
        self.restore(features=['content-dedupe'])
        self.assertEqual((self.output / 'uploads/id').read_bytes(), b'<svg/>')
        self.assertEqual((self.output / 'artifacts/p/.hidden/content').read_bytes(), b'<svg/>')

    def test_current_features_are_restored_and_audited_without_rewriting(self):
        payloads = {
            'execution-file-evidence/p/s/frames/f/activity-run/evidence.json':
                b'{ "schemaVersion": 1, "activityKind": "notebook-run" }\r\n',
            'execution-file-evidence/p/s/frames/f/activity-job/evidence.json':
                b'{ "schemaVersion": 1, "activityKind": "compute-job" }\r\n',
            'artifacts/p/s/.research-films/film/player.html': b'<!doctype html><p>Film</p>\r\n',
            'artifacts/p/s/.research-films/film/sources.zip': b'PK\x05\x06' + bytes(18),
        }
        for index, (key, data) in enumerate(payloads.items()):
            self.add_object(path='objects/payload-' + str(index), key=key, data=data)
        self.package.write_bytes(archive_bytes(
            self.files, self.inventory, features=['literature', 'ro-crate', 'content-dedupe',
                                                 'research-film', 'log-evidence',
                                                 'compute-log-evidence']))
        restored = unpack(self.package, self.output)
        for key, data in payloads.items():
            self.assertEqual((self.output / key).read_bytes(), data)
        with tarfile.open(self.package) as archive:
            for name in (*valid_files()[0], 'manifest.json'):
                self.assertEqual((self.output / name).read_bytes(), archive.extractfile(name).read())
        audit = self.root / 'audit'; audit.mkdir()
        self.assertEqual(unpack(self.package, audit, verify_only=True), restored)
        self.assertEqual(list(audit.iterdir()), [])

    def test_references_only_attachment_index_restores_and_audits_without_entities(self):
        path = 'attachment/attachment.json'
        raw = json.dumps({'schemaVersion': 1, 'projectId': 'p', 'sessionId': 's', 'revision': 1,
                          'categories': [], 'files': [], 'resourceReferences': [
                              {'kind': 'connector', 'id': 'reference', 'name': 'Reference'}]}).encode()
        self.files[path] = raw
        session = json.dumps({'version': 2, 'session': {'projectId': 'p', 'id': 's'}}).encode()
        self.files['session.json'] = session
        self.inventory[0] = declaration('session.json', session)
        self.restore(features=['attachment', 'attachment-resources-v1'],
                     source={'projectId': 'p', 'sessionId': 's'})
        self.assertEqual((self.output / path).read_bytes(), raw)
        self.assertEqual(len(list((self.output / 'attachment').iterdir())), 1)
        audit = self.root / 'audit'
        audit.mkdir()
        verified = unpack(self.package, audit, verify_only=True)
        self.assertIn({'path': path, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, verified)

    def test_attachment_schema_features_and_entity_set_are_checked_on_both_passes(self):
        base, manifest, index = self.attachment_members()
        path = ATTACHMENT_INDEX
        def reject(files, *, features=manifest['requiredFeatures'], inventory=manifest['inventory'], extra=()):
            self.package.write_bytes(archive_bytes(files, inventory, features=features, extra=extra,
                                                  source=manifest['source']))
            for audit in (False, True):
                with self.assertRaises(ValueError):
                    unpack(self.package, self.output, verify_only=audit)
                self.assertEqual(list(self.output.iterdir()), [])

        # Unknown extension fields are preserved verbatim, so their JSON must be portable too.
        reject({**base, path: json.dumps({**index, 'measurement': float('nan')}).encode()})
        note, csv, *others = index['files']
        for change in ({'categoryId': 'cat_missing'}, {'id': note['id']},
                       {'name': 'FIELDS.TXT'}, {'wholeSpecialistPackage': True},
                       {'sha256': 'f' * 64}, {'size': csv['size'] + 1}):
            with self.subTest(change=change):
                modified = {**index, 'files': [note, {**csv, **change}, *others]}
                reject({**base, path: json.dumps(modified).encode()})
        for change in ({'categories': index['categories'] * 2},
                       {'resourceReferences': [others[-1]['resource']]}):
            with self.subTest(change=change):
                reject({**base, path: json.dumps({**index, **change}).encode()})
        reject({key: data for key, data in base.items() if key != 'attachment/fields.txt'})
        reject({**base, 'attachment/extra.txt': b'x'})
        subdir = tarfile.TarInfo('attachment/extra')
        subdir.type = tarfile.DIRTYPE
        reject(base, extra=[(subdir, b'')])
        reject(base, features=[])
        reject(base, features=['attachment'])
        reject({key: data for key, data in base.items() if not key.startswith('attachment/')},
               features=['attachment-resources-v1'])
        reject({**base, 'objects/item': b'x'}, inventory=[*manifest['inventory'],
               declaration('objects/item', b'x', storageKey='Attachment/fields.txt')])
        reject(base, inventory=[*manifest['inventory'],
               declaration('attachment/fields.txt', base['attachment/fields.txt'])])

    def attachment_members(self):
        with tarfile.open(ATTACHMENT_FIXTURES / 'canonical-v1.science') as archive:
            files = {member.name: archive.extractfile(member).read() for member in archive if member.isfile()}
        manifest = json.loads(files.pop('manifest.json'))
        return files, manifest, json.loads(files[ATTACHMENT_INDEX])

    def test_attachment_features_must_match_index_in_both_passes(self):
        files, manifest, _ = self.attachment_members()
        feature_cases = (
            (['attachment', 'attachment-resources-v1'], 'folder'),
            (['attachment', 'attachment-folders-v1'], 'resource'),
            ([*manifest['requiredFeatures'], 'attachment-capacity-v1'], 'capacity'),
            ([*manifest['requiredFeatures'], 'attachment-connector-zip-v1'], 'Connector'),
        )
        for features, reason in feature_cases:
            with self.subTest(features=features):
                self.package.write_bytes(archive_bytes(files, manifest['inventory'], features=features,
                                                       source=manifest['source']))
                for audit in (False, True):
                    with self.assertRaisesRegex(ValueError, reason):
                        unpack(self.package, self.output, verify_only=audit)
                    self.assertEqual(list(self.output.iterdir()), [])

    def test_attachment_index_rejects_malformed_current_fields(self):
        files, manifest, index = self.attachment_members()
        root, child, other_root, other_child = index['categories']
        note, *rest, specialist = index['files']
        created = root['createdAt']
        cases = (
            ({'projectId': 'other-project'}, 'identity'),
            ({'sessionId': 'other-session'}, 'identity'),
            ({'categories': [root, {**child, 'parentId': 'cat_missing'}, other_root, other_child]}, 'folder'),
            ({'categories': [{**root, 'parentId': child['id']}, child, other_root, other_child]}, 'folder'),
            ({'categories': [root, child, other_root, {**other_child, 'parentId': root['id']}]}, 'category name'),
            ({'categories': [root, child, other_root, other_child, *(
                dict(id=f'cat_level-{n}', parentId=prev, name=f'Level {n}', createdAt=created)
                for n, prev in ((3, child['id']), (4, 'cat_level-3'), (5, 'cat_level-4'))
            )]}, 'folder'),
            ({'files': [{**note, 'categoryId': root['id']}, *rest, specialist]}, 'category association'),
            ({'files': [
                {**note, 'resource': {'kind': 'skill', 'id': 'not-a-note', 'name': 'Skill'}},
                *rest, specialist,
            ]}, 'used as the note'),
            ({'files': [note, *rest, {**specialist, 'resourceContentSha256': 'invalid'}]}, 'resource content checksum'),
        )
        for change, reason in cases:
            with self.subTest(reason=reason, change=next(iter(change))):
                files[ATTACHMENT_INDEX] = json.dumps({**index, **change}).encode()
                self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                                       features=manifest['requiredFeatures'],
                                                       source=manifest['source']))
                for audit in (False, True):
                    with self.assertRaisesRegex(ValueError, reason):
                        unpack(self.package, self.output, verify_only=audit)
                    self.assertEqual(list(self.output.iterdir()), [])

    def test_attachment_index_identity_must_match_session_payload(self):
        files, manifest, _ = self.attachment_members()
        session = json.loads(files['session.json'])
        session['session']['id'] = 'different-session'
        files['session.json'] = json.dumps(session).encode()
        inventory = [entry for entry in manifest['inventory'] if entry['path'] != 'session.json']
        inventory.append(declaration('session.json', files['session.json']))
        self.package.write_bytes(archive_bytes(files, inventory, features=manifest['requiredFeatures'],
                                               source=manifest['source']))
        for audit in (False, True):
            with self.assertRaisesRegex(ValueError, 'identity'):
                unpack(self.package, self.output, verify_only=audit)

    def test_agreeing_attachment_identities_must_have_the_native_source_format(self):
        for source_field, session_field, value in (
            ('projectId', 'projectId', 'project with spaces'),
            ('sessionId', 'id', '.session'),
            ('sessionId', 'id', 'a' * 201),
        ):
            with self.subTest(field=source_field, value=value):
                files, manifest, index = self.attachment_members()
                session = json.loads(files['session.json'])
                session['session'][session_field] = index[source_field] = value
                files['session.json'] = json.dumps(session).encode()
                files[ATTACHMENT_INDEX] = json.dumps(index).encode()
                inventory = [entry if entry['path'] != 'session.json' else
                             declaration('session.json', files['session.json'])
                             for entry in manifest['inventory']]
                self.package.write_bytes(archive_bytes(files, inventory, features=manifest['requiredFeatures'],
                                                       source={**manifest['source'], source_field: value}))
                for audit in (False, True):
                    output = Path(tempfile.mkdtemp(dir=self.root))
                    with self.assertRaisesRegex(ValueError, 'Invalid package attachment source identity'):
                        unpack(self.package, output, verify_only=audit)
                    self.assertEqual(list(output.iterdir()), [])

    def test_attachment_names_follow_desktop_note_and_unicode_rules(self):
        files, manifest, index = self.attachment_members()
        note, csv, other = index['files'][:3]
        for row, name in ((note, 'attachment.md'), (csv, 'Straße.txt'), (other, 'STRASSE.txt')):
            files['attachment/' + name] = files.pop('attachment/' + row['name'])
            row.update(name=name, originalName=name, categoryId='cat_data')
        files[ATTACHMENT_INDEX] = json.dumps(index).encode()
        self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                               features=manifest['requiredFeatures'],
                                               source=manifest['source']))
        paths = ('attachment/attachment.md', 'attachment/Straße.txt', 'attachment/STRASSE.txt')
        verified = unpack(self.package, self.output, verify_only=True)
        self.assertTrue(set(paths) <= {row['path'] for row in verified})
        probe = self.root / 'Straße.txt'
        probe.touch()
        if probe.with_name('STRASSE.txt').exists():
            with self.assertRaisesRegex(ValueError, 'filesystem cannot represent distinct package paths'):
                unpack(self.package, self.output)
            self.assertEqual(list(self.output.iterdir()), [])
        else:
            unpack(self.package, self.output)
            for name in paths:
                self.assertEqual((self.output / name).read_bytes(), files[name])

    def test_attached_markdown_never_changes_the_reserved_introduction_name(self):
        for name in ('Introduction.MD', 'introduction.md'):
            with self.subTest(name=name):
                files, manifest, index = self.attachment_members()
                note, _, ordinary = index['files'][:3]
                files['attachment/attachment.md'] = files.pop('attachment/' + note['name'])
                note['name'] = 'attachment.md'
                files['attachment/' + name] = files.pop('attachment/' + ordinary['name'])
                ordinary.update(name=name, categoryId='cat_data')
                files[ATTACHMENT_INDEX] = json.dumps(index).encode()
                self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                                       features=manifest['requiredFeatures'],
                                                       source=manifest['source']))
                for audit in (False, True):
                    with self.assertRaisesRegex(ValueError, 'Invalid attachment (name|category association)'):
                        unpack(self.package, self.output, verify_only=audit)
                    self.assertEqual(list(self.output.iterdir()), [])

    def test_attachment_timestamps_match_the_native_offset_datetime(self):
        for timestamp in ('2026-03-04T12:30Z', '2026-03-04T12:30:00+0100', '2026-03-04T12:30:00+00:60',
                          '2026-03-04T12:30:00+24:00', '2026-02-29T12:30:00Z', '2026-03-04T１２:30:00Z'):
            with self.subTest(timestamp=timestamp):
                files, manifest, index = self.attachment_members()
                index['files'][0]['updatedAt'] = timestamp
                files[ATTACHMENT_INDEX] = json.dumps(index).encode()
                self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                                       features=manifest['requiredFeatures'],
                                                       source=manifest['source']))
                with self.assertRaisesRegex(ValueError, 'Invalid attachment timestamp'):
                    unpack(self.package, self.output, verify_only=True)

    def test_attachment_index_uses_native_json_numbers_and_string_validation(self):
        files, manifest, index = self.attachment_members()
        index['revision'] = float(index['revision'])
        index['files'][0]['size'] = float(index['files'][0]['size'])
        index['files'][0]['updatedAt'] = '0000-02-29T12:30:00.1234567+01:00'
        files[ATTACHMENT_INDEX] = json.dumps(index).encode()
        self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                               features=manifest['requiredFeatures'],
                                               source=manifest['source']))
        self.assertIn(ATTACHMENT_INDEX, {row['path'] for row in unpack(self.package, self.output, verify_only=True)})

        index['categories'][0]['name'] = '\ufeff' + index['categories'][0]['name']
        files[ATTACHMENT_INDEX] = json.dumps(index).encode()
        self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                               features=manifest['requiredFeatures'],
                                               source=manifest['source']))
        with self.assertRaisesRegex(ValueError, 'Invalid attachment category name'):
            unpack(self.package, self.output, verify_only=True)

    def test_attachment_resource_length_counts_unicode_characters(self):
        files, manifest, index = self.attachment_members()
        for length in (512, 513):
            with self.subTest(length=length):
                index['resourceReferences'] = [{'kind': 'skill', 'id': '😃' * length, 'name': '😃' * length}]
                files[ATTACHMENT_INDEX] = json.dumps(index).encode()
                self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                                       features=manifest['requiredFeatures'],
                                                       source=manifest['source']))
                if length == 512:
                    unpack(self.package, self.output, verify_only=True)
                else:
                    with self.assertRaisesRegex(ValueError, 'Invalid attachment resource'):
                        unpack(self.package, self.output, verify_only=True)

    def test_attachment_markdown_is_restored_as_an_ordinary_file(self):
        files, manifest, index = self.attachment_members()
        other = index['files'][2]
        files['attachment/attachment.md'] = files.pop('attachment/' + other['name'])
        other.update(name='attachment.md', originalName='attachment.md', categoryId='cat_data')
        files[ATTACHMENT_INDEX] = json.dumps(index).encode()
        self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                               features=manifest['requiredFeatures'],
                                               source=manifest['source']))
        unpack(self.package, self.output)
        for path in ('attachment/introduction.md', 'attachment/attachment.md', ATTACHMENT_INDEX):
            self.assertEqual((self.output / path).read_bytes(), files[path])

    def test_attachment_names_must_use_nfc(self):
        files, manifest, index = self.attachment_members()
        row = index['files'][1]
        name = 'Cafe\u0301.csv'
        files['attachment/' + name] = files.pop('attachment/' + row['name'])
        row.update(name=name, originalName=name)
        files[ATTACHMENT_INDEX] = json.dumps(index).encode()
        self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                               features=manifest['requiredFeatures'],
                                               source=manifest['source']))
        with self.assertRaisesRegex(ValueError, 'Invalid attachment name'):
            unpack(self.package, self.output)

    def test_extended_attachment_capacity_allows_1000_ordinary_and_50_resource_files(self):
        files, manifest, index = self.attachment_members()
        files = {path: data for path, data in files.items() if not path.startswith('attachment/')}
        created = index['categories'][0]['createdAt']
        index.update(categories=[], files=[], resourceReferences=[])
        for kind, count in (('ordinary', 1000), ('resource', 50)):
            for n in range(count):
                name = 'introduction.md' if (kind, n) == ('ordinary', 0) else f'{kind}-{n}.txt'
                data = name.encode()
                files['attachment/' + name] = data
                row = dict(id=f'att_{kind}-{n}', name=name, originalName=name, categoryId=None,
                           size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                           mimeType='text/plain', addedAt=created)
                if kind == 'resource':
                    row['resource'] = {'kind': 'skill', 'id': name, 'name': name}
                index['files'].append(row)
        files[ATTACHMENT_INDEX] = json.dumps(index).encode()
        features = ['attachment', 'attachment-resources-v1', 'attachment-capacity-v1']
        self.package.write_bytes(archive_bytes(files, manifest['inventory'], features=features,
                                               source=manifest['source']))
        unpack(self.package, self.output)
        self.assertEqual(len(list((self.output / 'attachment').iterdir())), 1051)

        with self.assertRaisesRegex(ValueError, 'capacity'):
            self.package.write_bytes(archive_bytes(files, manifest['inventory'], features=features[:-1],
                                                   source=manifest['source']))
            rejected = self.root / 'rejected'
            rejected.mkdir()
            unpack(self.package, rejected)

        # Exercise each count independently, even below the combined member limit.
        for rows in (index['files'][:1000], index['files'][1000:]):
            extra = dict(rows[-1], id='att_extra', name='extra.txt')
            if 'resource' in extra:
                extra['resource'] = dict(extra['resource'], id='extra')
            files[ATTACHMENT_INDEX] = json.dumps(dict(index, files=[*rows, extra])).encode()
            self.package.write_bytes(archive_bytes(files, manifest['inventory'], features=features,
                                                   source=manifest['source']))
            with self.assertRaisesRegex(ValueError, 'Too many attachment files'):
                unpack(self.package, rejected, verify_only=True)

    def test_connector_zip_requires_matching_feature_and_verified_bytes(self):
        files, manifest, index = self.attachment_members()
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, 'w') as bundle:
            bundle.writestr('connector.json', '{"name":"Example"}')
        data = archive.getvalue()
        row = dict(index['files'][0], id='att_bundle', name='bundle.bin', originalName='Demo.ZIP',
                   resource=dict(kind='connector', id='demo', name='Demo'), mimeType='application/zip',
                   size=len(data), sha256=hashlib.sha256(data).hexdigest())
        index['files'].append(row)
        features = manifest['requiredFeatures']
        path = 'attachment/' + row['name']

        def package(body):
            files[path] = body
            files[ATTACHMENT_INDEX] = json.dumps(index).encode()
            self.package.write_bytes(archive_bytes(files, manifest['inventory'], features=features,
                                                   source=manifest['source']))

        package(data)
        with self.assertRaisesRegex(ValueError, 'Connector'):
            unpack(self.package, self.output, verify_only=True)
        features.append('attachment-connector-zip-v1')
        package(b'x' * len(data))
        for audit in (True, False):
            with self.assertRaisesRegex(ValueError, 'checksum'):
                unpack(self.package, self.output, verify_only=audit)
        package(data)
        audit = unpack(self.package, self.output, verify_only=True)
        self.assertEqual(audit, unpack(self.package, self.output))
        self.assertEqual((self.output / path).read_bytes(), data)
        self.assertIn(row, json.loads((self.output / ATTACHMENT_INDEX).read_bytes())['files'])
        self.assertIn('attachment-connector-zip-v1',
                      json.loads((self.output / 'manifest.json').read_bytes())['requiredFeatures'])

        # A legacy resource named like an inactive note is verified, then omitted.
        del files[path]
        row['name'] = 'Introduction.HTML'
        path = 'attachment/' + row['name']
        package(data)
        projected = self.root / 'projected'
        projected.mkdir()
        unpack(self.package, projected)
        self.assertFalse((projected / path).exists())
        self.assertEqual(json.loads((projected / 'manifest.json').read_bytes())['requiredFeatures'],
                         features[:-1])

    def test_unknown_features_are_rejected_before_restoration_or_audit(self):
        self.package.write_bytes(archive_bytes(
            self.files, self.inventory, features=['log-evidence', 'future-capability']))
        for verify_only in (False, True):
            with self.subTest(verify_only=verify_only):
                with self.assertRaisesRegex(ValueError, 'Unsupported package features'):
                    unpack(self.package, self.output, verify_only=verify_only)
                self.assertEqual(list(self.output.iterdir()), [])

    def test_native_features_outside_the_publishing_subset_are_rejected(self):
        files, manifest, _ = self.attachment_members()
        for feature in ('scene-video-film', 'web-evidence-v2', 'web-restricted-result-v1',
                        'web-search-operations-v1'):
            with self.subTest(feature=feature):
                self.package.write_bytes(archive_bytes(files, manifest['inventory'],
                                                       features=[*manifest['requiredFeatures'], feature],
                                                       source=manifest['source']))
                for audit in (False, True):
                    with self.assertRaisesRegex(ValueError, 'Unsupported package features'):
                        unpack(self.package, self.output, verify_only=audit)
                    self.assertEqual(list(self.output.iterdir()), [])

    def test_duplicate_inventory_requires_content_dedupe_and_distinct_keys(self):
        self.add_object()
        self.inventory.append({**self.inventory[-1], 'storageKey': 'uploads/other'})
        with self.assertRaises(ValueError):
            self.restore()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_unsafe_storage_paths_rejected_before_any_output(self):
        for key in ['../escape', '/absolute', 'C:/drive', 'C:drive', 'a\\b', 'a//b', 'a/./b',
                    'a/../b', 'a\x00b', 'a\nb', 'a:b', 'a/CON.txt', 'a/NUL', 'a/trailing.',
                    'a/trailing ', 'objects/copy', 'manifest.json', 'session.json/nested']:
            with self.subTest(key=key):
                self.files, self.inventory = valid_files()
                self.add_object(key=key)
                with self.assertRaises(ValueError):
                    self.restore()
                self.assertEqual(list(self.output.iterdir()), [])

    def test_portable_output_collisions_and_file_directory_conflicts_preflighted(self):
        for left, right in [('uploads/A', 'uploads/a'), ('uploads/é', 'uploads/e\u0301'),
                            ('uploads/file', 'uploads/file/child'), ('Uploads/a', 'uploads/b'),
                            ('uploads/a', 'uploads/a'), ('README.md', 'uploads/b')]:
            with self.subTest(left=left, right=right):
                self.files, self.inventory = valid_files()
                self.add_object('objects/a', left)
                self.add_object('objects/b', right)
                with self.assertRaises(ValueError):
                    self.restore()
                self.assertEqual(list(self.output.iterdir()), [])

    def test_archive_paths_links_specials_duplicates_and_collisions_preflighted(self):
        bad_members = []
        for name in ['../escape', '/absolute', 'C:/drive', 'objects//x', 'records.json',
                     'RECORDS.json', 'records.json/child', 'obj/A', 'obj/a/child']:
            bad_members.append((tarfile.TarInfo(name), b''))
        for kind in [tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE, tarfile.CHRTYPE, tarfile.BLKTYPE]:
            item = tarfile.TarInfo('objects/special'); item.type = kind; item.linkname = 'session.json'
            bad_members.append((item, b''))
        for member in bad_members:
            with self.subTest(name=member[0].name, kind=member[0].type):
                with self.assertRaises(ValueError):
                    self.restore(extra=[member])
                self.assertEqual(list(self.output.iterdir()), [])

    def test_archive_member_collisions_are_rejected_even_when_all_files_are_declared(self):
        for left, right in [('meta/A', 'meta/a'), ('meta/é', 'meta/e\u0301'),
                            ('meta/file', 'meta/file/child'), ('Meta/a', 'meta/b')]:
            with self.subTest(left=left, right=right):
                self.files, self.inventory = valid_files()
                for path in (left, right):
                    self.files[path] = b'metadata'
                    self.inventory.append(declaration(path, b'metadata'))
                with self.assertRaises(ValueError):
                    self.restore()
                self.assertEqual(list(self.output.iterdir()), [])

    def test_dedupe_conflicting_declarations_or_duplicate_keys_are_rejected(self):
        for change in ({'checksum': '0' * 64}, {'sizeBytes': 1}, {'storageKey': 'uploads/id'}):
            with self.subTest(change=change):
                self.files, self.inventory = valid_files()
                self.add_object()
                self.inventory.append({**self.inventory[-1], 'storageKey': 'uploads/other', **change})
                with self.assertRaises(ValueError):
                    self.restore(features=['content-dedupe'])
                self.assertEqual(list(self.output.iterdir()), [])

    def test_pax_sparse_file_without_extents_is_rejected(self):
        # PAX represents a hole-only sparse file with an empty, not absent, extent list.
        member = tarfile.TarInfo('objects/hole')
        member.pax_headers = {'GNU.sparse.size': '1024'}
        self.inventory.append(declaration('objects/hole', bytes(1024), storageKey='uploads/hole'))
        with self.assertRaises(ValueError):
            self.restore(extra=[(member, b'')])
        self.assertEqual(list(self.output.iterdir()), [])

    def test_inventory_size_and_checksum_must_match_each_restored_file(self):
        self.add_object()
        for field, value in [('sizeBytes', 0), ('sizeBytes', True), ('checksum', '0' * 64),
                             ('checksum', 'invalid')]:
            with self.subTest(field=field, value=value):
                original = self.inventory[-1][field]
                self.inventory[-1][field] = value
                with self.assertRaises(ValueError):
                    self.restore()
                self.inventory[-1][field] = original

    def test_metadata_corruption_and_undeclared_payload_are_rejected(self):
        self.files['records.json'] = self.files['records.json'].replace(b'old-id', b'new-id')
        with self.assertRaises(ValueError):
            self.restore()
        self.files, self.inventory = valid_files()
        self.files['credentials.env'] = b'should never be restored'
        with self.assertRaises(ValueError):
            self.restore()

    def test_hidden_tar_members_after_end_marker_are_rejected(self):
        data = archive_bytes(self.files, self.inventory)
        trailing = io.BytesIO()
        with tarfile.open(fileobj=trailing, mode='w') as archive:
            archive.addfile(tarfile.TarInfo('../escape'))
        self.package.write_bytes(gzip.compress(gzip.decompress(data) + trailing.getvalue()))
        with self.assertRaises(ValueError):
            unpack(self.package, self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_corrupt_gzip_trailer_and_truncation_are_rejected(self):
        data = archive_bytes(self.files, self.inventory)
        for broken in [data[:-8], data[:-8] + bytes([data[-8] ^ 1]) + data[-7:]]:
            with self.subTest(length=len(broken)):
                self.package.write_bytes(broken)
                with self.assertRaises((OSError, EOFError, ValueError, tarfile.TarError)):
                    unpack(self.package, self.output)
                self.assertEqual(list(self.output.iterdir()), [])

    def test_nonempty_output_and_symlink_output_are_not_touched(self):
        marker = self.output / 'keep'; marker.write_bytes(b'keep')
        with self.assertRaises(ValueError):
            self.restore()
        self.assertEqual(marker.read_bytes(), b'keep')
        alias = self.root / 'alias'; alias.symlink_to(self.output, target_is_directory=True)
        with self.assertRaises(ValueError):
            unpack(self.package, alias)
        self.assertEqual(marker.read_bytes(), b'keep')

"""Publish real archives through the filesystem S3 boundary."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from test_extract_science import package_bytes
from test_introduction_format import introduction_package
from test_publish import GitFixture, publisher


class IntroductionPublicationTests(GitFixture):
    def setUp(self):
        super().setUp()
        fixtures = Path(__file__).with_name('fixtures') / 'attachments'
        self.markdown_package = (fixtures / 'canonical-v1.science').read_bytes()
        self.fake_root = self.root / 's3'
        self.target = self.fake_root / 'bucket/cases'
        self.attachments = self.target / 'a-case/attachment'
        self.attachments.mkdir(parents=True)
        self.catalog = self.target / 'manifest.json'
        self.catalog.write_text('[]')
        fake = self.root / 'bin'
        fake.mkdir()
        aws = fake / 'aws'
        aws.write_text('#!' + sys.executable + '\n' + Path(__file__).with_name('fake_s3.py').read_text())
        aws.chmod(0o755)
        self.env = {**os.environ, 'PATH': str(fake) + os.pathsep + os.environ['PATH'],
                    'FAKE_S3_ROOT': str(self.fake_root), 'AWS_TARGET_FOLDER': 's3://bucket/cases',
                    'AWS_DISTRIBUITION_ID': 'test-distribution', 'GITHUB_RUN_ATTEMPT': '1'}
        self.plan_file = self.root / 'plan.json'

    def declare(self, data):
        package = self.entry['case']
        (self.root / package['path']).write_bytes(data)
        package.update(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        self.write_manifest()
        return self.commit()

    def prepare(self, after):
        plan = publisher.prepare(self.root, self.catalog.read_text(), after)
        self.plan_file.write_text(json.dumps(plan))
        return plan

    def publish(self, **overrides):
        return subprocess.run(
            [sys.executable, '-B', str(Path(__file__).with_name('fake_publish.py')),
             '--publish-plan', str(self.plan_file)],
            cwd=self.root, env={**self.env, **overrides}, capture_output=True, text=True)

    def calls(self):
        return [json.loads(line) for line in (self.fake_root / 'calls.jsonl').read_text().splitlines()]

    def assert_published(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def assert_replanned_event_is_blocked(self, old, current):
        accepted = self.catalog.read_text()
        self.git('checkout', '--detach', old)
        self.assertEqual(self.prepare(old)['baseline'], accepted)
        start = len(self.calls())
        result = self.publish(PUBLICATION_MAIN_TIP=current)
        read_commands = (['s3api', 'get-object'], ['s3api', 'head-object'], ['s3api', 'list-objects-v2'])
        self.assertEqual([call[:2] for call in self.calls()[start:] if call[:2] not in read_commands], [])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Publication target is no longer current main', result.stderr)
        self.assertEqual(self.catalog.read_text(), accepted)

    def test_stale_note_is_deleted_after_attachment_and_discovery_verification(self):
        self.prepare(self.declare(self.markdown_package))
        for name in ('a-case/attachment/introduction.html', 'a-case/attachment/introduction.backup',
                     'other/attachment/introduction.html', 'a-case/introduction.html'):
            path = self.target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'old')
        self.assert_published(self.publish())
        self.assertFalse((self.attachments / 'introduction.html').exists())
        self.assertTrue((self.attachments / 'introduction.md').is_file())
        for name in ('a-case/attachment/introduction.backup', 'other/attachment/introduction.html',
                     'a-case/introduction.html'):
            self.assertEqual((self.target / name).read_bytes(), b'old')
        calls = self.calls()
        delete = next(i for i, call in enumerate(calls) if call[:2] == ['s3api', 'delete-object'])
        verified = []
        for key in ('attachment/introduction.md', 'attachment/attachment.json', 'extracted/manifest.json'):
            target = 'cases/a-case/' + key
            uploaded = next(i for i, call in enumerate(calls) if call[:2] == ['s3', 'cp']
                            and call[3] == 's3://bucket/' + target)
            verified.append(next(i for i in range(uploaded + 1, delete)
                                 if calls[i][:2] == ['s3api', 'head-object'] and calls[i][5] == target))
        self.assertEqual(verified, sorted(verified))
        self.assertIn('--if-match', calls[delete])
        self.assertTrue(any(call[:2] == ['cloudfront', 'create-invalidation']
                            and '/cases/a-case/*' in call for call in calls[delete + 1:]))

    def test_cleanup_failure_leaves_checkpoint_pending_for_fresh_retry(self):
        self.prepare(self.declare(self.markdown_package))
        self.assert_published(self.publish())
        previous = self.catalog.read_text()
        (self.attachments / 'introduction.html').write_bytes(b'second old note')
        self.prepare(after := self.declare(package_bytes()))
        failed = self.publish(FAKE_S3_FAIL='delete-object')
        self.assertNotEqual(failed.returncode, 0, failed.stdout)
        self.assertEqual(self.catalog.read_text(), previous)
        self.assertTrue((self.attachments / 'introduction.md').is_file())
        self.assertTrue((self.attachments / 'introduction.html').is_file())
        status = json.loads((self.root / 'plan/status.json').read_text())['steps'][0]
        self.assertEqual(status['failed_phase'], 'clear_introduction')

        self.prepare(after)
        self.assert_published(self.publish())
        self.assertFalse((self.attachments / 'introduction.md').exists())
        self.assertFalse((self.attachments / 'introduction.html').exists())
        self.assertTrue((self.attachments / 'fields.txt').is_file())
        self.assertEqual(self.catalog.read_text(), (self.root / 'manifest.json').read_text())

    def test_same_case_switches_from_markdown_to_html_and_back(self):
        self.prepare(self.declare(self.markdown_package))
        self.assert_published(self.publish())
        package = self.root / 'staging/html.science'
        package.parent.mkdir()
        # The preview limit is measured in UTF-8 bytes, before archive compression.
        report = '<!doctype html><button onclick="this.textContent=18">測量</button>'.encode()
        report = report.ljust(8 * 1024 * 1024)
        introduction_package(package, 'html', html=report)
        self.prepare(self.declare(package.read_bytes()))
        self.assert_published(self.publish())
        self.assertEqual((self.attachments / 'introduction.html').read_bytes(), report)
        self.assertFalse((self.attachments / 'introduction.md').exists())
        html_index = json.loads((self.attachments / 'attachment.json').read_bytes())
        self.assertEqual(html_index['introductionFormat'], 'html')
        note = next(row for row in html_index['files'] if row['name'] == 'introduction.html')
        self.assertEqual((note['size'], note['sha256']), (len(report), hashlib.sha256(report).hexdigest()))
        self.assertNotIn('introduction.md', {row['name'] for row in html_index['files']})

        self.prepare(self.declare(self.markdown_package))
        self.assert_published(self.publish())
        self.assertTrue((self.attachments / 'introduction.md').is_file())
        self.assertFalse((self.attachments / 'introduction.html').exists())

    def test_changed_note_etag_blocks_deletion(self):
        stale = self.attachments / 'introduction.html'
        stale.write_bytes(b'previous note')
        self.prepare(self.declare(self.markdown_package))
        result = self.publish(FAKE_S3_REPLACE_ON_DELETE='cases/a-case/attachment/introduction.html')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(stale.read_bytes(), b'concurrently replaced')
        self.assertEqual(self.catalog.read_text(), '[]')

    def test_changed_discovery_blocks_cleanup(self):
        stale = self.attachments / 'introduction.html'
        stale.write_bytes(b'old')
        self.prepare(self.declare(self.markdown_package))
        result = self.publish(FAKE_S3_REPLACE_AFTER_HEAD='cases/a-case/extracted/manifest.json')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertTrue(stale.is_file())
        self.assertFalse(any(call[:2] == ['s3api', 'delete-object'] for call in self.calls()))
        self.assertEqual(self.catalog.read_text(), '[]')

    def test_stale_plan_cannot_clean_up_a_later_package(self):
        old = self.prepare(after := self.declare(package_bytes()))
        self.prepare(self.declare(self.markdown_package))
        self.assert_published(self.publish())
        self.git('checkout', '--detach', after)
        self.plan_file.write_text(json.dumps(old))
        start = len(self.calls())
        result = self.publish()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('S3 manifest changed since preparation', result.stderr)
        self.assertTrue((self.attachments / 'introduction.md').is_file())
        self.assertFalse(any(call[:2] == ['s3api', 'delete-object'] for call in self.calls()[start:]))

    def test_replanned_older_event_cannot_replace_current_note(self):
        old = self.declare(package_bytes())
        current = self.declare(self.markdown_package)
        self.prepare(current)
        self.assert_published(self.publish())
        self.assert_replanned_event_is_blocked(old, current)
        self.assertTrue((self.attachments / 'introduction.md').is_file())

    def test_replanned_older_event_cannot_restore_an_html_note(self):
        package = self.root / 'staging/old.science'
        package.parent.mkdir()
        introduction_package(package, 'html', only_html=True)
        old = self.declare(package.read_bytes())
        current = self.declare(package_bytes())
        self.prepare(current)
        self.assert_published(self.publish(PUBLICATION_MAIN_TIP=current))

        self.assert_replanned_event_is_blocked(old, current)
        self.assertFalse((self.attachments / 'introduction.html').exists())
        self.assertFalse((self.attachments / 'attachment.json').exists())
        discovery = json.loads((self.target / 'a-case/extracted/manifest.json').read_bytes())
        self.assertNotIn('attachment', discovery['requiredFeatures'])

    def test_replanned_older_event_cannot_overwrite_same_name_html(self):
        package = self.root / 'staging/note.science'
        package.parent.mkdir()
        introduction_package(package, 'html', only_html=True)
        old = self.declare(package.read_bytes())
        results = b'<p>Results</p>'
        introduction_package(package, 'html', only_html=True, html=results)
        current = self.declare(package.read_bytes())
        self.prepare(current)
        self.assert_published(self.publish(PUBLICATION_MAIN_TIP=current))

        self.assert_replanned_event_is_blocked(old, current)
        self.assertEqual((self.attachments / 'introduction.html').read_bytes(), results)

    def test_retires_old_portable_spelling_only_in_attachment_root(self):
        stale = self.attachments / 'Introduction.HTML'
        stale.write_bytes(b'old attachment')
        ordinary = self.attachments / 'introduction.html.notes'
        ordinary.write_bytes(b'ordinary file')
        self.prepare(self.declare(self.markdown_package))
        self.assert_published(self.publish())
        self.assertFalse(stale.exists())
        self.assertTrue(ordinary.exists())

    def test_directory_is_replaced_before_upload_and_removed_on_flat_export(self):
        from test_introduction_directory import DIRECTORY_FEATURE, directory_package
        self.prepare(self.declare(directory_package(asset='icons/logo.png')))
        self.attachments.mkdir(parents=True, exist_ok=True)
        stale = self.attachments / 'introduction.html'
        stale.write_bytes(b'old root copy')
        self.assert_published(self.publish())
        calls = self.calls()
        for filename in ('introduction.html', 'icons/logo.png'):
            key = 'cases/a-case/attachment/introduction/' + filename
            operations = [call[1] for call in calls
                          if (call[:2] == ['s3api', 'head-object'] and call[5] == key)
                          or (call[:2] == ['s3', 'cp'] and call[3] == 's3://bucket/' + key)]
            self.assertEqual(operations, ['cp', 'head-object'])
        tree = self.attachments / 'introduction'
        self.assertFalse(stale.exists())
        self.assertEqual((tree / 'introduction.html').read_bytes(), b'Methods')
        self.assertEqual((tree / 'icons/logo.png').read_bytes(), b'png data')
        manifest = json.loads((self.target / 'a-case/extracted/manifest.json').read_text())
        self.assertIn(DIRECTORY_FEATURE, manifest['requiredFeatures'])
        self.assertNotIn('introductionDirectory', manifest)
        sibling = self.attachments / 'report.csv'
        sibling.write_bytes(b'keep')
        self.prepare(self.declare(directory_package(asset='icons/new.png')))
        self.assert_published(self.publish())
        self.assertFalse((tree / 'icons/logo.png').exists())
        self.assertTrue((tree / 'icons/new.png').is_file())
        self.prepare(self.declare(self.markdown_package))
        self.assert_published(self.publish())
        self.assertFalse(tree.exists())
        self.assertTrue((self.attachments / 'introduction.md').exists())
        self.assertEqual(sibling.read_bytes(), b'keep')

    def test_interrupted_replacement_can_be_republished(self):
        from test_introduction_directory import directory_package
        def prepare_script(content):
            self.prepare(self.declare(directory_package(assets={'scripts/app.js': content})))
        script = self.attachments / 'introduction/scripts/app.js'
        prepare_script(b'A')
        self.assert_published(self.publish())
        prepare_script(b'B')
        accepted = self.catalog.read_bytes()
        before = len(self.calls())
        self.assertNotEqual(self.publish(FAKE_S3_FAIL='rm').returncode, 0)
        self.assertFalse(any(call[:2] == ['s3', 'cp'] for call in self.calls()[before:]))
        self.assertEqual(script.read_bytes(), b'A')
        self.assertNotEqual(self.publish(FAKE_S3_FAIL='cp').returncode, 0)
        self.assertFalse(script.exists())
        self.assertEqual(self.catalog.read_bytes(), accepted)
        self.assert_published(self.publish())
        self.assertEqual(script.read_bytes(), b'B')
        self.assertEqual((self.attachments / 'introduction/introduction.html').read_bytes(), b'Methods')

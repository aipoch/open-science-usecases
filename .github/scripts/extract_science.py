#!/usr/bin/env python3
"""Download changed science packages and prepare their extracted upload files."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unicodedata
from urllib.parse import urlsplit
from urllib.request import urlopen

from manifest_diff import git
from publish import extracted_prefix, file_integrity
from check_structure import read_json
from science_attachments import (ATTACHMENT_FEATURE, ATTACHMENT_SUBFEATURES, INDEX, MAX_ATTACHMENT_FILES,
                                 MAX_ATTACHMENT_FILE_BYTES, attachment_key, introduction_projection, matches,
                                 upload_headers, validate_asset, validate_index)

MAX_PACKAGE_BYTES = 256 * 1024 ** 3
MAX_INVENTORY = 10000
MAX_BASE_MEMBERS = MAX_INVENTORY + MAX_ATTACHMENT_FILES + 5
MAX_MEMBERS = MAX_BASE_MEMBERS + 2  # Directory and mirrored entry.
NESTED_HTML = 'attachment/introduction/introduction.html'
SOURCE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,199}')


class ScienceTarInfo(tarfile.TarInfo):
    @classmethod
    def frombuf(cls, buf, encoding, errors):
        member = super().frombuf(buf, encoding, errors)
        # tarfile reads extended headers internally before yielding a member.
        if member.type in (tarfile.XHDTYPE, tarfile.XGLTYPE, tarfile.GNUTYPE_LONGNAME,
                            tarfile.GNUTYPE_LONGLINK, tarfile.SOLARIS_XHDTYPE):
            if not 0 <= member.size <= 8 * 1024 ** 2:
                raise ValueError('Extended archive header exceeds the metadata limit')
        return member


def member_limit(name):
    if name in ('manifest.json', NESTED_HTML):
        return 8 * 1024 ** 2
    if name == INDEX or (not name.startswith('attachment/') and name.endswith('.json')):
        return 256 * 1024 ** 2
    return MAX_ATTACHMENT_FILE_BYTES if name.startswith('attachment/') else 32 * 1024 ** 3


def relative_path(value):
    # Reject ambiguous names on Windows, macOS and Linux without renaming anything.
    if (not isinstance(value, str) or not value or len(value) > 2048
            or re.search(r'[\x00-\x1f\x7f\\:*?"<>|]', value)
            or PurePosixPath(value).is_absolute()):
        raise ValueError('Unsafe package path: ' + repr(value))
    for part in value.split('/'):
        if (part in ('', '.', '..') or part.endswith((' ', '.'))
                or re.fullmatch(r'(?i:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\..*)?', part)):
            raise ValueError('Unsafe package path: ' + repr(value))
    return value


def check_layout(entries):
    # Include implicit parents: A/x and a/y collide even when the leaves differ.
    nodes, explicit = {}, set()
    for path, is_directory in entries:
        relative_path(path)
        if path in explicit:
            raise ValueError('Duplicate path: ' + path)
        explicit.add(path)
        parts = path.split('/')
        for length in range(1, len(parts) + 1):
            name = '/'.join(parts[:length])
            directory = length < len(parts) or is_directory
            portable = (attachment_key(name) if name.startswith('attachment/')
                        else unicodedata.normalize('NFC', name).casefold())
            previous = nodes.get(portable)
            if previous is not None and previous != (name, directory):
                raise ValueError('Portable path collision or file/directory conflict: ' + path)
            nodes[portable] = (name, directory)


def download(url, target, resource):
    if urlsplit(url).scheme not in ('http', 'https'):
        raise ValueError('Package download requires an HTTP(S) URL')
    expected = resource.get('sha256')
    size = resource.get('bytes')
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-fA-F]{64}', expected):
        raise ValueError('Package requires a valid SHA-256 declaration')
    if type(size) is not int or size < 0:
        raise ValueError('Package requires a nonnegative byte size')
    # Stream large release packages to disk, binding mutable URLs to the declaration.
    digest = hashlib.sha256()
    count = 0
    last_progress = time.monotonic()
    label = json.dumps(resource.get('key', target.name), ensure_ascii=True)
    with urlopen(url, timeout=60) as response, target.open('wb') as output:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            count += len(chunk)
            if count > size:
                raise ValueError('Downloaded package exceeds its declared byte size')
            digest.update(chunk); output.write(chunk)
            if time.monotonic() - last_progress >= 10:
                print(f'Download {label}: {count}/{size} bytes', flush=True)
                last_progress = time.monotonic()
    print(f'Download complete {label}: {count}/{size} bytes; verifying SHA-256', flush=True)
    if digest.hexdigest() != expected.lower():
        raise ValueError('Downloaded package SHA-256 does not match the manifest')
    if count != size:
        raise ValueError('Downloaded package byte size does not match the manifest')


def unpack(package, output, verify_only=False, *, package_sha256=None):
    if output.is_symlink() or not output.is_dir() or any(output.iterdir()):
        raise ValueError('Extraction requires an empty, non-symlink output directory')
    if package.stat().st_size > MAX_PACKAGE_BYTES:
        raise ValueError('Package exceeds the compressed size limit')
    with tarfile.open(package, 'r:gz', tarinfo=ScienceTarInfo) as archive:
        members = []
        total = 0
        base_members = 0
        for member in archive:
            total += member.size
            if not member.name.startswith('attachment/introduction/') and not (
                    member.isdir() and member.name == 'attachment/introduction'):
                base_members += 1
            if (len(members) >= MAX_MEMBERS or base_members > MAX_BASE_MEMBERS
                    or not 0 <= member.size <= member_limit(member.name)
                    or total > MAX_PACKAGE_BYTES or member.offset_data + member.size > MAX_PACKAGE_BYTES):
                raise ValueError('Package exceeds archive limits')
            members.append(member)
        # tarfile stops at the end-of-archive blocks, before gzip's CRC/size trailer.
        # Consume the tail too so truncated/corrupt compression cannot look complete.
        for chunk in iter(lambda: archive.fileobj.read(1024 * 1024), b''):
            if archive.fileobj.tell() > MAX_PACKAGE_BYTES or chunk.strip(b'\x00'):
                raise ValueError('Unexpected content after the tar end marker')
        for member in members:
            if (member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE)
                    or member.sparse is not None):
                raise ValueError('Link or special archive member: ' + member.name)
        check_layout([(member.name.removesuffix('/') if member.isdir() else member.name,
                       member.isdir()) for member in members])
        by_name = {member.name: member for member in members if member.isfile()}

        def package_json(name):
            if name not in by_name:
                raise ValueError('Missing package JSON: ' + name)
            with archive.extractfile(by_name[name]) as source:
                return read_json(source.read().decode('utf-8'), 'package ' + name)

        manifest = package_json('manifest.json')
        if (not isinstance(manifest, dict) or manifest.get('format') != 'open-science-session'
                or type(manifest.get('schemaVersion')) is not int or manifest['schemaVersion'] != 1
                or not isinstance(manifest.get('inventory'), list)
                or len(manifest['inventory']) > MAX_INVENTORY):
            raise ValueError('Unsupported science package format')
        if 'introductionDirectory' in manifest:
            raise ValueError('Introduction discovery metadata is publisher-owned')
        features = manifest.get('requiredFeatures', [])
        # Only capabilities supported by public replay are eligible for publication.
        if not isinstance(features, list) or any(
                feature not in ('literature', 'ro-crate', 'content-dedupe', 'research-film',
                                'log-evidence', 'compute-log-evidence', ATTACHMENT_FEATURE, *ATTACHMENT_SUBFEATURES)
                for feature in features):
            raise ValueError('Unsupported package features')
        session = package_json('session.json')
        if (not isinstance(session, dict) or session.get('version') != 2
                or not isinstance(session.get('session'), dict)):
            raise ValueError('Unsupported session JSON')
        package_json('records.json')

        destinations = {'manifest.json': [('manifest.json', None)]}
        projection = {}
        attachment_members = [m for m in members if m.name.split('/')[0].casefold() == 'attachment']
        if bool(attachment_members) != (ATTACHMENT_FEATURE in features):
            raise ValueError('Invalid package attachment declaration')
        if attachment_members:
            index = package_json(INDEX)
            files = validate_index(index, features)
            fmt = index.get('introductionFormat', 'md')
            selected = 'introduction.' + fmt
            note = next((row for row in files if row['name'] == selected), None)
            prefix = 'attachment/introduction/'
            directories = {'attachment'}
            for path, member in by_name.items():
                if not path.startswith(prefix):
                    continue
                if note is None:
                    raise ValueError('Missing indexed introduction entry')
                relative = path[len(prefix):]
                if relative == selected:
                    expected = (note['size'], note['sha256'])
                else:
                    validate_asset(relative, member.size, fmt)
                    # The package digest covers unindexed assets. Hash each object while streaming.
                    expected = None
                destinations[path] = [(path, expected)]
                directories.update(str(parent) for parent in PurePosixPath(path).parents)
            if any(m.isdir() and m.name.rstrip('/') not in directories for m in attachment_members):
                raise ValueError('Unexpected attachment subdirectory')
            projection = introduction_projection(index, manifest)
            if NESTED_HTML in by_name:
                with archive.extractfile(by_name[NESTED_HTML]) as html:
                    html.read().decode('utf-8')
            if note and any(path.startswith(prefix) and path != prefix + selected for path in by_name):
                # Only the published discovery document carries this binding.
                projection['manifest.json'] = {
                    **projection.get('manifest.json', manifest),
                    'introductionDirectory': {
                        'packageSha256': (package_sha256 or file_integrity(package)[1]).lower(),
                        'entrySha256': note['sha256'],
                    },
                }
            source = manifest.get('source')
            if (not isinstance(source, dict) or not matches(SOURCE_ID, source.get('projectId'))
                    or not matches(SOURCE_ID, source.get('sessionId'))):
                raise ValueError('Invalid package attachment source identity')
            identity = (index['projectId'], index['sessionId'])
            if (identity != (source['projectId'], source['sessionId'])
                    or identity != (session['session'].get('projectId'), session['session'].get('id'))):
                raise ValueError('Package attachment identity differs from manifest or session')
            destinations[INDEX] = [(INDEX, None)]
            for file in files:
                path = 'attachment/' + file['name']
                if file is note and path not in by_name and prefix + selected in destinations:
                    # Provide the same verified bytes at the legacy URL.
                    destinations[prefix + selected].append((path, (file['size'], file['sha256'])))
                    continue
                if path not in by_name or by_name[path].size != file['size']:
                    raise ValueError('Missing or incorrectly sized attachment: ' + path)
                destinations[path] = [(path, (file['size'], file['sha256']))]
        elif any(feature in features for feature in ATTACHMENT_SUBFEATURES):
            raise ValueError('Package attachment features require an attachment index')
        declared = {}
        for item in manifest['inventory']:
            if not isinstance(item, dict):
                raise ValueError('Invalid inventory entry')
            path = relative_path(item.get('path'))
            if path == 'manifest.json' or path not in by_name:
                raise ValueError('Missing or reserved inventory file: ' + path)
            size, checksum = item.get('sizeBytes'), item.get('checksum')
            if (type(size) is not int or size < 0 or size != by_name[path].size
                    or not isinstance(checksum, str) or not re.fullmatch(r'[a-fA-F0-9]{64}', checksum)):
                raise ValueError('Invalid inventory size or checksum: ' + path)
            key = relative_path(item['storageKey']) if 'storageKey' in item else path
            if any(p.split('/')[0].casefold() == 'attachment' for p in (path, key)):
                raise ValueError('Reserved attachment inventory path: ' + path)
            if key.split('/')[0].casefold() == 'objects':
                raise ValueError('Objects must be restored through storageKey: ' + path)
            if path in ('session.json', 'records.json', 'README.md') and 'storageKey' in item:
                raise ValueError('Package metadata cannot be relocated: ' + path)
            previous = declared.get(path)
            if previous is not None and (
                    'content-dedupe' not in features or 'storageKey' not in previous
                    or 'storageKey' not in item or previous['storageKey'] == key
                    or previous['sizeBytes'] != size or previous['checksum'] != checksum):
                raise ValueError('Invalid duplicate inventory path: ' + path)
            declared[path] = item
            destinations.setdefault(path, []).append((key, (size, checksum.lower())))
        if (not {'session.json', 'records.json', 'README.md'} <= declared.keys()
                or set(by_name) != set(destinations)):
            raise ValueError('Package inventory is incomplete or contains undeclared files')
        if sum(by_name[path].size * len(targets) for path, targets in destinations.items()) > MAX_PACKAGE_BYTES:
            raise ValueError('Restored package exceeds the size limit')
        check_layout([(key, False) for targets in destinations.values() for key, _ in targets])

        if verify_only:
            # Audit destinations from the package without extracting it a second time.
            verified = []
            for member in members:
                if member.name not in destinations:
                    continue
                digest, size = hashlib.sha256(), 0
                with archive.extractfile(member) as source:
                    for chunk in iter(lambda: source.read(1024 * 1024), b''):
                        digest.update(chunk)
                        size += len(chunk)
                actual = (size, digest.hexdigest())
                for key, expected in destinations[member.name]:
                    if size != member.size or (expected is not None and actual != expected):
                        raise ValueError('Inventory content size or checksum mismatch: ' + member.name)
                    verified.append({'path': key, 'bytes': size, 'sha256': actual[1]})
            return project_verified(verified, projection)

        # Stage privately; malformed content never leaves a partial restored tree.
        verified = []
        with tempfile.TemporaryDirectory(prefix='.restore-', dir=output.parent) as temporary:
            staging = Path(temporary) / 'extracted'
            staging.mkdir()
            # Preserve archive order for gzip reads. Dedupe aliases copy the verified first output.
            for member in members:
                first = None
                for key, expected in destinations.get(member.name, []):
                    target = staging / key
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if first is None:
                        digest, count = hashlib.sha256(), 0
                        try:
                            destination = target.open('xb')
                        except FileExistsError as error:
                            raise ValueError('Output filesystem cannot represent distinct package paths: ' + key) from error
                        with destination, archive.extractfile(member) as source:
                            for chunk in iter(lambda: source.read(1024 * 1024), b''):
                                digest.update(chunk); count += len(chunk); destination.write(chunk)
                        actual = (count, digest.hexdigest())
                        if count != member.size or (expected is not None and actual != expected):
                            raise ValueError('Inventory content size or checksum mismatch: ' + member.name)
                        first = target
                    else:
                        shutil.copyfile(first, target)
                    # Read back every restored file, including metadata and dedupe aliases.
                    if file_integrity(target) != actual or (expected is not None and actual != expected):
                        raise ValueError('Restored content size or checksum mismatch: ' + key)
                    verified.append({'path': key, 'bytes': actual[0], 'sha256': actual[1]})
            verified = project_verified(verified, projection, staging)
            output.rmdir()
            staging.rename(output)
        return verified


def project_verified(verified, projection, staging=None):
    """Apply the same filtered payload and metadata to extraction and the independent audit."""
    published = []
    for item in verified:
        path = item['path']
        if path in projection:
            value = projection[path]
            if value is None:
                if staging is not None:
                    (staging / path).unlink()
                continue
            data = json.dumps(value, separators=(',', ':'), ensure_ascii=path != 'manifest.json').encode(
                'utf-8', errors='backslashreplace')
            if len(data) > member_limit(path):
                raise ValueError('Projected member exceeds the size limit: ' + path)
            if staging is not None:
                (staging / path).write_bytes(data)
            item = {'path': path, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
        published.append(item)
    return published


def expand_plan(root, plan, output, *, names=None, check_local=True):
    if git(root, 'rev-parse', 'HEAD').strip() != plan['after']:
        raise ValueError('Checkout must match the prepared target commit')
    if plan.get('extraction_complete'):
        raise ValueError('Extraction requires a fresh, unprepared plan')
    from publish import verify_plan
    verify_plan(root, plan, names=names, check_local=check_local)
    if plan.get('packages') and plan.get('resources_prepared') is not True:
        raise ValueError('Prepare all resources before extracting packages')
    result = copy.deepcopy(plan)
    generated = []
    batch = None
    try:
        for package in plan.get('packages', []):
            extracted_prefix(package['name'])  # Validate before using the slug as a staging path.
            if batch is None:
                output.mkdir(parents=True, exist_ok=True)
                batch = Path(tempfile.mkdtemp(prefix='run-', dir=output))
            resource = package['resource']
            key = package['name'] + '/' + resource['file_name']
            selected = [item for item in plan['files'] if item['key'] == key]
            if len(selected) != 1:
                raise ValueError('Prepared package is missing from upload list')
            downloaded = root / selected[0]['path']
            if file_integrity(downloaded) != (resource['bytes'], resource['sha256'].lower()):
                raise ValueError('Prepared package size or checksum mismatch')
            directory = batch / package['name']
            directory.mkdir()
            print('Extracting prepared package: ' + package['name'], flush=True)
            extracted = directory / 'extracted'
            extracted.mkdir()
            verified = unpack(downloaded, extracted, package_sha256=resource['sha256'])
            for item in sorted(verified, key=lambda item: item['path']):
                key = published_key(package['name'], item['path'], resource['sha256'])
                upload = {**item, 'path': str((extracted / item['path']).resolve()), 'key': key}
                if item['path'].startswith('attachment/'):
                    upload['content_type'] = upload_headers(key)['ContentType']
                generated.append(upload)
    except BaseException:
        if batch is not None:
            shutil.rmtree(batch)
        raise
    # Publish readiness only after every download and unpack succeeds; manifest stays last.
    result['files'] = ([item for item in plan['files'] if item['key'] != 'manifest.json']
                       + generated
                       + [item for item in plan['files'] if item['key'] == 'manifest.json'])
    from publication_steps import group_files
    group_files(result)
    result['extraction_complete'] = True
    return result


def published_key(name, path, package_sha256):
    prefix = 'attachment/introduction/'
    if path.startswith(prefix):
        return f'{name}/{prefix}{package_sha256.lower()}/{path[len(prefix):]}'
    return (name + '/' if path.startswith('attachment/') else extracted_prefix(name)) + path


def main():
    if int(os.environ.get('GITHUB_RUN_ATTEMPT', '1')) != 1:
        raise ValueError('Native reruns are disabled; use workflow_dispatch on main')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    # A retry must never leave a previously ready plan publishable after failing.
    if plan.get('extraction_complete'):
        plan['extraction_complete'] = False
        args.plan.write_text(json.dumps(plan) + '\n', encoding='utf-8')
        raise ValueError('Prepare a fresh plan before retrying extraction')
    result = expand_plan(Path.cwd(), plan, args.output.resolve())
    from publication_steps import write_artifacts, print_plan, Reporter
    write_artifacts(result, args.plan.with_suffix(''))
    Reporter(result, args.plan.with_suffix(''))
    print_plan(result)
    args.plan.write_text(json.dumps(result) + '\n', encoding='utf-8')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, EOFError, tarfile.TarError, subprocess.CalledProcessError) as error:
        print('Extraction failed: ' + str(error), file=sys.stderr)
        sys.exit(1)

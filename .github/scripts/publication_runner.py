"""Bounded case workers; only the coordinator may commit the shared index."""
import copy
import os
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import subprocess
import threading
import time

from check_structure import source_errors, validate_head_size
from publication_steps import (Reporter, encoded, digest, print_plan, write_artifacts,
                               step_directory, atomic_json, checkpoint_entries)
from video_resources import changed_videos, validate_video
from science_attachments import INDEX, NOTE_NAMES, is_attachment_key


def step_names(step):
    if step['operation'] == 'UPDATE_CATALOG':
        return {entry['name'] for entry in step['before'] + step['after']}
    return {step['name']} if step['name'] else set()


def next_manifest(baseline, step):
    """Apply only this successful operation, never an earlier failed operation."""
    from publish import read_manifest
    current = read_manifest(baseline, 'accepted checkpoint') if baseline else []
    if step['operation'] == 'FINAL_SYNC':
        return step['manifest']
    text = encoded(checkpoint_entries(current, step))
    read_manifest(text, 'next checkpoint')  # Preserve global catalog and legacy-baseline invariants.
    return text


def upload_files(root, files, s3, step, state, reporter, workers, stop):
    """Bound the pending window too; drain in-flight requests on failure."""
    iterator = iter(files)
    failed = None
    executor = ThreadPoolExecutor(max_workers=workers)
    pending = {}

    def transfer(item, file_state):
        from publish import matching_head
        if stop.is_set():
            raise RuntimeError('Publication stopped before upload')
        started = time.monotonic()
        reporter.update(file_state, status='uploading')
        reporter.event(step, 'file', 'uploading', **item)
        try:
            if is_attachment_key(item['key']):
                head = s3.head(item['key'])
                if matching_head(head, item):
                    reporter.update(file_state, status='completed', action='skip')
                    reporter.event(step, 'file', 'completed', key=item['key'], action='skip')
                    return
                action = 'upload' if head is None else 'overwrite'
                reporter.update(file_state, action=action)
                reporter.event(step, 'file', 'decision', key=item['key'], action=action)
            s3.upload(root / item['path'], item['key'])
            s3.verify_upload(item['key'], item['bytes'], item['sha256'])
        except Exception as error:
            reporter.update(file_state, status='failed', error=str(error))
            reporter.event(step, 'file', 'failed', key=item['key'], error=str(error))
            raise
        reporter.update(file_state, status='completed')
        reporter.event(step, 'file', 'completed', key=item['key'],
                       elapsed_seconds=round(time.monotonic() - started, 3))

    def submit():
        item = next(iterator, None)
        if item is not None:
            pending[executor.submit(transfer, *item)] = item

    try:
        for _ in range(workers):
            submit()
        while pending:
            done, _ = wait(pending, timeout=1, return_when=FIRST_COMPLETED)
            reporter.progress()
            for future in done:
                pending.pop(future)
                try:
                    future.result()
                except Exception as error:
                    failed = failed or error
            if failed or stop.is_set():
                for future in pending:
                    future.cancel()
                break
            for _ in done:
                submit()
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
    if failed:
        raise failed
    if stop.is_set():
        raise RuntimeError('Publication stopped during upload')


def resource_step(root, source_plan, step, state, s3, reporter, workers, stop, prepare_cases):
    from publish import matching_head, scope_plan, prepare_resources, validate_prepared
    from extract_science import expand_plan
    started = time.monotonic()
    phase = 'preparation' if prepare_cases else 'files'
    try:
        if stop.is_set():
            raise RuntimeError('Publication stopped before case preparation')
        reporter.update(state, status='preparing' if prepare_cases else 'uploading')
        reporter.event(step, 'step', state['status'])
        for entry in changed_videos(step):
            validate_video(entry)
        if prepare_cases:
            names = step_names(step)
            scoped = scope_plan(source_plan, names)
            for case in scoped['cases']:
                entry = case['entry']
                errors = source_errors(root, entry)
                for kind in ('cover', 'case', 'introduction'):
                    item = entry[kind]
                    if item['release_url']:
                        validate_head_size(item['release_url'], item['bytes'], entry['name'] + '/' + kind, errors)
                if errors:
                    raise ValueError('; '.join(errors))
            directory = reporter.output.parent / (reporter.output.name + '-staging') / str(step['id'])
            scoped = prepare_resources(root, scoped, s3, directory / 'sources', names=names, check_local=False)
            phase = 'extraction'
            scoped = expand_plan(root, scoped, directory / 'extracted', names=names, check_local=False)
            phase = 'verification'
            validate_prepared(root, scoped, s3, names=names, check_local=False)
            files = [item for item in scoped['files'] if item['key'] != 'manifest.json']
            reporter.ready(step, state, files, scoped['packages'])
            atomic_json(step_directory(reporter.output, step) / 'resource-decisions.json', scoped['decisions'])
        phase = 'files'
        reporter.update(state, status='uploading')
        reporter.event(step, 'files', 'uploading', file_count=len(step['files']),
                       bytes=sum(f['bytes'] for f in step['files']), workers=workers)
        by_case = {}
        for item, file_state in zip(step['files'], state['files']):
            by_case.setdefault(item['key'].split('/', 1)[0], []).append((item, file_state))
        packages = {package['name'] for package in step['packages']}
        before = step['before'] if step['operation'] == 'UPDATE_CATALOG' else [step['before']]
        previous = {entry['name']: entry['case']['sha256'].lower() for entry in before if entry}
        # Dependent catalog groups retain case-by-case cleanup and one manifest commit.
        for name, files in by_case.items():
            phase = 'files'
            if stop.is_set():
                raise RuntimeError('Publication stopped before case writes')
            if name not in packages:
                upload_files(root, files, s3, step, state, reporter, workers, stop)
                continue

            index_key = name + '/' + INDEX
            discovery_key = name + '/extracted/manifest.json'
            attachments, ordinary, index, discovery = [], [], [], []
            for pair in files:
                key = pair[0]['key']
                if key == index_key:
                    index.append(pair)
                elif key == discovery_key:
                    discovery.append(pair)
                elif is_attachment_key(key):
                    attachments.append(pair)
                else:
                    ordinary.append(pair)

            phase = 'clear_introduction'
            prefix = name + '/attachment/'
            retained = {item['key'] for item, _ in attachments}
            # Readers and a failed catalog commit can still reference the previous generation.
            tree = prefix + 'introduction/'
            prior = tree + previous[name] + '/' if name in previous else None
            stale = {key: etag for key, etag in s3.list_etags(prefix).items()
                     if key not in retained and not (prior and key.startswith(prior))
                     and (key.removeprefix(prefix).lower() in NOTE_NAMES or key.startswith(tree))}
            phase = 'files'
            if attachments:
                upload_files(root, attachments, s3, step, state, reporter, workers, stop)
            reporter.event(step, 'clear_extracted', 'uploading', name=name)
            s3.clear_extracted(name)
            reporter.event(step, 'clear_extracted', 'completed', name=name)
            upload_files(root, ordinary, s3, step, state, reporter, workers, stop)
            # The prior discovery document remains readable even when the new package drops attachments.
            upload_files(root, index + discovery, s3, step, state, reporter, 1, stop)
            if stale:
                phase = 'clear_introduction'
                reporter.event(step, phase, 'uploading', name=name, keys=sorted(stale))
                for item, _ in index + discovery:
                    if not matching_head(s3.head(item['key']), item):
                        raise ValueError('Publication changed before introduction cleanup: ' + item['key'])
                for key, etag in stale.items():
                    if stop.is_set():
                        raise RuntimeError('Publication stopped before introduction cleanup')
                    s3.delete_if_match(key, etag)
                reporter.event(step, phase, 'completed', name=name)
        reporter.update(state, status='ready')
        reporter.event(step, 'resources', 'completed')
    except Exception as error:
        reporter.update(state, status='failed', failed_phase=phase, error=str(error))
        reporter.event(step, phase, 'failed', error=str(error), detail=getattr(error, 'stderr', None))
        raise
    finally:
        reporter.update(state, elapsed_seconds=round(time.monotonic() - started, 3))


def commit_step(step, state, baseline, s3, reporter):
    if s3.read_manifest() != baseline:
        raise ValueError('S3 manifest changed since preparation; dispatch a fresh run')
    text = next_manifest(baseline, step)
    path = step_directory(reporter.output, step) / 'applied-manifest.json'
    path.write_text(text, encoding='utf-8')
    reporter.event(step, 'manifest', 'uploading', sha256=digest(text))
    try:
        s3.commit_manifest(path)
        reporter.update(state, manifest_committed=True)
        reporter.event(step, 'manifest', 'accepted')
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or '').lower()
        if not any(message in detail for message in (
                'timeout', 'timed out', 'connection was closed', 'connection reset', 'connection aborted')):
            raise
        reporter.update(state, manifest_committed=None)
        reporter.event(step, 'manifest', 'unknown')
        if s3.read_manifest() != text:
            raise
        reporter.update(state, manifest_committed=True)
        reporter.event(step, 'manifest', 'accepted')
    if s3.read_manifest() != text:
        raise ValueError('Published manifest read-back mismatch')
    reporter.update(state, manifest_verified=True)
    reporter.event(step, 'manifest', 'completed')
    return text


def accept_step(step, state, baseline, s3, reporter):
    started = time.monotonic()
    # A shared-index error is fatal, unlike a case-local resource/CDN error.
    try:
        baseline = commit_step(step, state, baseline, s3, reporter)
    except Exception as error:
        reporter.update(state, status='failed', failed_phase='manifest', error=str(error))
        reporter.event(step, 'manifest', 'failed', error=str(error), detail=getattr(error, 'stderr', None))
        raise
    finally:
        reporter.update(state, elapsed_seconds=round(state.get('elapsed_seconds', 0) + time.monotonic() - started, 3))
    return baseline


def finish_cdn(step, state, s3, reporter):
    started = time.monotonic()
    reporter.update(state, cdn='uploading')
    reporter.event(step, 'cdn', 'uploading')
    cdn_errors = []
    refresh_names = {item['key'].split('/', 1)[0] for item in step['files']}
    refresh_names.update(e['name'] for e in changed_videos(step) if e['video']['type'] == 's3')
    for name in sorted(refresh_names) or [None]:
        try:
            s3.refresh_cdn(name)
        except Exception as error:
            cdn_errors.append(error)
            reporter.event(step, 'cdn', 'failed', name=name, error=str(error))
    reporter.update(state, elapsed_seconds=round(state.get('elapsed_seconds', 0) + time.monotonic() - started, 3))
    if cdn_errors:
        reporter.update(state, status='failed', cdn='failed', failed_phase='cdn', error=str(cdn_errors[0]))
    else:
        reporter.update(state, status='completed', cdn='completed')
        reporter.event(step, 'step', 'completed')
    return cdn_errors


def run(root, plan, s3, output, *, case_workers=4, file_workers=8, prepare_cases=False):
    from publish import verify_plan, validate_prepared
    if not (1 <= case_workers <= 16 and 1 <= file_workers <= 32 and case_workers * file_workers <= 64):
        raise ValueError('Invalid publication concurrency; maximum total is 64')
    # Actions supplies the main tip read under the workflow lock. A fresh S3
    # baseline alone does not prevent a queued event from reverting newer data.
    main_tip = os.environ.get('PUBLICATION_MAIN_TIP')
    if main_tip is not None and plan['after'] != main_tip:
        raise ValueError('Publication target is no longer current main. Dispatch current main.')
    expected = verify_plan(root, plan, check_local=not prepare_cases)
    if prepare_cases:
        if plan['files'] != expected['files'] or plan.get('resources_prepared'):
            raise ValueError('Case preparation requires a fresh plan')
    else:
        validate_prepared(root, plan, s3)
    if s3.read_manifest() != plan['baseline']:
        raise ValueError('S3 manifest changed since preparation; dispatch a fresh run')
    source_plan = copy.deepcopy(plan)
    write_artifacts(plan, output)
    reporter = Reporter(plan, output)
    print_plan(plan)
    print('Concurrency: {} cases x {} files = {} transfers maximum'.format(
        case_workers, file_workers, case_workers * file_workers), flush=True)
    pairs = list(zip(plan['steps'], reporter.state['steps']))
    resource_steps = iter((step, state) for step, state in pairs if step['operation'] not in ('REORDER', 'FINAL_SYNC'))
    baseline, failures = plan['baseline'], []
    stop = threading.Event()
    executor = ThreadPoolExecutor(max_workers=case_workers)
    cdn_executor = ThreadPoolExecutor(max_workers=min(case_workers, 4))
    pending = {}

    def submit():
        pair = next(resource_steps, None)
        if pair is not None:
            future = executor.submit(resource_step, root, source_plan, *pair, s3, reporter,
                                     file_workers, stop, prepare_cases)
            pending[future] = pair

    try:
        for _ in range(case_workers):
            submit()
        while pending:
            done, _ = wait(pending, timeout=1, return_when=FIRST_COMPLETED)
            reporter.progress()
            for future in sorted(done, key=lambda f: pending[f][0]['id']):
                step, state = pending.pop(future)
                try:
                    errors = future.result()
                except Exception as error:
                    failures.append(error)
                else:
                    if not state['manifest_verified']:
                        baseline = accept_step(step, state, baseline, s3, reporter)
                        pending[cdn_executor.submit(finish_cdn, step, state, s3, reporter)] = (step, state)
                        # Keep this case's slot until its CDN wait finishes, without blocking
                        # the coordinator from accepting other ready cases.
                        continue
                    failures.extend(errors)
                submit()
        complete_index = all(state['manifest_verified'] for step, state in pairs
                             if step['operation'] not in ('REORDER', 'FINAL_SYNC'))
        for step, state in pairs:
            if step['operation'] in ('REORDER', 'FINAL_SYNC'):
                if not complete_index:
                    reporter.update(state, status='skipped')
                    reporter.event(step, 'step', 'skipped', reason='Failed cases are excluded from the index')
                    continue
                reporter.update(state, status='uploading')
                baseline = accept_step(step, state, baseline, s3, reporter)
                failures.extend(finish_cdn(step, state, s3, reporter))
        if failures:
            raise failures[0]
    finally:
        stop.set()
        executor.shutdown(wait=True, cancel_futures=True)
        # Even after a shared-index failure, refresh every already accepted checkpoint.
        cdn_executor.shutdown(wait=True)
        reporter.summary()

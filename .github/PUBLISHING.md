# Case Publication

Publication reads its baseline from `manifest.json` in the target S3 location and compares it with the manifest in the fixed checkout. The Git push range is not the publication baseline. Only an explicit `NoSuchKey` indicates the first publication; permission errors, network failures, invalid JSON, or an invalid index cause preparation to fail.

## Difference rules

Index updates and resource uploads are evaluated separately. Historical S3 indexes support legacy root-level paths and compare missing cover and introduction `release_url` fields as `""`. Legacy entries without an introduction or without both `catalog` and `catalog_name` are also accepted when reading the old index so they can be upgraded. If either classification field is present, both must satisfy the string, conversion, path, and global collision rules; a partially populated classification is invalid. New indexes must follow [CHECKING.md](CHECKING.md). SHA comparisons ignore hexadecimal letter case.

| Change | Publication behavior |
| --- | --- |
| `path` only | Validate the new source path and update the index; do not upload, extract, or delete resources |
| `title` only | Update the index |
| `catalog` / `catalog_name`, optionally with `path` changes | Validate classification and paths, then update the index; do not upload, extract, or delete resources |
| Add `release_url: ""` | Update the index; this is not a source change |
| URL changes from empty to nonempty, to another URL, or from nonempty to empty | Force preparation and upload of the corresponding resource, overriding deduplication |
| `sha256`, `bytes`, or `file_name` | Add the corresponding resource to the candidate list |
| `name` | Look up the new name in the S3 index; compare incrementally if an entry exists, otherwise treat it as new |
| Removal or reordering | Update the index and retain existing resource objects |
| No relevant resource declaration changes | Do not scan objects with HEAD or repair them; still run FINAL_SYNC |

If a new name has only leftover objects, continue normal preparation: validate target covers and introductions according to candidate deduplication rules, and still prepare, upload, and extract the package. Do not skip a case merely because its prefix exists. Objects under an old name remain after that name leaves the index.

S3 keys always derive from `name` and `file_name`, not the repository `path`:

```text
<AWS_TARGET_FOLDER>/<name>/<file_name>
<AWS_TARGET_FOLDER>/<name>/extracted/...
<AWS_TARGET_FOLDER>/manifest.json
```

Source files are located only through each resource's declared repository-relative `path`. Classified resources use a `<catalog>/` prefix with arbitrary depth and separate subdirectories beneath it; unclassified resources retain arbitrary safe paths and do not require a `usecases/` prefix. Local files and all parent directories must still pass safety checks. Category or path changes update only the index and do not change S3 keys.

## Package filename migration

The 2026-10-22 naming rule replaces spaces in `.science` filenames with hyphens. Package bytes and SHA values stay identical, but `file_name` changes the stable resource object key, so this is not a path-only migration: packages are selected for preparation/upload/extraction by the existing difference rules. Keep the case `name` unchanged; do not hand-edit S3 or invoke publication merely to rename the source repository files. Historical source URLs remain available at their pinned revisions.

Optional [interactive experiences](../GUIDED-LABS.md) use a committed directory revision and a fixed HTML entry.

## Candidates and deduplication

During source preparation, candidate covers and introductions without a forced upload receive a target S3 `HeadObject` check. Attachment objects have a separate per-object check during transfer. Upload is skipped only when both the target `Metadata.sha256` and `ContentLength` match. Missing objects, missing metadata, or SHA or size mismatches trigger preparation and upload. A 403, network failure, or other error causes failure and must not be treated as a missing object; only an explicit 404/NoSuchKey/NotFound from HeadObject indicates absence.

Source changes apply consistently to all three resource types: upload is forced even when target metadata matches. For `.science` packages, extraction and replacement are also selected. Packages do not use metadata deduplication. Metadata from the source download URL is not evidence about the target S3 object.

The plan records candidate reasons, `force_upload`, HEAD evidence, upload or skip decisions, and their reasons. Before execution, HEAD is repeated for every skipped item. If any item no longer matches, its case or dependent catalog group fails before writes begin; unrelated cases continue.

## Preparation and extraction

The Action controls entry validation, resource preparation, package extraction, and manifest publication separately. Even when no resources are uploaded, it still publishes the required index and runs `FINAL_SYNC`.

Local sources are read from their `path` in the fixed checkout and copied to a temporary directory for the current run; remote sources are downloaded into that directory. Every selected file must match its declared actual size and SHA. Each independent case is checked, prepared, extracted and verified before any writes to that case. A failure in one case does not prevent other cases from publishing. A dependent catalog group must prepare and verify all of its resources before any writes to the group. Package upload and extraction reuse the same staged file, so a remote package is downloaded only once. Cover, introduction, title, or path changes do not select package extraction.

A `.science` file is a gzipped tar archive. Extraction preserves the original bytes of `session.json`, `records.json`, the package's `manifest.json`, and `README.md`. Resources in the inventory are restored to their corresponding paths under `extracted/` using `storageKey`, with support for `content-dedupe`. The intermediate `objects/` directory is not published, and historical `$DATA/` data is not rewritten. Clients must resolve `$DATA/<storageKey>` to the corresponding extracted URL and encode each path segment.

The publishing subset of `requiredFeatures` is `literature`, `ro-crate`, `content-dedupe`, `research-film`, `log-evidence`, `compute-log-evidence`, `attachment`, `attachment-resources-v1`, `attachment-folders-v1`, `attachment-capacity-v1`, `attachment-connector-zip-v1`, `attachment-introduction-html-v1` and `attachment-introduction-directory-v1`. The Open Science desktop archive schema at `9c22dbd56` also recognizes `scene-video-film`, `web-evidence-v2`, `web-restricted-result-v1`, and `web-search-operations-v1`. Publication rejects these four and any unknown feature before restoration. Supported evidence and film payloads use the same verified inventory restoration, preserving their records and identities.

Desktop import also validates the full manifest schema and the native session and record data. The publisher validates the archive envelope, inventory and output paths for restoration, checks the version-2 session envelope, and preserves the metadata bytes. The desktop schema's checks on fields such as creation time, omissions, exclusions and inventory kinds remain part of desktop import.

Extraction rejects path traversal, absolute paths, symbolic links, hard links, special files, duplicate or cross-platform conflicting paths, unsupported formats or features, missing or undeclared files, incorrect sizes or SHA values, and corrupt or truncated gzip data. Before execution, staged contents are verified again and the complete extraction upload inventory is audited against the verified package without extracting it to disk again. Missing items, extra files, and altered metadata are rejected. Candidates and checkpoints are derived again from the fixed commit, rejecting omitted forced uploads, fabricated skips, or tampered plans.

### Science attachments

When a selected package declares `attachment`, its independent v1 index owns the root files under `attachment/`. Both archive passes validate the feature flags, index schema, portable names, exact root membership, indexed sizes and SHA-256 values. The publisher checks that the manifest source IDs follow the desktop format and match the index and session payload. The index follows the desktop attachment schema at `9c22dbd56`, including Unicode code point limits, safe integer values, and date-times with seconds and a `Z` or `±HH:MM` offset.

`attachment-folders-v1` records folder nesting in `categories[].parentId`, with up to four levels and 50 categories. `attachment-capacity-v1` must be present exactly when there are 51–1,000 ordinary files, including the introduction. Up to 50 resource files are counted separately. The archive allows 11,055 base members and 11,057 members in total, including introduction directory entries. `attachment-resources-v1` covers stored resources and up to 50 reference entries. Stored resources keep their original file bytes, including a Specialist ZIP and its nested skills. A reference-only package publishes just its index.

`attachment-connector-zip-v1` must be present exactly when a stored Connector has an `originalName` ending in `.zip` (case-insensitive). The publisher verifies and copies the archive as one opaque file. It checks declarations against the original index before removing inactive introductions and updates the published features to match the remaining entries.

Declare `attachment-introduction-html-v1` alongside `attachment` only when the index explicitly selects HTML and lists `introduction.html`. The publisher rejects missing and extra declarations. A hidden legacy file or an empty HTML selection needs no marker. For an unmarked preview-build package, preserve the original, export a fresh copy from the source session with the updated client, refresh the package size and SHA-256, then republish the case. Upgrade Web and the publisher before distributing new exports.

Declare `attachment-introduction-directory-v1` alongside `attachment` exactly when the archive contains files below `attachment/introduction/`, including a lone entry mirror. Keep the selected entry in the v1 index. Provide its root URL even for a nested-only entry. Publish directory members at the same relative paths with download-only headers. The archive digest covers these assets.

Before uploading a replacement package, recursively clear only `<case-name>/attachment/introduction/`, even when the replacement is flat. This leaves ordinary attachments alone. As with `extracted/`, replacement is non-atomic. Readers can see missing or partially updated assets until publication finishes. Republish after failure.

The publisher writes the index at `<case-name>/attachment/attachment.json` and each payload alongside it at `<case-name>/attachment/<name>`, regardless of its folder in the index. The optional package description is a root file with a null category and no resource. The index field `introductionFormat` selects `introduction.md` (`md`) or `introduction.html` (`html`). An absent field selects Markdown. Both names are reserved case-insensitively. When an old archive includes an inactive introduction, both passes verify its bytes and exclude it from the published payloads and index. A file named `attachment.md` follows the ordinary attachment rules.

Attachment filenames must use NFC and are compared for uniqueness by the desktop lowercase rule. Use case-sensitive staging, as in the Ubuntu workflow. If the staging filesystem aliases distinct names, extraction reports the collision and leaves the output empty.

The publisher uses the raw UTF-8 S3 key and a UTF-8 filename in `Content-Disposition` for downloads. Each transfer starts with HEAD. Matching SHA-256 metadata and content length skip the write. An explicit missing object triggers an upload. Other mismatches trigger a same-key overwrite. Each write gets a second HEAD. Per-file decisions appear in the publication artifact.

All payloads finish before `attachment/attachment.json`, then the runner writes `extracted/manifest.json` for discovery and advances the case checkpoint. A failed payload transfer leaves both previous discovery documents in place. Concurrent readers can see newer bytes for a same-name file before the index switches. The Web client refreshes and verifies the preview once in that case. The existing case wildcard invalidation covers both directories. Removing a file from the index or dropping the feature stops listing it. Ordinary unlisted attachment objects remain in storage. Before replacing a case, the publisher lists its attachment prefix and records ETags for obsolete spellings of the two reserved names. It verifies the new discovery state and index, then conditionally deletes those exact ETags before advancing the checkpoint. A cleanup failure remains retryable through a fresh dispatch.

Deploy the attachment-capable aipoch-web replay before enabling this publisher in the existing case workflow. No cross-repository action or catalog schema change is needed. Use a staging case to verify IAM for missing-object HEAD, PUT and read-back, `s3:ListBucket` on the case attachment prefix, `s3:GetObject` and conditional `s3:DeleteObject` on obsolete introduction keys, CDN invalidation and CORS, UTF-8 download names, and desktop import from the original package. The existing baseline comparison selects packages. A retry of an uncommitted case checks all its attachment keys. An already accepted, unchanged package requires explicit selection for a historical backfill.

## Checkpoints and writes

Normally, each added or updated case commits its step's manifest only after completing its own resources. If a shared catalog rename or case replacement would create a catalog collision in an intermediate index, combine dependent operations, including nonconsecutive ones, into an `UPDATE_CATALOG` checkpoint. Unrelated operations remain independent. Commit only once the complete mapping is valid; the checkpoint's before/after values list the affected cases. All selected group resources must finish before the index is committed, so failures retain a valid baseline for a fresh plan. This does not make multi-resource writes atomic.

The default execution has **4 case workers and 8 file workers per case**, up to 32 simultaneous resource transfers. Repository Actions variables `CASE_UPLOAD_WORKERS` and `FILE_UPLOAD_WORKERS` (or the corresponding `--case-workers` / `--file-workers` CLI options) control these limits. Valid values are 1–16 case workers and 1–32 file workers, with a product of at most 64. These are starting values, not a measured production optimum. Compare throughput, CPU, memory and retries before raising them.

Workers share one Boto3 S3 client/connection pool. Each file task uploads with its own SHA metadata and verifies the resulting size and metadata with HEAD. Managed multipart uploads retain large-file support; nested SDK transfer threads are disabled, so the file-worker limit also bounds in-flight transfer requests. Install the pinned SDK with `python3 -m pip install -r .github/scripts/requirements.txt`. Global index reads/writes and CDN operations continue to use the AWS CLI.

The sequence is:

1. Require the fixed target to match the main SHA read by Actions under the publication lock. A mismatch aborts the run before resource uploads, deletes, index commits, or CDN invalidations, even if the plan uses the latest S3 baseline. Validate the plan and shared S3 baseline before starting workers.
2. Each worker checks source availability, prepares and verifies resources, extracts its packages, and audits the extracted inventory before modifying its case. If a package is selected, clear only that case's `<name>/extracted/` prefix.
3. Upload and HEAD-verify files concurrently within the case. Bound both active tasks and the submission window. On failure, stop submitting files, cancel queued work and wait for in-flight requests; already-started requests can still finish.
4. The single coordinator processes ready cases, checks that the S3 baseline has not changed, and conditionally commits a new index derived from the **last accepted index plus that successful operation**. It uses `If-Match` or `If-None-Match: *`, reads back the exact bytes, then schedules the checkpoint's CDN invalidation separately. CDN waits do not block the coordinator from accepting other ready cases. Workers never write the shared manifest. Ready cases may commit in completion order.
5. Case-local source, preparation, extraction, upload or HEAD failures are recorded and independent cases continue. A failed addition is excluded from the index; a failed update retains its old entry. Structural/plan validation errors and shared-index conflicts or unknown commit outcomes stop the run; no further cases are scheduled and in-flight work is drained.
6. Drain every case's CDN work before reordering and FINAL_SYNC. If every case operation's manifest was verified, these final steps restore the fixed target's exact bytes. Otherwise these steps are explicitly skipped so they cannot accidentally publish failed cases. After processing independent cases, any failure still makes the job fail.

`UPDATE_CATALOG` remains a dependent commit unit: the global catalog mapping can make individual case changes invalid (for example `Data Science` to `DataScience`, both mapping to `data-science`). Its resources are prepared together, then uploaded one case at a time, with bounded file concurrency. A failure prevents that group's index commit and leaves later cases in the group untouched; **unrelated groups continue**. This preserves the existing classification contract without changing the public manifest schema.

Steps that upload resources invalidate the manifest and the case's `<name>/*` path. Other steps invalidate only the manifest. Each request still waits for completion, with at most **4 concurrent CDN waits**, also bounded by the configured case-worker count. A case retains its worker slot through CDN completion, so neither the case queue nor CDN queue grows with the manifest size. With one case worker, the full per-case sequence remains serial. Wildcard requests are submitted at most once per second, matching the [CloudFront quota](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cloudfront-limits.html); the submission lock is released before waiting. The existing [AWS CLI waiter](https://docs.aws.amazon.com/cli/latest/reference/cloudfront/wait/invalidation-completed.html) polls every 20 seconds. Overlapping those waits avoids paying that interval serially for every case. The job keeps its workflow lock until all scheduled CDN work has finished, including accepted checkpoints when a later shared-index commit fails.

A later checkpoint can become visible while an earlier case's CDN refresh is pending. A case is only marked `completed` after its own refresh succeeds. For catalog groups, all uploaded case paths are attempted and individually recorded, even if one invalidation fails. A CDN failure after a verified manifest commit does not roll back that commit or block unrelated cases; it is reported as committed/verified with CDN failed. The final job still fails.

Removal, reordering, and index-only steps do not clean up resources. The trailing `/` in the cleanup prefix prevents accidental deletion of similarly named prefixes. Conditional conflicts fail without falling back to unconditional writes. Only an ambiguous transport failure permits a read-back check to determine whether PUT completed. ETag is used for version conditions, not as a content SHA.

The serial workflow lock covers the interval from reading the baseline through final publication. It does not make writes across multiple objects atomic: files may be briefly absent during package replacement, and objects uploaded successfully before a failure remain in place. All publishers must honor the same lock.

## Evidence, failures, and recovery

`publication-plan.json` and its corresponding directory store the baseline, candidates, decisions, complete plan, per-step manifests, file lists, before-and-after entries, `status.json`, `events.jsonl`, and `summary.md`. Actions always save the evidence artifact for 14 days, without uploading staged bodies. Full deduplication evidence is in each step's `resource-decisions.json`; URLs should not contain credentials. `applied-manifest.json` records the actual commit body, which can differ from the planned manifest after case failures or out-of-order completion.

Step status is `waiting`, `preparing`, `uploading`, `ready`, `completed`, `failed`, or `skipped`, with separate records for manifest commitment, read-back verification, and CDN status. Case-local failures do not stop unrelated cases. Global validation and shared-manifest failures stop the run. FINAL_SYNC runs only when every case operation has a verified manifest commit; it may run after a case CDN failure. If the process is terminated, status may remain `preparing`, `uploading`, or `ready`; recovery still uses S3 as the source of truth. Several checkpoints can now be committed with CDN work pending. Inspect every committed/verified checkpoint whose CDN status is not `completed`, not only the last checkpoint. Invalidation submission logs include both the request ID and its paths so concurrent waits remain attributable. No new status values or persistent record formats are introduced.

For example, if the first two cases complete and the third uploads but fails to write the index, a new run reads the checkpoint containing the first two cases and processes only the remaining differences. The third case's cover and introduction may be deduplicated using target metadata, but source changes still force upload, and its package is prepared and extracted again. If the index was committed but CDN invalidation failed, the new run's `FINAL_SYNC` only retries invalidation of the manifest; it does not automatically invalidate resource caches for cases that were already committed. Use the failed run's CDN path logs to issue a separate invalidation for each affected case and confirm completion. If the request was accepted but waiting failed, first check the actual status of that invalidation request.

After fixing the cause, start a new `workflow_dispatch` on main with `dry_run: false`; do not use native Re-run jobs. The scripts and Action reject `GITHUB_RUN_ATTEMPT != 1`. Each new run uses a newly fixed SHA, fresh staging, and a fresh S3 baseline. Never reuse an old plan whose extraction has completed to retry extraction. When the runner rejects a superseded target, dispatch current main if its publication still needs to run.

There is no proactive object repair or garbage collection. Unchanged declarations will not reveal manually deleted objects, and reverting declarations does not guarantee repair of object changes left by a failed batch. Arrange explicit resource repair separately when needed.

## usecases migration acceptance

Move directories as a whole, preserving resource contents, filenames, sizes, SHA values, names, and titles. Change only `path` and add empty URL fields. Use the pre-migration index as the fake S3 baseline and prove that the resource candidate/upload, package extraction, and S3 deletion lists are all empty. After the new manifest is written, its read-back must match, and existing resource keys and bytes must remain unchanged.

The classification upgrade only adds `catalog: ""` and `catalog_name: ""` to existing cases, preserving `usecases/`, every resource path, and resource metadata. Historical S3 indexes may omit both fields. This upgrade also changes only the index and selects no resource operations.

## Video references

Optional `video` references are never staged, uploaded or extracted by the publisher. Additions, updates, type switches and removals enter case comparisons and checkpoints; existing resource candidate rules and video-free indexes remain valid. See [VIDEOS.md](VIDEOS.md) for upload and validation details.

Validate changed references before any affected-case or dependent-group writes. Failure retains the previous case entry and fails the job; independent cases may continue. S3 checks use `s3://{bucket name}/open-science/usecases/`, where `{bucket name}` is the Action's internal-video bucket, independent of the index target. Missing credentials, objects or metadata cannot be skipped. Removing a reference never deletes its object.

Changed internal-video declarations refresh the case CDN path even without resource uploads. Unchanged declarations trigger no remote checks or repair. Stable-key upload, metadata, index and cache updates are non-atomic; overwritten objects have no automatic rollback. Existing locks, conditional commits and recovery rules apply.

## Local validation

```sh
python3 -B -m unittest discover -s .github/tests -v
```

Actions console output contains counts, case/phase transitions, failures and progress approximately every 10 seconds. Full file events are appended to `events.jsonl`. A lock serializes journal/snapshot writes; full `status.json` snapshots are written at boundaries, failures and approximately every 5 seconds during file activity. On abrupt termination a snapshot may lag the journal. The job summary shows verified files/bytes, elapsed time, manifest acceptance/read-back and CDN outcomes. No per-file success JSON or repeated complete inventories are printed to the console.

The manually dispatched workflow defaults to `dry_run: true`, runs the actual publisher's tests with local HTTP/fake S3, and has no production AWS credentials. PR CI runs the same publication test suite. Explicitly choose `dry_run: false` only for an authorized publication on main.

Historical baseline readers remain unchanged. Public manifest fields, stable object keys and package bytes do not change; no data migration or reupload is needed. Existing case updates still overwrite stable keys, so a failed case may be partially replaced even while its previous index entry is retained. This change isolates other cases; it does not add rollback or versioned resource storage. Old run plans/staging are not resumable. Concurrent CDN waiting adds no historical-data compatibility layer, migration, persistent queue, or status enum values; it changes scheduling and adds paths to the existing submission log line. Existing resource formats and S3 keys remain unchanged.

Tests use temporary Git repositories, local HTTP, and fake S3 without accessing production AWS. Coverage includes HEAD without GET, source combinations and switches, incremental candidates, metadata deduplication, preparation integrity, extraction safety, plan tampering, cleanup scope, per-case failure recovery, and index writes for path migrations. Actual Actions permissions, AWS/CDN behavior, and compatibility with production consumers still require separate post-merge verification; passing local tests does not mean live publication has run.

The local timing harness `python3 -B .github/tests/benchmark_publication.py` includes both file-transfer latency and a separate 12-case scenario with 200 ms simulated CDN waits. It exercises the real coordinator with fake S3; its timings are regression evidence, not a forecast of production AWS performance.

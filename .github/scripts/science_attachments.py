"""Validate the independent Science attachment index and describe its published objects."""
from datetime import date
import mimetypes
import re
import unicodedata
from urllib.parse import quote

INDEX = 'attachment/attachment.json'
ATTACHMENT_FEATURE = 'attachment'
RESOURCE_FEATURE = 'attachment-resources-v1'
FOLDERS_FEATURE = 'attachment-folders-v1'
CAPACITY_FEATURE = 'attachment-capacity-v1'
CONNECTOR_ZIP_FEATURE = 'attachment-connector-zip-v1'
DIRECTORY_FEATURE = 'attachment-introduction-directory-v1'
MAX_ASSETS = 256
ASSET_LIMIT = 8 * 1024 ** 2
ASSET_TYPES = {
    'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'gif': 'image/gif',
    'webp': 'image/webp', 'avif': 'image/avif', 'svg': 'image/svg+xml', 'css': 'text/css',
    'js': 'text/javascript', 'json': 'application/json', 'txt': 'text/plain', 'woff2': 'font/woff2',
}
HTML_FEATURE = 'attachment-introduction-html-v1'
ATTACHMENT_SUBFEATURES = (RESOURCE_FEATURE, FOLDERS_FEATURE, CAPACITY_FEATURE, CONNECTOR_ZIP_FEATURE, HTML_FEATURE, DIRECTORY_FEATURE)
NOTE_FILENAME = 'introduction.md'
NOTE_NAMES = ('introduction.md', 'introduction.html')
MAX_RESOURCE_FILES = 50
MAX_ORDINARY_FILES = 1000
MAX_ATTACHMENT_FILES = MAX_ORDINARY_FILES + MAX_RESOURCE_FILES
LEGACY_ORDINARY_FILES = 50
MAX_FOLDER_LEVELS = 4
MAX_ATTACHMENT_FILE_BYTES = 10 * 1024 ** 3
MAX_SAFE_INTEGER = 2 ** 53 - 1
SHA256 = re.compile(r'[a-f0-9]{64}')
PORTABLE_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f-\x9f]')
DEVICE = re.compile(r'(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)', re.I)
CATEGORY = re.compile(r'cat_[a-zA-Z0-9-]+')
FILE = re.compile(r'att_[a-zA-Z0-9-]+')
TIMESTAMP = re.compile(
    r'\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?'
    r'(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', re.ASCII
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def attachment_key(value):
    return unicodedata.normalize('NFC', value).lower()


def text(value, limit=None):
    return isinstance(value, str) and bool(value) and (limit is None or len(value) <= limit)


def integer(value, minimum=0, maximum=MAX_SAFE_INTEGER):
    return (type(value) in (int, float) and minimum <= value <= maximum
            and (type(value) is int or value.is_integer()))


def timestamp(value):
    require(matches(TIMESTAMP, value), 'Invalid attachment timestamp')
    # Python has no year zero. Both years 0000 and 2000 are leap years in the native calendar.
    day = value[:10]
    try:
        date.fromisoformat('2000' + day[4:] if day.startswith('0000') else day)
    except ValueError as error:
        raise ValueError('Invalid attachment timestamp') from error


def unique(values, label):
    require(len(set(values)) == len(values), f'Duplicate {label}')


def resource_key(value):
    require(isinstance(value, dict) and set(value) == {'kind', 'id', 'name'}
            and value['kind'] in ('skill', 'connector', 'specialist')
            and text(value['id'], 512) and text(value['name'], 512), 'Invalid attachment resource')
    return value['kind'], value['id']


def has_connector_archive(files):
    return any(row.get('resource', {}).get('kind') == 'connector'
               and row['originalName'].lower().endswith('.zip') for row in files)


def validate_introduction(introduction):
    require(isinstance(introduction, dict) and set(introduction) == {'format', 'entry', 'files'},
            'Invalid introduction directory')
    fmt, entry, members = introduction['format'], introduction['entry'], introduction['files']
    require(fmt in ('md', 'html') and entry == 'introduction.' + fmt
            and isinstance(members, list) and 1 <= len(members) <= MAX_ASSETS + 1,
            'Invalid introduction directory entry')
    total = 0
    names = []
    for member in members:
        require(isinstance(member, dict) and set(member) == {'path', 'size', 'sha256', 'mimeType'}
                and matches(SHA256, member['sha256']) and text(member['path'], 512),
                'Invalid introduction member')
        name, size, mime = member['path'], member['size'], member['mimeType']
        names.append(attachment_key(name))
        if name == entry:
            require(mime == ('text/html' if fmt == 'html' else 'text/markdown')
                    and integer(size, 1, ASSET_LIMIT if fmt == 'html' else MAX_ATTACHMENT_FILE_BYTES),
                    'Invalid introduction entry type or size')
            continue
        parts = name.split('/')
        require(2 <= len(parts) <= 9 and unicodedata.is_normalized('NFC', name)
                and len(name.encode()) <= 512 and parts[0].lower() not in (*NOTE_NAMES, 'attachment')
                and not re.search(r'%(2f|5c|2e|00)', name, re.I)
                and all(part and not part.startswith('.') and not part.endswith((' ', '.'))
                        and not DEVICE.match(part) and not PORTABLE_FORBIDDEN.search(part)
                        and len(part.encode()) <= 255 for part in parts), 'Invalid introduction asset path')
        expected = ASSET_TYPES.get(parts[-1].rpartition('.')[2].lower()) if '.' in parts[-1] else None
        require(expected and mime == expected and (fmt == 'html' or mime.startswith('image/'))
                and integer(size, 1, ASSET_LIMIT), 'Invalid introduction asset type or size')
        total += size
    unique(names, 'introduction path')
    require(any(item['path'] == entry for item in members) and total <= 64 * 1024 ** 2,
            'Invalid introduction entry or total size')
    return fmt


def validate_index(index, features):
    require(isinstance(index, dict) and integer(index.get('schemaVersion'), 1, 2)
            and integer(index.get('revision'), 1) and text(index.get('projectId'))
            and text(index.get('sessionId')), 'Unsupported attachment index')
    directory = index['schemaVersion'] == 2
    require(directory == (DIRECTORY_FEATURE in features) and 'introductionAssets' not in index,
            'Invalid introduction directory feature')
    if directory:
        require(set(index) <= {'schemaVersion', 'projectId', 'sessionId', 'revision', 'categories',
                               'files', 'resourceReferences', 'introduction'}, 'Invalid introduction index')
        fmt = validate_introduction(index.get('introduction'))
    else:
        require('introduction' not in index, 'Unexpected introduction directory')
        fmt = index.get('introductionFormat', 'md')
    require(fmt in ('md', 'html'), 'Invalid attachment introduction format')
    selected = 'introduction.' + fmt
    categories, files, refs = index.get('categories'), index.get('files'), index.get('resourceReferences', [])
    require(isinstance(categories, list) and len(categories) <= 50 and isinstance(files, list)
            and len(files) <= MAX_ATTACHMENT_FILES and isinstance(refs, list)
            and len(refs) <= MAX_RESOURCE_FILES
            and (files or refs or directory), 'Invalid or empty attachment index')
    parent_ids, sibling_names = {}, []
    for category in categories:
        require(isinstance(category, dict) and matches(CATEGORY, category.get('id')),
                'Invalid attachment category ID')
        category_id = category['id']
        require(category_id not in parent_ids, 'Duplicate attachment category ID')
        name = category.get('name')
        require(text(name, 64) and name == name.strip().strip('\ufeff')
                and not re.search(r'[\x00-\x1f\x7f-\x9f]', name), 'Invalid attachment category name')
        timestamp(category.get('createdAt'))
        parent_id = category.get('parentId')
        require('parentId' not in category or matches(CATEGORY, parent_id), 'Invalid attachment folder parent')
        parent_ids[category_id] = parent_id
        sibling_names.append((parent_id, attachment_key(name)))
    unique(sibling_names, 'attachment category name among siblings')
    for parent_id in parent_ids.values():
        for _ in range(MAX_FOLDER_LEVELS - 1):
            if parent_id is None:
                break
            require(parent_id in parent_ids, 'Invalid attachment folder parent')
            parent_id = parent_ids[parent_id]
        require(parent_id is None, 'Invalid attachment folder depth or cycle')
    require(any(parent_ids.values()) == (FOLDERS_FEATURE in features), 'Invalid attachment folder feature')
    resources = [resource_key(ref) for ref in refs]
    file_ids, names = [], []
    for file in files:
        require(isinstance(file, dict) and matches(FILE, file.get('id'))
                and text(file.get('originalName')) and text(file.get('mimeType'))
                and integer(file.get('size'), maximum=MAX_ATTACHMENT_FILE_BYTES)
                and matches(SHA256, file.get('sha256')) and 'categoryId' in file,
                'Invalid attachment file')
        name = file.get('name')
        require(isinstance(name, str) and bool(name) and not PORTABLE_FORBIDDEN.search(name)
                and not DEVICE.match(name) and not name.endswith((' ', '.')) and not name.startswith('.')
                and unicodedata.is_normalized('NFC', name) and len(name.encode()) <= 255
                and attachment_key(name) != 'attachment.json'
                and (not directory or attachment_key(name) not in (*NOTE_NAMES, 'introduction'))
                and (attachment_key(name) not in (NOTE_FILENAME, selected) or name == attachment_key(name)),
                f'Invalid attachment name: {name!r}')
        category_id = file['categoryId']
        require(category_id is None or (matches(CATEGORY, category_id) and category_id in parent_ids
                                        and name not in (NOTE_FILENAME, selected)),
                'Invalid attachment category association')
        timestamp(file.get('addedAt'))
        if 'updatedAt' in file:
            timestamp(file['updatedAt'])
        if 'resource' in file:
            resources.append(resource_key(file['resource']))
            require(category_id is None and name not in (NOTE_FILENAME, selected), 'Resource cannot be categorized or used as the note')
        if 'resourceContentSha256' in file:
            require(matches(SHA256, file['resourceContentSha256']), 'Invalid attachment resource content checksum')
        if 'wholeSpecialistPackage' in file:
            require(file['wholeSpecialistPackage'] is True and file.get('resource', {}).get('kind') == 'specialist',
                    'Invalid whole Specialist package marker')
        file_ids.append(file['id'])
        names.append(attachment_key(name))
    unique(file_ids, 'attachment file ID')
    unique(names, 'portable attachment filename')
    unique(resources, 'attachment resource key')
    resource_files = len(resources) - len(refs)
    ordinary_files = len(files) - resource_files
    require(resource_files <= MAX_RESOURCE_FILES and ordinary_files <= MAX_ORDINARY_FILES,
            'Too many attachment files')
    require((ordinary_files > LEGACY_ORDINARY_FILES) == (CAPACITY_FEATURE in features),
            'Invalid attachment capacity feature')
    require(bool(resources) == (RESOURCE_FEATURE in features), 'Invalid attachment resource feature')
    require(has_connector_archive(files) == (CONNECTOR_ZIP_FEATURE in features),
            'Invalid attachment Connector archive feature')
    html = fmt == 'html' and (directory or any(row['name'] == selected for row in files))
    require(html == (HTML_FEATURE in features), 'Invalid HTML introduction feature')
    return files


def introduction_projection(index, manifest):
    """Describe only published differences. The original archive is always fully verified."""
    if index['schemaVersion'] == 2:
        return {}
    selected = 'introduction.' + index.get('introductionFormat', 'md')
    hidden = [row for row in index['files']
              if attachment_key(row['name']) in NOTE_NAMES and row['name'] != selected]
    if not hidden:
        return {}
    hidden_ids = {row['id'] for row in hidden}
    files = [row for row in index['files'] if row['id'] not in hidden_ids]
    changes = {'attachment/' + row['name']: None for row in hidden}
    features = list(manifest['requiredFeatures'])
    if files or index.get('resourceReferences'):
        changes[INDEX] = {**index, 'files': files}
        if sum('resource' not in row for row in files) <= LEGACY_ORDINARY_FILES:
            features = [feature for feature in features if feature != CAPACITY_FEATURE]
        if not has_connector_archive(files):
            features = [feature for feature in features if feature != CONNECTOR_ZIP_FEATURE]
        if not index.get('resourceReferences') and not any('resource' in row for row in files):
            features = [feature for feature in features if feature != RESOURCE_FEATURE]
    else:
        changes[INDEX] = None
        features = [feature for feature in features
                    if feature not in (ATTACHMENT_FEATURE, *ATTACHMENT_SUBFEATURES)]
    if features != manifest['requiredFeatures']:
        changes['manifest.json'] = {**manifest, 'requiredFeatures': features}
    return changes


def is_attachment_key(key):
    return key.partition('/')[2].startswith('attachment/')


def upload_headers(key):
    name = key.rsplit('/', 1)[-1]
    if key.partition('/')[2] == INDEX:
        return {'ContentType': 'application/json'}
    if key.partition('/')[2].startswith('attachment/introduction/'):
        return {'ContentType': 'application/octet-stream',
                'ContentDisposition': "attachment; filename*=UTF-8''" + quote(name, safe='')}
    content_type = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    if name.lower().endswith(('.md', '.markdown')):
        content_type = 'text/markdown'
    # Cross-origin anchors rely on the response to download rather than navigate.
    return {'ContentType': content_type,
            'ContentDisposition': "attachment; filename*=UTF-8''" + quote(name, safe='')}

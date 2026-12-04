"""Validate the independent Science attachment index and describe its published objects."""
from datetime import datetime
import mimetypes
import re
import unicodedata
from urllib.parse import quote

INDEX = 'attachment/attachment.json'
RESOURCE_FEATURE = 'attachment-resources-v1'
GIB = 1024 ** 3
SHA256 = re.compile(r'[a-f0-9]{64}')
PORTABLE_FORBIDDEN = re.compile(r'[<>:"/\\|?*\x00-\x1f\x7f-\x9f]')
DEVICE = re.compile(r'(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)', re.I)
CATEGORY = re.compile(r'cat_[a-zA-Z0-9-]+')
FILE = re.compile(r'att_[a-zA-Z0-9-]+')
TIMESTAMP = re.compile(r'\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def matches(pattern, value):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def attachment_key(value):
    return unicodedata.normalize('NFC', value).lower()


def text(value, limit=None):
    return isinstance(value, str) and bool(value) and (limit is None or len(value.encode('utf-16-le')) <= 2 * limit)


def timestamp(value):
    require(matches(TIMESTAMP, value), 'Invalid attachment timestamp')
    # Accept the timezone offset forms used by the desktop schema.
    datetime.fromisoformat(value)


def unique(values, label):
    require(len(set(values)) == len(values), f'Duplicate {label}')


def resource_key(value):
    require(isinstance(value, dict) and set(value) == {'kind', 'id', 'name'}
            and value['kind'] in ('skill', 'connector', 'specialist')
            and text(value['id'], 512) and text(value['name'], 512), 'Invalid attachment resource')
    return value['kind'], value['id']


def validate_index(index, features):
    require(isinstance(index, dict) and type(index.get('schemaVersion')) is int
            and index['schemaVersion'] == 1 and type(index.get('revision')) is int
            and 0 < index['revision'] < 2 ** 53 and text(index.get('projectId'))
            and text(index.get('sessionId')), 'Unsupported attachment index')
    categories, files, refs = index.get('categories'), index.get('files'), index.get('resourceReferences', [])
    require(isinstance(categories, list) and len(categories) <= 50 and isinstance(files, list)
            and len(files) <= 100 and isinstance(refs, list) and len(refs) <= 50
            and (files or refs), 'Invalid or empty attachment index')
    category_ids, category_names = [], []
    for category in categories:
        require(isinstance(category, dict) and matches(CATEGORY, category.get('id')),
                'Invalid attachment category ID')
        name = category.get('name')
        require(isinstance(name, str) and 0 < len(name) <= 64 and name == name.strip()
                and not re.search(r'[\x00-\x1f\x7f-\x9f]', name), 'Invalid attachment category name')
        timestamp(category.get('createdAt'))
        category_ids.append(category['id'])
        category_names.append(attachment_key(name))
    unique(category_ids, 'attachment category ID')
    unique(category_names, 'attachment category name')
    resources = [resource_key(ref) for ref in refs]
    file_ids, names = [], []
    for file in files:
        require(isinstance(file, dict) and matches(FILE, file.get('id'))
                and text(file.get('originalName')) and text(file.get('mimeType'))
                and type(file.get('size')) is int and 0 <= file['size'] <= 10 * GIB
                and matches(SHA256, file.get('sha256')) and 'categoryId' in file,
                'Invalid attachment file')
        name = file.get('name')
        require(isinstance(name, str) and bool(name) and not PORTABLE_FORBIDDEN.search(name)
                and not DEVICE.match(name) and not name.endswith((' ', '.')) and not name.startswith('.')
                and len(unicodedata.normalize('NFC', name).encode()) <= 255
                and attachment_key(name) != 'attachment.json'
                and (attachment_key(name) != 'attachment.md' or name == 'attachment.md'),
                f'Invalid attachment name: {name!r}')
        category_id = file['categoryId']
        require(category_id is None or (category_id in category_ids and name != 'attachment.md'),
                'Invalid attachment category association')
        timestamp(file.get('addedAt'))
        if 'updatedAt' in file:
            timestamp(file['updatedAt'])
        if 'resource' in file:
            resources.append(resource_key(file['resource']))
            require(category_id is None and name != 'attachment.md', 'Resource cannot be categorized')
        if 'wholeSpecialistPackage' in file:
            require(file['wholeSpecialistPackage'] is True and file.get('resource', {}).get('kind') == 'specialist',
                    'Invalid whole Specialist package marker')
        file_ids.append(file['id'])
        names.append(attachment_key(name))
    unique(file_ids, 'attachment file ID')
    unique(names, 'portable attachment filename')
    unique(resources, 'attachment resource key')
    resource_files = len(resources) - len(refs)
    require(resource_files <= 50 and len(files) - resource_files <= 50, 'Too many attachment files')
    require(bool(resources) == (RESOURCE_FEATURE in features), 'Invalid attachment resource feature')
    return files


def is_attachment_key(key):
    return key.partition('/')[2].startswith('attachment/')


def upload_headers(key):
    name = key.rsplit('/', 1)[-1]
    if key.endswith('/' + INDEX):
        return {'ContentType': 'application/json'}
    content_type = mimetypes.guess_type(name)[0] or 'application/octet-stream'
    if name.lower().endswith(('.md', '.markdown')):
        content_type = 'text/markdown'
    # Cross-origin anchors rely on the response to download rather than navigate.
    return {'ContentType': content_type,
            'ContentDisposition': "attachment; filename*=UTF-8''" + quote(name, safe='')}

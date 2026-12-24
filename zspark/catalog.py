"""Catalog & embedded project detection for Lilith, Luna, and generic ZIM archives."""
import hashlib
import json
import re
from urllib.parse import urlsplit

MAX_CATALOG = 8 * 1024 * 1024
PROJECT_KEY = 'ZIMSProject'
SOURCES_KEY = 'ZIMSSources'
_ASSIGN = re.compile(r'window\.(LUNA_MANIFEST|MANIFEST)\s*=\s*')
_PROJECT_FIELDS = {
    'schema', 'generator', 'engine', 'engine_version', 'layout_version',
    'project_id', 'revision', 'revision_id',
    'parent_revision', 'template', 'catalog_sha256', 'settings', 'items',
}


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key')
        obj[key] = value
    return obj


def _hex(value, length):
    return isinstance(value, str) and len(value) == length and bool(re.fullmatch('[0-9a-f]+', value))


def _catalog_digest(manifest):
    canonical = json.dumps(
        manifest, ensure_ascii=False, separators=(',', ':'), sort_keys=True, allow_nan=False
    ).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def _candidate(archive, path, lookup, issue):
    entry = lookup(archive, path)
    if entry is None:
        return None
    try:
        if entry.is_redirect:
            raise ValueError('redirected catalog')
        item = entry.get_item()
        if item.size > MAX_CATALOG:
            raise ValueError('catalog exceeds 8 MiB')
        text = bytes(item.content).decode('utf-8-sig').strip()
        engine = 'lilith'
        if path == 'data.js':
            match = _ASSIGN.match(text)
            if not match:
                if 'window.MANIFEST' in text or 'window.LUNA_MANIFEST' in text:
                    raise ValueError('unsupported assignment')
                return None
            if match[1] == 'LUNA_MANIFEST':
                engine = 'luna'
            text = text[match.end():].removesuffix(';')
        obj = json.loads(text, object_pairs_hook=_unique)
        if not isinstance(obj, dict):
            raise ValueError('expected a JSON object')
        if path == 'manifest.json' and 'videos' not in obj:
            return None
        json.dumps(obj, ensure_ascii=False, allow_nan=False).encode('utf-8')
        return engine, obj
    except (ValueError, RecursionError, RuntimeError) as exc:
        issue(f'{path}: invalid catalog ({exc})')
        return None


def _layout(engine, obj):
    if (engine == 'lilith' and isinstance(obj.get('videos'), list)
            and ('chipOrder' in obj or 'template' in obj)):
        return 'lilith', 'videos'
    if engine == 'luna':
        if 'pages' in obj and 'lessons' in obj:
            return None
        if isinstance(obj.get('lessons'), list) and 'slug' in obj:
            return 'luna-course', 'lessons'
        pages = obj.get('pages')
        if isinstance(pages, list) and pages and all(isinstance(p, dict) for p in pages):
            if 'ui_theme' in obj and all('format' in p for p in pages):
                return 'luna-documents', 'pages'
            if all('orig_url' in p for p in pages):
                return 'luna-mirror', 'pages'
            if 'categories' in obj and all('slug' in p and 'backlinks_count' in p for p in pages):
                return 'luna-wiki', 'pages'
    return None


def _web_source(value):
    try:
        url = urlsplit(value) if isinstance(value, str) else None
        return bool(url and url.scheme in ('http', 'https') and url.hostname)
    except ValueError:
        return False


def _strings(values):
    return isinstance(values, list) and all(isinstance(v, str) for v in values)


def read_catalog(archive, report, issue, lookup, portable_parts):
    """Detect Lilith/Luna player catalogs safely without executing bundled JS."""
    report.update(layout='generic', catalog_sources=[], records=0, source_urls=0)
    candidates = {}
    for path in ('manifest.json', 'data.js'):
        candidate = _candidate(archive, path, lookup, issue)
        if candidate:
            candidates[path] = candidate
    report['catalog_sources'] = list(candidates)
    if not candidates:
        return None
    engine, obj = next(iter(candidates.values()))
    if len(candidates) == 2:
        other_engine, other = candidates['data.js']
        if engine != other_engine or json.dumps(obj, sort_keys=True) != json.dumps(other, sort_keys=True):
            issue('Conflicting manifest.json and data.js. No catalog selected.')
            report['layout'] = 'ambiguous'
            return None
    detected = _layout(engine, obj)
    if not detected or not isinstance(obj.get('title'), str):
        issue('Unrecognized catalog schema')
        return None

    layout, collection = detected
    records = obj[collection]
    report.update(layout=layout, records=len(records))
    if not records:
        issue('Empty catalog')
    if layout == 'lilith':
        if report['main'] != 'index.html':
            issue('Unexpected Lilith main target')
        if len(candidates) == 1:
            issue('Only one Lilith catalog copy is usable')
        if type(obj.get('count')) is not int or obj['count'] != len(records):
            issue('Video count mismatch')
        if not _strings(obj.get('chipOrder')) or not isinstance(obj.get('template'), str):
            issue('Invalid chipOrder or template')

    def reference(path, label, size=None):
        if not isinstance(path, str) or not path:
            issue(f'{label}: expected a path')
            return
        try:
            portable_parts(path)
        except ValueError as exc:
            issue(f'{label}: {exc}')
            return
        entry = lookup(archive, path)
        if entry is None:
            issue(f'{label}: missing {path}')
        elif entry.is_redirect:
            issue(f'{label}: redirected asset {path}')
        elif size is not None and entry.get_item().size != size:
            issue(f'{label}: size mismatch for {path}')

    for root in ('index.html', 'style.css', 'app.js', 'data.js'):
        reference(root, 'player')

    seen_paths, seen_ids = set(), set()
    for i, row in enumerate(records):
        label = f'{collection}[{i}]'
        if not isinstance(row, dict):
            issue(f'{label}: expected an object')
            continue
        key = 'src' if layout == 'lilith' else 'href'
        path = row.get(key)
        if isinstance(path, str):
            if path in seen_paths:
                issue(f'{label}: duplicate {key} {path}')
            seen_paths.add(path)
        if layout == 'luna-mirror':
            reference(path, label)
            if _web_source(row.get('orig_url')):
                report['source_urls'] += 1
            continue
        ident = row.get('id' if layout == 'lilith' else 'slug')
        if not isinstance(ident, str) or not ident or '/' in ident or '\\' in ident:
            issue(f'{label}: invalid ID or slug')
        elif ident in seen_ids:
            issue(f'{label}: duplicate ID or slug {ident}')
        else:
            seen_ids.add(ident)
        if layout != 'lilith':
            reference(path, label)
            for field in ('cover', 'download_href'):
                if row.get(field):
                    reference(row[field], f'{label}.{field}')
            continue
        size = row.get('size') if type(row.get('size')) is int and row.get('size') >= 0 else None
        reference(path, label, size)
        if ident:
            reference(f'v/{ident}.html', label)
        if row.get('thumb'):
            reference(row['thumb'], f'{label}.thumb')
        if row.get('commentFile'):
            reference(row['commentFile'], f'{label}.commentFile')
    return obj


def read_zims_project(archive, manifest=None):
    """Read and validate an embedded ZIMSProject v1 metadata record if present."""
    if PROJECT_KEY not in archive.metadata_keys:
        return None
    item = archive.get_metadata_item(PROJECT_KEY)
    if item.size > MAX_CATALOG or item.mimetype.partition(';')[0] != 'application/json':
        raise ValueError('Invalid ZIMSProject size or MIME type')
    obj = json.loads(bytes(item.content).decode('utf-8'), object_pairs_hook=_unique)
    if not isinstance(obj, dict) or set(obj) != _PROJECT_FIELDS:
        raise ValueError('Invalid ZIMSProject fields')
    if obj.get('schema') != 1 or obj.get('engine') != 'lilith':
        raise ValueError('Unsupported ZIMSProject schema or engine')
    if not _hex(obj.get('project_id'), 32) or not _hex(obj.get('revision_id'), 32):
        raise ValueError('Invalid ZIMSProject identity')
    if manifest is not None and obj.get('catalog_sha256') != _catalog_digest(manifest):
        raise ValueError('ZIMSProject catalog digest disagrees with player manifest')
    return obj

"""Universal ZIM reader: verify, inspect, inventory, static link audit & safe extract."""
import gc
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import unicodedata
from urllib.parse import quote, unquote, urljoin, urlsplit

from . import catalog as C

HASH_BUF = 1024 * 1024
MAX_DOC_SCAN = 2 * 1024 * 1024
_CSS_REF = re.compile(r"""(?:url\(\s*['"]?|@import\s+['"])([^'"()\s]+)""", re.I)
_DEVICE = re.compile(r'^(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)$', re.I)


def open_archive(path):
    from libzim.reader import Archive
    p = Path(path).expanduser().resolve(strict=True)
    if not p.is_file():
        raise ValueError(f'Expected a .zim file: {p}')
    return Archive(str(p))


def sha256_file(path, stop_event=None):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        while True:
            if stop_event and stop_event.is_set():
                raise RuntimeError('Cancelled')
            chunk = fh.read(HASH_BUF)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def entries(archive, prefix=''):
    if prefix and hasattr(archive, 'find_by_path'):
        yield from archive.find_by_path(prefix)
        return
    if hasattr(archive, 'iter_by_path'):
        source = archive.iter_by_path()
    else:
        source = (archive.get_entry_by_id(i) for i in range(archive.entry_count))
    for entry in source:
        if not prefix or entry.path.startswith(prefix):
            yield entry


def lookup(archive, path):
    try:
        entry = archive.get_entry_by_path(path)
    except KeyError:
        return None
    return entry if entry.path == path else None


def inventory(archive, prefix='', limit=None):
    """Yield entry dicts without dereferencing media payloads."""
    count = 0
    for entry in entries(archive, prefix):
        row = dict(path=entry.path, title=entry.title, redirect=None, mime=None, size=None)
        if entry.is_redirect:
            row['redirect'] = entry.get_redirect_entry().path
        else:
            item = entry.get_item()
            row.update(mime=item.mimetype, size=item.size)
        yield row
        count += 1
        if limit is not None and count >= limit:
            break


def verify_archive(zim_path, compute_sha256=True, stop_event=None):
    """Verify any ZIM file using libzim native checksum + metadata + optional SHA-256."""
    p = Path(zim_path).expanduser().resolve()
    if not p.is_file():
        return {'ok': False, 'path': str(p), 'error': 'File not found'}
    st = p.stat()
    info = {
        'ok': False,
        'filename': p.name,
        'path': str(p),
        'size': st.st_size,
        'mtime': int(st.st_mtime),
        'title': p.stem,
        'language': '',
        'date': '',
        'creator': '',
        'publisher': '',
        'entry_count': 0,
        'article_count': 0,
        'media_count': 0,
        'has_fulltext_index': False,
        'has_title_index': False,
        'has_checksum': False,
        'checksum_valid': False,
        'zim_checksum': '',
        'sha256': '',
        'error': '',
    }
    arch = None
    try:
        arch = open_archive(p)
        for k, dst in (('Title', 'title'), ('Language', 'language'), ('Date', 'date'),
                       ('Creator', 'creator'), ('Publisher', 'publisher')):
            try:
                raw = arch.get_metadata(k)
                if raw:
                    val = raw.decode('utf-8', errors='replace') if isinstance(raw, (bytes, bytearray)) else str(raw)
                    if val.strip():
                        info[dst] = val.strip()
            except Exception:
                pass
        info['entry_count'] = int(getattr(arch, 'entry_count', 0))
        info['article_count'] = int(getattr(arch, 'article_count', 0))
        info['media_count'] = int(getattr(arch, 'media_count', 0))
        info['has_fulltext_index'] = bool(getattr(arch, 'has_fulltext_index', False))
        info['has_title_index'] = bool(getattr(arch, 'has_title_index', False))
        info['has_checksum'] = bool(getattr(arch, 'has_checksum', False))
        try:
            info['zim_checksum'] = str(getattr(arch, 'checksum', '') or '')
        except Exception:
            pass
        if hasattr(arch, 'check'):
            info['checksum_valid'] = bool(arch.check())
        else:
            info['error'] = 'libzim build does not support checksum verification'
        info['ok'] = info['has_checksum'] and info['checksum_valid']
        if not info['ok'] and not info['error']:
            info['error'] = 'Internal ZIM checksum missing or invalid'
    except Exception as exc:
        info['error'] = str(exc)
        info['ok'] = False
    finally:
        arch = None
        gc.collect()

    if info['ok'] and compute_sha256:
        try:
            info['sha256'] = sha256_file(p, stop_event=stop_event)
        except Exception as exc:
            info['error'] = str(exc)
            info['ok'] = False
    return info


class _LinkCollector(HTMLParser):
    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base = base
        self.links = []

    def handle_starttag(self, tag, attrs):
        amap = dict(attrs)
        if tag == 'base' and amap.get('href'):
            self.base = urljoin(self.base, amap['href'])
            return
        for attr in ('href', 'src', 'poster', 'data'):
            val = amap.get(attr)
            if val:
                self.links.append((self.base, val))
        if tag in ('img', 'source') and amap.get('srcset'):
            ss = amap['srcset']
            if 'data:' not in ss.lower():
                for part in ss.split(','):
                    tok = part.strip().split()
                    if tok:
                        self.links.append((self.base, tok[0]))


def check_assets(archive, issue):
    """Static offline HTML/CSS link checker using Python stdlib only."""
    scanned = 0
    for entry in entries(archive):
        if entry.is_redirect:
            continue
        item = entry.get_item()
        mime = item.mimetype.partition(';')[0].lower()
        if mime not in ('text/html', 'application/xhtml+xml', 'text/css'):
            continue
        if item.size > MAX_DOC_SCAN:
            issue(f'{entry.path}: skipped document over 2 MiB')
            continue
        base = 'https://archive.invalid/' + quote(entry.path)
        try:
            text = bytes(item.content).decode('utf-8', errors='replace')
            if mime == 'text/css':
                refs = [(base, m.group(1)) for m in _CSS_REF.finditer(text)]
            else:
                parser = _LinkCollector(base)
                parser.feed(text)
                refs = parser.links
            for origin, link in refs:
                link = (link or '').strip()
                if not link or link.startswith(('#', '//', 'data:', 'mailto:', 'javascript:')):
                    continue
                try:
                    if urlsplit(link).scheme:
                        continue
                    url = urlsplit(urljoin(origin, link))
                except ValueError:
                    issue(f'{entry.path}: malformed link {link[:80]}')
                    continue
                if url.netloc != 'archive.invalid':
                    continue
                path = unquote(url.path.lstrip('/'))
                if path.endswith('/') or not path:
                    path += 'index.html'
                if lookup(archive, path) is None:
                    issue(f'{entry.path}: missing {path}')
            scanned += 1
        except (ValueError, RuntimeError) as exc:
            issue(f'{entry.path}: incomplete link scan ({exc})')
    return scanned


def inspect_archive(zim_path, check_links=False, include_project=False):
    """Inspect any ZIM file and return (report_dict, optional_catalog_manifest)."""
    arch = open_archive(zim_path)
    try:
        report = dict(
            path=str(Path(zim_path).expanduser().resolve()),
            size=int(getattr(arch, 'filesize', Path(zim_path).stat().st_size)),
            entries=arch.entry_count,
            articles=arch.article_count,
            media=getattr(arch, 'media_count', 0),
            metadata={},
            metadata_keys=sorted(arch.metadata_keys),
            title_index=arch.has_title_index,
            fulltext_index=arch.has_fulltext_index,
            has_checksum=arch.has_checksum,
            main=None,
            illustrations=[],
            issues=[],
            issue_count=0,
            links_checked=False,
        )

        def issue(message):
            report['issue_count'] += 1
            if len(report['issues']) < 50:
                report['issues'].append(str(message)[:500])

        if arch.has_main_entry:
            try:
                report['main'] = arch.main_entry.get_item().path
            except (KeyError, RuntimeError):
                issue('Main entry cannot be resolved')
        else:
            issue('No main entry')

        for key in ('Name', 'Title', 'Language', 'Creator', 'Publisher', 'Description', 'Date', 'Tags'):
            if key in report['metadata_keys']:
                item = arch.get_metadata_item(key)
                if item.size <= 65536:
                    report['metadata'][key] = bytes(item.content).decode('utf-8', 'replace')
                else:
                    issue(f'Skipped oversized metadata field {key}')
        for img in arch.get_illustrations_info():
            report['illustrations'].append(dict(width=img.width, height=img.height, scale=img.scale))

        manifest = C.read_catalog(arch, report, issue, lookup, portable_parts)
        if C.PROJECT_KEY in report['metadata_keys']:
            try:
                project = C.read_zims_project(arch, manifest if report['layout'] == 'lilith' else None)
                report['project_status'] = 'embedded'
                report['project'] = (
                    project if include_project
                    else {k: v for k, v in project.items() if k != 'items'}
                )
            except (ValueError, KeyError, RuntimeError, RecursionError) as exc:
                report['project_status'] = 'invalid'
                issue(f'Invalid ZIMSProject: {exc}')
        elif report['layout'] == 'lilith':
            report['project_status'] = 'legacy'

        if check_links:
            report['links_checked'] = True
            report['documents_scanned'] = check_assets(arch, issue)

        report['universal_repack'] = True
        return report, manifest
    finally:
        arch = None
        gc.collect()


def list_entries(zim_path, prefix='', limit=500):
    """Return a bounded list of entry inventory rows and release the archive handle."""
    arch = open_archive(zim_path)
    try:
        return list(inventory(arch, prefix=prefix, limit=limit))
    finally:
        arch = None
        gc.collect()


def portable_parts(path):
    """Validate an archive path against Zip-Slip and Windows reserved filenames."""
    if len(path) > 4096 or path.count('/') >= 128:
        raise ValueError('Archive path is too long or too deeply nested')
    parts = path.split('/')
    for part in parts:
        if (not part or part in ('.', '..') or part.endswith((' ', '.'))
                or not part.isprintable()
                or any(c in part for c in '\\:*?"<>|')
                or _DEVICE.fullmatch(part.split('.')[0].rstrip())):
            raise ValueError(f'Unsafe or non-portable archive path {path!r}')
    return parts


def selection(archive, picks):
    """Resolve picks (exact paths, folder prefixes ending in '/', or '*' for all)."""
    files = {}
    names = {}
    pick_all = any(p in ('*', 'all', '') for p in picks)
    iter_picks = ['*'] if pick_all else list(dict.fromkeys(picks))
    for pick in iter_picks:
        if pick == '*':
            matches = (e for e in entries(archive) if not e.is_redirect)
        elif pick.endswith('/'):
            portable_parts(pick[:-1])
            matches = (e for e in entries(archive, pick) if not e.is_redirect)
        else:
            portable_parts(pick)
            matches = [lookup(archive, pick)]
        found = False
        for entry in matches:
            if entry is None:
                break
            found = True
            path = entry.path
            if path in files:
                continue
            if entry.is_redirect:
                raise ValueError(f'{path!r} redirects to {entry.get_redirect_entry().path!r}. Select the target.')
            parts = portable_parts(path)
            for i in range(1, len(parts) + 1):
                name = '/'.join(parts[:i])
                key = unicodedata.normalize('NFC', name).casefold()
                kind = (name, i == len(parts))
                if names.setdefault(key, kind) != kind:
                    raise ValueError(f'Conflicting archive paths at {name!r}')
            files[path] = entry.get_item().size
        if not found:
            raise ValueError(f'No exact match for {pick!r}')
    if not files:
        raise ValueError('No files selected for extraction')
    return files


def extract_archive(zim_path, picks, output_dir, *, stop_event=None, progress_cb=None):
    """Safely extract selected files (or '*' for all) from any ZIM into a new folder."""
    output = Path(output_dir).expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(f'Destination already exists: {output}')
    output.parent.mkdir(parents=True, exist_ok=True)
    arch = open_archive(zim_path)
    try:
        files = selection(arch, picks or ['*'])
        total = sum(files.values())
        if total > shutil.disk_usage(output.parent).free:
            raise OSError(f'Not enough free space for {total:,} bytes')
        output.mkdir(mode=0o700)
        try:
            base = output.resolve(strict=True)
            done = 0
            for idx, (path, size) in enumerate(files.items(), 1):
                if stop_event and stop_event.is_set():
                    raise RuntimeError('Cancelled')
                dest = output.joinpath(*path.split('/'))
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.parent.resolve(strict=True).is_relative_to(base):
                    raise ValueError('Output directory changed during extraction')
                item = arch.get_entry_by_path(path).get_item()
                with dest.open('xb') as stream, item.content as data:
                    if data.nbytes != size:
                        raise OSError(f'Incomplete data for {path!r}')
                    for offset in range(0, size, HASH_BUF):
                        if stop_event and stop_event.is_set():
                            raise RuntimeError('Cancelled')
                        chunk = data[offset:offset + HASH_BUF]
                        if stream.write(chunk) != chunk.nbytes:
                            raise OSError(f'Incomplete write for {path!r}')
                done += size
                if progress_cb:
                    progress_cb(idx, len(files), done, total, path)
        except BaseException:
            shutil.rmtree(output, ignore_errors=True)
            raise
        return dict(files=len(files), bytes=total, output=str(output))
    finally:
        arch = None
        gc.collect()

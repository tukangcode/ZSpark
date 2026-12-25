"""Universal ZIM pack, repack/patch (works on ALL ZIMs), and FAT32 splitter."""
import datetime
import gc
import hashlib
import html as html_mod
import io
import mimetypes
import os
from pathlib import Path
import re
import tempfile

from . import libzim_compat, reader as R

_TITLE_RE = re.compile(r'<title[^>]*>(.*?)</title>', re.I | re.S)
HASH_BUF = 1024 * 1024

MIMES = {
    '.html': 'text/html; charset=utf-8',
    '.htm':  'text/html; charset=utf-8',
    '.xhtml': 'application/xhtml+xml; charset=utf-8',
    '.css':  'text/css; charset=utf-8',
    '.js':   'application/javascript; charset=utf-8',
    '.mjs':  'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.xml':  'application/xml',
    '.txt':  'text/plain; charset=utf-8',
    '.md':   'text/markdown; charset=utf-8',
    '.vtt':  'text/vtt; charset=utf-8',
    '.jpg':  'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.png':  'image/png',
    '.gif':  'image/gif',
    '.webp': 'image/webp',
    '.svg':  'image/svg+xml',
    '.ico':  'image/x-icon',
    '.bmp':  'image/bmp',
    '.woff': 'font/woff',
    '.woff2': 'font/woff2',
    '.ttf':  'font/ttf',
    '.otf':  'font/otf',
    '.pdf':  'application/pdf',
    '.epub': 'application/epub+zip',
    '.cbz':  'application/vnd.comicbook+zip',
    '.zip':  'application/zip',
    '.mp4':  'video/mp4',
    '.m4a':  'audio/mp4',
    '.webm': 'video/webm',
    '.mp3':  'audio/mpeg',
    '.ogg':  'audio/ogg',
    '.opus': 'audio/opus',
    '.wav':  'audio/wav',
}

_PRESERVE_META_SKIP = {'Counter'}


def guess_mime(path_str):
    ext = os.path.splitext(path_str)[1].lower()
    if ext in MIMES:
        return MIMES[ext]
    mt, _ = mimetypes.guess_type(path_str)
    return mt or 'application/octet-stream'


def _html_title_from_bytes(raw, fallback):
    try:
        head = raw[:16384].decode('utf-8', errors='replace')
        m = _TITLE_RE.search(head)
        if m:
            t = re.sub(r'\s+', ' ', html_mod.unescape(m.group(1))).strip()
            if t:
                return t[:180]
    except Exception:
        pass
    return fallback


def _html_title_from_file(full_path, fallback):
    try:
        with open(full_path, 'rb') as fh:
            return _html_title_from_bytes(fh.read(16384), fallback)
    except OSError:
        return fallback


def _make_illustration(icon_path=None):
    """Return 48x48 PNG bytes from icon_path or a default ZSpark badge."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    if icon_path and os.path.isfile(icon_path):
        im = Image.open(icon_path).convert('RGBA')
        w, h = im.size
        side = min(w, h)
        im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
        im = im.resize((48, 48), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format='PNG')
        return buf.getvalue()
    im = Image.new('RGBA', (48, 48), (18, 16, 30, 255))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([2, 2, 45, 45], radius=12, fill=(30, 25, 48, 255), outline=(232, 77, 138, 255), width=2)
    dr.polygon([(27, 8), (14, 26), (23, 26), (20, 40), (34, 22), (25, 22)], fill=(255, 200, 87, 255))
    buf = io.BytesIO()
    im.save(buf, format='PNG')
    return buf.getvalue()


def _add_illustration(creator, png_bytes):
    if not png_bytes:
        return
    try:
        creator.add_illustration(48, png_bytes)
    except TypeError:
        creator.add_illustration(png_bytes, 48)


def _publish_staged(staged_path, target_path, force=False):
    target = Path(target_path).expanduser().absolute()
    if target.exists() and not force:
        raise FileExistsError(f'Output already exists: {target}. Pass --force or pick a new filename.')
    if force:
        os.replace(staged_path, target)
    elif os.name == 'nt':
        os.rename(staged_path, target)
    else:
        try:
            os.link(staged_path, target)
            os.unlink(staged_path)
        except OSError:
            with target.open('xb'):
                pass
            os.replace(staged_path, target)
    return target


def pack_folder(source_dir, output_zim, *, title='', name='', language='eng',
                description='', creator_name='', publisher='ZSpark', tags='',
                main_path='', icon_path=None, enable_ftindex=True,
                low_memory=False, force=False, progress_cb=None, stop_event=None):
    """Pack any directory of static web/document/media files into a verified ZIM archive."""
    from libzim.writer import Creator, FileProvider, Hint
    libzim_compat.ensure_large_zim_support()

    src_root = Path(source_dir).expanduser().resolve(strict=True)
    if not src_root.is_dir():
        raise ValueError(f'Expected a source folder: {src_root}')
    target = Path(output_zim).expanduser().absolute()
    if target.suffix.lower() != '.zim' or target.is_dir() or target.is_symlink():
        raise ValueError('Output must be a .zim file path')
    if target.exists() and not force:
        raise FileExistsError(f'Output already exists: {target}')
    target.parent.mkdir(parents=True, exist_ok=True)

    files = []
    for root, dirs, fnames in os.walk(src_root):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
        for fn in sorted(fnames):
            if fn.startswith('.') or fn.endswith('.tmp'):
                continue
            full = os.path.join(root, fn)
            if os.path.realpath(full) == os.path.realpath(target):
                continue
            rel = os.path.relpath(full, src_root).replace('\\', '/')
            R.portable_parts(rel)
            files.append((rel, full))
    if not files:
        raise ValueError('Source folder contains no files to pack')

    rels = {rel for rel, _ in files}
    resolved_main = (main_path or '').lstrip('/')
    if not resolved_main:
        if 'index.html' in rels:
            resolved_main = 'index.html'
        else:
            htmls = sorted(r for r in rels if r.lower().endswith(('.html', '.htm')))
            resolved_main = htmls[0] if htmls else files[0][0]
    elif resolved_main not in rels:
        raise ValueError(f'Main entry {resolved_main!r} not found in source folder')

    slug = re.sub(r'[^a-z0-9_.-]+', '_', (name or target.stem).lower()).strip('_') or 'archive'
    lang3 = (language or 'eng').strip()[:3] or 'eng'
    illu = _make_illustration(icon_path)

    class _FileItem:
        def __init__(self, full, mime, rel, item_title, is_front):
            self._p, self._m, self._path, self._t, self._front = full, mime, rel, item_title, is_front
        def get_path(self): return self._path
        def get_mimetype(self): return self._m
        def get_title(self): return self._t
        def get_hints(self): return {Hint.FRONT_ARTICLE: self._front}
        def get_contentprovider(self): return FileProvider(self._p)
        def get_filename(self): return self._p

    with tempfile.TemporaryDirectory(dir=target.parent, prefix='.zspark-') as staging:
        pending = os.path.join(staging, 'output.zim')
        creator = Creator(pending)
        if low_memory:
            creator.config_nbworkers(1)
        creator.config_verbose(False)
        creator.config_clustersize(1024 * 1024)
        creator.config_indexing(bool(enable_ftindex), lang3)

        with creator:
            _add_illustration(creator, illu)
            creator.add_metadata('Title', (title or target.stem).strip())
            creator.add_metadata('Name', slug)
            creator.add_metadata('Language', lang3)
            creator.add_metadata('Date', datetime.date.today().isoformat())
            creator.add_metadata('Publisher', (publisher or 'ZSpark').strip())
            if creator_name:
                creator.add_metadata('Creator', creator_name.strip())
            if description:
                creator.add_metadata('Description', description.strip())
            ft_tag = 'yes' if enable_ftindex else 'no'
            tag_val = tags.strip() if tags else f'_pictures:yes;_ftindex:{ft_tag}'
            creator.add_metadata('Tags', tag_val)

            total = len(files)
            for idx, (rel, full) in enumerate(files, 1):
                if stop_event and stop_event.is_set():
                    raise RuntimeError('Cancelled')
                mime = guess_mime(rel)
                is_html = mime.startswith('text/html') or mime.startswith('application/xhtml')
                is_front = (rel == resolved_main) or is_html
                item_title = _html_title_from_file(full, Path(rel).stem) if is_html else Path(rel).name
                creator.add_item(_FileItem(full, mime, rel, item_title, is_front))
                if progress_cb:
                    progress_cb(idx, total, rel)
            creator.set_mainpath(resolved_main)

        del creator
        gc.collect()
        check = R.verify_archive(pending, compute_sha256=False, stop_event=stop_event)
        if not check['ok']:
            raise RuntimeError(f'Verification failed on packed ZIM: {check["error"]}')
        final = _publish_staged(pending, target, force=force)

    return dict(
        ok=True, path=str(final), filename=final.name, size=check['size'],
        entries=check['entry_count'], main=resolved_main, checksum_valid=True,
    )


def _matches_remove(path, patterns):
    for pat in patterns:
        p = pat.lstrip('/')
        if not p:
            continue
        if p.endswith('/') and path.startswith(p):
            return True
        if path == p:
            return True
    return False


def repack_archive(source_zim, output_zim, *, metadata_overrides=None,
                   add_files=None, remove_paths=None, main_path=None,
                   icon_path=None, enable_ftindex=None, low_memory=False,
                   force=False, progress_cb=None, stop_event=None):
    """Universal ZIM repack & patch: streams entries from ANY ZIM into a new verified ZIM.

    Supports editing metadata, adding/replacing files (add_files=[(local_path, zim_path)]),
    removing paths/prefixes, changing main_path, and toggling full-text indexing.
    Never modifies the original source ZIM.
    """
    from libzim.writer import Blob, ContentProvider, Creator, FileProvider, Hint
    libzim_compat.ensure_large_zim_support()

    src_path = Path(source_zim).expanduser().resolve(strict=True)
    target = Path(output_zim).expanduser().absolute()
    if target.suffix.lower() != '.zim' or target.is_dir() or target.is_symlink():
        raise ValueError('Output must be a .zim file path')
    if target == src_path or (target.exists() and target.samefile(src_path)):
        raise ValueError('Output path cannot overwrite the source ZIM. Choose a different filename.')
    if target.exists() and not force:
        raise FileExistsError(f'Output already exists: {target}')
    target.parent.mkdir(parents=True, exist_ok=True)

    add_map = {}
    for local_p, zim_p in (add_files or []):
        lp = Path(local_p).expanduser().resolve(strict=True)
        if not lp.is_file():
            raise ValueError(f'Add file not found: {lp}')
        zp = str(zim_p).replace('\\', '/').lstrip('/')
        R.portable_parts(zp)
        add_map[zp] = str(lp)

    remove_list = [str(p).replace('\\', '/').lstrip('/') for p in (remove_paths or []) if str(p).strip()]
    overrides = {k: str(v).strip() for k, v in (metadata_overrides or {}).items() if v is not None and str(v).strip()}

    class _ArchiveItemProvider(ContentProvider):
        def __init__(self, item):
            super().__init__()
            self._item = item
            self._size = item.size
        def get_size(self):
            return self._size
        def gen_blob(self):
            view = memoryview(self._item.content)
            try:
                for off in range(0, len(view), HASH_BUF):
                    yield Blob(bytes(view[off:off + HASH_BUF]))
            finally:
                view.release()

    class _CopiedItem:
        def __init__(self, rel, mime, title, item, is_front):
            self._path, self._mime, self._title, self._item, self._front = rel, mime, title, item, is_front
        def get_path(self): return self._path
        def get_mimetype(self): return self._mime
        def get_title(self): return self._title
        def get_hints(self): return {Hint.FRONT_ARTICLE: self._front}
        def get_contentprovider(self): return _ArchiveItemProvider(self._item)

    class _FileItem:
        def __init__(self, full, mime, rel, item_title, is_front):
            self._p, self._m, self._path, self._t, self._front = full, mime, rel, item_title, is_front
        def get_path(self): return self._path
        def get_mimetype(self): return self._m
        def get_title(self): return self._t
        def get_hints(self): return {Hint.FRONT_ARTICLE: self._front}
        def get_contentprovider(self): return FileProvider(self._p)
        def get_filename(self): return self._p

    arch = R.open_archive(src_path)
    try:
        # Read existing metadata & illustrations
        meta = {}
        for key in arch.metadata_keys:
            if key in _PRESERVE_META_SKIP or key.startswith('Illustration_'):
                continue
            try:
                meta[key] = bytes(arch.get_metadata_item(key).content)
            except Exception:
                pass
        for k, v in overrides.items():
            meta[k] = v.encode('utf-8')
        meta.setdefault('Title', target.stem.encode('utf-8'))
        meta.setdefault('Name', (re.sub(r'[^a-z0-9_.-]+', '_', target.stem.lower()).strip('_') or 'archive').encode('utf-8'))
        meta.setdefault('Language', b'eng')
        meta.setdefault('Date', datetime.date.today().isoformat().encode('utf-8'))
        meta.setdefault('Publisher', b'ZSpark')

        lang3 = meta['Language'].decode('utf-8', errors='replace').strip()[:3] or 'eng'
        use_ft = arch.has_fulltext_index if enable_ftindex is None else bool(enable_ftindex)
        orig_main = ''
        if arch.has_main_entry:
            try:
                orig_main = arch.main_entry.get_item().path
            except Exception:
                orig_main = ''
        resolved_main = (main_path or orig_main).lstrip('/')

        illustrations = []
        if icon_path and os.path.isfile(icon_path):
            png = _make_illustration(icon_path)
            if png:
                illustrations.append((48, png))
        else:
            for info in arch.get_illustrations_info():
                try:
                    raw = bytes(arch.get_illustration_item(info.width).content)
                    illustrations.append((info.width, raw))
                except Exception:
                    pass
            if not illustrations:
                png = _make_illustration(None)
                if png:
                    illustrations.append((48, png))

        with tempfile.TemporaryDirectory(dir=target.parent, prefix='.zspark-repack-') as staging:
            pending = os.path.join(staging, 'repacked.zim')
            creator = Creator(pending)
            if low_memory:
                creator.config_nbworkers(1)
            creator.config_verbose(False)
            creator.config_clustersize(1024 * 1024)
            creator.config_indexing(use_ft, lang3)

            kept, removed, replaced, redirects_kept = 0, 0, 0, 0
            written_paths = set()
            redirects = []

            with creator:
                for size_px, png_bytes in illustrations:
                    try:
                        creator.add_illustration(size_px, png_bytes)
                    except TypeError:
                        creator.add_illustration(png_bytes, size_px)
                for mk, mv in meta.items():
                    if mk in ('Title', 'Name', 'Language', 'Date', 'Publisher', 'Creator', 'Description', 'Tags'):
                        creator.add_metadata(mk, mv.decode('utf-8', errors='replace'))
                    else:
                        try:
                            orig_mime = arch.get_metadata_item(mk).mimetype
                        except Exception:
                            orig_mime = 'text/plain;charset=utf-8'
                        creator.add_metadata(mk, mv, orig_mime)

                total_est = arch.entry_count + len(add_map)
                idx = 0
                for entry in R.entries(arch):
                    idx += 1
                    if stop_event and stop_event.is_set():
                        raise RuntimeError('Cancelled')
                    rel = entry.path
                    if _matches_remove(rel, remove_list):
                        removed += 1
                        continue
                    if rel in add_map:
                        replaced += 1
                        continue
                    if entry.is_redirect:
                        target_rel = entry.get_redirect_entry().path
                        redirects.append((rel, entry.title, target_rel))
                        continue
                    item = entry.get_item()
                    mime = item.mimetype or guess_mime(rel)
                    is_html = mime.startswith('text/html') or mime.startswith('application/xhtml')
                    is_front = (rel == resolved_main) or is_html
                    creator.add_item(_CopiedItem(rel, mime, entry.title or Path(rel).name, item, is_front))
                    written_paths.add(rel)
                    kept += 1
                    if progress_cb and (idx % 25 == 0 or idx == arch.entry_count):
                        progress_cb(idx, total_est, rel)

                # Add new / replacement local files
                added = 0
                for zp, lp in add_map.items():
                    if stop_event and stop_event.is_set():
                        raise RuntimeError('Cancelled')
                    mime = guess_mime(zp)
                    is_html = mime.startswith('text/html') or mime.startswith('application/xhtml')
                    is_front = (zp == resolved_main) or is_html
                    item_title = _html_title_from_file(lp, Path(zp).stem) if is_html else Path(zp).name
                    creator.add_item(_FileItem(lp, mime, zp, item_title, is_front))
                    written_paths.add(zp)
                    added += 1

                # Re-attach redirects whose targets still exist
                for rpath, rtitle, rtarget in redirects:
                    if rtarget in written_paths and rpath not in written_paths:
                        creator.add_redirection(rpath, rtitle, rtarget)
                        written_paths.add(rpath)
                        redirects_kept += 1

                if not written_paths:
                    raise ValueError('Repack resulted in an empty archive')
                if resolved_main and resolved_main in written_paths:
                    creator.set_mainpath(resolved_main)
                else:
                    htmls = sorted(p for p in written_paths if p.lower().endswith(('.html', '.htm')))
                    resolved_main = htmls[0] if htmls else sorted(written_paths)[0]
                    creator.set_mainpath(resolved_main)

            del creator
            gc.collect()
            check = R.verify_archive(pending, compute_sha256=False, stop_event=stop_event)
            if not check['ok']:
                raise RuntimeError(f'Verification failed on repacked ZIM: {check["error"]}')
            final = _publish_staged(pending, target, force=force)

        return dict(
            ok=True, path=str(final), filename=final.name, size=check['size'],
            kept=kept, added=added, replaced=replaced, removed=removed,
            redirects=redirects_kept, main=resolved_main, checksum_valid=True,
        )
    finally:
        arch = None
        gc.collect()


def split_zim(source_zim, output_dir, *, chunk_mib=2048, stop_event=None):
    """Split a .zim into Kiwix-compatible .zimaa/.zimab parts with SHA-256 verification."""
    src = Path(source_zim).expanduser().resolve(strict=True)
    if not src.is_file() or src.suffix.lower() != '.zim':
        raise ValueError('Expected a .zim file to split')
    chunk_bytes = max(1, int(chunk_mib)) * 1024 * 1024
    total = src.stat().st_size
    count = max(1, (total + chunk_bytes - 1) // chunk_bytes)
    if count > 676:
        raise ValueError('Too many split parts (>676). Increase chunk size.')
    out = Path(output_dir).expanduser().absolute()
    out.mkdir(parents=True, exist_ok=True)
    names = [src.name + chr(97 + i // 26) + chr(97 + i % 26) for i in range(count)]
    for name in names:
        if (out / name).exists():
            raise FileExistsError(f'Target already contains {name}. Choose an empty folder.')

    expected_sha = R.sha256_file(src, stop_event=stop_event)
    parts = []
    with tempfile.TemporaryDirectory(dir=out, prefix='.split-') as tmp:
        with src.open('rb') as fin:
            for name in names:
                written = 0
                dst_tmp = Path(tmp) / name
                with dst_tmp.open('xb') as fout:
                    while written < chunk_bytes:
                        if stop_event and stop_event.is_set():
                            raise RuntimeError('Cancelled')
                        buf = fin.read(min(HASH_BUF, chunk_bytes - written))
                        if not buf:
                            break
                        fout.write(buf)
                        written += len(buf)
                parts.append((name, written))
        h = hashlib.sha256()
        for name, _ in parts:
            with (Path(tmp) / name).open('rb') as fh:
                while chunk := fh.read(HASH_BUF):
                    h.update(chunk)
        if h.hexdigest() != expected_sha:
            raise IOError('Split parts failed SHA-256 verification')
        for name, _ in parts:
            os.replace(Path(tmp) / name, out / name)
    return dict(ok=True, source=str(src), output_dir=str(out), sha256=expected_sha,
                parts=[dict(name=n, size=s) for n, s in parts])

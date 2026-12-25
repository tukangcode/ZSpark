"""Unified CLI for ZSpark — standalone universal ZIM tool."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

from . import APP_NAME, APP_VERSION, packer, reader


def _parse_add_spec(spec):
    """Parse LOCAL_PATH:ZIM_PATH (handles Windows drive letters like C:\\file.html:index.html)."""
    s = str(spec or '').strip()
    # Split on the LAST colon so Windows drive letters (C:\...) remain intact.
    idx = s.rfind(':')
    if idx <= 1 or idx >= len(s) - 1:
        raise argparse.ArgumentTypeError(
            f'Expected LOCAL_FILE:ZIM_PATH (e.g. ./index.html:index.html), got {spec!r}'
        )
    return s[:idx], s[idx + 1:].lstrip('/')


def build_parser():
    ap = argparse.ArgumentParser(
        prog='zspark',
        description=f'{APP_NAME} v{APP_VERSION} — Experimental standalone universal ZIM pack, inspect, extract, verify & repack tool.',
        epilog='Run zspark without arguments in an interactive terminal to open the keyboard menu, or run "zspark ui" for the browser UI.',
    )
    ap.add_argument('-V', '--version', action='version', version=f'{APP_NAME} {APP_VERSION}')
    sub = ap.add_subparsers(dest='command', required=True)

    sub.add_parser('tui', help='Open interactive keyboard menu')
    sub.add_parser('doctor', help='Check Python and libzim reader/writer dependencies')

    ui = sub.add_parser('ui', help='Launch lightweight standalone local Web UI')
    ui.add_argument('--host', default='127.0.0.1', choices=['127.0.0.1', 'localhost'])
    ui.add_argument('--port', type=int, default=8790)
    ui.add_argument('--no-browser', action='store_true')

    ver = sub.add_parser('verify', help='Verify any ZIM internal checksum and compute SHA-256')
    ver.add_argument('archive', type=Path)
    ver.add_argument('--no-sha256', action='store_true', help='Skip SHA-256 file hash')
    ver.add_argument('--json', action='store_true')

    ins = sub.add_parser('inspect', help='Inspect any ZIM metadata, layout, entries, or static links')
    ins.add_argument('archive', type=Path)
    ins.add_argument('--entries', action='store_true', help='List entries (path, mime, size)')
    ins.add_argument('--prefix', default='', help='Filter --entries by path prefix')
    ins.add_argument('--limit', type=int, default=500, help='Max entries shown with --entries (0 = unlimited)')
    ins.add_argument('--check-links', action='store_true', help='Scan HTML/CSS for broken internal links')
    ins.add_argument('--manifest', action='store_true', help='Print recovered Lilith/Luna catalog JSON')
    ins.add_argument('--project', action='store_true', help='Print embedded ZIMSProject JSON')
    ins.add_argument('--json', action='store_true')

    ext = sub.add_parser('extract', help='Safely extract selected files/folders (or all) from any ZIM')
    ext.add_argument('archive', type=Path)
    ext.add_argument('-o', '--output', required=True, type=Path, help='New output directory')
    ext.add_argument('--pick', action='append', default=[],
                     help='Exact path, folder ending in /, or * for all (default: *)')
    ext.add_argument('--json', action='store_true')

    pk = sub.add_parser('pack', help='Pack any folder of HTML/docs/media into a verified ZIM')
    pk.add_argument('source', type=Path, help='Source folder')
    pk.add_argument('-o', '--output', required=True, type=Path, help='Destination .zim path')
    pk.add_argument('--title', default='')
    pk.add_argument('--name', default='')
    pk.add_argument('--language', default='eng')
    pk.add_argument('--creator', default='')
    pk.add_argument('--publisher', default='ZSpark')
    pk.add_argument('--description', default='')
    pk.add_argument('--tags', default='')
    pk.add_argument('--main', default='', help='Main entry path inside folder (default: index.html)')
    pk.add_argument('--icon', type=Path, help='Optional PNG/JPG icon resized to 48x48')
    pk.add_argument('--ftindex', action=argparse.BooleanOptionalAction, default=True,
                    help='Build full-text search index (default: enabled)')
    pk.add_argument('--low-memory', action='store_true', help='Use 1 libzim writer worker')
    pk.add_argument('--force', action='store_true', help='Replace existing output after verification')
    pk.add_argument('--json', action='store_true')

    rp = sub.add_parser('repack', help='Universal repack/patch for ANY ZIM (edit metadata, add/replace/remove files)')
    rp.add_argument('archive', type=Path, help='Source .zim (never modified)')
    rp.add_argument('-o', '--output', required=True, type=Path, help='New output .zim path')
    rp.add_argument('--title', default=None)
    rp.add_argument('--name', default=None)
    rp.add_argument('--language', default=None)
    rp.add_argument('--creator', default=None)
    rp.add_argument('--publisher', default=None)
    rp.add_argument('--description', default=None)
    rp.add_argument('--tags', default=None)
    rp.add_argument('--main', default=None, help='Override main entry path')
    rp.add_argument('--icon', type=Path, help='Replace 48x48 illustration')
    rp.add_argument('--add', action='append', type=_parse_add_spec, default=[],
                    metavar='LOCAL:ZIM_PATH', help='Add or replace a file inside the ZIM (repeatable)')
    rp.add_argument('--remove', action='append', default=[],
                    metavar='PATH_OR_PREFIX/', help='Remove an exact path or prefix ending in / (repeatable)')
    rp.add_argument('--ftindex', action=argparse.BooleanOptionalAction, default=None,
                    help='Keep source setting by default, or force --ftindex / --no-ftindex')
    rp.add_argument('--low-memory', action='store_true', help='Use 1 libzim writer worker')
    rp.add_argument('--force', action='store_true', help='Replace existing output (never source)')
    rp.add_argument('--json', action='store_true')

    sp = sub.add_parser('split', help='Split a .zim into FAT32-safe .zimaa/.zimab parts with SHA-256 check')
    sp.add_argument('archive', type=Path)
    sp.add_argument('-o', '--output', required=True, type=Path, help='Output directory for split parts')
    sp.add_argument('--chunk-mib', type=int, default=2048, help='Chunk size in MiB (default: 2048)')
    sp.add_argument('--json', action='store_true')

    return ap


def doctor():
    print(f'{APP_NAME} v{APP_VERSION}')
    print('Python', sys.version.split()[0], sys.executable)
    missing = []
    for mod in ('libzim', 'PIL', 'prompt_toolkit'):
        ok = importlib.util.find_spec(mod) is not None
        if not ok:
            missing.append(mod)
        print(f'  {mod:16} {"OK" if ok else "missing"}')
    try:
        from libzim.writer import Creator, FileProvider, Hint  # noqa: F401
        print('  libzim.writer    OK')
        from . import libzim_compat
        compat = libzim_compat.ensure_large_zim_support()
        tag = 'OK' if compat.get('ok') else 'warn'
        print(f'  libzim.large_zim {tag} ({compat.get("status")}: {compat.get("detail")})')
    except Exception as exc:
        missing.append('libzim.writer')
        print(f'  libzim.writer    missing ({exc})')
    if missing:
        print('Install dependencies: python -m pip install -r requirements.txt')
    return int(bool(missing))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    ap = build_parser()
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    if not argv and not interactive:
        ap.print_help()
        return 0
    args = ap.parse_args(argv or ['tui'])
    try:
        if args.command == 'doctor':
            return doctor()
        if args.command == 'tui':
            if not interactive:
                ap.error('TUI requires an interactive terminal. Use zspark --help or zspark ui.')
            from . import tui
            return tui.run()
        if args.command == 'ui':
            from . import web
            return web.serve(host=args.host, port=args.port, open_browser=not args.no_browser)
        if args.command == 'verify':
            res = reader.verify_archive(args.archive, compute_sha256=not args.no_sha256)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                status = 'OK' if res['ok'] else f'FAILED ({res.get("error")})'
                print(f'Verify: {status}')
                print(f'File:   {res["path"]} ({res.get("size", 0):,} bytes)')
                print(f'Title:  {res.get("title", "")} | Lang: {res.get("language", "")} | Entries: {res.get("entry_count", 0)}')
                if res.get('sha256'):
                    print(f'SHA256: {res["sha256"]}')
            return 0 if res['ok'] else 1
        if args.command == 'inspect':
            if args.entries:
                lim = None if args.limit <= 0 else args.limit
                rows = reader.list_entries(args.archive, prefix=args.prefix, limit=lim)
                for row in rows:
                    if args.json:
                        print(json.dumps(row, ensure_ascii=False))
                    elif row['redirect'] is not None:
                        print(f"{row['path']}\t->\t{row['redirect']}")
                    else:
                        print(f"{row['path']}\t{row['mime']}\t{row['size']}")
                return 0
            report, manifest = reader.inspect_archive(
                args.archive, check_links=args.check_links, include_project=args.project
            )
            if args.manifest:
                if manifest is None:
                    raise ValueError('No Lilith/Luna player catalog found in this ZIM.')
                print(json.dumps(manifest, indent=2, ensure_ascii=False))
                return 0
            if args.project:
                if 'project' not in report:
                    raise ValueError('No embedded ZIMSProject metadata found in this ZIM.')
                print(json.dumps(report['project'], indent=2, ensure_ascii=False))
                return 0
            if args.json:
                print(json.dumps(report, indent=2, ensure_ascii=False))
                return 0
            print(report['metadata'].get('Title') or Path(args.archive).name)
            print(f"Layout: {report['layout']} | Main: {report['main'] or '(none)'}")
            print(f"Entries: {report['entries']} | Articles: {report['articles']} | Full-text: {'yes' if report['fulltext_index'] else 'no'}")
            if report.get('project_status'):
                print(f"ZIMSProject: {report['project_status']}")
            if args.check_links:
                print(f"HTML/CSS scanned: {report.get('documents_scanned', 0)}")
            print(f"Issues: {report['issue_count']}")
            for msg in report['issues']:
                print(' -', msg)
            return 0
        if args.command == 'extract':
            res = reader.extract_archive(args.archive, args.pick or ['*'], args.output)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                print(f"Extracted {res['files']} files ({res['bytes']:,} bytes) -> {res['output']}")
            return 0
        if args.command == 'pack':
            res = packer.pack_folder(
                args.source, args.output, title=args.title, name=args.name,
                language=args.language, description=args.description,
                creator_name=args.creator, publisher=args.publisher, tags=args.tags,
                main_path=args.main, icon_path=str(args.icon) if args.icon else None,
                enable_ftindex=args.ftindex, low_memory=args.low_memory, force=args.force,
            )
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                print(f"Packed & verified: {res['path']} ({res['size']:,} bytes, {res['entries']} entries)")
            return 0
        if args.command == 'repack':
            overrides = {}
            for attr, key in [('title', 'Title'), ('name', 'Name'), ('language', 'Language'),
                              ('creator', 'Creator'), ('publisher', 'Publisher'),
                              ('description', 'Description'), ('tags', 'Tags')]:
                val = getattr(args, attr)
                if val is not None:
                    overrides[key] = val
            res = packer.repack_archive(
                args.archive, args.output, metadata_overrides=overrides,
                add_files=args.add, remove_paths=args.remove, main_path=args.main,
                icon_path=str(args.icon) if args.icon else None,
                enable_ftindex=args.ftindex, low_memory=args.low_memory, force=args.force,
            )
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                print(f"Repacked & verified: {res['path']} ({res['size']:,} bytes)")
                print(f"  Kept: {res['kept']} | Added: {res['added']} | Replaced: {res['replaced']} | Removed: {res['removed']} | Redirects: {res['redirects']}")
            return 0
        if args.command == 'split':
            res = packer.split_zim(args.archive, args.output, chunk_mib=args.chunk_mib)
            if args.json:
                print(json.dumps(res, indent=2, ensure_ascii=False))
            else:
                print(f"Split into {len(res['parts'])} part(s) in {res['output_dir']} (SHA-256: {res['sha256']})")
            return 0
        return 0
    except KeyboardInterrupt:
        print('Cancelled.', file=sys.stderr)
        return 130
    except Exception as exc:
        print(f'ZSpark: {exc}', file=sys.stderr)
        return 1

"""Lightweight standalone local Web UI server for ZSpark (stdlib HTTP only)."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import sys
import threading
import urllib.parse
import webbrowser

from . import APP_NAME, APP_VERSION, packer, reader

UI_HTML = Path(__file__).resolve().parent / 'ui.html'
SERVER_REF = {'httpd': None}


def _find_free_port(host, preferred):
    for port in range(preferred, preferred + 25):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    return preferred


def _check_csrf(handler):
    sfs = (handler.headers.get('Sec-Fetch-Site') or '').strip().lower()
    if sfs == 'cross-site':
        return False
    origin = (handler.headers.get('Origin') or '').strip()
    host = (handler.headers.get('Host') or '').strip().lower()
    if origin == 'null':
        return False
    if origin and urllib.parse.urlparse(origin).netloc.lower() != host:
        return False
    ct = (handler.headers.get('Content-Type') or '').lower()
    return ct.startswith('application/json') or handler.headers.get('X-ZSpark-Req') == '1'


class ZSparkHandler(BaseHTTPRequestHandler):
    def parse_request(self):
        if not super().parse_request():
            return False
        host = (self.headers.get('Host') or '').lower()
        port = self.server.server_port
        if host not in (f'127.0.0.1:{port}', f'localhost:{port}'):
            self.send_error(403)
            return False
        return True

    def log_message(self, *args):
        pass

    def _json(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            pass

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if not 0 <= n <= 2 * 1024 * 1024:
            raise ValueError('Invalid request size')
        return json.loads(self.rfile.read(n).decode('utf-8', errors='replace')) if n else {}

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == '/':
            raw = UI_HTML.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(raw)
        elif path == '/api/info':
            self._json({'app': APP_NAME, 'version': APP_VERSION, 'experimental': True, 'cwd': os.getcwd()})
        else:
            self.send_error(404)

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        if not _check_csrf(self):
            self._json({'ok': False, 'error': 'Forbidden (CSRF policy)'}, 403)
            return
        try:
            body = self._body()
            if not isinstance(body, dict):
                raise ValueError('Expected JSON object')
        except Exception as exc:
            self._json({'ok': False, 'error': str(exc)}, 400)
            return

        try:
            if path == '/api/verify':
                res = reader.verify_archive(body.get('path', ''), compute_sha256=bool(body.get('sha256', True)))
                self._json(res, 200 if res.get('ok') else 400)
            elif path == '/api/inspect':
                rep, manifest = reader.inspect_archive(
                    body.get('path', ''),
                    check_links=bool(body.get('check_links', False)),
                    include_project=bool(body.get('include_project', False)),
                )
                self._json({'ok': True, 'report': rep, 'has_catalog': manifest is not None})
            elif path == '/api/entries':
                lim = int(body.get('limit') or 300)
                rows = reader.list_entries(body.get('path', ''), prefix=str(body.get('prefix') or ''), limit=max(1, min(5000, lim)))
                self._json({'ok': True, 'entries': rows})
            elif path == '/api/extract':
                raw_picks = body.get('picks')
                if isinstance(raw_picks, str):
                    picks = [p.strip() for p in raw_picks.splitlines() if p.strip()] or ['*']
                elif isinstance(raw_picks, list):
                    picks = [str(p).strip() for p in raw_picks if str(p).strip()] or ['*']
                else:
                    picks = ['*']
                res = reader.extract_archive(body.get('path', ''), picks, body.get('output', ''))
                self._json({'ok': True, **res})
            elif path == '/api/pack':
                res = packer.pack_folder(
                    body.get('source_dir', ''), body.get('output_zim', ''),
                    title=str(body.get('title') or ''), name=str(body.get('name') or ''),
                    language=str(body.get('language') or 'eng'),
                    description=str(body.get('description') or ''),
                    creator_name=str(body.get('creator') or ''),
                    publisher=str(body.get('publisher') or 'ZSpark'),
                    tags=str(body.get('tags') or ''),
                    main_path=str(body.get('main_path') or ''),
                    icon_path=body.get('icon_path') or None,
                    enable_ftindex=bool(body.get('ftindex', True)),
                    low_memory=bool(body.get('low_memory', False)),
                    force=bool(body.get('force', False)),
                )
                self._json(res)
            elif path == '/api/repack':
                add_pairs = []
                raw_adds = body.get('add_files') or []
                if isinstance(raw_adds, str):
                    raw_adds = [ln.strip() for ln in raw_adds.splitlines() if ln.strip()]
                for item in raw_adds:
                    if isinstance(item, (list, tuple)) and len(item) == 2:
                        add_pairs.append((item[0], item[1]))
                    elif isinstance(item, str) and ':' in item:
                        idx = item.rfind(':')
                        add_pairs.append((item[:idx].strip(), item[idx + 1:].strip()))
                rem = body.get('remove_paths') or []
                if isinstance(rem, str):
                    rem = [ln.strip() for ln in rem.splitlines() if ln.strip()]
                ft = body.get('ftindex')
                res = packer.repack_archive(
                    body.get('source_zim', ''), body.get('output_zim', ''),
                    metadata_overrides=body.get('metadata') or {},
                    add_files=add_pairs, remove_paths=rem,
                    main_path=body.get('main_path') or None,
                    icon_path=body.get('icon_path') or None,
                    enable_ftindex=None if ft in (None, '', 'keep') else bool(ft),
                    low_memory=bool(body.get('low_memory', False)),
                    force=bool(body.get('force', False)),
                )
                self._json(res)
            elif path == '/api/split':
                res = packer.split_zim(
                    body.get('source_zim', ''), body.get('output_dir', ''),
                    chunk_mib=int(body.get('chunk_mib') or 2048),
                )
                self._json(res)
            elif path == '/api/shutdown':
                self._json({'ok': True})
                threading.Timer(0.2, lambda: SERVER_REF['httpd'].shutdown() if SERVER_REF['httpd'] else None).start()
            else:
                self.send_error(404)
        except Exception as exc:
            self._json({'ok': False, 'error': str(exc)}, 400)


def serve(host='127.0.0.1', port=8790, open_browser=True):
    if host not in ('127.0.0.1', 'localhost'):
        raise ValueError('ZSpark Web UI binds to localhost only.')
    actual = _find_free_port(host, int(port))
    httpd = ThreadingHTTPServer((host, actual), ZSparkHandler)
    SERVER_REF['httpd'] = httpd
    url = f'http://127.0.0.1:{actual}/'
    print(f'{APP_NAME} v{APP_VERSION} Web UI running on {url}', flush=True)
    has_gui = (os.name == 'nt' or sys.platform == 'darwin' or bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY')))
    if open_browser and has_gui:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0

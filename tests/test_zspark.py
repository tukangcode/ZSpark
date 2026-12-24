"""Comprehensive unit & integration tests for ZSpark (CLI, TUI, Web UI, universal ZIM ops)."""
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from prompt_toolkit.application import create_app_session
from prompt_toolkit.input.defaults import create_pipe_input
from prompt_toolkit.output import DummyOutput

from zspark import cli, packer, reader, tui, web


class ZSparkCoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.site = self.root / 'demo_site'
        (self.site / 'assets').mkdir(parents=True)
        (self.site / 'ads').mkdir(parents=True)
        (self.site / 'index.html').write_text(
            '<html><head><title>Demo Home</title><link rel="stylesheet" href="assets/style.css"></head>'
            '<body><h1>Hello ZSpark</h1><a href="page2.html">Next</a><img src="assets/logo.svg"></body></html>',
            encoding='utf-8',
        )
        (self.site / 'page2.html').write_text(
            '<html><head><title>Page Two</title></head><body><a href="missing.html">Broken</a></body></html>',
            encoding='utf-8',
        )
        (self.site / 'assets' / 'style.css').write_text('body{color:#fff}', encoding='utf-8')
        (self.site / 'assets' / 'logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding='utf-8')
        (self.site / 'ads' / 'banner.js').write_text('console.log("ad");', encoding='utf-8')

    def test_pack_verify_inspect_links_and_extract(self):
        out = self.root / 'demo.zim'
        packed = packer.pack_folder(
            self.site, out, title='Demo Archive', language='eng',
            creator_name='Tester', description='Sample site', enable_ftindex=True,
        )
        self.assertTrue(packed['ok'])
        self.assertTrue(out.is_file())

        ver = reader.verify_archive(out, compute_sha256=True)
        self.assertTrue(ver['ok'])
        self.assertEqual(ver['title'], 'Demo Archive')
        self.assertEqual(len(ver['sha256']), 64)

        rep, manifest = reader.inspect_archive(out, check_links=True)
        self.assertEqual(rep['layout'], 'generic')
        self.assertIsNone(manifest)
        self.assertEqual(rep['main'], 'index.html')
        self.assertTrue(any('missing.html' in msg for msg in rep['issues']), rep['issues'])

        # Extract subset
        sub_dir = self.root / 'sub_out'
        ext = reader.extract_archive(out, ['index.html', 'assets/'], sub_dir)
        self.assertEqual(ext['files'], 3)
        self.assertTrue((sub_dir / 'index.html').is_file())
        self.assertTrue((sub_dir / 'assets' / 'style.css').is_file())
        self.assertFalse((sub_dir / 'page2.html').exists())

        # Extract all
        all_dir = self.root / 'all_out'
        ext_all = reader.extract_archive(out, ['*'], all_dir)
        self.assertEqual(ext_all['files'], 5)

        # Zip-slip & reserved filename safety
        with self.assertRaises(ValueError):
            reader.portable_parts('../evil.txt')
        with self.assertRaises(ValueError):
            reader.portable_parts('folder/CON.txt')

    def test_universal_repack_metadata_add_replace_remove_and_source_intact(self):
        orig = self.root / 'orig.zim'
        packer.pack_folder(self.site, orig, title='Original Title', language='eng', enable_ftindex=False)
        before_bytes = orig.read_bytes()

        replacement = self.root / 'new_index.html'
        replacement.write_text('<html><head><title>Patched Home</title></head><body>Patched!</body></html>', encoding='utf-8')
        extra = self.root / 'about.html'
        extra.write_text('<html><head><title>About</title></head><body>New page</body></html>', encoding='utf-8')

        patched = self.root / 'patched.zim'
        res = packer.repack_archive(
            orig, patched,
            metadata_overrides={'Title': 'Patched Title', 'Language': 'ind', 'Description': 'Updated'},
            add_files=[(replacement, 'index.html'), (extra, 'about.html')],
            remove_paths=['ads/'],
            enable_ftindex=True,
        )
        self.assertTrue(res['ok'])
        self.assertEqual(res['added'], 2)
        self.assertEqual(res['replaced'], 1)
        self.assertEqual(res['removed'], 1)
        # Original must be byte-for-byte untouched
        self.assertEqual(orig.read_bytes(), before_bytes)

        # Cannot overwrite source ZIM
        with self.assertRaises(ValueError):
            packer.repack_archive(orig, orig, force=True)

        rep, _ = reader.inspect_archive(patched)
        self.assertEqual(rep['metadata']['Title'], 'Patched Title')
        self.assertEqual(rep['metadata']['Language'], 'ind')
        self.assertTrue(rep['fulltext_index'])
        paths = {r['path'] for r in reader.list_entries(patched)}
        self.assertIn('about.html', paths)
        self.assertNotIn('ads/banner.js', paths)

        unpacked = self.root / 'check_patched'
        reader.extract_archive(patched, ['index.html'], unpacked)
        self.assertIn('Patched!', (unpacked / 'index.html').read_text(encoding='utf-8'))

    def test_fat32_split(self):
        z = self.root / 'big.zim'
        packer.pack_folder(self.site, z, title='Split Test', enable_ftindex=False)
        out_dir = self.root / 'parts'
        res = packer.split_zim(z, out_dir, chunk_mib=1)
        self.assertTrue(res['ok'])
        self.assertEqual(len(res['parts']), 1)
        self.assertTrue((out_dir / 'big.zimaa').is_file())
        self.assertEqual(reader.sha256_file(out_dir / 'big.zimaa'), res['sha256'])

    def test_cli_end_to_end_and_launcher(self):
        z = self.root / 'cli.zim'
        z2 = self.root / 'cli_patched.zim'
        cmd = [sys.executable, '-B', '-X', 'utf8', str(ROOT / 'zspark.py')]
        subprocess.run([*cmd, 'doctor'], check=True, capture_output=True)
        subprocess.run([*cmd, 'pack', str(self.site), '-o', str(z), '--title', 'CLI Pack', '--no-ftindex'],
                       check=True, capture_output=True)
        ver = subprocess.run([*cmd, 'verify', str(z), '--json'], check=True, capture_output=True, text=True)
        self.assertTrue(json.loads(ver.stdout)['ok'])
        subprocess.run([*cmd, 'repack', str(z), '-o', str(z2), '--title', 'CLI Repacked', '--remove', 'ads/'],
                       check=True, capture_output=True)
        ins = subprocess.run([*cmd, 'inspect', str(z2), '--json'], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(ins.stdout)['metadata']['Title'], 'CLI Repacked')

    def test_tui_keyboard_menu(self):
        with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
            pipe.send_text('5')
            self.assertEqual(tui.menu('Home', tui.MENU_ITEMS), 'repack')
        with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
            pipe.send_text('q')
            with self.assertRaises(EOFError):
                tui.menu('Home', tui.MENU_ITEMS)

    def test_standalone_web_ui_api(self):
        srv = ThreadingHTTPServer(('127.0.0.1', 0), web.ZSparkHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f'http://127.0.0.1:{srv.server_port}'

        with urllib.request.urlopen(base + '/', timeout=5) as r:
            html = r.read().decode('utf-8')
            self.assertIn('ZSpark', html)
            self.assertIn('EXPERIMENTAL', html)

        def post(path, body, expect=200, extra_headers=None):
            hdrs = {'Content-Type': 'application/json', 'X-ZSpark-Req': '1'}
            if extra_headers:
                hdrs.update(extra_headers)
            req = urllib.request.Request(base + path, data=json.dumps(body).encode('utf-8'), headers=hdrs)
            try:
                with urllib.request.urlopen(req, timeout=15) as resp:
                    self.assertEqual(resp.status, expect)
                    return json.loads(resp.read().decode('utf-8'))
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, expect)
                return json.loads(e.read().decode('utf-8'))

        # Cross-site CSRF must be rejected
        post('/api/verify', {'path': 'x.zim'}, expect=403, extra_headers={'Origin': 'https://evil.example'})

        out_zim = str(self.root / 'web_packed.zim')
        res = post('/api/pack', {'source_dir': str(self.site), 'output_zim': out_zim, 'title': 'Web UI Pack', 'ftindex': False})
        self.assertTrue(res['ok'], res)

        ver = post('/api/verify', {'path': out_zim, 'sha256': True})
        self.assertTrue(ver['ok'], ver)

        ins = post('/api/inspect', {'path': out_zim, 'check_links': True})
        self.assertTrue(ins['ok'])
        self.assertEqual(ins['report']['metadata']['Title'], 'Web UI Pack')

        rep_zim = str(self.root / 'web_repacked.zim')
        rep = post('/api/repack', {'source_zim': out_zim, 'output_zim': rep_zim, 'metadata': {'Title': 'Web Patched'}, 'remove_paths': 'ads/'})
        self.assertTrue(rep['ok'], rep)
        self.assertEqual(rep['removed'], 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)

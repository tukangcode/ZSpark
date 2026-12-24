"""Interactive keyboard TUI for ZSpark (Windows, Linux, and Termux)."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

from prompt_toolkit import prompt
from prompt_toolkit.application import Application
from prompt_toolkit.completion import PathCompleter
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import HSplit, Layout
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import Label, RadioList

from . import APP_NAME, APP_VERSION

ROOT = Path(__file__).resolve().parents[1]
STYLE = Style.from_dict({
    'heading': 'bold ansicyan',
    'hint': 'ansigreen',
    'radio-selected': 'reverse bold',
})
MENU_ITEMS = [
    ('verify',  'Verify any ZIM (checksum + SHA-256)'),
    ('inspect', 'Inspect ZIM & check links'),
    ('extract', 'Extract / Unpack ZIM'),
    ('pack',    'Pack folder -> ZIM'),
    ('repack',  'Repack / Patch any ZIM'),
    ('split',   'Split ZIM for FAT32 (.zimaa)'),
    ('ui',      'Open standalone Web UI'),
    ('doctor',  'Check dependencies'),
]


class Back(Exception):
    pass


def _is_compact():
    return os.environ.get('PREFIX', '').rstrip('/').endswith('/com.termux/files/usr') or shutil.get_terminal_size().columns < 56


def menu(title, options):
    numbered = [(val, f'{i}  {label}') for i, (val, label) in enumerate(options, 1)]
    widget = RadioList(values=numbered, select_on_focus=True, open_character='', select_character='>', close_character='')
    keys = KeyBindings()
    hint = '1-8 / Arrows + Enter  Esc back  Q quit' if _is_compact() else 'Number or Arrows + Enter  |  Esc back  |  Q quit'
    footer = Label(hint, style='class:hint')

    @keys.add('escape')
    def _back(event):
        event.app.exit(exception=Back())

    @keys.add('c-c', eager=True)
    @keys.add('c-d', eager=True)
    @keys.add('q', eager=True)
    @keys.add('Q', eager=True)
    def _quit(event):
        event.app.exit(exception=EOFError())

    @keys.add('enter', eager=True)
    def _accept(event):
        event.app.exit(result=widget.current_value)

    def _num(event):
        idx = int(event.data) - 1
        if 0 <= idx < len(options):
            event.app.exit(result=options[idx][0])

    for n in range(1, min(9, len(options)) + 1):
        keys.add(str(n), eager=True)(_num)

    app = Application(
        layout=Layout(HSplit([Label(f'{APP_NAME} v{APP_VERSION} / {title}', style='class:heading'), widget, footer]),
                      focused_element=widget),
        style=STYLE, key_bindings=keys, erase_when_done=True,
    )
    return app.run()


def ask(label, default='', path=False, allow_empty=False):
    keys = KeyBindings()

    @keys.add('escape')
    def _cancel(event):
        event.app.exit(exception=Back())

    while True:
        val = prompt(
            label + ' > ', default=default, key_bindings=keys,
            completer=PathCompleter(expanduser=True) if path else None,
            complete_while_typing=False,
        ).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if val or allow_empty:
            return val
        print('Enter a value or press Esc.')


def _exec_cli(argv):
    child = subprocess.Popen([sys.executable, '-B', '-X', 'utf8', str(ROOT / 'zspark.py'), *argv])
    try:
        rc = child.wait()
    except KeyboardInterrupt:
        rc = child.wait()
    if rc:
        print(f'Command exited with status {rc}.')
    return rc


def run():
    try:
        while True:
            try:
                action = menu('Home (Experimental)', MENU_ITEMS)
            except Back:
                return 0
            try:
                if action in ('doctor', 'ui'):
                    _exec_cli([action])
                elif action == 'verify':
                    p = ask('ZIM file path', path=True)
                    _exec_cli(['verify', p])
                elif action == 'inspect':
                    p = ask('ZIM file path', path=True)
                    mode = menu('Inspect mode', [
                        ('summary', 'Summary & catalog'),
                        ('links', 'Summary + check HTML/CSS links'),
                        ('entries', 'List entries (first 200)'),
                    ])
                    cmd = ['inspect', p]
                    if mode == 'links':
                        cmd.append('--check-links')
                    elif mode == 'entries':
                        cmd += ['--entries', '--limit', '200']
                    _exec_cli(cmd)
                elif action == 'extract':
                    p = ask('ZIM file path', path=True)
                    pick = ask('Pick path/prefix/ or * for all', default='*', allow_empty=True) or '*'
                    out = ask('New output folder', default=Path(p).stem + '-unpacked', path=True)
                    _exec_cli(['extract', p, '-o', out, '--pick', pick])
                elif action == 'pack':
                    src = ask('Source folder', path=True)
                    out = ask('Output .zim path', default=Path(src).name + '.zim', path=True)
                    title = ask('Title (optional)', allow_empty=True)
                    lang = ask('Language (ISO-639-3)', default='eng')
                    cmd = ['pack', src, '-o', out, '--language', lang]
                    if title:
                        cmd += ['--title', title]
                    _exec_cli(cmd)
                elif action == 'repack':
                    src = ask('Source .zim (unchanged)', path=True)
                    out = ask('New output .zim', default=Path(src).stem + '_repacked.zim', path=True)
                    title = ask('New Title (blank = keep)', allow_empty=True)
                    add_spec = ask('Add/replace LOCAL:ZIM_PATH (blank = skip)', allow_empty=True)
                    rem = ask('Remove path or prefix/ (blank = skip)', allow_empty=True)
                    cmd = ['repack', src, '-o', out]
                    if title:
                        cmd += ['--title', title]
                    if add_spec:
                        cmd += ['--add', add_spec]
                    if rem:
                        cmd += ['--remove', rem]
                    _exec_cli(cmd)
                elif action == 'split':
                    src = ask('Source .zim', path=True)
                    out = ask('Output folder for .zimaa parts', default=Path(src).stem + '-split', path=True)
                    _exec_cli(['split', src, '-o', out])
            except Back:
                continue
    except EOFError:
        return 0

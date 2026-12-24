# ⚡ ZSpark — Standalone Universal ZIM Pack, Inspect, Extract & Repack Tool

[English](README.md) · [Bahasa Indonesia](README.id.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md) · [Русский](README.ru.md)

> **⚠️ EXPERIMENTAL SOFTWARE (`v0.1.0-experimental`)**  
> ZSpark is an experimental, standalone tool spun out of [ZIMS (ZIM Maker Studio)](https://github.com/tukangcode/ZIMS). Always keep a backup copy of your original `.zim` files and verify every output archive in [Kiwix](https://kiwix.org/) before deleting originals.

**ZSpark** is a lightweight, independent toolkit for working directly with **ZIM archives** without launching Lilith, Luna, or a full media studio. It ships with three interfaces in one tiny package:

1. **CLI** (`zspark.cmd` / `sh zspark.sh` / `python zspark.py`) — scriptable automation for Windows, Linux, and Termux.
2. **Keyboard TUI** (`zspark tui` or running `zspark` with no arguments) — interactive arrow-key menu that adapts to narrow phone screens.
3. **Lightweight Local Web UI** (`zspark ui` → `http://127.0.0.1:8790`) — standalone browser UI (Dark / Light / Hanime themes, 5 interface languages, localhost-only with CSRF protection).

---

## Does ZSpark work on ALL ZIM files?

| Capability | Works on ALL ZIMs? | Details & Caveats |
| :--- | :---: | :--- |
| **Verify** (`zspark verify`) | **Yes — all ZIMs** | Checks native `libzim` internal checksum, metadata, entry counts, and computes SHA-256. |
| **Inspect** (`zspark inspect`) | **Yes — all ZIMs** | Reads metadata, illustrations, main page, entry inventory (`--entries`), and runs offline HTML/CSS broken-link audits (`--check-links`). |
| **Extract / Unpack** (`zspark extract`) | **Yes — all ZIMs** | Safely extracts `*` (all files) or selected paths/prefixes into a new folder (Zip-Slip and Windows reserved-name safe). |
| **Pack Folder → ZIM** (`zspark pack`) | **Yes — any folder** | Packages any static HTML, docs, images, or media folder into a verified Kiwix-ready `.zim`. |
| **Universal Repack / Patch** (`zspark repack`) | **Yes — all ZIMs** *(file & metadata level)* | Streams entries from any source `.zim` into a brand-new verified `.zim` while overriding metadata, adding/replacing files (`--add`), removing paths/prefixes (`--remove`), preserving redirects & illustrations, and toggling full-text indexing. **Never overwrites the source ZIM.** Note: repacking multi-GB archives (e.g. full Wikipedia) requires matching disk space and time. |
| **FAT32 Split** (`zspark split`) | **Yes — all ZIMs** | Splits large `.zim` files into Kiwix-standard `.zimaa` / `.zimab` chunks (default 2 GiB) with full SHA-256 verification. |
| **Catalog & Project Recognition** | **Lilith & Luna ZIMs** | Automatically detects `lilith`, `luna-wiki`, `luna-documents`, `luna-mirror`, `luna-course` layouts and validates embedded `ZIMSProject` v1 metadata (`--manifest`, `--project`). Generic/Wikipedia/Kiwix ZIMs are handled cleanly as `generic`. |

---

## Requirements

- **Python 3.10+** (Windows x64, Linux, or Android Termux ARM64)
- Only **3 Python dependencies** (see [requirements.txt](requirements.txt)):
  - `libzim>=4.0,<5` (with writer support)
  - `Pillow>=10` (48×48 illustration generation)
  - `prompt-toolkit>=3.0.52,<4` (interactive keyboard TUI)

---

## Quick Start

### Windows (PowerShell / CMD)
```powershell
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\zspark.cmd doctor      # check dependencies
.\zspark.cmd             # open interactive TUI menu
.\zspark.cmd ui          # open standalone local Web UI (http://127.0.0.1:8790)
```

### Linux
```sh
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

sh zspark.sh doctor
sh zspark.sh             # open TUI
sh zspark.sh ui          # open Web UI
```

### Android (Termux ARM64)
Install a writer-enabled `libzim` wheel (for example from ZIMS Termux 2.0) along with `Pillow` and `prompt-toolkit`, then run:
```sh
python zspark.py doctor
python zspark.py         # compact phone TUI
```

---

## CLI Command Reference

```sh
# 1. Verify internal checksum + SHA-256 on any ZIM
zspark verify archive.zim
zspark verify archive.zim --no-sha256 --json

# 2. Inspect metadata, catalog layout, entries, or broken internal links
zspark inspect archive.zim
zspark inspect archive.zim --check-links
zspark inspect archive.zim --entries --prefix articles/ --limit 100
zspark inspect lilith_channel.zim --manifest
zspark inspect lilith_channel.zim --project

# 3. Extract all files or specific paths/folders into a new directory
zspark extract archive.zim -o ./unpacked
zspark extract archive.zim -o ./subset --pick index.html --pick assets/

# 4. Pack any folder into a verified ZIM
zspark pack ./my-site -o ./my-site.zim --title "My Site" --language eng --creator "Me"
zspark pack ./my-site -o ./my-site.zim --no-ftindex --low-memory

# 5. Universal Repack / Patch ANY ZIM (source is never modified!)
zspark repack original.zim -o patched.zim \
  --title "Updated Title" \
  --description "Patched offline edition" \
  --add ./new_index.html:index.html \
  --remove ads/ \
  --remove old.html

# 6. Split a large ZIM for FAT32 USB / SD cards (.zimaa, .zimab, ...)
zspark split big.zim -o ./usb-parts --chunk-mib 2048

# 7. Launch standalone local Web UI (localhost only)
zspark ui --port 8790
```

---

## Running Tests

```sh
python -B -X utf8 tests/test_zspark.py
```

---

## Safety & Design Principles

- **Source archives are never modified in place.** `repack` refuses to overwrite its input path and stages every output into a temporary file, verifying the internal `libzim` checksum before publishing.
- **Zip-Slip & Windows path safety.** `extract` rejects `..`, absolute paths, Windows reserved device names (`CON`, `NUL`, `COM1`, etc.), and existing destination directories.
- **Localhost-only Web UI.** `zspark ui` binds strictly to `127.0.0.1` with Host-header validation and CSRF protection. Do not expose it directly to the public internet.

---

## License

Released under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. See [LICENSE](LICENSE).  
Provided **"AS IS"** without warranty of any kind. Users are solely responsible for ensuring they have the rights to pack, modify, or redistribute any archived content.

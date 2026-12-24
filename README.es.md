# ⚡ ZSpark — Herramienta Independiente Universal para Empaquetar, Inspeccionar, Extraer y Reempaquetar ZIM

[English](README.md) · [Bahasa Indonesia](README.id.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md) · [Русский](README.ru.md)

> **⚠️ SOFTWARE EXPERIMENTAL (`v0.1.0-experimental`)**  
> ZSpark es una herramienta independiente y experimental derivada de [ZIMS (ZIM Maker Studio)](https://github.com/tukangcode/ZIMS). Conserva siempre una copia de seguridad de tus archivos `.zim` originales y verifica el resultado en [Kiwix](https://kiwix.org/).

**ZSpark** permite trabajar directamente con archivos **ZIM** sin abrir Lilith ni Luna, ofreciendo **CLI**, **TUI de teclado** y una **Web UI local ligera** (`http://127.0.0.1:8790`).

## Compatibilidad con archivos ZIM
- **Para TODOS los ZIM** (Wikipedia, Kiwix, Luna, Lilith, personalizados): `verify` (checksum interno + SHA-256), `inspect` (metadatos, listado de entradas, revisión de enlaces HTML/CSS), `extract` (extracción segura), `pack` (carpeta → ZIM), `repack` (editar metadatos, añadir/reemplazar/eliminar archivos sin modificar el original) y `split` (división `.zimaa/.zimab` para FAT32).
- **Detección de catálogos de reproductor:** reconoce automáticamente `lilith`, `luna-wiki`, `luna-documents`, `luna-mirror`, `luna-course` y valida metadatos `ZIMSProject` v1.

## Inicio rápido
```sh
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python -m venv .venv
# Windows: .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Linux:   .venv/bin/python -m pip install -r requirements.txt

python zspark.py doctor
python zspark.py          # menú TUI
python zspark.py ui       # Web UI local (127.0.0.1:8790)
```

## Ejemplos CLI
```sh
zspark verify archivo.zim
zspark inspect archivo.zim --check-links
zspark extract archivo.zim -o ./extraido
zspark pack ./carpeta -o ./salida.zim --title "Mi Archivo" --language spa
zspark repack original.zim -o parcheado.zim --title "Nuevo Título" --add ./index.html:index.html --remove anuncios/
zspark split grande.zim -o ./partes --chunk-mib 2048
```

## Licencia
**GPL-3.0-or-later** ([LICENSE](LICENSE)). Se proporciona "tal cual", sin garantía.

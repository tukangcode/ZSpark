# ⚡ ZSpark — Автономный универсальный инструмент для упаковки, проверки, распаковки и перепаковки ZIM

[English](README.md) · [Bahasa Indonesia](README.id.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md) · [Русский](README.ru.md)

> **⚠️ ЭКСПЕРИМЕНТАЛЬНОЕ ПО (`v0.1.0-experimental`)**  
> ZSpark — экспериментальный автономный инструмент, выделенный из [ZIMS (ZIM Maker Studio)](https://github.com/tukangcode/ZIMS). Всегда сохраняйте резервную копию исходных `.zim` файлов и проверяйте результат в [Kiwix](https://kiwix.org/).

**ZSpark** позволяет работать напрямую с **ZIM-архивами** без запуска Lilith или Luna. В одном лёгком пакете доступны **CLI**, **клавиатурный TUI** и **локальный Web UI** (`http://127.0.0.1:8790`).

## Поддерживаются ли ВСЕ файлы ZIM?
- **Для ВСЕХ ZIM** (Wikipedia, Kiwix, Luna, Lilith, пользовательские): `verify` (внутренняя контрольная сумма `libzim` + SHA-256), `inspect` (метаданные, список записей, проверка локальных HTML/CSS-ссылок), `extract` (безопасная распаковка), `pack` (папка → `.zim`), `repack` (правка метаданных, добавление/замена/удаление файлов без изменения исходника) и `split` (разбиение `.zimaa/.zimab` для FAT32).
- **Распознавание каталогов:** автоматически определяет форматы Lilith / Luna и проверяет встроенные метаданные `ZIMSProject` v1; остальные архивы обрабатываются как `generic`.

## Быстрый старт
```sh
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python -m venv .venv
# Windows: .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Linux:   .venv/bin/python -m pip install -r requirements.txt

python zspark.py doctor
python zspark.py          # клавиатурное меню TUI
python zspark.py ui       # локальный Web UI (127.0.0.1:8790)
```

## Примеры CLI
```sh
zspark verify archive.zim
zspark inspect archive.zim --check-links
zspark extract archive.zim -o ./unpacked
zspark pack ./site -o ./site.zim --title "Мой архив" --language rus
zspark repack original.zim -o patched.zim --title "Новое название" --add ./index.html:index.html --remove ads/
zspark split big.zim -o ./parts --chunk-mib 2048
```

## Лицензия
**GPL-3.0-or-later** ([LICENSE](LICENSE)). Предоставляется «как есть», без каких-либо гарантий.

# Changelog

## 0.1.0-experimental (2026-12-24)
- Initial standalone release of **ZSpark**, spun out from ZIMS (`ZIMSparkt`).
- Universal ZIM operations for any `.zim` archive: `verify`, `inspect` (with `--entries` and stdlib offline HTML/CSS `--check-links`), `extract` (Zip-Slip & Windows-safe), `pack`, universal `repack` / patch (metadata overrides, `--add`, `--remove`, redirect & illustration preservation, full-text index toggle), and FAT32 `split` (`.zimaa`/`.zimab`).
- Lilith & Luna catalog recognition and `ZIMSProject` v1 metadata validation.
- Three interfaces: CLI (`zspark.cmd` / `zspark.sh` / `zspark.py`), keyboard TUI (`prompt_toolkit`), and lightweight localhost-only Web UI (`zspark ui`, Dark / Light / Hanime themes, 5 languages).
- 5-language READMEs (`EN`, `ID`, `ES`, `ZH-CN`, `RU`) and GitHub Actions CI for Windows, Linux, and Termux source packaging.

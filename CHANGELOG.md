# Changelog

## 0.1.1 (2026-12-25)
- **Critical Fix — >2 GiB ZIM Pack & Repack on Windows x64:** Added a dynamic, version-independent 64-bit `libzim` compatibility shim (`zspark/libzim_compat.py`) that fixes the 32-bit `ftell()`/`fseek()` overflow in `libzim`'s `BinaryFile` on Windows x64 (which previously failed validation on >2 GiB archives with `"Zim file(s) is of bad size or corrupted."`), while remaining a safe no-op on 64-bit Linux/macOS/Termux ARM64.
- **Streaming Universal Repack:** Updated `repack_archive()` to stream archive entries lazily in 1 MiB `memoryview` chunks instead of copying every entry into RAM eagerly, enabling multi-GiB repacks without memory spikes.
- **Diagnostics & Tests:** Added `libzim.large_zim` status to `zspark doctor` and added cross-platform compatibility + multi-GiB pack/repack tests in `tests/test_zspark.py`.

## 0.1.0-experimental (2026-12-24)
- Initial standalone release of **ZSpark**, spun out from ZIMS (`ZIMSparkt`).
- Universal ZIM operations for any `.zim` archive: `verify`, `inspect` (with `--entries` and stdlib offline HTML/CSS `--check-links`), `extract` (Zip-Slip & Windows-safe), `pack`, universal `repack` / patch (metadata overrides, `--add`, `--remove`, redirect & illustration preservation, full-text index toggle), and FAT32 `split` (`.zimaa`/`.zimab`).
- Lilith & Luna catalog recognition and `ZIMSProject` v1 metadata validation.
- Three interfaces: CLI (`zspark.cmd` / `zspark.sh` / `zspark.py`), keyboard TUI (`prompt_toolkit`), and lightweight localhost-only Web UI (`zspark ui`, Dark / Light / Hanime themes, 5 languages).
- 5-language READMEs (`EN`, `ID`, `ES`, `ZH-CN`, `RU`) and GitHub Actions CI for Windows, Linux, and Termux source packaging.

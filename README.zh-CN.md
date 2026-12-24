# ⚡ ZSpark — 独立通用 ZIM 打包、检查、解包与重打包工具

[English](README.md) · [Bahasa Indonesia](README.id.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md) · [Русский](README.ru.md)

> **⚠️ 实验性软件 (`v0.1.0-experimental`)**  
> ZSpark 是从 [ZIMS (ZIM Maker Studio)](https://github.com/tukangcode/ZIMS) 拆分出来的独立实验性工具。请始终保留原始 `.zim` 文件备份，并在 [Kiwix](https://kiwix.org/) 中验证生成结果。

**ZSpark** 让你无需启动 Lilith 或 Luna 即可直接处理 **ZIM 归档**，集成 **CLI 命令行**、**键盘 TUI 菜单** 和 **轻量级本地 Web UI**（`http://127.0.0.1:8790`，仅监听本机，支持深色/浅色/Hanime 三种主题与 5 种界面语言）。

## 是否支持所有 ZIM 文件？
- **通用支持所有 ZIM**（Wikipedia、Kiwix、Luna、Lilith、自定义归档）：
  - `verify`：原生 `libzim` 内部校验和 + SHA-256。
  - `inspect`：元数据、主入口、条目列表（`--entries`）以及离线 HTML/CSS 断链检查（`--check-links`）。
  - `extract`：安全解包全部或指定路径/目录（防 Zip-Slip 与 Windows 保留文件名）。
  - `pack`：将任意静态网页/文档/媒体文件夹打包为可验证的 `.zim`。
  - `repack`：通用重打包/修补（修改元数据、添加/替换文件 `--add`、删除路径 `--remove`、保留重定向与图标、开关全文索引，**绝不覆盖原文件**）。
  - `split`：按 FAT32 兼容格式切分为 `.zimaa`/`.zimab` 并校验 SHA-256。
- **目录结构识别**：自动识别 Lilith / Luna 归档布局及 `ZIMSProject` v1 元数据；其他归档统一作为 `generic` 正常处理。

## 快速开始
```sh
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python -m venv .venv
# Windows: .\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Linux:   .venv/bin/python -m pip install -r requirements.txt

python zspark.py doctor
python zspark.py          # 打开键盘 TUI
python zspark.py ui       # 启动本地 Web UI (127.0.0.1:8790)
```

## 常用命令
```sh
zspark verify archive.zim
zspark inspect archive.zim --check-links
zspark extract archive.zim -o ./unpacked
zspark pack ./my-site -o ./my-site.zim --title "我的归档" --language zho
zspark repack original.zim -o patched.zim --title "新标题" --add ./index.html:index.html --remove ads/
zspark split large.zim -o ./parts --chunk-mib 2048
```

## 许可证
采用 **GPL-3.0-or-later** 开源许可（详见 [LICENSE](LICENSE)）。按“现状”提供，不附带任何担保。

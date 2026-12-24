# ⚡ ZSpark — Tool Mandiri Universal untuk Pack, Inspect, Extract & Repack ZIM

[English](README.md) · [Bahasa Indonesia](README.id.md) · [Español](README.es.md) · [简体中文](README.zh-CN.md) · [Русский](README.ru.md)

> **⚠️ PERANGKAT LUNAK EKSPERIMENTAL (`v0.1.0-experimental`)**  
> ZSpark adalah tool mandiri (independen) berstatus **eksperimental** yang dipisahkan dari [ZIMS (ZIM Maker Studio)](https://github.com/tukangcode/ZIMS). Selalu simpan cadangan file `.zim` asli dan verifikasi hasil arsip di [Kiwix](https://kiwix.org/) sebelum menghapus file lama.

**ZSpark** memungkinkan kamu mengelola file **ZIM** secara langsung **tanpa perlu membuka Lilith, Luna, atau Hub**. Satu paket ringan dengan 3 antarmuka:

1. **CLI** (`zspark.cmd` / `sh zspark.sh` / `python zspark.py`) — untuk otomasi di Windows, Linux, dan Termux.
2. **TUI Keyboard** (`zspark tui` atau jalankan `zspark` tanpa argumen) — menu panah/angka interaktif yang ramah layar HP Termux.
3. **Web UI Lokal Ringan** (`zspark ui` → `http://127.0.0.1:8790`) — tampilan browser mandiri (tema Dark / Light / Hanime, 5 bahasa, khusus localhost dengan proteksi CSRF).

---

## Apakah ZSpark bisa untuk SEMUA file ZIM?

| Fitur | Bisa untuk SEMUA ZIM? | Detail & Batasan |
| :--- | :---: | :--- |
| **Verify** (`zspark verify`) | **Ya — semua ZIM** | Cek checksum internal `libzim`, metadata, jumlah entri, dan hitung SHA-256. |
| **Inspect** (`zspark inspect`) | **Ya — semua ZIM** | Baca metadata, ilustrasi, halaman utama, daftar file (`--entries`), dan cek broken link HTML/CSS offline (`--check-links`). |
| **Extract / Unpack** (`zspark extract`) | **Ya — semua ZIM** | Ekstrak seluruh isi (`*`) atau file/folder tertentu secara aman ke folder baru (anti Zip-Slip & nama perangkat ilegal Windows). |
| **Pack Folder → ZIM** (`zspark pack`) | **Ya — semua folder** | Bungkus folder HTML statis, dokumen, gambar, atau media apa pun menjadi `.zim` terverifikasi siap baca di Kiwix. |
| **Universal Repack / Patch** (`zspark repack`) | **Ya — semua ZIM** *(level file & metadata)* | Menyalin isi dari ZIM mana pun ke `.zim` baru sambil mengubah metadata, menambah/mengganti file (`--add`), menghapus file/folder (`--remove`), mempertahankan redirect & ikon, serta mengatur indeks pencarian teks penuh. **File ZIM asli tidak pernah ditimpa.** Catatan: repack ZIM raksasa (mis. Wikipedia puluhan GB) membutuhkan waktu dan ruang disk setara. |
| **Split FAT32** (`zspark split`) | **Ya — semua ZIM** | Memecah `.zim` besar menjadi bagian `.zimaa` / `.zimab` standar Kiwix (default 2 GiB) dengan verifikasi SHA-256. |
| **Deteksi Katalog & Proyek** | **ZIM Lilith & Luna** | Mendeteksi otomatis layout `lilith`, `luna-wiki`, `luna-documents`, `luna-mirror`, `luna-course` dan memvalidasi metadata `ZIMSProject` v1 (`--manifest`, `--project`). ZIM umum/Wikipedia/Kiwix ditangani sebagai `generic`. |

---

## Kebutuhan Sistem

- **Python 3.10+** (Windows x64, Linux, atau Android Termux ARM64)
- Hanya **3 dependensi Python** ([requirements.txt](requirements.txt)):
  - `libzim>=4.0,<5` (dengan dukungan writer)
  - `Pillow>=10` (ikon 48×48)
  - `prompt-toolkit>=3.0.52,<4` (menu TUI keyboard)

---

## Mulai Cepat

### Windows (PowerShell / CMD)
```powershell
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\zspark.cmd doctor      # cek dependensi
.\zspark.cmd             # buka menu TUI keyboard
.\zspark.cmd ui          # buka Web UI lokal mandiri (http://127.0.0.1:8790)
```

### Linux
```sh
git clone https://github.com/tukangcode/ZSpark.git
cd ZSpark
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

sh zspark.sh doctor
sh zspark.sh             # buka TUI
sh zspark.sh ui          # buka Web UI
```

### Android (Termux ARM64)
Pasang wheel `libzim` yang mendukung writer (mis. dari bundle ZIMS Termux 2.0) beserta `Pillow` dan `prompt-toolkit`, lalu jalankan:
```sh
python zspark.py doctor
python zspark.py
```

---

## Contoh Perintah CLI

```sh
# 1. Verifikasi checksum internal + SHA-256 ZIM apa pun
zspark verify arsip.zim

# 2. Inspeksi metadata, layout katalog, daftar entri, atau cek link rusak
zspark inspect arsip.zim
zspark inspect arsip.zim --check-links
zspark inspect arsip.zim --entries --prefix articles/ --limit 100

# 3. Ekstrak semua file atau path/folder tertentu ke folder baru
zspark extract arsip.zim -o ./hasil-ekstrak
zspark extract arsip.zim -o ./sebagian --pick index.html --pick assets/

# 4. Pack folder apa pun menjadi ZIM terverifikasi
zspark pack ./folder-web -o ./arsip.zim --title "Arsip Saya" --language ind --creator "Saya"

# 5. Repack / Patch universal untuk ZIM apa pun (file asli aman tidak berubah!)
zspark repack asli.zim -o baru.zim \
  --title "Judul Baru" \
  --description "Edisi revisi offline" \
  --add ./index_baru.html:index.html \
  --remove iklan/

# 6. Pecah ZIM besar untuk flashdisk FAT32 (.zimaa, .zimab, ...)
zspark split besar.zim -o ./usb-parts --chunk-mib 2048

# 7. Jalankan Web UI lokal mandiri
zspark ui --port 8790
```

---

## Menjalankan Tes

```sh
python -B -X utf8 tests/test_zspark.py
```

---

## Lisensi & Penafian

Dirilis di bawah **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. Lihat [LICENSE](LICENSE).  
Perangkat lunak ini disediakan **"SEBAGAIMANA ADANYA"** tanpa jaminan apa pun. Pengguna bertanggung jawab penuh atas hak cipta dan kepatuhan hukum terhadap konten yang diarsipkan atau didistribusikan ulang.

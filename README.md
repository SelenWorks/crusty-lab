<div align="center">

<img src="assets/icon.png" alt="CRUSTY LAB v2.0 Icon" width="128" />

# CRUSTY LAB v2.0

**No Python Needed · No FFmpeg Setup · Unzip & Detonate**

<p>
  <img src="https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-18191D?style=flat-square" alt="Platform" />
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-F0F0F2?style=flat-square" alt="License: MIT" /></a>
  <img src="https://img.shields.io/badge/i18n-7%20Languages%20(EN%20%7C%20ZH%20%7C%20JA%20%7C%20KO%20%7C%20ES%20%7C%20RU%20%7C%20PT--BR)-A855F7?style=flat-square" alt="Languages" />
</p>

<p>
  <a href="https://github.com/SelenWorks/crusty-lab/releases/latest">
    <img src="https://img.shields.io/badge/DOWNLOAD_v2.0_PORTABLE_(WIN64)-E53935?style=for-the-badge" alt="Download v2.0 Portable" />
  </a>
</p>

</div>

---

<p align="center">
  <img src="docs/hero_pro_obsidian.png" width="59%" alt="CRUSTY LAB Pro Lab — Stealth Obsidian" />
  &nbsp;
  <img src="docs/normal_silver.png" width="36%" alt="CRUSTY LAB Normal Mode — Retro Silver" />
</p>

## ⚡ Why Crusty Lab?
<p align="center">
  <img src="docs/demo_hero.gif" width="680" alt="CRUSTY LAB Live Video Shredder Demo" />
</p>

A precision industrial-hardware Windows desktop unit engineered to deep-fry videos, clip bass into tectonic oblivion, and age pristine 4K footage into 2006 infrared cybercafe relics — while keeping your original source file **100% untouched**.

---

## 🎨 5 Built-in Hardware Skins

> Default: **1. Stealth Obsidian** · Switchable live in `⚙ Settings`

| 1. Stealth Obsidian | 2. Amber Lab | 3. Biohazard Green | 4. Electric Purple | 5. Retro Silver |
| :---: | :---: | :---: | :---: | :---: |
| <img src="docs/preview_skin_1_obsidian.png" width="160" /> | <img src="docs/preview_skin_2_amber.png" width="160" /> | <img src="docs/preview_skin_3_green.png" width="160" /> | <img src="docs/preview_skin_4_purple.png" width="160" /> | <img src="docs/preview_skin_5_silver.png" width="160" /> |

---

## 🎬 Before & After Demo

**Before — Raw Innocent Footage (`5.6 MB`)**

https://github.com/user-attachments/assets/4e1a65da-45c0-46b9-914b-3380278e3ec8

> [!CAUTION]
> **⚠️ VOLUME WARNING**: Lower your volume **below 20%** before playing the second video — seriously.

**After — 1-Click UN Banned Crust (`231 KB`)**

https://github.com/user-attachments/assets/abb5f819-3689-4cb5-8d90-b4a622f6f593

---

## 🔥 Key Features

- **Zero-Dependency Portable**: Built-in `ffmpeg.exe` & `ffprobe.exe` (automatically falls back to system `PATH` if removed).
- **24 Curated Audio Presets**: `BOOM` / `VOICE` / `RUIN` / `CURSED` + `MY LAB` custom shareable recipe vault (`CRUSTY2-A:...` short codes) & independent `REVERSE` toggle with `>60s` RAM safety guard.
- **Expandable Dual-Column Expert Labs (`460×700` ↔ `760×700`)**:
  - **AUDIO LAB**: Live clipping oscilloscope + `PREVIEW 3s` (`Space` shortcut) with independent **40% safe local volume slider** + 10 DSP parameters.
  - **SHREDDER**: 16:9 live CRT preview + `HOLD FOR ORIGINAL` + real debounced FFmpeg macroblock/glitch preview.
- **Quick Video Ruin**: Continuous `Deep Fry`, authentic bilinear+boxblur `Boomer Blur` (never cheap mosaic), and sharp nearest-neighbor `Pixelate`.
- **Frictionless Workflow**: Drag & drop, `Ctrl+V` paste file directly from clipboard, built-in 3s zero-size demo clip generator, native outward mouse drag straight into Discord/WeChat/QQ/Desktop, and safe multi-round **Stack More Buffs**.
- **7 Native Meme Localizations**: English (default), Simplified Chinese, Japanese, Korean, Spanish, Russian, and Brazilian Portuguese.

---

## 🛡️ Windows SmartScreen First-Run Notice

Because open-source indie releases are unsigned by commercial EV certificates, Windows SmartScreen may show *"Windows protected your PC"* on first launch:

1. Click **"More info"**
2. Click **"Run anyway"** (only needed once)

---

## ⚠️ Ear Safety Disclaimer

Take off headphones and lower your system volume below **10%** before previewing or playing exported files. Use responsibly — the author accepts zero liability for blown subwoofers or angry neighbors.

---

## 🛠️ Development & Build

```powershell
# 1. Create virtual environment & install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install pywebview pillow pyinstaller

# 2. Run in development mode
.\.venv\Scripts\python.exe main.py

# 3. Run automated engine & GUI verification suites
.\.venv\Scripts\python.exe tests\verify_v2_engine.py
.\.venv\Scripts\python.exe tests\verify_v2_gui.py

# 4. Build portable --onedir --noupx Windows release & shareable .zip
.\.venv\Scripts\python.exe build_release.py
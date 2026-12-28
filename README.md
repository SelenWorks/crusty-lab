<div align="center">

<img src="assets/icon.png" alt="CRUSTY LAB v2.1 Icon" width="128" />

# CRUSTY LAB v2.1

**免装 Python · 免配 FFmpeg · 解压双击即用**  
**No Python Needed · No FFmpeg Setup · Unzip & Detonate**

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11%20x64-18191D?style=flat-square)](#)
[![License: MIT](https://img.shields.io/badge/License-MIT-F0F0F2?style=flat-square)](LICENSE)
[![Languages](https://img.shields.io/badge/i18n-EN%20%7C%20%E7%AE%80%E4%B8%AD%20%7C%20%E6%97%A5%E6%9C%AC%E8%AA%9E%20%7C%20%ED%95%9C%EA%B5%AD%EC%96%B4%20%7C%20ES%20%7C%20RU%20%7C%20PT--BR-A855F7?style=flat-square)](#)

</div>

---

## Why CRUSTY LAB?

A 100% offline, zero-watermark Windows desktop synthesizer built to deep-fry videos, hard-clip bass into tectonic distortion, and age crisp 4K clips into 2006 Nokia 3G relics in one click. Drop any audio or video file in, preview live at a speaker-safe 40% volume, and drag the finished clip straight into Discord, WeChat, or QQ — **your original file is never overwritten**.

## Download (Windows 64-bit)

Grab the latest **`v2.1.0`** build from the [**Releases Page**](https://github.com/SelenWorks/crusty-lab/releases/latest):

- **Windows Installer (`CRUSTY_LAB_v2.1_Setup.exe`)** — Per-user install, no Admin required, installs side-by-side cleanly.
- **Portable Package (`CRUSTY_LAB_v2.1_Win64_Portable.zip`)** — Zero-install archive with bundled `ffmpeg.exe` & `ffprobe.exe`. Extract and run `CRUSTY LAB.exe`.

## Key Features

- **True Hard-Clip Audio Lab**: 24 curated one-click earrape & lo-fi presets, standalone `REVERSE` with seamless 3-stage chunked reverse for `>30s` videos, and a Pro DSP deck with explicit hard-clipping overdrive, `250 Hz` Lowpass floor, unified `48 kHz` stereo output, and a speaker-safe limiter.
- **Symmetric Video Shredder**: 6 one-click video presets (`Light Crust`, `Cyber Mold`, `Pixel Face`, `Total Mush`, `2008 Nokia`, `Haunted CCTV`) plus a Pro Video Lab with 4 main physics sliders and 6 collapsible Advanced sliders — including unlimited `Wide Stretch` meme stacking backed by a crash-proof `64px` codec floor.
- **Non-Destructive Buff Stacking**: After exporting, choose **Done / New File** for a clean eject and reset, or **Stack More Buffs** to chain effects endlessly (`_CRUSTY` → `_BUFFx2` → `_BUFFx3`) with zero overwrites.
- **Hardware UI & Global Support**: Expandable Standard (`460×700`) ↔ Pro (`760×700`) layout, 5 built-in hardware skins (including **Stealth Obsidian** and **Light Lab**), 7 languages (`EN / ZH / JA / KO / ES / RU / PT`), and shareable `CRUSTY2-A/V:...` recipe short-codes.

## Running from Source

Requires **Python 3.10+**, `pywebview`, and `ffmpeg` / `ffprobe` available on your `PATH`:

```bash
git clone [https://github.com/SelenWorks/crusty-lab.git](https://github.com/SelenWorks/crusty-lab.git)
cd crusty-lab
pip install pywebview
python [invalid URL]

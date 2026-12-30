<h1>
<img src="assets/icon.png" width="44" align="absmiddle" alt="CRUSTY LAB" /> CRUSTY LAB v2.4</h1>
<p>
  <a href="https://github.com/SelenWorks/crusty-lab/releases/latest"><img src="https://img.shields.io/github/v/release/SelenWorks/crusty-lab?style=flat-square&color=f59e0b" alt="Release" /></a>
  <a href="https://github.com/SelenWorks/crusty-lab/releases/latest"><img src="https://img.shields.io/badge/platform-Windows%2010%2F11%20x64-1f2937?style=flat-square" alt="Platform" /></a>
  <a href="#download-windows-64-bit"><img src="https://img.shields.io/badge/100%25%20offline-no%20cloud%20%2F%20no%20account-10b981?style=flat-square" alt="Offline" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-3b82f6?style=flat-square" alt="License" /></a>
</p>

---

<div align="center">
  <img src="docs/CRUSTY_LAB_v2.2_Process.gif" alt="CRUSTY LAB Live Alchemy Workflow" width="546" />
  <br />
  <sub><b>Live Alchemy Workflow</b> — <code>LV.0</code> clean footage → Video/Audio mutation &amp; oscilloscope clipping → <code>DETONATE</code> → <code>LV.5 BIOHAZARD</code> card</sub>
</div>

---

## Interface & Specimen Cards

<div align="center">
  <img src="docs/v22_pro_omega.png" alt="CRUSTY LAB Pro Lab Cockpit — LV.7 OMEGA" width="88%" />
  <br />
  <sub><b>Pro Lab (Stealth Obsidian)</b> — Dual 16:9 CRT + Oscilloscope cockpit at <b>LV.7 OMEGA</b> with <code>ASPECT CONTRAST · 2006 NOKIA RELIC</code> triggered</sub>
</div>

<br />

<table>
  <tr>
    <td align="center" width="33.3%">
      <img src="docs/card_lv1_dusted.jpg" alt="LV.1 DUSTED Thermal Receipt" width="100%" />
      <br />
      <sub><b>LV.1 DUSTED</b><br />Serrated B&amp;W thermal receipt</sub>
    </td>
    <td align="center" width="33.3%">
      <img src="docs/card_lv5_biohazard.jpg" alt="LV.5 BIOHAZARD Specimen Tag" width="100%" />
      <br />
      <sub><b>LV.5 BIOHAZARD</b><br />Safety-yellow hazard tag with thumbnail</sub>
    </td>
    <td align="center" width="33.3%">
      <img src="docs/card_lv7_omega.jpg" alt="LV.7 OMEGA Black-Gold Collector Plate" width="100%" />
      <br />
      <sub><b>LV.7 OMEGA</b><br />Riveted matte black-gold collector plate</sub>
    </td>
  </tr>
</table>

<br />

<div align="center">
  <img src="docs/v22_normal_silver.png" alt="CRUSTY LAB Normal Mode — Retro Silver" width="340" />
  <br />
  <sub><b>Normal Mode (Retro Silver)</b> — One-click presets &amp; instant rank preview in Braun-inspired silver chassis</sub>
</div>

---

## Before & After Audio/Video Demo

**Before — Raw Innocent Footage (`5.6 MB`)**

https://github.com/user-attachments/assets/4e1a65da-45c0-46b9-914b-3380278e3ec8

> [!CAUTION]
> **VOLUME WARNING**: Lower your volume **below 20%** before playing the second video — seriously.

**After — 1-Click UN Banned Crust (`231 KB`)**

https://github.com/user-attachments/assets/abb5f819-3689-4cb5-8d90-b4a622f6f593

---

## What's New in v2.4.0 — *Delayed Detonation & BG Invert*

- **`FUSE` Delayed Detonation (Pro Lab)**: Keep the first `N` seconds (`2s / 3s / 5s` or custom `0–60s`) 100% untouched original HD video & clean audio, then hard-cut straight into full crust at the exact drop point.
  - **Zero-Reencode Audio Fast-Path**: When only Audio Lab is active at `1.0x` speed, the video stream passes through via `-c:v copy` with zero quality loss (preserving native 4K/HDR).
  - **Clickless Splice & Drop-Centered 3s Preview**: Sample-accurate WAV concatenation with single-pass AAC encoding prevents splice clicks and drift, while 3-second previews automatically center on `1.5s clean -> 1.5s instant drop`.
- **Unified Single-Model Separation (`FULL MIX / VOCALS / BG`)**: Streamlined onto a single bundled **`Kim_Vocal_2` (UVR-MDX-NET)** ONNX model on `onnxruntime-directml` (NVIDIA/AMD/Intel GPU + automatic CPU fallback), shrinking the installer by ~7.5 MB while cleanly capturing laughter, shouts, and noisy real-world voices.
  - **`VOCALS` (`BG MIX`)**: Blow out or pitch-shift only the voices while keeping BGM and ambience crystal clear.
  - **`BG` (`VOCAL MIX`)**: Invert the chaos — destroy only the background audio while keeping human voices clean. Switching between `VOCALS` and `BG` shares the exact same local stem cache with zero re-inference.
- **2 New Hidden Synergies & `CRUSTY3` `ver=2`**: Added **`★ CURSED SOUNDTRACK`** (`BG` crust + clean vocals) and **`★ SLEEPER TRAP`** (`FUSE` delayed drop), with upgraded `CRUSTY3` short codes that stay 100% backward-compatible with `v2.2` and `v2.3`.

---

## Alchemy Lab & Hardware Cockpit

### 1. Dual A/V Hardware Cockpit (`820×720` Pro Lab)
- **Left Dual Monitor Stack**: Permanently pairs a **16:9 CRT Video Monitor** (with *Hold for Original* & 3s video preview) above a live **Audio Oscilloscope** (automatically displays `NO VIDEO SIGNAL // AUDIO ONLY` for pure audio files).
- **Top 48px Geiger Telemetry Strip**: Combines the `1 2 3 | 4 5 6 | Ω` 7-step LED gauge, a clean single-line amber dot-matrix status screen (no empty checklist slots, no cold math multipliers — just serendipitous Easter-egg reveals), and a `CLARITY / CHARRED` analog needle that flags conflicting slider tracks in red when overcooked.
- **2 Flagship Achromatic Chassis**: Streamlined down to **Stealth Obsidian** (default) and **Retro Silver** (Braun-inspired light) via the dual-tone title-bar capsule, ensuring zero color clashes with amber/yellow/red hazard LEDs.

### 2. 3-Axis Alchemy Scoring & 7-Tier Hazard Scale
Instead of rewarding users for blindly slamming every slider to 100%, `CRUSTY LAB` evaluates `Chaos × Signal Integrity × Hidden Synergy`:
- **Brute-Force Cap (`LV.3 CYBERCAFE`)**: Single-track maxing hits a physical barrier at `3|4` on the LED gauge.
- **Mud-Collision Warning (`CHARRED`)**: Stacking destructive conflicts drops signal integrity and highlights offending tracks in thin red — without locking your freedom to export.
- **9 Hidden Physics & Meme Synergies**: Naturally discover combos like *Aspect Contrast*, *2006 Nokia Relic*, *Cybercafe Mic*, *Haunted CCTV*, *Temporal Fracture*, *Multi-Gen Buff*, *$2 Walmart Mic*, *Cursed Soundtrack*, and *Sleeper Trap* to reach **`LV.7 OMEGA · UN BANNED`** (`SEAL SPECIMEN`).

### 3. `CRUSTY3` Offline Short Codes & 3-Tier Specimen Cards
- **Zero-Server `CRUSTY3` Codes (`ver=2`)**: Sparse bit-packed Crockford Base32 codes with CRC-6 checksums, comment-section auto-extraction, Tagged / Mystery Patch / Raw copy modes, and non-blocking clipboard auto-sniff on window focus (now encodes `VOCALS`/`BG` & `FUSE` timers, fully backward-compatible with `CRUSTY2` and `v2.2`/`v2.3`).
- **Collectible `1080×1440` PNG Export Cards**: Every export slides out a physical-style card complete with coarse retro-pixel QR code — B&W serrated thermal receipt (`LV.1–4`), safety-yellow biohazard tag (`LV.5–6`), and matte black-gold riveted collector plate (`LV.7 OMEGA`).

---

## Core Engine & Features

- **100% Offline & Private**: Bundled FFmpeg + bundled `Kim_Vocal_2` ONNX separation model + pure local processing. No uploads, no accounts, no telemetry.
- **Strictly Decoupled Audio & Video**:
  - **Normal Mode (`460×700`)**: 24 one-click audio presets + 6 video presets + standalone `REVERSE` + Random + Private Recipes.
  - **Pro Lab (`820×720`)**: Selective Stem Target (`FULL MIX / VOCALS / BG` + dynamic `BG MIX` / `VOCAL MIX`), `FUSE` Delayed Detonation (`0–60s`), full DSP rack (Gain, Bass, Pitch, Speed, Treble, Crush, Echo, Tremolo, Pan, Lowpass `250–20000 Hz`, Phase Flip), and video shredder rack (Saturation, Contrast & Burn, Pixelate, FPS Drop, Bitrate Starve, Blur, Wide Stretch, Alien Hue, RGB Glitch, Cursed Invert).
- **Audio & Video Guardrails**: Float-headroom explicit hard-clipper before DC-blocking 35 Hz HPF + speaker-safe limiter, freedom-preserving `Wide Stretch` (`>=64px` even crash floor), and seamless 3-stage chunked reverse for `>30s` media.
- **Multi-Gen Buff Stacking**: Click *Stack More Buffs* to re-fry outputs (`_CRUSTY` → `_BUFFx2` → `_BUFFx3`) with collision-safe filenames.
- **7 Languages**: `EN` (default), `中文`, `日本語`, `한국어`, `ES`, `RU`, `PT-BR` with live hot-switching.

---

## Download (Windows 64-bit)

| Package | Size | Description |
| :--- | :---: | :--- |
| [**`CRUSTY_LAB_v2.4_Setup.exe`**](https://github.com/SelenWorks/crusty-lab/releases/latest) | 235.6 MB | Recommended installer with FFmpeg & offline `Kim_Vocal_2` ONNX model included |
| [**`CRUSTY_LAB_v2.4_Win64_Portable.zip`**](https://github.com/SelenWorks/crusty-lab/releases/latest) | 316.2 MB | Zero-install portable archive — unzip & run |

> **SmartScreen note**: Because this is an unsigned indie open-source release, Windows may show a SmartScreen warning. Click **More info → Run anyway**, or build from source below.

---

## Run from Source

```bash
git clone https://github.com/SelenWorks/crusty-lab.git
cd crusty-lab
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

---

## License

Released under the [MIT License](LICENSE). Third-party notices (including bundled FFmpeg and ONNX models) are listed in [`THIRD_PARTY_LICENSES.txt`](THIRD_PARTY_LICENSES.txt).

<div align="center">
  <sub>Built with craft and chaos by <a href="https://github.com/SelenWorks">SelenWorks</a> · CRUSTY LAB v2.4</sub>
</div>
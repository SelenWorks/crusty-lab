# -*- coding: utf-8 -*-
"""
CRUSTY LAB // 包浆音效厂 v2.0
Core FFmpeg/FFprobe Engine:
- 24 Exact Audio Presets (0 video side-effects except 1.5x chipmunk & 0.65x slowed doom time-sync)
- Independent Audio/A+V Reverse with >60s RAM protection
- Audio Lab (10 parameters with multi-stage atempo & real WAV peak envelope preview)
- Video Quick Ruin (Deep Fry, Bilinear+Boxblur Vaseline Blur, Nearest-Neighbor Pixelate)
- Video Shredder (Deep Fry, Bitrate Starve, FPS Drop, Stretch, Hue, RGB Glitch, Invert, Flip + live single-frame preview)
- Portrait rotation-safe re-encoding, -(2)/-(3) non-overwrite, 260-char path guard, temp/<pid> janitor, and live abortable Popen progress.
"""

from __future__ import annotations

import ctypes
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import uuid
import wave
from typing import Any, Callable, Optional

from user_store import get_exe_dir, get_resource_path, upgrade_legacy_video_params

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
ILLEGAL_FILENAME_RE = re.compile(r'[\\/:*?"<>|\r\n\t]+')
BUFF_SUFFIX_RE = re.compile(r"_(?:CRUSTY|BUFFx(\d+))(?:\s*\(\d+\))?$", re.IGNORECASE)
CRUSTY_TMP_MARKER = "_crusty_tmp"

AUDIO_EXTENSIONS = {
    ".mp3",
    ".wav",
    ".m4a",
    ".flac",
    ".aac",
    ".ogg",
    ".opus",
    ".wma",
}

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".webm",
    ".avi",
    ".flv",
    ".wmv",
    ".m4v",
    ".ts",
    ".3gp",
    ".mpeg",
    ".mpg",
}

AUDIO_CATEGORIES = ["boom", "voice", "ruin", "cursed", "mylab"]

# 24 Exact v2.0 Audio Presets (Redline #1: NO 8-bit crush; Redline #4: NO sneaky video filters!)
AUDIO_PRESETS: list[dict[str, Any]] = [
    # ---- 1. BOOM (核爆) ----
    {
        "id": "earrape",
        "category": "boom",
        "suffix": "EARRAPE",
        "af_tpl": "bass=g=14:f=110:w=0.6,volume=24dB,asoftclip=type=hard",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 58,
    },
    {
        "id": "deep_fried",
        "category": "boom",
        "suffix": "DEEPFRIED",
        "af_tpl": "bass=g=20:f=100,acompressor=threshold=-18dB:ratio=8:attack=5:release=60,volume=28dB,asoftclip=type=hard,acrusher=bits=6:mode=log:samples=4,lowpass=f=2800",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 64,
    },
    {
        "id": "megaphone",
        "category": "boom",
        "suffix": "MEGAPHONE",
        "af_tpl": "highpass=f=550,highpass=f=550,lowpass=f=2800,volume=16dB,asoftclip=type=hard,highpass=f=480,aecho=0.8:0.7:90:0.35",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 50,
    },
    {
        "id": "sub_quake",
        "category": "boom",
        "suffix": "SUBQUAKE",
        "af_tpl": "bass=g=28:f=55:w=0.8,lowpass=f=4500,volume=14dB,asoftclip=type=hard",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 60,
    },
    {
        "id": "emp_rip",
        "category": "boom",
        "suffix": "EMPRIP",
        "af_tpl": "volume=22dB,asoftclip=type=hard,acrusher=level_in=4:level_out=1:bits=4:mode=log:aa=0,treble=g=10:f=5000",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 72,
    },
    {
        "id": "thermonuclear",
        "category": "boom",
        "suffix": "THERMONUCLEAR",
        "af_tpl": "bass=g=26:f=95,treble=g=10:f=3500,volume=36dB,asoftclip=type=hard,acrusher=bits=4:mode=log:samples=6",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 92,
    },
    # ---- 2. VOICE (变声) ----
    {
        "id": "minion_1x",
        "category": "voice",
        "suffix": "MINION",
        "af_tpl": "asetrate={sr}*1.45,aresample={sr},atempo=0.6897",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 22,
    },
    {
        "id": "demon_1x",
        "category": "voice",
        "suffix": "DEMON",
        "af_tpl": "asetrate={sr}*0.68,aresample={sr},atempo=1.4706,bass=g=10:f=90",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 28,
    },
    {
        "id": "hell_choir",
        "category": "voice",
        "suffix": "HELLCHOIR",
        "af_tpl": "asetrate={sr}*0.72,aresample={sr},atempo=1.3889,aecho=0.8:0.88:60|90:0.5|0.4,bass=g=12:f=80",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 34,
    },
    {
        "id": "chipmunk_15x",
        "category": "voice",
        "suffix": "CHIPMUNK15X",
        "af_tpl": "asetrate={sr}*1.5,aresample={sr}",
        "sync_vf": "setpts=PTS/1.5",
        "speed_factor": 1.5,
        "danger": 26,
    },
    {
        "id": "slowed_doom",
        "category": "voice",
        "suffix": "SLOWDOOM",
        "af_tpl": "asetrate={sr}*0.65,aresample={sr},aecho=0.8:0.85:180:0.35",
        "sync_vf": "setpts=PTS/0.65",
        "speed_factor": 0.65,
        "danger": 30,
    },
    {
        "id": "cyborg_voice",
        "category": "voice",
        "suffix": "CYBORG",
        "af_tpl": "flanger=delay=8:depth=4:regen=50:speed=4,highpass=f=300,lowpass=f=4200,aecho=0.8:0.8:15:0.6",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 28,
    },
    # ---- 3. RUIN (劣化 — strictly 6 presets) ----
    {
        "id": "nokia_3g",
        "category": "ruin",
        "suffix": "NOKIA3G",
        "af_tpl": "highpass=f=500,lowpass=f=2400,aresample=8000,aresample=48000,volume=8dB,asoftclip=type=hard,volume=-4dB",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 35,
    },
    {
        "id": "bad_bt",
        "category": "ruin",
        "suffix": "BADBT",
        "af_tpl": "highpass=f=300,lowpass=f=4500,acrusher=bits=5:mode=log:aa=0:samples=8,volume=6dB,asoftclip=type=hard,volume=-2dB",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 30,
    },
    {
        "id": "bathroom",
        "category": "ruin",
        "suffix": "BATHROOM",
        "af_tpl": "aecho=0.8:0.85:35|70|110:0.55|0.4|0.25,highpass=f=200,lowpass=f=5000",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 22,
    },
    {
        "id": "cathedral",
        "category": "ruin",
        "suffix": "CATHEDRAL",
        "af_tpl": "aecho=0.8:0.9:220|440|660:0.6|0.45|0.3",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 24,
    },
    {
        "id": "underwater",
        "category": "ruin",
        "suffix": "UNDERWATER",
        "af_tpl": "lowpass=f=480,aecho=0.8:0.7:80:0.3,tremolo=f=2.5:d=0.35",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 25,
    },
    {
        "id": "box_fan",
        "category": "ruin",
        "suffix": "BOXFAN",
        "af_tpl": "tremolo=f=18:d=0.85,bass=g=8:f=100",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 28,
    },
    # ---- 4. CURSED (整蛊) ----
    {
        "id": "panic_3d",
        "category": "cursed",
        "suffix": "PANIC3D",
        "af_tpl": "apulsator=mode=sine:hz=2.8:amount=1",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 36,
    },
    {
        "id": "alien_tape",
        "category": "cursed",
        "suffix": "ALIENTAPE",
        "af_tpl": "vibrato=f=6.5:d=0.85,flanger=delay=12:depth=6:speed=1.5",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 38,
    },
    {
        "id": "broken_dac",
        "category": "cursed",
        "suffix": "BROKENDAC",
        "af_tpl": "acrusher=level_in=6:level_out=1:bits=3:samples=12:mode=log:aa=0,tremolo=f=14:d=0.6,alimiter=limit=0.98",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 68,
    },
    {
        "id": "brain_itch",
        "category": "cursed",
        "suffix": "BRAINITCH",
        "af_tpl": "aformat=channel_layouts=stereo,pan=stereo|c0=c0|c1=-1*c1,apulsator=mode=sine:hz=0.8:amount=0.85",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 45,
    },
    {
        "id": "tinnitus",
        "category": "cursed",
        "suffix": "TINNITUS",
        "af_tpl": "equalizer=f=4800:width_type=q:w=4:g=22,highpass=f=600,volume=6dB,alimiter=limit=0.95",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 62,
    },
    {
        "id": "sickness",
        "category": "cursed",
        "suffix": "SICKNESS",
        "af_tpl": "vibrato=f=1.2:d=0.9,apulsator=mode=sine:hz=0.45:amount=0.95,aecho=0.8:0.8:150:0.4",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 44,
    },
]

AUDIO_PRESET_MAP: dict[str, dict[str, Any]] = {p["id"]: p for p in AUDIO_PRESETS}

DEFAULT_AUDIO_LAB: dict[str, Any] = {
    "gain": 0.0,         # -20 ~ +60 dB
    "bass": 0.0,         # -20 ~ +40 dB
    "pitch": 1.0,        # 0.50 ~ 2.00x
    "speed": 1.0,        # 0.50 ~ 2.00x
    "treble": 0.0,       # -30 ~ +35 dB
    "lowpass": 20000,    # 250 ~ 20000 Hz (20000 = full-band neutral)
    "crush": 0.0,        # 0 ~ 100 %
    "echo": 0.0,         # 0 ~ 1000 ms
    "tremolo": 0.0,      # 0 ~ 40 Hz
    "pan": 0.0,          # 0 ~ 15 Hz
    "phase_flip": False, # bool
}

DEFAULT_VIDEO_PARAMS: dict[str, Any] = {
    # 4 Primary Parameters
    "saturation": 0.0,       # -100 ~ +100 % (0 = neutral; <0 desaturate; >0 neon boost)
    "contrast_burn": 0.0,    # 0 ~ 100 % (contrast + crispy burn)
    "pixelate": 0.0,         # 0 ~ 100 % (nearest-neighbor mosaic)
    "fps_drop": 0.0,         # 0 ~ 100 % (choppy frame drop)
    # 6 Advanced Parameters
    "bitrate_starve": 0.0,   # 0 ~ 100 % (H.264 macroblock starvation)
    "blur": 0.0,             # 0 ~ 100 % (smooth bilinear + boxblur)
    "wide_stretch": 0.0,     # 0 ~ 100 % (horizontal thicc squish)
    "alien_hue": 0.0,        # 0 ~ 100 % (alien skin hue shift)
    "rgb_glitch": 0.0,       # 0 ~ 100 % (chromatic channel shift + ghost trail)
    "cursed_invert": False,  # bool (negative X-ray invert)
}

# Aliases kept for bootstrap/caller compatibility
DEFAULT_SHREDDER: dict[str, Any] = dict(DEFAULT_VIDEO_PARAMS)
DEFAULT_QUICK_RUIN: dict[str, Any] = dict(DEFAULT_VIDEO_PARAMS)

# 6 One-Click Normal Video Presets (4 Re-mapped Classics + 2 New Signature Styles)
VIDEO_PRESETS: list[dict[str, Any]] = [
    {
        "id": "light",
        "danger": 20,
        "params": {
            "saturation": 28.0,
            "contrast_burn": 24.0,
            "pixelate": 16.0,
            "fps_drop": 0.0,
            "bitrate_starve": 22.0,
            "blur": 14.0,
            "wide_stretch": 0.0,
            "alien_hue": 0.0,
            "rgb_glitch": 0.0,
            "cursed_invert": False,
        },
    },
    {
        "id": "patina",
        "danger": 45,
        "params": {
            "saturation": 64.0,
            "contrast_burn": 58.0,
            "pixelate": 34.0,
            "fps_drop": 24.0,
            "bitrate_starve": 52.0,
            "blur": 26.0,
            "wide_stretch": 0.0,
            "alien_hue": 14.0,
            "rgb_glitch": 18.0,
            "cursed_invert": False,
        },
    },
    {
        "id": "mosaic",
        "danger": 48,
        "params": {
            "saturation": 38.0,
            "contrast_burn": 36.0,
            "pixelate": 84.0,
            "fps_drop": 18.0,
            "bitrate_starve": 42.0,
            "blur": 8.0,
            "wide_stretch": 0.0,
            "alien_hue": 0.0,
            "rgb_glitch": 0.0,
            "cursed_invert": False,
        },
    },
    {
        "id": "disaster",
        "danger": 82,
        "params": {
            "saturation": 86.0,
            "contrast_burn": 84.0,
            "pixelate": 76.0,
            "fps_drop": 64.0,
            "bitrate_starve": 88.0,
            "blur": 64.0,
            "wide_stretch": 24.0,
            "alien_hue": 0.0,
            "rgb_glitch": 36.0,
            "cursed_invert": False,
        },
    },
    {
        "id": "nokia_2008",
        "danger": 56,
        "params": {
            "saturation": -26.0,
            "contrast_burn": 28.0,
            "pixelate": 38.0,
            "fps_drop": 84.0,
            "bitrate_starve": 84.0,
            "blur": 18.0,
            "wide_stretch": 0.0,
            "alien_hue": 0.0,
            "rgb_glitch": 0.0,
            "cursed_invert": False,
        },
    },
    {
        "id": "cctv_ghost",
        "danger": 60,
        "params": {
            "saturation": -68.0,
            "contrast_burn": 76.0,
            "pixelate": 20.0,
            "fps_drop": 74.0,
            "bitrate_starve": 58.0,
            "blur": 46.0,
            "wide_stretch": 0.0,
            "alien_hue": 26.0,
            "rgb_glitch": 24.0,
            "cursed_invert": False,
        },
    },
]

VIDEO_PRESET_MAP: dict[str, dict[str, Any]] = {vp["id"]: vp for vp in VIDEO_PRESETS}


# ==============================================================================
# Binary Discovery & Multi-Instance temp/<pid>/ Janitor
# ==============================================================================

def find_binaries(custom_dir: Optional[str] = None) -> dict[str, Any]:
    """Locate ffmpeg.exe and ffprobe.exe (prioritizing app directory, then sys._MEIPASS, then PATH)."""
    base_dir = custom_dir if custom_dir else get_exe_dir()
    meipass = get_resource_path("")

    ffmpeg_path: Optional[str] = None
    ffmpeg_source = "missing"

    loc_ff = os.path.join(base_dir, "ffmpeg.exe")
    mei_ff = os.path.join(meipass, "ffmpeg.exe")
    path_ff = shutil.which("ffmpeg")

    if os.path.isfile(loc_ff):
        ffmpeg_path, ffmpeg_source = os.path.abspath(loc_ff), "local"
    elif os.path.isfile(mei_ff):
        ffmpeg_path, ffmpeg_source = os.path.abspath(mei_ff), "bundled"
    elif path_ff and os.path.isfile(path_ff):
        ffmpeg_path, ffmpeg_source = os.path.abspath(path_ff), "path"

    ffprobe_path: Optional[str] = None
    loc_fp = os.path.join(base_dir, "ffprobe.exe")
    mei_fp = os.path.join(meipass, "ffprobe.exe")
    path_fp = shutil.which("ffprobe")

    if os.path.isfile(loc_fp):
        ffprobe_path = os.path.abspath(loc_fp)
    elif os.path.isfile(mei_fp):
        ffprobe_path = os.path.abspath(mei_fp)
    elif ffmpeg_path and os.path.isfile(os.path.join(os.path.dirname(ffmpeg_path), "ffprobe.exe")):
        ffprobe_path = os.path.join(os.path.dirname(ffmpeg_path), "ffprobe.exe")
    elif path_fp and os.path.isfile(path_fp):
        ffprobe_path = os.path.abspath(path_fp)

    return {
        "ffmpeg": ffmpeg_path,
        "ffprobe": ffprobe_path,
        "source": ffmpeg_source,
        "ready": bool(ffmpeg_path),
    }


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        try:
            code = ctypes.c_ulong(0)
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == STILL_ACTIVE
            return False
        finally:
            kernel32.CloseHandle(handle)
    else:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


def get_temp_root() -> str:
    root = os.path.join(get_exe_dir(), "temp")
    os.makedirs(root, exist_ok=True)
    return root


def get_pid_temp_dir() -> str:
    d = os.path.join(get_temp_root(), str(os.getpid()))
    os.makedirs(d, exist_ok=True)
    return d


def _safe_remove_path(target: str) -> None:
    if not target:
        return
    try:
        if os.path.isdir(target) and not os.path.islink(target):
            shutil.rmtree(target, ignore_errors=True)
        elif os.path.exists(target):
            os.remove(target)
    except OSError:
        pass


def sweep_crusty_temp_remnants(directories: list[str]) -> None:
    """Silently clean power-loss `*_crusty_tmp*` files/dirs across temp/output directories."""
    seen: set[str] = set()
    for d in directories:
        if not d:
            continue
        norm_d = os.path.abspath(d)
        if norm_d.lower() in seen or not os.path.isdir(norm_d):
            continue
        seen.add(norm_d.lower())
        try:
            for entry in os.listdir(norm_d):
                if CRUSTY_TMP_MARKER in entry:
                    _safe_remove_path(os.path.join(norm_d, entry))
        except OSError:
            pass


def get_system_fallback_temp_dir() -> str:
    d = os.path.join(tempfile.gettempdir(), "CrustyLabTemp")
    os.makedirs(d, exist_ok=True)
    return d


def init_temp_janitor(extra_scan_dirs: Optional[list[str]] = None) -> str:
    """Clean orphan temp/<dead_pid> folders & *_crusty_tmp* remnants asynchronously on startup, and warm HAS_ZSCALE."""
    root = get_temp_root()
    my_pid = os.getpid()
    try:
        for entry in os.listdir(root):
            full = os.path.join(root, entry)
            if os.path.isdir(full) and entry.isdigit():
                pid = int(entry)
                if pid != my_pid and not _is_pid_alive(pid):
                    shutil.rmtree(full, ignore_errors=True)
            elif CRUSTY_TMP_MARKER in entry or entry.startswith("err_"):
                _safe_remove_path(full)
    except Exception:
        pass
    scan_targets = [get_system_fallback_temp_dir()] + (extra_scan_dirs or [])
    threading.Thread(target=sweep_crusty_temp_remnants, args=(scan_targets,), daemon=True).start()
    start_async_zscale_probe()
    return get_pid_temp_dir()


# ==============================================================================
# Async `zscale` Capability Probe & Deadlock-Free SubprocessManager
# ==============================================================================

_ZSCALE_LOCK = threading.Lock()
_ZSCALE_EVENT = threading.Event()
HAS_ZSCALE: Optional[bool] = None
HAS_ASOFTCLIP: Optional[bool] = None
_ZSCALE_THREAD_STARTED = False


def _probe_zscale_worker() -> None:
    global HAS_ZSCALE, HAS_ASOFTCLIP
    detected_zscale = False
    detected_asoftclip = False
    try:
        bins = find_binaries()
        ff = bins.get("ffmpeg")
        if ff:
            proc = subprocess.run(
                [ff, "-hide_banner", "-filters"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
                timeout=25,
            )
            if proc.returncode == 0 and proc.stdout:
                detected_zscale = bool(re.search(r"\bzscale\b", proc.stdout))
                detected_asoftclip = bool(re.search(r"\basoftclip\b", proc.stdout))
    except Exception:
        detected_zscale = False
        detected_asoftclip = False
    with _ZSCALE_LOCK:
        HAS_ZSCALE = detected_zscale
        HAS_ASOFTCLIP = detected_asoftclip
        _ZSCALE_EVENT.set()


def start_async_zscale_probe() -> None:
    global _ZSCALE_THREAD_STARTED
    with _ZSCALE_LOCK:
        if _ZSCALE_THREAD_STARTED:
            return
        _ZSCALE_THREAD_STARTED = True
    threading.Thread(target=_probe_zscale_worker, daemon=True).start()


def has_zscale() -> bool:
    start_async_zscale_probe()
    _ZSCALE_EVENT.wait(timeout=25.0)
    return bool(HAS_ZSCALE)


def has_asoftclip() -> bool:
    start_async_zscale_probe()
    _ZSCALE_EVENT.wait(timeout=25.0)
    return bool(HAS_ASOFTCLIP)


def _hard_clip_filter() -> str:
    return "asoftclip=type=hard" if has_asoftclip() else "acrusher=bits=5:mode=log:aa=0"


def read_error_log_tail(log_path: str, max_lines: int = 10) -> str:
    if not log_path or not os.path.isfile(log_path):
        return ""
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as fp:
            lines = [ln.rstrip() for ln in fp.readlines() if ln.strip()]
        return "\n".join(lines[-max_lines:])
    except OSError:
        return ""


class SubprocessManager:
    """
    Unified deadlock-free, zero-zombie FFmpeg process supervisor:
    - Enforces list-only `shell=False` + `CREATE_NO_WINDOW`
    - Redirects `stderr` to `err_<uuid>.log` (NEVER pairs `stderr=PIPE` with `stdout=PIPE`)
    - Tracks all active processes and executes `proc.kill(); proc.wait(timeout=2)` before cleaning temp files
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.active_procs: dict[int, dict[str, Any]] = {}

    def register(
        self,
        proc: subprocess.Popen[Any],
        category: str,
        err_fp: Optional[Any] = None,
        err_log_path: Optional[str] = None,
        cleanup_paths: Optional[list[str]] = None,
    ) -> int:
        key = id(proc)
        with self._lock:
            self.active_procs[key] = {
                "proc": proc,
                "category": category,
                "err_fp": err_fp,
                "err_log_path": err_log_path,
                "cleanup_paths": list(cleanup_paths or []),
                "killed_by_manager": False,
            }
        return key

    def was_killed(self, key: int) -> bool:
        with self._lock:
            entry = self.active_procs.get(key)
            return bool(entry and entry.get("killed_by_manager"))

    def unregister(self, key: int, remove_err_log: bool = True) -> None:
        with self._lock:
            entry = self.active_procs.pop(key, None)
        if not entry:
            return
        err_fp = entry.get("err_fp")
        if err_fp is not None:
            try:
                err_fp.close()
            except Exception:
                pass
        if remove_err_log and entry.get("err_log_path"):
            _safe_remove_path(entry["err_log_path"])

    def kill_procs(self, category: Optional[str] = None) -> int:
        with self._lock:
            targets = [
                (k, v)
                for k, v in list(self.active_procs.items())
                if category is None or v.get("category") == category
            ]
            for _k, v in targets:
                v["killed_by_manager"] = True

        killed_count = 0
        for key, entry in targets:
            proc: subprocess.Popen[Any] = entry["proc"]
            if proc.poll() is None:
                try:
                    proc.kill()
                    killed_count += 1
                except OSError:
                    pass
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
            err_fp = entry.get("err_fp")
            if err_fp is not None:
                try:
                    err_fp.close()
                except Exception:
                    pass
            for cp in entry.get("cleanup_paths") or []:
                _safe_remove_path(cp)
            if entry.get("err_log_path"):
                _safe_remove_path(entry["err_log_path"])
            with self._lock:
                self.active_procs.pop(key, None)
        return killed_count

    def kill_all_procs(self) -> int:
        return self.kill_procs(category=None)

    def run_logged(
        self,
        cmd: list[str],
        category: str = "preview",
        timeout: Optional[float] = 15.0,
        cleanup_paths: Optional[list[str]] = None,
        on_stdout_line: Optional[Callable[[str], None]] = None,
        abort_check: Optional[Callable[[], bool]] = None,
    ) -> dict[str, Any]:
        if not isinstance(cmd, list):
            raise TypeError("SubprocessManager strictly requires list args (shell=False)")

        pid_dir = get_pid_temp_dir()
        err_log_path = os.path.join(pid_dir, f"err_{uuid.uuid4().hex[:10]}.log")
        err_fp = open(err_log_path, "w", encoding="utf-8", errors="replace")

        proc: Optional[subprocess.Popen[Any]] = None
        reg_key: Optional[int] = None
        timed_out = False

        try:
            if abort_check and abort_check():
                err_fp.close()
                _safe_remove_path(err_log_path)
                return {"ok": False, "cancelled": True, "returncode": -1, "error_tail": ""}

            proc = subprocess.Popen(
                cmd,
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if on_stdout_line is not None else subprocess.DEVNULL,
                stderr=err_fp,
                bufsize=1 if on_stdout_line is not None else -1,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            reg_key = self.register(
                proc=proc,
                category=category,
                err_fp=err_fp,
                err_log_path=err_log_path,
                cleanup_paths=cleanup_paths,
            )

            if abort_check and abort_check():
                self.kill_procs(category=category)
                return {"ok": False, "cancelled": True, "returncode": -1, "error_tail": ""}

            if on_stdout_line is not None and proc.stdout is not None:
                start_t = time.monotonic()
                while True:
                    raw_line = proc.stdout.readline()
                    if not raw_line:
                        break
                    if abort_check and abort_check():
                        try:
                            proc.kill()
                            proc.wait(timeout=2.0)
                        except Exception:
                            pass
                        break
                    if timeout is not None and (time.monotonic() - start_t) > timeout:
                        timed_out = True
                        try:
                            proc.kill()
                            proc.wait(timeout=2.0)
                        except Exception:
                            pass
                        break
                    on_stdout_line(raw_line.strip())
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    proc.kill()
                    proc.wait(timeout=2.0)
            else:
                try:
                    proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    try:
                        proc.kill()
                    except OSError:
                        pass
                    try:
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass

            try:
                err_fp.flush()
                err_fp.close()
            except Exception:
                pass

            was_killed = (reg_key is not None and self.was_killed(reg_key)) or bool(abort_check and abort_check())
            err_tail = read_error_log_tail(err_log_path, max_lines=10)

            if timed_out:
                for cp in cleanup_paths or []:
                    _safe_remove_path(cp)
                return {
                    "ok": False,
                    "timed_out": True,
                    "cancelled": False,
                    "returncode": -9,
                    "error_tail": err_tail or f"Process timed out after {timeout}s",
                }

            if was_killed:
                for cp in cleanup_paths or []:
                    _safe_remove_path(cp)
                return {
                    "ok": False,
                    "timed_out": False,
                    "cancelled": True,
                    "returncode": proc.returncode if proc else -1,
                    "error_tail": err_tail,
                }

            rc = proc.returncode if proc is not None else -1
            if rc != 0:
                for cp in cleanup_paths or []:
                    _safe_remove_path(cp)
                return {
                    "ok": False,
                    "timed_out": False,
                    "cancelled": False,
                    "returncode": rc,
                    "error_tail": err_tail or f"FFmpeg exited with code {rc}",
                }

            return {
                "ok": True,
                "timed_out": False,
                "cancelled": False,
                "returncode": 0,
                "error_tail": "",
            }
        finally:
            try:
                err_fp.close()
            except Exception:
                pass
            if reg_key is not None:
                self.unregister(reg_key, remove_err_log=True)
            else:
                _safe_remove_path(err_log_path)


PROC_MANAGER = SubprocessManager()


# ==============================================================================
# Same-Drive Atomic Output Workspace, Disk Precheck, & Buff-Stack Namer
# ==============================================================================

def get_windows_desktop_dir() -> str:
    """Resolve user's true Windows Desktop path (supports drive-redirected Desktops)."""
    override = os.environ.get("CRUSTY_DESKTOP_OVERRIDE")
    if override and os.path.isdir(override):
        return os.path.abspath(override)
    if os.name == "nt":
        try:
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(0, 0x0010, 0, 0, buf) == 0 and buf.value:
                if os.path.isdir(buf.value):
                    return os.path.abspath(buf.value)
        except Exception:
            pass
    fallback = os.path.join(os.path.expanduser("~"), "Desktop")
    return os.path.abspath(fallback if os.path.isdir(fallback) else os.path.expanduser("~"))


def _is_directory_writable(dir_path: str) -> bool:
    if not dir_path or not os.path.isdir(dir_path):
        return False
    probe_file = os.path.join(dir_path, f".{uuid.uuid4().hex[:8]}{CRUSTY_TMP_MARKER}.probe")
    try:
        with open(probe_file, "wb") as fp:
            fp.write(b"1")
        os.remove(probe_file)
        return True
    except OSError:
        _safe_remove_path(probe_file)
        return False


def prepare_export_workspace(
    input_path: str,
    input_size: int,
    is_audio_only: bool,
    is_long_reverse: bool = False,
    custom_out_dir: Optional[str] = None,
    force_readonly_test: bool = False,
    min_free_override_bytes: Optional[int] = None,
) -> dict[str, Any]:
    """
    Prepare same-drive hidden temp file path, read-only Desktop fallback, and disk free-space guard.
    - Required free space: `max(200MB, input_size * (2.0 if is_long_reverse else 1.5))`
    - When target folder is writable: temp file is `.<uuid>_crusty_tmp.mp4` inside target folder (0ms `os.replace`)
    - When target folder is read-only: renders inside system temp and finalizes onto user's Desktop
    """
    norm_in = os.path.abspath(input_path)
    desired_dir = (
        os.path.abspath(custom_out_dir)
        if (custom_out_dir and os.path.isdir(custom_out_dir))
        else os.path.dirname(norm_in)
    )
    out_ext = ".mp3" if is_audio_only else ".mp4"
    uid = uuid.uuid4().hex[:10]

    writable = (not force_readonly_test) and _is_directory_writable(desired_dir)
    if writable:
        final_dir = desired_dir
        temp_work_dir = desired_dir
        readonly_fallback = False
    else:
        final_dir = get_windows_desktop_dir()
        os.makedirs(final_dir, exist_ok=True)
        temp_work_dir = get_system_fallback_temp_dir()
        readonly_fallback = True

    mult = 2.0 if is_long_reverse else 1.5
    min_free_bytes = (
        int(min_free_override_bytes)
        if min_free_override_bytes is not None
        else max(200 * 1024 * 1024, int(max(0, input_size) * mult))
    )

    for check_dir in {temp_work_dir, final_dir}:
        try:
            free_bytes = shutil.disk_usage(check_dir).free
            if free_bytes < min_free_bytes:
                return {
                    "ok": False,
                    "reason": "disk_full",
                    "free_bytes": free_bytes,
                    "required_bytes": min_free_bytes,
                    "error": f"Insufficient disk space ({format_size(free_bytes)} free, {format_size(min_free_bytes)} required).",
                }
        except OSError:
            pass

    temp_out_path = os.path.join(temp_work_dir, f".{uid}{CRUSTY_TMP_MARKER}{out_ext}")
    temp_seg_dir = os.path.join(temp_work_dir, f".{uid}{CRUSTY_TMP_MARKER}_segs")
    return {
        "ok": True,
        "final_dir": final_dir,
        "temp_work_dir": temp_work_dir,
        "temp_out_path": temp_out_path,
        "temp_seg_dir": temp_seg_dir,
        "readonly_fallback": readonly_fallback,
        "out_ext": out_ext,
    }


def compute_v21_target_path(
    input_path: str,
    target_dir: str,
    is_audio_only: bool,
) -> str:
    """
    Incremental Buff-Stacking Namer + Anti-Overwrite Collision Guard:
    - First export: `stem_CRUSTY.mp4` (or `.mp3`)
    - Buff stacking (`_CRUSTY` or `_BUFFxN` in input stem): replaces suffix with `_BUFFx2`, `_BUFFx3`, ...
    - Guards against 260-char Windows MAX_PATH overflow
    - Never overwrites an existing file: appends `(1)`, `(2)`, ... if `target_path` already exists!
    """
    norm_in = os.path.abspath(input_path)
    os.makedirs(target_dir, exist_ok=True)
    out_ext = ".mp3" if is_audio_only else ".mp4"

    raw_stem, _ = os.path.splitext(os.path.basename(norm_in))
    clean_stem = sanitize_filename_token(raw_stem)

    m = BUFF_SUFFIX_RE.search(clean_stem)
    if m:
        base_root = clean_stem[: m.start()].rstrip(" _.") or "crusty"
        prev_num = int(m.group(1)) if m.group(1) else 1
        next_suffix = f"_BUFFx{prev_num + 1}"
    else:
        base_root = clean_stem
        next_suffix = "_CRUSTY"

    max_total_path = 242
    avail_for_root = max(16, max_total_path - len(target_dir) - 1 - len(next_suffix) - len(out_ext) - 6)
    if len(base_root) > avail_for_root:
        base_root = base_root[:avail_for_root].rstrip(" _.") or "crusty"

    base_name = f"{base_root}{next_suffix}"
    target_path = os.path.join(target_dir, f"{base_name}{out_ext}")

    # Anti-overwrite collision guard: append (1), (2), ... if target already exists
    dup_idx = 1
    while os.path.exists(target_path) or os.path.abspath(target_path).lower() == norm_in.lower():
        target_path = os.path.join(target_dir, f"{base_name}({dup_idx}){out_ext}")
        dup_idx += 1

    return target_path


def atomic_finalize_output(
    temp_out_path: str,
    input_path: str,
    target_dir: str,
    is_audio_only: bool,
) -> str:
    """Re-verify collision guard immediately before landing and perform 0ms same-drive `os.replace()`."""
    final_path = compute_v21_target_path(
        input_path=input_path,
        target_dir=target_dir,
        is_audio_only=is_audio_only,
    )
    try:
        os.replace(temp_out_path, final_path)
    except OSError:
        shutil.move(temp_out_path, final_path)
    return final_path


def cleanup_own_temp_dir() -> None:
    """Remove temp/<my_pid> cleanly on exit."""
    own = os.path.join(get_exe_dir(), "temp", str(os.getpid()))
    if os.path.isdir(own):
        shutil.rmtree(own, ignore_errors=True)
    # Remove parent temp/ if completely empty
    root = os.path.join(get_exe_dir(), "temp")
    if os.path.isdir(root):
        try:
            if not os.listdir(root):
                os.rmdir(root)
        except OSError:
            pass


# ==============================================================================
# Media Probing & Built-in 3s Demo Sample Generator
# ==============================================================================

def format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def format_mmss(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    m, s = divmod(sec, 60)
    return f"{m:02d}:{s:02d}"


def _parse_fps(r_frame_rate: str) -> float:
    if not r_frame_rate or r_frame_rate == "0/0":
        return 30.0
    try:
        if "/" in r_frame_rate:
            num, den = r_frame_rate.split("/", 1)
            d = float(den)
            if d > 0:
                val = float(num) / d
                if 1.0 <= val <= 240.0:
                    return round(val, 2)
        val = float(r_frame_rate)
        if 1.0 <= val <= 240.0:
            return round(val, 2)
    except Exception:
        pass
    return 30.0


def probe_media(file_path: str) -> dict[str, Any]:
    """
    Unified `ffprobe` security & metadata entry check (v2.1 Step 1.1):
    - Rejects directories, missing files, 0-byte files, unsupported extensions, and corrupted streamless files.
    - Extracts: `valid`, `error`, `has_video`, `has_audio`, `width`, `height`,
      `display_width`, `display_height`, `duration`, `fps`, `is_hdr`, `file_size`, `channels`, `sample_rate`.
    - Portrait rotation correction: swaps `display_width` and `display_height` when rotation is ±90° or 270°.
    - HDR recognition: marks `is_hdr = True` when `color_transfer` is `smpte2084` or `arib-std-b67`.
    """
    if not file_path:
        return {"valid": False, "ok": False, "reason": "empty", "error": "No file path provided"}

    norm_path = os.path.abspath(file_path)
    if os.path.isdir(norm_path):
        return {"valid": False, "ok": False, "reason": "is_directory", "error": "Directory drop is not supported"}
    if not os.path.isfile(norm_path):
        return {"valid": False, "ok": False, "reason": "not_found", "error": f"File not found: {norm_path}"}

    try:
        file_size = os.path.getsize(norm_path)
    except OSError as exc:
        return {"valid": False, "ok": False, "reason": "not_found", "error": str(exc)}

    if file_size <= 0:
        return {"valid": False, "ok": False, "reason": "zero_byte", "error": "File is empty (0 bytes)"}

    filename = os.path.basename(norm_path)
    stem, ext = os.path.splitext(filename)
    ext_lower = ext.lower()

    if ext_lower in AUDIO_EXTENSIONS:
        kind = "audio"
    elif ext_lower in VIDEO_EXTENSIONS:
        kind = "video"
    else:
        return {"valid": False, "ok": False, "reason": "bad_format", "error": f"Unsupported file extension: {ext}"}

    bins = find_binaries()
    ffprobe = bins["ffprobe"]
    if not ffprobe:
        return {"valid": False, "ok": False, "reason": "ffprobe_missing", "error": "ffprobe binary not found"}

    duration = 0.0
    has_video = False
    has_audio = False
    raw_w, raw_h = 0, 0
    rotation = 0
    fps = 30.0
    sample_rate = 44100
    channels = 2
    channel_layout = "stereo"
    is_hdr = False

    try:
        proc = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,duration,sample_rate,channels,channel_layout,color_transfer,tags:stream_side_data=rotation",
                "-of",
                "json",
                norm_path,
            ],
            shell=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            timeout=20,
        )
        if proc.returncode != 0 or not proc.stdout:
            err_msg = (proc.stderr or "Corrupted or unreadable media header").strip()[-300:]
            return {"valid": False, "ok": False, "reason": "corrupted", "error": err_msg}

        pdata = json.loads(proc.stdout)
        fmt = pdata.get("format", {})
        if fmt.get("duration"):
            try:
                duration = max(0.0, float(fmt["duration"]))
            except (TypeError, ValueError):
                duration = 0.0

        streams = pdata.get("streams", [])
        v_streams = [
            s for s in streams
            if s.get("codec_type") == "video"
            and s.get("codec_name") not in ("mjpeg", "png", "webp", "bmp")
        ]
        if kind == "video" and not v_streams:
            v_streams = [s for s in streams if s.get("codec_type") == "video"]

        a_streams = [s for s in streams if s.get("codec_type") == "audio"]
        has_video = (kind == "video") and len(v_streams) > 0
        has_audio = len(a_streams) > 0

        if not has_video and not has_audio:
            return {"valid": False, "ok": False, "reason": "corrupted", "error": "No valid audio or video stream found"}

        if v_streams and has_video:
            vs = v_streams[0]
            raw_w = int(vs.get("width") or 0)
            raw_h = int(vs.get("height") or 0)
            if raw_w <= 0 or raw_h <= 0:
                return {"valid": False, "ok": False, "reason": "corrupted", "error": "Invalid video dimensions"}
            fps = _parse_fps(str(vs.get("avg_frame_rate") if vs.get("avg_frame_rate") not in (None, "0/0") else vs.get("r_frame_rate", "30/1")))
            if duration <= 0.0 and vs.get("duration"):
                try:
                    duration = max(0.0, float(vs["duration"]))
                except (TypeError, ValueError):
                    pass

            ct = str(vs.get("color_transfer") or "").strip().lower()
            if ct in ("smpte2084", "arib-std-b67"):
                is_hdr = True

            tags = vs.get("tags") or {}
            if "rotate" in tags:
                try:
                    rotation = int(round(float(tags["rotate"])))
                except Exception:
                    pass
            for sd in vs.get("side_data_list") or []:
                if "rotation" in sd:
                    try:
                        rotation = int(round(float(sd["rotation"])))
                    except Exception:
                        pass

        if a_streams:
            ast = a_streams[0]
            asr = int(ast.get("sample_rate") or 44100)
            if 8000 <= asr <= 192000:
                sample_rate = asr
            channels = int(ast.get("channels") or 2)
            channel_layout = str(ast.get("channel_layout") or ("stereo" if channels == 2 else f"{channels}ch"))
            if duration <= 0.0 and ast.get("duration"):
                try:
                    duration = max(0.0, float(ast["duration"]))
                except (TypeError, ValueError):
                    pass
    except Exception as exc:
        return {"valid": False, "ok": False, "reason": "corrupted", "error": str(exc)[-300:]}

    if kind == "audio":
        has_video = False

    # Portrait rotation correction: ±90° or 270° swaps display_width and display_height
    rot_norm = abs(rotation) % 360
    if has_video and rot_norm in (90, 270):
        disp_w, disp_h = raw_h, raw_w
    else:
        disp_w, disp_h = raw_w, raw_h

    return {
        "valid": True,
        "ok": True,
        "error": "",
        "path": norm_path,
        "filename": filename,
        "stem": stem,
        "ext": ext_lower,
        "ext_badge": (ext_lower.lstrip(".") or "MEDIA").upper(),
        "kind": kind,
        "has_video": has_video,
        "has_audio": has_audio,
        "width": raw_w,
        "height": raw_h,
        "display_width": disp_w,
        "display_height": disp_h,
        "raw_width": raw_w,
        "raw_height": raw_h,
        "rotation": rotation,
        "fps": fps,
        "is_hdr": is_hdr,
        "sample_rate": sample_rate,
        "channels": channels,
        "channel_layout": channel_layout,
        "duration": round(duration, 3),
        "duration_mmss": format_mmss(duration),
        "file_size": file_size,
        "size_bytes": file_size,
        "size_text": format_size(file_size),
    }


inspect_input_file = probe_media


def generate_builtin_demo_clip() -> dict[str, Any]:
    """Generate a 3s retro testsrc2 + quirky synth MP4 into temp/<pid>/demo_sample.mp4 (0 static size)."""
    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    if not ffmpeg:
        return {"ok": False, "error": "FFmpeg missing"}

    demo_path = os.path.join(get_pid_temp_dir(), "demo_sample.mp4")
    if not os.path.isfile(demo_path) or os.path.getsize(demo_path) == 0:
        synth_expr = (
            "0.32*sin(2*PI*t*(220+110*mod(floor(t*4),4)))"
            "+0.20*sin(2*PI*t*440*(1+0.25*mod(floor(t*8),2)))"
            "+0.14*sin(2*PI*t*110)"
        )
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=duration=3:size=640x360:rate=24",
            "-f",
            "lavfi",
            "-i",
            f"aevalsrc='{synth_expr}':s=44100:d=3",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            demo_path,
        ]
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr[-300:]}

    return inspect_input_file(demo_path)


# ==============================================================================
# v2.1 Filter Chain Builders (9 Cliff-Edge Guardrails + Audio/Video Time-Sync)
# ==============================================================================

AUDIO_STEREO_NORM = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
ALIMITER_TAIL = "alimiter=limit=0.89:attack=5:release=50"
LOWPASS_MIN_HZ = 250
LOWPASS_DEFAULT_HZ = 20000
_LOWPASS_RE = re.compile(r"lowpass=f=(\d+(?:\.\d+)?)")
_AECHO_RE = re.compile(r"aecho=([^,]+)")
_ALIMITER_RE = re.compile(r",?alimiter=[^,]+")


def clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(val)))


def _build_atempo_chain(factor: float) -> list[str]:
    """Factor arbitrary tempo ratio into FFmpeg-legal [0.5, 2.0] atempo stages."""
    f = float(factor)
    if abs(f - 1.0) < 1e-4:
        return []
    stages: list[str] = []
    while f > 2.0:
        stages.append("atempo=2.0")
        f /= 2.0
    while f < 0.5:
        stages.append("atempo=0.5")
        f /= 0.5
    if abs(f - 1.0) >= 1e-4:
        stages.append(f"atempo={f:.4f}")
    return stages


def compute_effective_speed(
    requested_speed: float,
    duration: float,
    src_fps: float = 30.0,
    fps_drop_pct: float = 0.0,
) -> float:
    """
    Step 3.0 Unified Audio/Video Speed Pre-Calculation:
    - If `duration >= 1.5s`, clamps `effective_speed` so `duration / effective_speed >= 1.5s`.
    - If `duration < 1.5s` and acceleration would yield < 2 output frames, falls back to `1.0`.
    - Shared identically between audio `atempo` and video `setpts=PTS/{effective_speed}`.
    """
    req = float(requested_speed or 1.0)
    if abs(req - 1.0) <= 1e-4 or duration <= 0.0:
        return 1.0
    if duration >= 1.5:
        if req > 1.0 and (duration / req) < 1.5:
            return round(max(0.5, duration / 1.5), 4)
        return round(req, 4)
    if req > 1.0:
        out_dur = duration / req
        eff_fps = 4.0 if fps_drop_pct > 0.5 else max(3.0, src_fps)
        if (out_dur * eff_fps) < 2.0 or out_dur < 0.08:
            return 1.0
    return round(req, 4)


def _harden_preset_af_string(raw_af: str, pad_reverb_tail: bool = False) -> str:
    """Apply Step 3.2 guardrails (5.1->stereo head, lowpass>=250Hz, asoftclip fallback, DC highpass=35, aecho<=0.65, alimiter=0.89) to preset chain."""
    s = _ALIMITER_RE.sub("", raw_af).strip(",")

    if "asoftclip=" in s and not has_asoftclip():
        s = re.sub(r"asoftclip=[^,]+", "acrusher=bits=5:mode=log:aa=0", s)

    # Guardrail #7: Lowpass cutoff >= 250Hz
    def _clamp_lp(m: re.Match[str]) -> str:
        hz = max(float(LOWPASS_MIN_HZ), float(m.group(1)))
        return f"lowpass=f={int(round(hz))}"

    s = _LOWPASS_RE.sub(_clamp_lp, s)

    # Guardrail #8: Cap every aecho decay <= 0.65
    def _clamp_echo(m: re.Match[str]) -> str:
        parts = m.group(1).split(":")
        if len(parts) >= 4:
            decays = parts[3].split("|")
            clamped = "|".join(f"{min(0.65, float(d)):.2f}" for d in decays)
            parts[3] = clamped
        return "aecho=" + ":".join(parts)

    s = _AECHO_RE.sub(_clamp_echo, s)

    chain: list[str] = [AUDIO_STEREO_NORM]
    if pad_reverb_tail and "aecho=" in s:
        chain.append("apad=pad_dur=1.4")
    if s:
        chain.append(s)
    # Always strip post-clipping DC offset right before terminal limiter
    chain.append("highpass=f=35")
    chain.append(ALIMITER_TAIL)
    return ",".join(chain)


def sanitize_audio_lab(raw: Optional[dict[str, Any]]) -> dict[str, Any]:
    src = raw or {}
    lp_raw = src.get("lowpass", LOWPASS_DEFAULT_HZ)
    try:
        lp_num = float(lp_raw) if lp_raw is not None else float(LOWPASS_DEFAULT_HZ)
        lp_clean = int(round(clamp(lp_num, float(LOWPASS_MIN_HZ), float(LOWPASS_DEFAULT_HZ))))
    except (TypeError, ValueError):
        lp_clean = LOWPASS_DEFAULT_HZ

    return {
        "gain": round(clamp(src.get("gain", 0.0), -20.0, 60.0), 2),
        "bass": round(clamp(src.get("bass", 0.0), -20.0, 40.0), 2),
        "pitch": round(clamp(src.get("pitch", 1.0), 0.50, 2.00), 3),
        "speed": round(clamp(src.get("speed", 1.0), 0.50, 2.00), 3),
        "treble": round(clamp(src.get("treble", 0.0), -30.0, 35.0), 2),
        "lowpass": lp_clean,
        "crush": round(clamp(src.get("crush", 0.0), 0.0, 100.0), 1),
        "echo": round(clamp(src.get("echo", 0.0), 0.0, 1000.0), 1),
        "tremolo": round(clamp(src.get("tremolo", 0.0), 0.0, 40.0), 2),
        "pan": round(clamp(src.get("pan", 0.0), 0.0, 15.0), 2),
        "phase_flip": bool(src.get("phase_flip", False)),
    }


def is_audio_lab_active(lab: dict[str, Any]) -> bool:
    c = sanitize_audio_lab(lab)
    return (
        abs(c["gain"]) > 0.01
        or abs(c["bass"]) > 0.01
        or abs(c["pitch"] - 1.0) > 0.005
        or abs(c["speed"] - 1.0) > 0.005
        or abs(c["treble"]) > 0.01
        or int(c.get("lowpass", LOWPASS_DEFAULT_HZ)) < 19950
        or c["crush"] > 0.1
        or c["echo"] > 0.5
        or c["tremolo"] > 0.05
        or c["pan"] > 0.04
        or c["phase_flip"]
    )


def build_audio_lab_filters(
    lab_raw: dict[str, Any],
    sr: int = 48000,
    effective_speed: Optional[float] = None,
    pad_reverb_tail: bool = False,
) -> tuple[list[str], Optional[str], float]:
    """
    Build Audio Lab chain in strict physical order:
    `Front 5.1->48kHz Stereo -> EQ (lowpass>=250Hz) -> Gain (+hardclip if >6dB) / Bitcrush -> highpass=35 + aecho(<=0.65) + mod + atempo -> alimiter=0.89`
    """
    _ = sr  # Chain head normalizes all streams to 48000 Hz float stereo
    c = sanitize_audio_lab(lab_raw)
    eff_spd = float(effective_speed) if effective_speed is not None else float(c["speed"])
    pitch = float(c["pitch"])

    # 1. Front 5.1 -> 48kHz float stereo normalization
    af: list[str] = [AUDIO_STEREO_NORM]

    # 2. EQ Stage (Guardrail #7: lowpass >= 250Hz)
    if abs(c["bass"]) > 0.01:
        af.append(f"bass=g={c['bass']:.2f}:f=80:w=0.6")
    if abs(c["treble"]) > 0.01:
        af.append(f"treble=g={c['treble']:.2f}:f=3800")
    if int(c.get("lowpass", LOWPASS_DEFAULT_HZ)) < 19950:
        af.append(f"lowpass=f={max(LOWPASS_MIN_HZ, int(c['lowpass']))}")

    # 3. Gain (+ real hard-clip overdrive when gain > 6 dB) / Bitcrush Stage
    if abs(c["gain"]) > 0.01:
        af.append(f"volume={c['gain']:.2f}dB")
        if c["gain"] > 6.0:
            af.append(_hard_clip_filter())
    if c["crush"] > 0.1:
        t = c["crush"] / 100.0
        bits = round(16.0 - 13.0 * t, 2)
        samples = max(1, int(round(1.0 + 17.0 * t)))
        lvl_in = round(1.0 + 4.5 * t, 2)
        af.append(f"acrusher=level_in={lvl_in}:level_out=1:bits={bits}:samples={samples}:mode=log:aa=1")

    # 4. DC-offset highpass=35 + Reverb (<=0.65) + Modulation + Pitch/Effective-Speed atempo
    af.append("highpass=f=35")

    if c["echo"] >= 1.0:
        if pad_reverb_tail:
            af.append("apad=pad_dur=1.4")
        ms = max(1, min(1000, int(round(c["echo"]))))
        decay = round(min(0.65, 0.35 + 0.30 * (ms / 1000.0)), 2)
        af.append(f"aecho=0.8:0.78:{ms}:{decay:.2f}")

    if c["tremolo"] >= 0.1:
        hz = clamp(c["tremolo"], 0.1, 40.0)
        af.append(f"tremolo=f={hz:.2f}:d=0.8")

    if c["pan"] >= 0.05:
        hz = clamp(c["pan"], 0.05, 15.0)
        af.append(f"apulsator=mode=sine:hz={hz:.2f}:amount=0.95")

    if c["phase_flip"]:
        af.append("pan=stereo|c0=c0|c1=-1*c1")

    if abs(pitch - 1.0) > 0.005:
        af.append(f"asetrate=48000*{pitch:.4f},aresample=48000")
        af.extend(_build_atempo_chain(eff_spd / pitch))
    elif abs(eff_spd - 1.0) > 0.005:
        af.extend(_build_atempo_chain(eff_spd))

    # 5. Terminal Limiter (Guardrail #8)
    af.append(ALIMITER_TAIL)

    sync_vf = f"setpts=PTS/{eff_spd:.6f}" if abs(eff_spd - 1.0) > 1e-4 else None
    return af, sync_vf, eff_spd


def resolve_job_requested_speed(job_cfg: dict[str, Any], has_audio: bool) -> float:
    if not has_audio:
        return 1.0
    audio_source = job_cfg.get("audio_source")
    if not audio_source:
        if job_cfg.get("audio_mode") == "lab":
            audio_source = "lab"
        elif job_cfg.get("custom_audio_params"):
            audio_source = "custom"
        elif job_cfg.get("preset_id"):
            audio_source = "preset"
        else:
            audio_source = "none"

    if audio_source == "lab":
        lab = sanitize_audio_lab(job_cfg.get("audio_lab"))
        return float(lab["speed"]) if is_audio_lab_active(lab) else 1.0
    if audio_source == "custom" and isinstance(job_cfg.get("custom_audio_params"), dict):
        lab = sanitize_audio_lab(job_cfg["custom_audio_params"])
        return float(lab["speed"]) if is_audio_lab_active(lab) else 1.0
    if audio_source == "preset":
        pid = job_cfg.get("preset_id")
        if pid in AUDIO_PRESET_MAP:
            return float(AUDIO_PRESET_MAP[pid]["speed_factor"])
    return 1.0


def resolve_job_video_params(job_cfg: dict[str, Any]) -> dict[str, Any]:
    """Extract unified v2.1 10-param video state from `job_cfg` (compatible with presets, shredder, or legacy quick_ruin)."""
    preset_id = job_cfg.get("active_video_preset")
    if preset_id and preset_id in VIDEO_PRESET_MAP and not job_cfg.get("video_params") and not job_cfg.get("shredder"):
        return sanitize_video_params(VIDEO_PRESET_MAP[preset_id]["params"])
    if job_cfg.get("video_params"):
        return sanitize_video_params(job_cfg["video_params"], fallback_raw=job_cfg.get("quick_ruin"))
    return sanitize_video_params(job_cfg.get("shredder"), fallback_raw=job_cfg.get("quick_ruin"))


def build_audio_chain_for_job(
    job_cfg: dict[str, Any],
    effective_speed: float,
    include_reverse: bool = True,
    pad_reverb_tail: bool = False,
) -> list[str]:
    audio_source = job_cfg.get("audio_source")
    if not audio_source:
        if job_cfg.get("audio_mode") == "lab":
            audio_source = "lab"
        elif job_cfg.get("custom_audio_params"):
            audio_source = "custom"
        elif job_cfg.get("preset_id"):
            audio_source = "preset"
        else:
            audio_source = "none"

    af_parts: list[str] = []
    if audio_source == "lab":
        lab_params = job_cfg.get("audio_lab") or {}
        if is_audio_lab_active(lab_params):
            lab_af, _, _ = build_audio_lab_filters(
                lab_params,
                sr=48000,
                effective_speed=effective_speed,
                pad_reverb_tail=pad_reverb_tail,
            )
            af_parts.extend(lab_af)
    elif audio_source == "custom" and isinstance(job_cfg.get("custom_audio_params"), dict):
        custom_audio = job_cfg["custom_audio_params"]
        if is_audio_lab_active(custom_audio):
            lab_af, _, _ = build_audio_lab_filters(
                custom_audio,
                sr=48000,
                effective_speed=effective_speed,
                pad_reverb_tail=pad_reverb_tail,
            )
            af_parts.extend(lab_af)
    elif audio_source == "preset":
        pid = job_cfg.get("preset_id")
        if pid and pid in AUDIO_PRESET_MAP:
            p = AUDIO_PRESET_MAP[pid]
            raw_af = p["af_tpl"].format(sr=48000)
            hardened = _harden_preset_af_string(raw_af, pad_reverb_tail=pad_reverb_tail)
            # If effective_speed was clamped vs preset's nominal speed_factor, append compensating atempo before alimiter
            nom_spd = float(p["speed_factor"])
            if abs(effective_speed - nom_spd) > 1e-4:
                extra_atempo = _build_atempo_chain(effective_speed / nom_spd)
                if extra_atempo:
                    hardened = hardened.replace(
                        f",{ALIMITER_TAIL}",
                        "," + ",".join(extra_atempo) + f",{ALIMITER_TAIL}",
                    )
            af_parts.append(hardened)

    if include_reverse and job_cfg.get("reverse_audio"):
        if not af_parts:
            af_parts.append(AUDIO_STEREO_NORM)
        af_parts.append("areverse")

    return af_parts


# ==============================================================================
# v2.4 Selective Vocal / Background Isolation & FUSE Helpers
# ==============================================================================

SUPPORTED_VOCAL_MODES = ("full", "vocals", "bg")
VOCAL_PRE_CRUST_GATE = "agate=threshold=-42dB:ratio=4:attack=5:release=80"
VOCAL_REMIX_TAIL = "amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.98:attack=1:release=25"

_VOCAL_SEP_LOCK = threading.Lock()
_VOCAL_SEP_INSTANCE: Optional[Any] = None


def get_vocal_separator() -> Any:
    """Return shared lazy-initialized `VocalSeparator` singleton."""
    global _VOCAL_SEP_INSTANCE
    with _VOCAL_SEP_LOCK:
        if _VOCAL_SEP_INSTANCE is None:
            from vocal_separator import VocalSeparator
            _VOCAL_SEP_INSTANCE = VocalSeparator()
        return _VOCAL_SEP_INSTANCE


def normalize_vocal_mode(raw_mode: Any) -> str:
    s = str(raw_mode or "full").strip().lower()
    if s in ("vocals", "speech", "music"):
        return "vocals"
    if s == "bg":
        return "bg"
    return "full"


def normalize_bg_mix(raw_mix: Any) -> float:
    if raw_mix is None:
        return 1.0
    try:
        v = float(raw_mix)
    except (TypeError, ValueError):
        return 1.0
    if not math.isfinite(v):
        return 1.0
    return round(clamp(v, 0.0, 1.0), 4)


def normalize_fuse_sec(raw: Any, duration: Any) -> float:
    """
    Normalize FUSE detonation delay timestamp (seconds):
    - Returns `0.0` if `duration <= 1.5`, `raw <= 0`, or either input is non-finite.
    - Otherwise clamps to `[0.0, max(0.0, duration - 1.0)]` rounded to 1 decimal place.
    """
    if raw is None or duration is None or isinstance(raw, bool) or isinstance(duration, bool):
        return 0.0
    try:
        val = float(raw)
        dur = float(duration)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(val) or not math.isfinite(dur):
        return 0.0
    if dur <= 1.5 or val <= 0.0:
        return 0.0
    upper = max(0.0, dur - 1.0)
    res = round(clamp(val, 0.0, upper), 1)
    return res if res > 0.0 else 0.0


def resolve_job_fuse_sec(
    job_cfg: Optional[dict[str, Any]],
    duration: float,
    fuse_sec: Optional[float] = None,
) -> float:
    cfg = job_cfg or {}
    raw = fuse_sec if fuse_sec is not None else cfg.get("fuse_sec", 0.0)
    return normalize_fuse_sec(raw, duration)


def resolve_job_vocal_config(
    job_cfg: Optional[dict[str, Any]],
    vocal_mode: Optional[str] = None,
    bg_mix: Optional[float] = None,
) -> tuple[str, float]:
    cfg = job_cfg or {}
    eff_mode_raw = vocal_mode if vocal_mode is not None else cfg.get("vocal_mode", "full")
    eff_mix_raw = bg_mix if bg_mix is not None else cfg.get("bg_mix", 1.0)
    return normalize_vocal_mode(eff_mode_raw), normalize_bg_mix(eff_mix_raw)


def _ensure_vocal_stems_for_job(
    input_path: str,
    vocal_mode: str,
    ffmpeg_bin: str,
    abort_check: Optional[Callable[[], bool]] = None,
    progress_cb: Optional[Callable[[int], None]] = None,
) -> tuple[str, str]:
    """Fetch cached `(vocals.wav, bg.wav)` or run `VocalSeparator.separate()` with cooperative abort."""
    sep = get_vocal_separator()
    cancel_ev = threading.Event()
    done_ev = threading.Event()

    if abort_check is not None:
        if abort_check():
            cancel_ev.set()

        def _abort_watcher() -> None:
            while not done_ev.wait(0.05):
                if abort_check():
                    cancel_ev.set()
                    break

        threading.Thread(target=_abort_watcher, daemon=True).start()

    try:
        return sep.separate(
            input_path=input_path,
            mode=vocal_mode,
            ffmpeg_path=ffmpeg_bin,
            progress_cb=progress_cb,
            cancel_event=cancel_ev,
        )
    finally:
        done_ev.set()


def build_vocal_remix_filter_complex(
    voc_in_idx: int,
    bg_in_idx: int,
    job_cfg: dict[str, Any],
    bg_mix: float,
    effective_speed: float,
    include_reverse: bool = True,
    pad_reverb_tail: bool = False,
    out_label: str = "aout",
    vocal_mode: str = "vocals",
) -> str:
    """
    Build selective vocal/background crust FFmpeg `-filter_complex` audio subgraph:
    - `vocal_mode == "vocals"`:
        `[voc_in]` -> `AUDIO_STEREO_NORM` -> `-42dB` `VOCAL_PRE_CRUST_GATE` -> Audio Lab / Preset -> `[vcrust]`
        `[bg_in]`  -> `AUDIO_STEREO_NORM` -> `volume={bg_mix}` (+ `atempo` / `areverse` sync) -> `[bgclean]`
    - `vocal_mode == "bg"`:
        `[bg_in]`  -> `AUDIO_STEREO_NORM` -> Audio Lab / Preset (NO `-42dB` voice gate) -> `[bgcrust]`
        `[voc_in]` -> `AUDIO_STEREO_NORM` -> `volume={bg_mix}` (+ `atempo` / `areverse` sync) -> `[vclean]`
    """
    v_mode = normalize_vocal_mode(vocal_mode)
    raw_af = build_audio_chain_for_job(
        job_cfg=job_cfg,
        effective_speed=effective_speed,
        include_reverse=include_reverse,
        pad_reverb_tail=pad_reverb_tail,
    )
    stripped_af: list[str] = []
    prefix_token = f"{AUDIO_STEREO_NORM},"
    for part in raw_af:
        if part == AUDIO_STEREO_NORM:
            continue
        if part.startswith(prefix_token):
            rest = part[len(prefix_token) :].strip(",")
            if rest:
                stripped_af.append(rest)
        else:
            stripped_af.append(part)

    clean_chain = [AUDIO_STEREO_NORM, f"volume={normalize_bg_mix(bg_mix):.4f}"]
    if pad_reverb_tail and any("apad=" in seg for seg in stripped_af):
        clean_chain.append("apad=pad_dur=1.4")
    if abs(effective_speed - 1.0) > 0.005:
        clean_chain.extend(_build_atempo_chain(effective_speed))
    if include_reverse and bool(job_cfg.get("reverse_audio")):
        clean_chain.append("areverse")

    if v_mode == "bg":
        bg_crust_chain = [AUDIO_STEREO_NORM] + stripped_af
        return (
            f"[{bg_in_idx}:a]{','.join(bg_crust_chain)}[bgcrust];"
            f"[{voc_in_idx}:a]{','.join(clean_chain)}[vclean];"
            f"[bgcrust][vclean]{VOCAL_REMIX_TAIL}[{out_label}]"
        )

    voc_chain = [AUDIO_STEREO_NORM, VOCAL_PRE_CRUST_GATE] + stripped_af
    return (
        f"[{voc_in_idx}:a]{','.join(voc_chain)}[vcrust];"
        f"[{bg_in_idx}:a]{','.join(clean_chain)}[bgclean];"
        f"[vcrust][bgclean]{VOCAL_REMIX_TAIL}[{out_label}]"
    )


def sanitize_video_params(
    raw: Optional[dict[str, Any]],
    fallback_raw: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Sanitize v2.1 10-parameter video degradation state (auto-upgrading any legacy v2.0 `deep_fry` dict).
    All sliders stay 100% free in UI; backend clamps physical ranges cleanly.
    """
    merged_input: dict[str, Any] = {}
    if fallback_raw:
        merged_input.update(upgrade_legacy_video_params(fallback_raw))
    if raw:
        merged_input.update(upgrade_legacy_video_params(raw))

    raw_inv = merged_input.get("cursed_invert", False)
    if isinstance(raw_inv, (int, float)):
        inv_bool = float(raw_inv) > 0.5
    else:
        inv_bool = bool(raw_inv)

    return {
        "saturation": round(clamp(merged_input.get("saturation", 0.0), -100.0, 100.0), 1),
        "contrast_burn": round(clamp(merged_input.get("contrast_burn", 0.0), 0.0, 100.0), 1),
        "pixelate": round(clamp(merged_input.get("pixelate", 0.0), 0.0, 100.0), 1),
        "fps_drop": round(clamp(merged_input.get("fps_drop", 0.0), 0.0, 100.0), 1),
        "bitrate_starve": round(clamp(merged_input.get("bitrate_starve", 0.0), 0.0, 100.0), 1),
        "blur": round(clamp(merged_input.get("blur", 0.0), 0.0, 100.0), 1),
        "wide_stretch": round(clamp(merged_input.get("wide_stretch", 0.0), 0.0, 100.0), 1),
        "alien_hue": round(clamp(merged_input.get("alien_hue", 0.0), 0.0, 100.0), 1),
        "rgb_glitch": round(clamp(merged_input.get("rgb_glitch", 0.0), 0.0, 100.0), 1),
        "cursed_invert": inv_bool,
    }


def is_video_params_active(raw: Optional[dict[str, Any]]) -> bool:
    v = sanitize_video_params(raw)
    return (
        abs(v["saturation"]) > 0.5
        or v["contrast_burn"] > 0.5
        or v["pixelate"] > 0.5
        or v["fps_drop"] > 0.5
        or v["bitrate_starve"] > 0.5
        or v["blur"] > 0.5
        or v["wide_stretch"] > 0.5
        or v["alien_hue"] > 0.5
        or v["rgb_glitch"] > 0.5
        or bool(v["cursed_invert"])
    )


sanitize_shredder = sanitize_video_params
sanitize_quick_ruin = sanitize_video_params


def build_video_ruin_filters(
    video_mode: str,
    quick_raw: Optional[dict[str, Any]],
    shred_raw: Optional[dict[str, Any]],
    eff_w: int = 640,
    eff_h: int = 360,
    src_fps: float = 30.0,
    single_frame: bool = False,
    duration: float = 3.0,
    is_hdr: bool = False,
    effective_speed: float = 1.0,
    include_reverse: bool = False,
    max_dim: int = 1920,
    include_bitrate_starve: bool = True,
) -> tuple[list[str], dict[str, Any]]:
    """
    Build Step 3.1 5-stage hardened video filter chain & VBV encoding hints:
      Stage 1: Entry pre-scale `min(1920,iw/ih)` + safe HDR `zscale` tonemap (when `HAS_ZSCALE`)
      Stage 2: Color & Burn (`contrast <= 2.3`, `saturation <= 2.9`, soft `unsharp` attenuation >70%) + Hue + Glitch + Invert
      Stage 3: Fixed `Blur -> Pixelate` order + soft blur attenuation when `pixelate > 70%` + `>=48px` silhouette floor
      Stage 4: `Wide Stretch` + `FPS Drop` (`3-4 fps` floor, ultra-short `<0.7s` >=2 frames floor) + `setpts=PTS/{effective_speed}`
      Stage 5: Terminal `scale=max(16,trunc(min(iw,1920)/2)*2):max(16,trunc(min(ih,1920)/2)*2),format=yuv420p` + `0.0045 bpp` VBV floor
    """
    _ = video_mode
    s = sanitize_video_params(shred_raw, fallback_raw=quick_raw)
    has_degradation = is_video_params_active(s)

    min_dim = min(64, max(16, (int(max_dim) // 2) * 2))
    cap_scale = min(1.0, float(max_dim) / max(1.0, float(max(eff_w, eff_h))))
    w_work = min(max_dim, max(min_dim, (int(round(eff_w * cap_scale)) // 2) * 2))
    h_work = min(max_dim, max(min_dim, (int(round(eff_h * cap_scale)) // 2) * 2))

    vf_core: list[str] = []
    uses_neighbor = False

    # ---- Stage 2: Saturation, Contrast & Burn (Guardrail #2), Alien Hue, RGB Glitch, Cursed Invert ----
    has_sat = abs(s["saturation"]) > 0.5
    has_cb = s["contrast_burn"] > 0.5
    if has_sat or has_cb:
        if s["saturation"] >= 0:
            sat_val = 1.0 + 1.85 * (s["saturation"] / 100.0)   # Capped <= 2.85 (<= 2.9 guardrail)
        else:
            sat_val = max(0.0, 1.0 + (s["saturation"] / 100.0))
        t_cb = s["contrast_burn"] / 100.0
        con_val = 1.0 + 1.25 * t_cb                            # Capped <= 2.25 (<= 2.3 guardrail)
        vf_core.append(f"eq=saturation={sat_val:.3f}:contrast={con_val:.3f}")

        if has_cb:
            sharp = 2.2 * t_cb
            if s["contrast_burn"] > 70.0:
                # Soft-attenuate unsharp above 70% contrast_burn to prevent pure white/black blowout
                atten = 1.0 - 0.65 * ((s["contrast_burn"] - 70.0) / 30.0)
                sharp *= atten
            vf_core.append(f"unsharp=5:5:{sharp:.3f}:5:5:0")
            noise_s = max(1, int(round(26.0 * t_cb)))
            vf_core.append(f"noise=alls={noise_s}:allf=t")

    if s["alien_hue"] > 0.5:
        hue_deg = round((s["alien_hue"] / 100.0) * 300.0, 1)
        vf_core.append(f"hue=h={hue_deg:.1f}")

    if s["rgb_glitch"] > 0.5:
        tg = s["rgb_glitch"] / 100.0
        sh = max(2, int(round(22.0 * tg)))
        sv = max(1, int(round(6.0 * tg)))
        vf_core.append(f"rgbashift=rh=-{sh}:bh={sh}:rv={sv}:bv=-{sv}")
        if not single_frame:
            op = round(0.22 + 0.48 * tg, 2)
            vf_core.append(f"tblend=all_mode=average:all_opacity={op:.2f}")

    if s["cursed_invert"]:
        vf_core.append("negate")

    # ---- Stage 3: Strictly Fixed Order `Blur -> Pixelate` + Soft Coupling (Guardrail #3) ----
    if s["blur"] > 0.5:
        tb = s["blur"] / 100.0
        if s["pixelate"] > 70.0:
            blur_atten = 1.0 - 0.65 * ((s["pixelate"] - 70.0) / 30.0)
            tb *= blur_atten
        factor = 1.0 - 0.74 * tb
        bw = max(16, int(round(w_work * factor / 2.0)) * 2)
        bh = max(16, int(round(h_work * factor / 2.0)) * 2)
        max_safe_rad = max(1, min(w_work, h_work) // 8 - 1)
        rad = max(1, min(max_safe_rad, int(round(1.0 + 4.8 * tb))))
        vf_core.append(
            f"scale={bw}:{bh}:flags=bilinear,scale={w_work}:{h_work}:flags=bilinear,boxblur={rad}:1"
        )

    if s["pixelate"] > 0.5:
        tp = s["pixelate"] / 100.0
        if w_work >= 96:
            min_pw = 48
            start_pw = min(w_work, 320)
            down_w = max(min_pw, int(round((start_pw - (start_pw - min_pw) * tp) / 2.0)) * 2)
        else:
            min_pw = max(16, (int(w_work * 0.5) // 2) * 2)
            down_w = max(min_pw, int(round((w_work - (w_work - min_pw) * tp) / 2.0)) * 2)
        down_w = max(16, (int(down_w) // 2) * 2)
        # Never allow 0px or odd intermediate mosaic height when Wide Stretch stacks ih down to 64~220px
        down_h = max(16, (int(h_work * (down_w / max(1.0, float(w_work)))) // 2) * 2)
        vf_core.append(
            f"scale={down_w}:{down_h}:flags=neighbor,scale={w_work}:{h_work}:flags=neighbor"
        )
        uses_neighbor = True

    # ---- Stage 4: Wide Stretch (pure H.264 >=64 even floor, NO aspect-ratio cap!), FPS Drop, & Audio-Synced `setpts` ----
    w_eff_out, h_eff_out = w_work, h_work
    if s["wide_stretch"] > 0.5:
        ts = s["wide_stretch"] / 100.0
        raw_sw = int(round(w_work * (1.0 + 0.85 * ts)))
        raw_sh = int(round(h_work * (1.0 - 0.35 * ts)))
        sw = min(max_dim, max(min_dim, (raw_sw // 2) * 2))
        sh_h = max(min_dim, (raw_sh // 2) * 2)
        vf_core.append(f"scale={sw}:{sh_h}:flags=bilinear,setsar=1")
        w_eff_out, h_eff_out = sw, sh_h

    out_dur = (duration / max(0.1, effective_speed)) if duration > 0 else 3.0
    if 0.0 < duration < 0.7:
        fps_floor = float(max(3, min(60, math.ceil(2.0 / max(0.03, out_dur)))))
    else:
        fps_floor = 4.0

    fps_eff = clamp(src_fps, 1.0, 60.0)
    if not single_frame:
        if s["fps_drop"] > 0.5:
            tf = s["fps_drop"] / 100.0
            base_fps = max(fps_floor, clamp(src_fps, 10.0, 60.0))
            target_fps = max(fps_floor, round(base_fps - (base_fps - fps_floor) * tf, 2))
            vf_core.append(f"fps={target_fps:.2f}")
            fps_eff = target_fps
        elif 0.0 < duration < 0.7 and (fps_eff * out_dur) < 2.0:
            vf_core.append(f"fps={fps_floor:.2f}")
            fps_eff = fps_floor

        if abs(effective_speed - 1.0) > 1e-4:
            vf_core.append(f"setpts=PTS/{effective_speed:.6f}")

        if include_reverse:
            vf_core.append("reverse")

    # ---- Compute VBV Dynamic Bitrate Floor (`0.0045 bpp`, Guardrail #4) ----
    enc_hints: dict[str, Any] = {
        "crf": None,
        "preview_1f_crf": None,
        "bv_kbps": None,
        "maxrate_kbps": None,
        "bufsize_kbps": None,
        "min_kbps": None,
        "uses_neighbor": uses_neighbor,
        "w_eff": w_eff_out,
        "h_eff": h_eff_out,
        "fps_eff": fps_eff,
    }
    if include_bitrate_starve and s["bitrate_starve"] > 0.5:
        t_br = s["bitrate_starve"] / 100.0
        min_kbps = max(45, int(w_eff_out * h_eff_out * fps_eff * 0.0045 / 1000.0))
        high_kbps = max(min_kbps * 4, int(w_eff_out * h_eff_out * fps_eff * 0.028 / 1000.0))
        kbps = max(min_kbps, int(round(min_kbps + (high_kbps - min_kbps) * ((1.0 - t_br) ** 2.3))))
        enc_hints["min_kbps"] = min_kbps
        enc_hints["bv_kbps"] = kbps
        enc_hints["maxrate_kbps"] = int(round(kbps * 1.2))
        enc_hints["bufsize_kbps"] = int(round(kbps * 2.0))
        enc_hints["preview_1f_crf"] = int(round(30.0 + 13.0 * t_br))  # 30..43 for 1-frame static preview only

    any_video_work = (
        has_degradation
        or len(vf_core) > 0
        or enc_hints["bv_kbps"] is not None
        or include_reverse
        or abs(effective_speed - 1.0) > 1e-4
    )
    if not any_video_work:
        return [], enc_hints

    # ---- Stage 1 (Entry Pre-Scale + Safe HDR Tonemap) & Stage 5 (Terminal Guardrail) ----
    full_vf: list[str] = [
        f"scale='min({max_dim},iw)':'min({max_dim},ih)':force_original_aspect_ratio=decrease"
    ]
    if is_hdr and has_zscale():
        full_vf.append(
            "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p"
        )
    full_vf.extend(vf_core)

    tail_flags = ":flags=neighbor" if uses_neighbor else ""
    full_vf.append(
        f"scale='min({max_dim},max({min_dim},trunc(iw/2)*2))':'max({min_dim},trunc(min(ih,{max_dim})/2)*2)'{tail_flags},setsar=1,format=yuv420p"
    )
    return full_vf, enc_hints


# ==============================================================================
# Safe Output Naming: Windows Illegal Char Wash, 260-Char Guard, & _(2) Non-Overwrite
# ==============================================================================

def sanitize_filename_token(text: str) -> str:
    cleaned = ILLEGAL_FILENAME_RE.sub("_", (text or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned or "crusty"


def resolve_safe_output_path(
    input_path: str,
    suffix_tokens: list[str],
    is_audio_only: bool,
    custom_out_dir: Optional[str] = None,
) -> str:
    """
    Build collision-free output path:
    - Washes illegal Windows filename characters
    - Guards against 260-char MAX_PATH overflow during repeated Buff Stacking
    - Appends `_(2)`, `_(3)` when target path already exists (never overwrites!)
    """
    norm_in = os.path.abspath(input_path)
    out_dir = (
        os.path.abspath(custom_out_dir)
        if (custom_out_dir and os.path.isdir(custom_out_dir))
        else os.path.dirname(norm_in)
    )
    os.makedirs(out_dir, exist_ok=True)

    raw_stem, _ = os.path.splitext(os.path.basename(norm_in))
    clean_stem = sanitize_filename_token(raw_stem)
    clean_tags = [sanitize_filename_token(t) for t in suffix_tokens if t]
    tag_part = ("_" + "_".join(clean_tags)) if clean_tags else "_CRUSTY"
    out_ext = ".mp3" if is_audio_only else ".mp4"

    # Windows MAX_PATH 260-character safety margin (reserve room for out_dir, tag_part, _(99), ext)
    max_total_path = 242
    avail_for_stem = max_total_path - len(out_dir) - 1 - len(tag_part) - len(out_ext) - 6
    if avail_for_stem < 16:
        # Even tag_part is huge; trim tag_part too
        tag_part = tag_part[:36]
        avail_for_stem = max(16, max_total_path - len(out_dir) - 1 - len(tag_part) - len(out_ext) - 6)

    if len(clean_stem) > avail_for_stem:
        clean_stem = clean_stem[:avail_for_stem].rstrip(" _.")

    base_name = f"{clean_stem}{tag_part}"
    candidate = os.path.join(out_dir, f"{base_name}{out_ext}")
    idx = 2
    while os.path.exists(candidate) or os.path.abspath(candidate).lower() == norm_in.lower():
        candidate = os.path.join(out_dir, f"{base_name}_({idx}){out_ext}")
        idx += 1

    return candidate


# ==============================================================================
# Full FFmpeg Job Command Assembly
# ==============================================================================

def _resolve_cfr_target_fps(src_fps: float, fps_eff: float, fps_drop_active: bool) -> int:
    """Resolve a clean standard Constant Frame Rate (CFR) integer target FPS (prevents non-standard VFR output)."""
    if fps_drop_active:
        return max(3, min(60, int(round(fps_eff))))
    clamped = clamp(src_fps, 4.0, 60.0)
    if abs(clamped - round(clamped)) < 0.05:
        return max(4, min(60, int(round(clamped))))
    # Snap fractional VFR averages (e.g. 22.70 fps, 29.3 fps) to nearest standard broadcast CFR if close
    for std in (24, 25, 30, 50, 60):
        if abs(clamped - std) <= 1.6:
            return std
    return max(4, min(60, int(round(clamped))))


def _cap_cfr_fps_for_h264_l41(w: int, h: int, cfr_fps: int) -> int:
    """Ensure `(MB_w * MB_h * fps) <= 245760` so H.264 Main@L4.1 never overflows hardware decoders."""
    mbs_per_frame = max(1, ((int(w) + 15) // 16) * ((int(h) + 15) // 16))
    max_l41_fps = max(4, 245760 // mbs_per_frame)
    return max(3, min(int(cfr_fps), max_l41_fps))


COMMON_FUSE_X264_FLAGS: tuple[str, ...] = (
    "-c:v",
    "libx264",
    "-preset",
    "veryfast",
    "-bf",
    "0",
    "-refs",
    "1",
    "-profile:v",
    "main",
    "-level",
    "4.1",
    "-x264-params",
    "stitchable=1",
    "-pix_fmt",
    "yuv420p",
    "-colorspace",
    "bt709",
    "-color_primaries",
    "bt709",
    "-color_trc",
    "bt709",
    "-video_track_timescale",
    "90000",
)


def build_v2_ffmpeg_plan(
    ffmpeg_bin: str,
    media_info: dict[str, Any],
    job_cfg: dict[str, Any],
    temp_out_path: str,
    vocal_mode: Optional[str] = None,
    bg_mix: Optional[float] = None,
    vocal_stems: Optional[tuple[str, str]] = None,
    fuse_sec: Optional[float] = None,
) -> dict[str, Any]:
    """
    Assemble v2.1–v2.4 single-pass (or >30s 3-stage segmented reverse, or two-segment FUSE) FFmpeg execution plan:
    - Computes unified `effective_speed` BEFORE building audio & video filter chains (Step 3.0)
    - Applies all 9 cliff-edge guardrails across video & audio pipelines (Step 3.1 & 3.2)
    - Empty-effect protection: even when `fuse_sec > 0`, returns `no_effect_selected` if all Audio/Video params are default
    - When `eff_fuse_sec == 0`, runs the exact existing pipeline with zero changes
    - When `eff_fuse_sec > 0`, returns a structured `fuse_export` plan (Fast-Path `-c:v copy` or locked-SPS/PPS two-segment A+V)
    """
    eff_vocal_mode, eff_bg_mix = resolve_job_vocal_config(job_cfg, vocal_mode=vocal_mode, bg_mix=bg_mix)
    use_vocal_isolation = eff_vocal_mode in ("vocals", "bg")

    is_audio_input = media_info["kind"] == "audio" or not bool(media_info.get("has_video", False))
    has_video = not is_audio_input
    has_audio = bool(media_info.get("has_audio", True))
    duration = float(media_info.get("duration") or 0.0)
    eff_fuse_sec = resolve_job_fuse_sec(job_cfg, duration, fuse_sec=fuse_sec)
    src_fps = float(media_info.get("fps") or 30.0)
    disp_w = int(media_info.get("display_width") or media_info.get("width") or 640)
    disp_h = int(media_info.get("display_height") or media_info.get("height") or 360)
    is_hdr = bool(media_info.get("is_hdr", False))

    v_params = resolve_job_video_params(job_cfg) if has_video else dict(DEFAULT_VIDEO_PARAMS)
    has_video_degradation = has_video and is_video_params_active(v_params)
    want_reverse_video = has_video and bool(job_cfg.get("reverse_video"))
    want_reverse_audio = has_audio and bool(job_cfg.get("reverse_audio"))

    # Step 3.0: Compute single unified `effective_speed` shared by audio `atempo` and video `setpts`
    req_speed = resolve_job_requested_speed(job_cfg, has_audio=has_audio)
    effective_speed = compute_effective_speed(
        requested_speed=req_speed,
        duration=duration,
        src_fps=src_fps,
        fps_drop_pct=float(v_params.get("fps_drop", 0.0)),
    )
    expected_duration = max(0.1, duration / max(0.1, effective_speed)) if duration > 0 else 1.0

    # Decide whether >30s video reverse segmented pipeline applies (Step 3.3)
    use_segmented_reverse = bool(has_video and want_reverse_video and duration > 30.0)

    # ---- 1. Audio Chain (Step 3.2: only when `has_audio == True`) ----
    af_parts: list[str] = []
    if has_audio:
        af_parts = build_audio_chain_for_job(
            job_cfg=job_cfg,
            effective_speed=effective_speed,
            include_reverse=(want_reverse_audio and not use_segmented_reverse),
            pad_reverb_tail=False,
        )

    # ---- 2. Video Chain (Step 3.1: only when `has_video == True`) ----
    vf_parts: list[str] = []
    enc_hints: dict[str, Any] = {
        "bv_kbps": None,
        "maxrate_kbps": None,
        "bufsize_kbps": None,
        "uses_neighbor": False,
    }
    if has_video:
        vf_parts, enc_hints = build_video_ruin_filters(
            video_mode="shredder",
            quick_raw=None,
            shred_raw=v_params,
            eff_w=disp_w,
            eff_h=disp_h,
            src_fps=src_fps,
            single_frame=False,
            duration=duration,
            is_hdr=is_hdr,
            effective_speed=effective_speed,
            include_reverse=(want_reverse_video and not use_segmented_reverse),
            max_dim=1920,
            include_bitrate_starve=(not use_segmented_reverse),
        )

    has_any_audio_effect = (
        len(af_parts) > 0
        or (use_segmented_reverse and want_reverse_audio)
        or (has_audio and use_vocal_isolation)
    )
    has_any_video_effect = has_video and (
        has_video_degradation
        or want_reverse_video
        or abs(effective_speed - 1.0) > 1e-4
        or len(vf_parts) > 0
        or enc_hints.get("bv_kbps") is not None
    )

    if not has_audio and not has_any_video_effect:
        return {
            "ok": False,
            "reason": "silent_audio_only",
            "error": "Silent video has no audio track to apply audio-only effects.",
        }

    if not has_any_audio_effect and not has_any_video_effect:
        return {
            "ok": False,
            "reason": "no_effect_selected",
            "error": "No audio or video effect selected.",
        }

    # ---- v2.4 FUSE Two-Segment Delayed Detonation Plan (ONLY when `eff_fuse_sec > 0`) ----
    if eff_fuse_sec > 0.0:
        rem_dur = max(0.5, duration - eff_fuse_sec)
        expected_fuse_dur = max(0.2, eff_fuse_sec + rem_dur / max(0.1, effective_speed))
        is_audio_fast_path = bool(
            has_video
            and has_audio
            and not has_video_degradation
            and not want_reverse_video
            and not want_reverse_audio
            and abs(effective_speed - 1.0) <= 0.005
            and media_info.get("ext") in (".mp4", ".mov", ".m4v", ".mkv")
        )
        return {
            "ok": True,
            "fuse_export": True,
            "segmented_reverse": False,
            "fuse_sec": eff_fuse_sec,
            "rem_duration": rem_dur,
            "is_audio_only": is_audio_input,
            "has_video": has_video,
            "has_audio": has_audio,
            "audio_fast_path": is_audio_fast_path,
            "v_params": v_params,
            "disp_w": disp_w,
            "disp_h": disp_h,
            "src_fps": src_fps,
            "is_hdr": is_hdr,
            "want_reverse_video": want_reverse_video,
            "want_reverse_audio": want_reverse_audio,
            "vocal_mode": eff_vocal_mode,
            "bg_mix": eff_bg_mix,
            "vocal_stems": vocal_stems,
            "effective_speed": effective_speed,
            "expected_duration": expected_fuse_dur,
            "video_codec": "none" if is_audio_input else ("copy" if is_audio_fast_path else "libx264"),
            "merged_vf": None if (is_audio_input or is_audio_fast_path) else ",".join(vf_parts),
            "merged_af": ",".join(af_parts) if af_parts else (eff_vocal_mode if use_vocal_isolation else None),
        }

    # ---- v2.4 Selective Vocal/BG Crust Branch (ONLY when `vocal_mode in ("vocals", "bg")` & `has_audio`) ----
    if use_vocal_isolation and has_audio and vocal_stems is not None:
        voc_wav, bg_wav = vocal_stems

        if use_segmented_reverse:
            _, final_vbv_hints = build_video_ruin_filters(
                video_mode="shredder",
                quick_raw=None,
                shred_raw=v_params,
                eff_w=disp_w,
                eff_h=disp_h,
                src_fps=src_fps,
                single_frame=False,
                duration=duration,
                is_hdr=is_hdr,
                effective_speed=effective_speed,
                include_reverse=False,
                max_dim=1920,
                include_bitrate_starve=True,
            )
            fps_drop_on = float(v_params.get("fps_drop", 0.0)) > 0.5
            target_fps = _resolve_cfr_target_fps(
                src_fps=src_fps,
                fps_eff=float(final_vbv_hints.get("fps_eff") or src_fps),
                fps_drop_active=fps_drop_on,
            )
            if not vf_parts:
                vf_parts = [
                    "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease",
                    "scale='min(1920,max(64,trunc(iw/2)*2))':'max(64,trunc(min(ih,1920)/2)*2)',setsar=1,format=yuv420p",
                ]
            stage1_audio_fc = build_vocal_remix_filter_complex(
                voc_in_idx=1,
                bg_in_idx=2,
                job_cfg=job_cfg,
                bg_mix=eff_bg_mix,
                effective_speed=effective_speed,
                include_reverse=False,
                pad_reverb_tail=False,
                out_label="aout",
                vocal_mode=eff_vocal_mode,
            )
            return {
                "ok": True,
                "segmented_reverse": True,
                "vocal_stems": (voc_wav, bg_wav),
                "stage1_audio_fc": stage1_audio_fc,
                "stage1_vf": ",".join(vf_parts),
                "stage1_af": stage1_audio_fc,
                "target_fps": target_fps,
                "has_audio": True,
                "reverse_audio": want_reverse_audio,
                "final_vbv_hints": final_vbv_hints,
                "effective_speed": effective_speed,
                "expected_duration": expected_duration,
                "video_codec": "libx264",
                "merged_vf": ",".join(vf_parts) + ",reverse",
                "merged_af": stage1_audio_fc,
            }

        if is_audio_input:
            audio_fc = build_vocal_remix_filter_complex(
                voc_in_idx=0,
                bg_in_idx=1,
                job_cfg=job_cfg,
                bg_mix=eff_bg_mix,
                effective_speed=effective_speed,
                include_reverse=want_reverse_audio,
                pad_reverb_tail=False,
                out_label="aout",
                vocal_mode=eff_vocal_mode,
            )
            cmd_a = [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostats",
                "-progress",
                "pipe:1",
                "-stats_period",
                "0.15",
                "-y",
                "-i",
                voc_wav,
                "-i",
                bg_wav,
                "-vn",
                "-filter_complex",
                audio_fc,
                "-map",
                "[aout]",
                "-c:a",
                "libmp3lame",
                "-q:a",
                "2",
                temp_out_path,
            ]
            return {
                "ok": True,
                "segmented_reverse": False,
                "cmd": cmd_a,
                "effective_speed": effective_speed,
                "expected_duration": expected_duration,
                "video_codec": "none",
                "merged_vf": None,
                "merged_af": audio_fc,
            }

        audio_fc = build_vocal_remix_filter_complex(
            voc_in_idx=1,
            bg_in_idx=2,
            job_cfg=job_cfg,
            bg_mix=eff_bg_mix,
            effective_speed=effective_speed,
            include_reverse=want_reverse_audio,
            pad_reverb_tail=False,
            out_label="aout",
            vocal_mode=eff_vocal_mode,
        )
        is_mp4_in = media_info["ext"] == ".mp4"
        needs_video_encode = (not is_mp4_in) or has_any_video_effect

        if not needs_video_encode:
            cmd_copy = [
                ffmpeg_bin,
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostats",
                "-progress",
                "pipe:1",
                "-stats_period",
                "0.15",
                "-y",
                "-i",
                media_info["path"],
                "-i",
                voc_wav,
                "-i",
                bg_wav,
                "-filter_complex",
                audio_fc,
                "-map",
                "0:v:0",
                "-map",
                "[aout]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "48000",
                "-ac",
                "2",
                "-movflags",
                "+faststart",
                temp_out_path,
            ]
            return {
                "ok": True,
                "segmented_reverse": False,
                "cmd": cmd_copy,
                "effective_speed": effective_speed,
                "expected_duration": expected_duration,
                "video_codec": "copy",
                "merged_vf": None,
                "merged_af": audio_fc,
            }

        if not vf_parts:
            vf_parts = [
                "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease",
                "scale='min(1920,max(64,trunc(iw/2)*2))':'max(64,trunc(min(ih,1920)/2)*2)',setsar=1,format=yuv420p",
            ]
        merged_vf_iso = ",".join(vf_parts)
        cfr_fps_iso = _resolve_cfr_target_fps(
            src_fps=src_fps,
            fps_eff=float(enc_hints.get("fps_eff") or src_fps),
            fps_drop_active=(float(v_params.get("fps_drop", 0.0)) > 0.5),
        )
        full_fc = f"[0:v:0]{merged_vf_iso}[vout];{audio_fc}"
        cmd_enc = [
            ffmpeg_bin,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostats",
            "-progress",
            "pipe:1",
            "-stats_period",
            "0.15",
            "-y",
            "-i",
            media_info["path"],
            "-i",
            voc_wav,
            "-i",
            bg_wav,
            "-filter_complex",
            full_fc,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-fps_mode",
            "cfr",
            "-r",
            str(cfr_fps_iso),
            "-metadata:s:v:0",
            "rotate=",
        ]
        if enc_hints.get("bv_kbps") is not None:
            kbps_iso = int(enc_hints["bv_kbps"])
            cmd_enc.extend([
                "-b:v",
                f"{kbps_iso}k",
                "-maxrate",
                f"{int(kbps_iso * 1.2)}k",
                "-bufsize",
                f"{int(kbps_iso * 2)}k",
            ])
        cmd_enc.extend([
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            temp_out_path,
        ])
        return {
            "ok": True,
            "segmented_reverse": False,
            "cmd": cmd_enc,
            "effective_speed": effective_speed,
            "expected_duration": expected_duration,
            "video_codec": "libx264",
            "merged_vf": merged_vf_iso,
            "merged_af": audio_fc,
        }

    # ---- Case S: >30s Video Seamless Segmented Reverse Plan (Step 3.3) ----
    if use_segmented_reverse:
        # Compute target VBV hints separately for Stage 2 final video compression
        _, final_vbv_hints = build_video_ruin_filters(
            video_mode="shredder",
            quick_raw=None,
            shred_raw=v_params,
            eff_w=disp_w,
            eff_h=disp_h,
            src_fps=src_fps,
            single_frame=False,
            duration=duration,
            is_hdr=is_hdr,
            effective_speed=effective_speed,
            include_reverse=False,
            max_dim=1920,
            include_bitrate_starve=True,
        )
        fps_drop_on = float(v_params.get("fps_drop", 0.0)) > 0.5
        target_fps = _resolve_cfr_target_fps(
            src_fps=src_fps,
            fps_eff=float(final_vbv_hints.get("fps_eff") or src_fps),
            fps_drop_active=fps_drop_on,
        )
        # Ensure Stage 1 always normalizes frame format/dimensions cleanly even if only Reverse was toggled
        if not vf_parts:
            vf_parts = [
                "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease",
                "scale='min(1920,max(64,trunc(iw/2)*2))':'max(64,trunc(min(ih,1920)/2)*2)',setsar=1,format=yuv420p",
            ]
        stage1_af_str = ",".join(af_parts) if af_parts else (AUDIO_STEREO_NORM if has_audio else None)
        return {
            "ok": True,
            "segmented_reverse": True,
            "stage1_vf": ",".join(vf_parts),
            "stage1_af": stage1_af_str,
            "target_fps": target_fps,
            "has_audio": has_audio,
            "reverse_audio": want_reverse_audio,
            "final_vbv_hints": final_vbv_hints,
            "effective_speed": effective_speed,
            "expected_duration": expected_duration,
            "video_codec": "libx264",
            "merged_vf": ",".join(vf_parts) + ",reverse",
            "merged_af": (f"{stage1_af_str},areverse" if want_reverse_audio else stage1_af_str) if has_audio else None,
        }

    cmd: list[str] = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-progress",
        "pipe:1",
        "-stats_period",
        "0.15",
        "-y",
        "-i",
        media_info["path"],
    ]

    # ---- Case A: Pure audio -> .mp3 ----
    if is_audio_input:
        cmd.append("-vn")
        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.extend(["-c:a", "libmp3lame", "-q:a", "2", temp_out_path])
        return {
            "ok": True,
            "segmented_reverse": False,
            "cmd": cmd,
            "effective_speed": effective_speed,
            "expected_duration": expected_duration,
            "video_codec": "none",
            "merged_vf": None,
            "merged_af": ",".join(af_parts) if af_parts else None,
        }

    # ---- Case B: .mp4 input with ZERO video changes -> instant `-c:v copy` (Redline #4!) ----
    is_mp4_in = media_info["ext"] == ".mp4"
    needs_video_encode = (not is_mp4_in) or has_any_video_effect

    if not needs_video_encode:
        cmd.extend(["-c:v", "copy"])
        if has_audio:
            if af_parts:
                cmd.extend(["-af", ",".join(af_parts)])
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
        else:
            cmd.append("-an")
        cmd.extend(["-movflags", "+faststart", temp_out_path])
        return {
            "ok": True,
            "segmented_reverse": False,
            "cmd": cmd,
            "effective_speed": effective_speed,
            "expected_duration": expected_duration,
            "video_codec": "copy",
            "merged_vf": None,
            "merged_af": ",".join(af_parts) if af_parts else None,
        }

    # ---- Case C: Video re-encode (`libx264` + `yuv420p` + `-fps_mode cfr` + `0.0045 bpp` VBV) ----
    if not vf_parts:
        # Non-mp4 container conversion with audio-only effect: still guard entry/exit resolution & yuv420p
        vf_parts = [
            "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease",
            "scale='min(1920,max(64,trunc(iw/2)*2))':'max(64,trunc(min(ih,1920)/2)*2)',setsar=1,format=yuv420p",
        ]
    merged_vf = ",".join(vf_parts)
    cfr_fps = _resolve_cfr_target_fps(
        src_fps=src_fps,
        fps_eff=float(enc_hints.get("fps_eff") or src_fps),
        fps_drop_active=(float(v_params.get("fps_drop", 0.0)) > 0.5),
    )

    cmd.extend([
        "-vf",
        merged_vf,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-fps_mode",
        "cfr",
        "-r",
        str(cfr_fps),
        "-metadata:s:v:0",
        "rotate=",
    ])
    if enc_hints.get("bv_kbps") is not None:
        kbps = int(enc_hints["bv_kbps"])
        cmd.extend([
            "-b:v",
            f"{kbps}k",
            "-maxrate",
            f"{int(kbps * 1.2)}k",
            "-bufsize",
            f"{int(kbps * 2)}k",
        ])

    if has_audio:
        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
    else:
        cmd.append("-an")

    cmd.extend(["-movflags", "+faststart", temp_out_path])
    return {
        "ok": True,
        "segmented_reverse": False,
        "cmd": cmd,
        "effective_speed": effective_speed,
        "expected_duration": expected_duration,
        "video_codec": "libx264",
        "merged_vf": merged_vf,
        "merged_af": ",".join(af_parts) if af_parts else None,
    }


# ==============================================================================
# v2.1 Unified Deadlock-Free Preview Engines (15s Timeout, Unique UUID Files, Fast -ss)
# ==============================================================================

_PREVIEW_SWEEP_LOCK = threading.Lock()


def _sweep_old_preview_files(prefix: str, keep_paths: Optional[set[str]] = None) -> None:
    """Best-effort cleanup of unlocked previous preview files in `temp/<pid>/` without failing on active handles."""
    keep = {os.path.abspath(p).lower() for p in (keep_paths or set()) if p}
    pid_dir = get_pid_temp_dir()
    with _PREVIEW_SWEEP_LOCK:
        try:
            for entry in os.listdir(pid_dir):
                if entry.startswith(prefix):
                    full = os.path.join(pid_dir, entry)
                    if os.path.abspath(full).lower() not in keep:
                        _safe_remove_path(full)
        except OSError:
            pass


def purge_all_preview_temp_files() -> None:
    """Kill any active preview FFmpeg processes (`wait(timeout=2)`) and remove all `preview_*` temp files."""
    PROC_MANAGER.kill_procs(category="preview")
    pid_dir = get_pid_temp_dir()
    with _PREVIEW_SWEEP_LOCK:
        try:
            for entry in os.listdir(pid_dir):
                if entry.startswith("preview_"):
                    _safe_remove_path(os.path.join(pid_dir, entry))
        except OSError:
            pass


def _compute_wav_peaks(wav_path: str, num_bins: int = 88) -> list[float]:
    """Read 16-bit PCM WAV and return `num_bins` normalized peak amplitudes in [0.0, 1.0]."""
    try:
        with wave.open(wav_path, "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            n_frames = wf.getnframes()
            if n_frames <= 0 or sampwidth != 2:
                return [0.15] * num_bins
            raw = wf.readframes(n_frames)
        total_samples = len(raw) // 2
        if total_samples <= 0:
            return [0.15] * num_bins
        samples = struct.unpack(f"<{total_samples}h", raw[: total_samples * 2])
        step = max(1, total_samples // num_bins)
        peaks: list[float] = []
        for b in range(num_bins):
            start = b * step
            end = min(total_samples, start + step)
            if start >= end:
                peaks.append(0.05)
                continue
            sub_stride = max(1, (end - start) // (64 * max(1, n_channels)))
            mx = max(abs(samples[i]) for i in range(start, end, sub_stride))
            peaks.append(round(min(1.0, mx / 32767.0), 4))
        return peaks
    except Exception:
        return [0.2] * num_bins


def render_audio_preview_3s(
    media_info: Optional[dict[str, Any]],
    job_cfg: dict[str, Any],
    abort_check: Optional[Callable[[], bool]] = None,
    vocal_mode: Optional[str] = None,
    bg_mix: Optional[float] = None,
    fuse_sec: Optional[float] = None,
) -> dict[str, Any]:
    """
    Step 4.2 Audio 3s WAV Preview:
    - Managed by `PROC_MANAGER` with 15s hard timeout & `err_<uuid>.log`
    - Unique filename `preview_audio_<uuid>.wav` (never overwrites locked handle)
    - `-ss` strictly before `-i`; forces `-ss 0` when `duration <= 3.5s` while keeping `-t 3.0` + reverb tail pad
    - v2.4: Supports `vocal_mode in ("vocals", "bg")` and FUSE (`eff_fuse_sec > 0` -> `1.5s clean -> 1.5s detonation` across any 0.5x–2.0x speed).
    """
    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    if not ffmpeg:
        return {"ok": False, "error": "FFmpeg not found"}

    _sweep_old_preview_files("preview_audio_")
    pid_dir = get_pid_temp_dir()
    uid = uuid.uuid4().hex[:8]
    wav_name = f"preview_audio_{uid}.wav"
    wav_path = os.path.join(pid_dir, wav_name)

    has_real_audio = bool(media_info and media_info.get("ok") and media_info.get("has_audio"))
    dur = float(media_info.get("duration") or 3.0) if has_real_audio else 3.0
    src_fps = float(media_info.get("fps") or 30.0) if has_real_audio else 30.0

    eff_vocal_mode, eff_bg_mix = resolve_job_vocal_config(job_cfg, vocal_mode=vocal_mode, bg_mix=bg_mix)
    eff_fuse_sec = resolve_job_fuse_sec(job_cfg, dur, fuse_sec=fuse_sec) if has_real_audio else 0.0
    req_spd = resolve_job_requested_speed(job_cfg, has_audio=True)
    v_params = resolve_job_video_params(job_cfg)
    eff_spd = compute_effective_speed(
        req_spd,
        dur,
        src_fps=src_fps,
        fps_drop_pct=float(v_params.get("fps_drop", 0.0)),
    )
    want_rev = bool(job_cfg.get("reverse_audio"))
    pad_tail = bool(has_real_audio and dur <= 3.5 and eff_fuse_sec == 0.0)

    voc_wav = ""
    bg_wav = ""
    if has_real_audio and eff_vocal_mode in ("vocals", "bg"):
        try:
            voc_wav, bg_wav = _ensure_vocal_stems_for_job(
                input_path=media_info["path"],
                vocal_mode=eff_vocal_mode,
                ffmpeg_bin=ffmpeg,
                abort_check=abort_check,
            )
        except Exception as exc:
            if abort_check and abort_check():
                return {"ok": False, "cancelled": True}
            return {"ok": False, "error": str(exc)}

    if has_real_audio and eff_fuse_sec > 0.0:
        win_start = max(0.0, round(eff_fuse_sec - 1.5, 3))
        local_fuse = round(eff_fuse_sec - win_start, 3)
        target_b_out = round(min(3.0 - local_fuse, max(0.5, dur - eff_fuse_sec)), 3)
        need_b = max(1.6, target_b_out + 0.1)
        raw_b_slice = round(min(dur - eff_fuse_sec, max(1.6, need_b * max(1.0, eff_spd))), 3)

        if eff_vocal_mode in ("vocals", "bg"):
            b_fc = build_vocal_remix_filter_complex(
                voc_in_idx=1,
                bg_in_idx=2,
                job_cfg=job_cfg,
                bg_mix=eff_bg_mix,
                effective_speed=eff_spd,
                include_reverse=want_rev,
                pad_reverb_tail=False,
                out_label="braw",
                vocal_mode=eff_vocal_mode,
            )
            full_fc = (
                f"[0:a]{AUDIO_STEREO_NORM},atrim=0:{local_fuse:.3f},asetpts=PTS-STARTPTS[asega];"
                f"{b_fc};"
                f"[braw]atrim=0:{target_b_out:.3f},asetpts=PTS-STARTPTS[asegb];"
                f"[asega][asegb]concat=n=2:v=0:a=1[aout]"
            )
            cmd = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                f"{win_start:.3f}",
                "-t",
                f"{local_fuse:.3f}",
                "-i",
                media_info["path"],
                "-ss",
                f"{eff_fuse_sec:.3f}",
                "-t",
                f"{raw_b_slice:.3f}",
                "-i",
                voc_wav,
                "-ss",
                f"{eff_fuse_sec:.3f}",
                "-t",
                f"{raw_b_slice:.3f}",
                "-i",
                bg_wav,
                "-vn",
                "-filter_complex",
                full_fc,
                "-map",
                "[aout]",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                wav_path,
            ]
        else:
            af_b = build_audio_chain_for_job(
                job_cfg=job_cfg,
                effective_speed=eff_spd,
                include_reverse=want_rev,
                pad_reverb_tail=False,
            )
            af_b_str = ",".join(af_b) if af_b else AUDIO_STEREO_NORM
            full_fc = (
                f"[0:a]{AUDIO_STEREO_NORM},atrim=0:{local_fuse:.3f},asetpts=PTS-STARTPTS[asega];"
                f"[1:a]{af_b_str},atrim=0:{target_b_out:.3f},asetpts=PTS-STARTPTS[asegb];"
                f"[asega][asegb]concat=n=2:v=0:a=1[aout]"
            )
            cmd = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                f"{win_start:.3f}",
                "-t",
                f"{local_fuse:.3f}",
                "-i",
                media_info["path"],
                "-ss",
                f"{eff_fuse_sec:.3f}",
                "-t",
                f"{raw_b_slice:.3f}",
                "-i",
                media_info["path"],
                "-vn",
                "-filter_complex",
                full_fc,
                "-map",
                "[aout]",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                wav_path,
            ]
    elif has_real_audio and eff_vocal_mode in ("vocals", "bg"):
        start_sec = 0.0 if dur <= 3.5 else max(0.0, round(dur * 0.5 - 1.5, 2))
        slice_win = f"{max(3.5, round(3.2 * max(1.0, eff_spd), 2))}"
        audio_fc = build_vocal_remix_filter_complex(
            voc_in_idx=0,
            bg_in_idx=1,
            job_cfg=job_cfg,
            bg_mix=eff_bg_mix,
            effective_speed=eff_spd,
            include_reverse=want_rev,
            pad_reverb_tail=pad_tail,
            out_label="aout",
            vocal_mode=eff_vocal_mode,
        )
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(start_sec),
            "-t",
            slice_win,
            "-i",
            voc_wav,
            "-ss",
            str(start_sec),
            "-t",
            slice_win,
            "-i",
            bg_wav,
            "-filter_complex",
            audio_fc,
            "-map",
            "[aout]",
            "-t",
            "3.0",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            wav_path,
        ]
    else:
        af_parts = build_audio_chain_for_job(
            job_cfg=job_cfg,
            effective_speed=eff_spd,
            include_reverse=want_rev,
            pad_reverb_tail=pad_tail,
        )

        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
        if has_real_audio:
            start_sec = 0.0 if dur <= 3.5 else max(0.0, round(dur * 0.5 - 1.5, 2))
            cmd.extend(["-ss", str(start_sec), "-i", media_info["path"], "-vn"])
        else:
            synth = (
                "0.30*sin(2*PI*t*(196+98*mod(floor(t*4),3)))"
                "+0.22*sin(2*PI*t*392)"
                "+0.18*sin(2*PI*t*98)*exp(-3*mod(t,0.5))"
            )
            cmd.extend(["-f", "lavfi", "-i", f"aevalsrc='{synth}':s=48000:d=3.0"])

        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.extend(["-t", "3.0", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", wav_path])

    run_res = PROC_MANAGER.run_logged(
        cmd=cmd,
        category="preview",
        timeout=15.0,
        cleanup_paths=[wav_path],
        abort_check=abort_check,
    )
    if not run_res.get("ok") or not os.path.isfile(wav_path):
        _safe_remove_path(wav_path)
        if run_res.get("timed_out"):
            return {"ok": False, "timed_out": True, "reason": "timeout", "error": run_res.get("error_tail")}
        if run_res.get("cancelled"):
            return {"ok": False, "cancelled": True}
        return {"ok": False, "error": run_res.get("error_tail") or "Audio preview failed"}

    peaks = _compute_wav_peaks(wav_path, num_bins=88)
    return {
        "ok": True,
        "file_path": wav_path,
        "url": f"/temp/{wav_name}?t={int(time.time() * 1000)}",
        "peaks": peaks,
    }


def ensure_reference_frame(media_info: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Extract midpoint reference PNG frame from loaded video (`-ss` before `-i`), or retro TV color bars if none."""
    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    if not ffmpeg:
        return {"ok": False, "error": "FFmpeg not found"}

    pid_dir = get_pid_temp_dir()
    has_vid = bool(media_info and media_info.get("ok") and media_info.get("has_video"))

    if has_vid:
        fsize = media_info.get("file_size") or media_info.get("size_bytes") or 0
        src_hash = uuid.uuid5(uuid.NAMESPACE_URL, f"{media_info['path']}:{fsize}").hex[:10]
        ref_name = f"ref_{src_hash}.png"
        ref_path = os.path.join(pid_dir, ref_name)
        if not os.path.isfile(ref_path):
            dur = float(media_info.get("duration") or 1.0)
            seek = max(0.0, round(dur * 0.45, 2)) if dur > 0.8 else 0.0
            vf_ref = "scale='min(640,iw)':'min(640,ih)':force_original_aspect_ratio=decrease"
            if media_info.get("is_hdr") and has_zscale():
                vf_ref += ",zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p"
            cmd = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                str(seek),
                "-i",
                media_info["path"],
                "-frames:v",
                "1",
                "-vf",
                vf_ref,
                ref_path,
            ]
            PROC_MANAGER.run_logged(cmd, category="probe", timeout=15.0, cleanup_paths=[ref_path])
            if not os.path.isfile(ref_path):
                cmd_zero = [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-ss",
                    "0",
                    "-i",
                    media_info["path"],
                    "-frames:v",
                    "1",
                    "-vf",
                    vf_ref,
                    ref_path,
                ]
                PROC_MANAGER.run_logged(cmd_zero, category="probe", timeout=15.0, cleanup_paths=[ref_path])
        w = int(media_info.get("display_width") or media_info.get("width") or 640)
        h = int(media_info.get("display_height") or media_info.get("height") or 360)
    else:
        ref_name = "ref_tvbars.png"
        ref_path = os.path.join(pid_dir, ref_name)
        if not os.path.isfile(ref_path):
            PROC_MANAGER.run_logged(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "smptebars=size=640x360:rate=1",
                    "-frames:v",
                    "1",
                    ref_path,
                ],
                category="probe",
                timeout=10.0,
                cleanup_paths=[ref_path],
            )
        w, h = 640, 360

    if not os.path.isfile(ref_path):
        return {"ok": False, "error": "Could not extract reference frame"}

    return {
        "ok": True,
        "ref_path": ref_path,
        "orig_url": f"/temp/{ref_name}?v=orig",
        "width": w,
        "height": h,
    }


def render_video_preview_frame(
    media_info: Optional[dict[str, Any]],
    video_mode: str,
    quick_raw: Optional[dict[str, Any]],
    shred_raw: Optional[dict[str, Any]],
    abort_check: Optional[Callable[[], bool]] = None,
) -> dict[str, Any]:
    """Run single-frame FFmpeg video degradation preview using unique `preview_frame_<uuid>.jpg` via `PROC_MANAGER`."""
    ref = ensure_reference_frame(media_info)
    if not ref.get("ok"):
        return ref

    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    if not ffmpeg:
        return {"ok": False, "error": "FFmpeg not found"}

    _sweep_old_preview_files("preview_frame_")
    pid_dir = get_pid_temp_dir()

    rw, rh = int(ref["width"]), int(ref["height"])
    scale_r = min(1.0, 640.0 / max(1, max(rw, rh)))
    pw = max(32, int(round(rw * scale_r / 2.0)) * 2)
    ph = max(32, int(round(rh * scale_r / 2.0)) * 2)

    v_params = sanitize_video_params(shred_raw, fallback_raw=quick_raw)
    if not is_video_params_active(v_params):
        return {
            "ok": True,
            "orig_url": ref["orig_url"],
            "ruin_url": ref["orig_url"],
        }

    vf_parts, enc_hints = build_video_ruin_filters(
        video_mode=video_mode,
        quick_raw=None,
        shred_raw=v_params,
        eff_w=pw,
        eff_h=ph,
        src_fps=30.0,
        single_frame=True,
        max_dim=640,
    )
    if not vf_parts and enc_hints.get("preview_1f_crf") is None:
        return {
            "ok": True,
            "orig_url": ref["orig_url"],
            "ruin_url": ref["orig_url"],
        }

    merged_vf = ",".join(vf_parts) if vf_parts else "format=yuv420p"
    uid = uuid.uuid4().hex[:8]
    out_name = f"preview_frame_{uid}.jpg"
    out_jpg = os.path.join(pid_dir, out_name)

    if enc_hints.get("preview_1f_crf") is not None:
        tmp_mp4 = os.path.join(pid_dir, f"preview_1f_{uid}.mp4")
        r1 = PROC_MANAGER.run_logged(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                ref["ref_path"],
                "-vf",
                merged_vf,
                "-frames:v",
                "1",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                str(enc_hints["preview_1f_crf"]),
                tmp_mp4,
            ],
            category="preview",
            timeout=15.0,
            cleanup_paths=[tmp_mp4, out_jpg],
            abort_check=abort_check,
        )
        if r1.get("ok") and os.path.isfile(tmp_mp4):
            PROC_MANAGER.run_logged(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    tmp_mp4,
                    "-frames:v",
                    "1",
                    "-q:v",
                    "3",
                    out_jpg,
                ],
                category="preview",
                timeout=15.0,
                cleanup_paths=[out_jpg],
                abort_check=abort_check,
            )
        _safe_remove_path(tmp_mp4)
    else:
        PROC_MANAGER.run_logged(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-i",
                ref["ref_path"],
                "-vf",
                merged_vf,
                "-frames:v",
                "1",
                "-q:v",
                "3",
                out_jpg,
            ],
            category="preview",
            timeout=15.0,
            cleanup_paths=[out_jpg],
            abort_check=abort_check,
        )

    if not os.path.isfile(out_jpg):
        return {"ok": False, "cancelled": True}

    ts = int(time.time() * 1000)
    return {
        "ok": True,
        "file_path": out_jpg,
        "orig_url": ref["orig_url"],
        "ruin_url": f"/temp/{out_name}?t={ts}",
    }


class PreviewController:
    """
    Step 4.2 Unified 3-Second Dynamic Video / A+V Preview Manager (`<= 480px`, 15s Timeout):
    - Backed by `PROC_MANAGER` (`stderr` -> `err_<uuid>.log`, zero pipe deadlock, `wait(timeout=2)`)
    - Unique `preview_<uuid>.mp4` filenames (eliminates Windows file-lock overwrite errors)
    - Fast `-ss` before `-i`; forces `-ss 0` when `duration <= 3.5s` while keeping `-t 3.0` + reverb tail pad
    - Applies `0.0045 bpp` (`min_kbps >= 45 kbps`) VBV so `Bitrate Starve` macroblocks appear clearly in 3s preview
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._temp_files: set[str] = set()
        self._cancelled = False

    def is_cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def cancel_and_cleanup(self) -> bool:
        with self._lock:
            self._cancelled = True
            files_to_clean = list(self._temp_files)
            self._temp_files.clear()

        PROC_MANAGER.kill_procs(category="preview")
        for fp in files_to_clean:
            _safe_remove_path(fp)
        _sweep_old_preview_files("preview_")
        return True

    def render_dynamic_3s(
        self,
        media_info: Optional[dict[str, Any]],
        job_cfg: dict[str, Any],
        include_audio: bool = False,
        abort_check: Optional[Callable[[], bool]] = None,
        vocal_mode: Optional[str] = None,
        bg_mix: Optional[float] = None,
        fuse_sec: Optional[float] = None,
    ) -> dict[str, Any]:
        self.cancel_and_cleanup()

        bins = find_binaries()
        ffmpeg = bins["ffmpeg"]
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found"}

        pid_dir = get_pid_temp_dir()
        uid = uuid.uuid4().hex[:8]
        out_name = f"preview_{uid}.mp4"
        out_path = os.path.join(pid_dir, out_name)
        orig_name = f"preview_orig_{uid}.mp4"
        orig_path = os.path.join(pid_dir, orig_name)

        has_real_media = bool(media_info and media_info.get("ok"))
        has_vid = bool(has_real_media and media_info.get("has_video"))
        has_aud = bool(has_real_media and media_info.get("has_audio"))
        src_fps = float(media_info.get("fps", 24.0)) if has_vid else 24.0
        is_hdr = bool(media_info.get("is_hdr", False)) if has_vid else False
        dur = float(media_info.get("duration") or 3.0) if has_real_media else 3.0
        eff_fuse_sec = resolve_job_fuse_sec(job_cfg, dur, fuse_sec=fuse_sec) if has_real_media else 0.0

        if has_vid:
            rw = int(media_info.get("display_width") or media_info.get("width") or 640)
            rh = int(media_info.get("display_height") or media_info.get("height") or 360)
            scale_r = min(1.0, 480.0 / max(1, max(rw, rh)))
            pw = max(32, int(round(rw * scale_r / 2.0)) * 2)
            ph = max(32, int(round(rh * scale_r / 2.0)) * 2)
            start_sec = 0.0 if dur <= 3.5 else max(0.0, round(dur * 0.5 - 1.5, 2))
        else:
            pw, ph = 480, 270
            start_sec = 0.0

        if eff_fuse_sec > 0.0:
            win_start = max(0.0, round(eff_fuse_sec - 1.5, 3))
            local_fuse = round(eff_fuse_sec - win_start, 3)
            target_b_out = round(min(3.0 - local_fuse, max(0.5, dur - eff_fuse_sec)), 3)
        else:
            win_start = start_sec
            local_fuse = 0.0
            target_b_out = 3.0

        with self._lock:
            self._cancelled = False
            self._temp_files.add(out_path)
            if not include_audio:
                self._temp_files.add(orig_path)

        def _should_abort() -> bool:
            return self.is_cancelled() or bool(abort_check and abort_check())

        # Only generate Hold-Original reference video for Shredder's muted dynamic loop (`include_audio == False`)
        if not include_audio:
            orig_cmd: list[str] = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
            ref_start = win_start if eff_fuse_sec > 0.0 else start_sec
            ref_dur = f"{(local_fuse + target_b_out):.3f}" if eff_fuse_sec > 0.0 else "3.0"
            if has_vid:
                vf_orig = f"scale={pw}:{ph}"
                if is_hdr and has_zscale():
                    vf_orig = (
                        "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p,"
                        + vf_orig
                    )
                orig_cmd.extend([
                    "-ss", str(ref_start),
                    "-i", media_info["path"],
                    "-t", ref_dur,
                    "-vf", f"{vf_orig},format=yuv420p",
                    "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-fps_mode", "cfr", "-metadata:s:v:0", "rotate=",
                    orig_path,
                ])
            else:
                orig_cmd.extend([
                    "-f", "lavfi", "-i", f"testsrc2=duration=3:size={pw}x{ph}:rate=24",
                    "-t", "3.0",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    orig_path,
                ])

            r_orig = PROC_MANAGER.run_logged(
                cmd=orig_cmd,
                category="preview",
                timeout=15.0,
                cleanup_paths=[orig_path, out_path],
                abort_check=_should_abort,
            )
            if not r_orig.get("ok") or not os.path.isfile(orig_path):
                self.cancel_and_cleanup()
                if r_orig.get("timed_out"):
                    return {"ok": False, "timed_out": True, "reason": "timeout", "error": r_orig.get("error_tail")}
                if r_orig.get("cancelled") or _should_abort():
                    return {"ok": False, "cancelled": True}
                return {"ok": False, "error": r_orig.get("error_tail") or "Original 3s reference failed"}

        v_params = resolve_job_video_params(job_cfg)
        emit_audio = bool(include_audio and (has_aud or not has_vid))
        eff_vocal_mode, eff_bg_mix = resolve_job_vocal_config(job_cfg, vocal_mode=vocal_mode, bg_mix=bg_mix)
        use_vocal_iso = bool(emit_audio and has_aud and eff_vocal_mode in ("vocals", "bg"))

        req_spd = resolve_job_requested_speed(job_cfg, has_audio=emit_audio) if include_audio else 1.0
        eff_spd = compute_effective_speed(
            requested_speed=req_spd,
            duration=dur,
            src_fps=src_fps,
            fps_drop_pct=float(v_params.get("fps_drop", 0.0)),
        )

        # ---- v2.4 FUSE Two-Segment 3s Preview (`[win_start, eff_fuse_sec]` clean -> `[eff_fuse_sec, ...]` explosion) ----
        if eff_fuse_sec > 0.0 and has_real_media:
            need_b = max(1.6, target_b_out + 0.1)
            raw_b_slice = round(min(dur - eff_fuse_sec, max(1.6, need_b * max(1.0, eff_spd))), 3)
            fps_prev = _cap_cfr_fps_for_h264_l41(
                pw,
                ph,
                _resolve_cfr_target_fps(src_fps=src_fps, fps_eff=src_fps, fps_drop_active=False),
            )
            seg_a_v = os.path.join(pid_dir, f"preview_fsega_{uid}.mp4")
            seg_b_v = os.path.join(pid_dir, f"preview_fsegb_{uid}.mp4")
            v_list_p = os.path.join(pid_dir, f"preview_fvlist_{uid}.txt")
            fuse_temps = [seg_a_v, seg_b_v, v_list_p]
            with self._lock:
                for ft in fuse_temps:
                    self._temp_files.add(ft)

            prev_x264_flags = [
                "-c:v", "libx264", "-preset", "ultrafast",
                "-bf", "0", "-refs", "1", "-profile:v", "main", "-level", "4.1",
                "-x264-params", "stitchable=1", "-pix_fmt", "yuv420p",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-fps_mode", "cfr", "-r", str(fps_prev),
                "-video_track_timescale", "90000", "-metadata:s:v:0", "rotate=",
            ]

            try:
                voc_wav = ""
                bg_wav = ""
                if use_vocal_iso:
                    try:
                        voc_wav, bg_wav = _ensure_vocal_stems_for_job(
                            input_path=media_info["path"],
                            vocal_mode=eff_vocal_mode,
                            ffmpeg_bin=ffmpeg,
                            abort_check=_should_abort,
                        )
                    except Exception as exc:
                        self.cancel_and_cleanup()
                        if _should_abort():
                            return {"ok": False, "cancelled": True}
                        return {"ok": False, "error": str(exc)}

                # 1. Preview Video Segment A (clean original `[win_start, eff_fuse_sec]`)
                vf_a_list: list[str] = []
                if has_vid and is_hdr and has_zscale():
                    vf_a_list.append(
                        "scale='min(480,iw)':'min(480,ih)':force_original_aspect_ratio=decrease,"
                        "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p"
                    )
                vf_a_list.append(f"scale={pw}:{ph},setsar=1,fps={fps_prev},format=yuv420p")

                cmd_pa = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
                if has_vid:
                    cmd_pa.extend(["-ss", f"{win_start:.3f}", "-t", f"{local_fuse:.3f}", "-i", media_info["path"]])
                else:
                    cmd_pa.extend(["-f", "lavfi", "-i", f"testsrc2=duration={local_fuse:.3f}:size={pw}x{ph}:rate={fps_prev}"])
                cmd_pa.extend(["-an", "-vf", ",".join(vf_a_list)] + prev_x264_flags + ["-crf", "18", seg_a_v])

                r_pa = PROC_MANAGER.run_logged(
                    cmd=cmd_pa,
                    category="preview",
                    timeout=15.0,
                    cleanup_paths=fuse_temps + [out_path],
                    abort_check=_should_abort,
                )
                if not r_pa.get("ok") or not os.path.isfile(seg_a_v):
                    self.cancel_and_cleanup()
                    if r_pa.get("timed_out"):
                        return {"ok": False, "timed_out": True, "reason": "timeout", "error": r_pa.get("error_tail")}
                    if r_pa.get("cancelled") or _should_abort():
                        return {"ok": False, "cancelled": True}
                    return {"ok": False, "error": r_pa.get("error_tail") or "Preview FUSE Segment A failed"}

                # 2. Preview Video Segment B (detonated `[eff_fuse_sec, ...]` truncated to `target_b_out`)
                vf_b_parts, enc_hints_b = build_video_ruin_filters(
                    video_mode="shredder",
                    quick_raw=None,
                    shred_raw=v_params,
                    eff_w=pw,
                    eff_h=ph,
                    src_fps=src_fps,
                    single_frame=False,
                    duration=raw_b_slice,
                    is_hdr=is_hdr,
                    effective_speed=eff_spd,
                    include_reverse=bool(job_cfg.get("reverse_video")),
                    max_dim=480,
                    include_bitrate_starve=True,
                )
                vf_b_chain: list[str] = ["setpts=PTS-STARTPTS"]
                if vf_b_parts:
                    vf_b_chain.extend(vf_b_parts)
                elif has_vid and is_hdr and has_zscale():
                    vf_b_chain.append(
                        "scale='min(480,iw)':'min(480,ih)':force_original_aspect_ratio=decrease,"
                        "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p"
                    )

                if float(v_params.get("fps_drop", 0.0)) > 0.5:
                    vf_b_chain.append(f"fps={fps_prev}")
                if float(v_params.get("wide_stretch", 0.0)) > 0.5:
                    vf_b_chain.append(
                        f"scale={pw}:{ph}:force_original_aspect_ratio=decrease,"
                        f"pad={pw}:{ph}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,format=yuv420p"
                    )
                else:
                    n_flag = ":flags=neighbor" if enc_hints_b.get("uses_neighbor") else ""
                    vf_b_chain.append(f"scale={pw}:{ph}{n_flag},setsar=1,format=yuv420p")

                cmd_pb = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
                if has_vid:
                    cmd_pb.extend(["-ss", f"{eff_fuse_sec:.3f}", "-t", f"{raw_b_slice:.3f}", "-i", media_info["path"]])
                else:
                    cmd_pb.extend(["-f", "lavfi", "-i", f"testsrc2=duration={raw_b_slice:.3f}:size={pw}x{ph}:rate={fps_prev}"])
                cmd_pb.extend(["-an", "-vf", ",".join(vf_b_chain), "-t", f"{target_b_out:.3f}"] + prev_x264_flags)
                if enc_hints_b.get("bv_kbps") is not None:
                    kbps_b = int(enc_hints_b["bv_kbps"])
                    cmd_pb.extend(["-b:v", f"{kbps_b}k", "-maxrate", f"{int(kbps_b * 1.2)}k", "-bufsize", f"{int(kbps_b * 2)}k"])
                else:
                    cmd_pb.extend(["-crf", "20"])
                cmd_pb.append(seg_b_v)

                r_pb = PROC_MANAGER.run_logged(
                    cmd=cmd_pb,
                    category="preview",
                    timeout=15.0,
                    cleanup_paths=fuse_temps + [out_path],
                    abort_check=_should_abort,
                )
                if not r_pb.get("ok") or not os.path.isfile(seg_b_v):
                    self.cancel_and_cleanup()
                    if r_pb.get("timed_out"):
                        return {"ok": False, "timed_out": True, "reason": "timeout", "error": r_pb.get("error_tail")}
                    if r_pb.get("cancelled") or _should_abort():
                        return {"ok": False, "cancelled": True}
                    return {"ok": False, "error": r_pb.get("error_tail") or "Preview FUSE Segment B failed"}

                with open(v_list_p, "w", encoding="utf-8") as vfp:
                    for vp_seg in (seg_a_v, seg_b_v):
                        sp_norm = os.path.abspath(vp_seg).replace("\\", "/").replace("'", "'\\''")
                        vfp.write(f"file '{sp_norm}'\n")

                # 3. Seamless video copy concat + stitched PCM audio single-pass AAC mux
                cmd_pmux = [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-safe", "0", "-i", v_list_p,
                ]
                if emit_audio and has_aud:
                    if use_vocal_iso:
                        b_afc = build_vocal_remix_filter_complex(
                            voc_in_idx=2,
                            bg_in_idx=3,
                            job_cfg=job_cfg,
                            bg_mix=eff_bg_mix,
                            effective_speed=eff_spd,
                            include_reverse=bool(job_cfg.get("reverse_audio")),
                            pad_reverb_tail=False,
                            out_label="braw",
                            vocal_mode=eff_vocal_mode,
                        )
                        mux_fc = (
                            f"[1:a]{AUDIO_STEREO_NORM},atrim=0:{local_fuse:.3f},asetpts=PTS-STARTPTS[asega];"
                            f"{b_afc};"
                            f"[braw]atrim=0:{target_b_out:.3f},asetpts=PTS-STARTPTS[asegb];"
                            f"[asega][asegb]concat=n=2:v=0:a=1[aout]"
                        )
                        cmd_pmux.extend([
                            "-ss", f"{win_start:.3f}", "-t", f"{local_fuse:.3f}", "-i", media_info["path"],
                            "-ss", f"{eff_fuse_sec:.3f}", "-t", f"{raw_b_slice:.3f}", "-i", voc_wav,
                            "-ss", f"{eff_fuse_sec:.3f}", "-t", f"{raw_b_slice:.3f}", "-i", bg_wav,
                            "-filter_complex", mux_fc,
                            "-map", "0:v:0", "-map", "[aout]",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                        ])
                    else:
                        af_pb = build_audio_chain_for_job(
                            job_cfg=job_cfg,
                            effective_speed=eff_spd,
                            include_reverse=bool(job_cfg.get("reverse_audio")),
                            pad_reverb_tail=False,
                        )
                        af_pb_str = ",".join(af_pb) if af_pb else AUDIO_STEREO_NORM
                        mux_fc = (
                            f"[1:a]{AUDIO_STEREO_NORM},atrim=0:{local_fuse:.3f},asetpts=PTS-STARTPTS[asega];"
                            f"[2:a]{af_pb_str},atrim=0:{target_b_out:.3f},asetpts=PTS-STARTPTS[asegb];"
                            f"[asega][asegb]concat=n=2:v=0:a=1[aout]"
                        )
                        cmd_pmux.extend([
                            "-ss", f"{win_start:.3f}", "-t", f"{local_fuse:.3f}", "-i", media_info["path"],
                            "-ss", f"{eff_fuse_sec:.3f}", "-t", f"{raw_b_slice:.3f}", "-i", media_info["path"],
                            "-filter_complex", mux_fc,
                            "-map", "0:v:0", "-map", "[aout]",
                            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                        ])
                else:
                    cmd_pmux.extend(["-map", "0:v:0", "-c:v", "copy", "-an"])
                cmd_pmux.extend(["-movflags", "+faststart", out_path])

                r_pmux = PROC_MANAGER.run_logged(
                    cmd=cmd_pmux,
                    category="preview",
                    timeout=15.0,
                    cleanup_paths=fuse_temps + [out_path],
                    abort_check=_should_abort,
                )
            finally:
                for ft in fuse_temps:
                    _safe_remove_path(ft)
                    with self._lock:
                        self._temp_files.discard(ft)

            if not r_pmux.get("ok") or not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
                self.cancel_and_cleanup()
                if r_pmux.get("timed_out"):
                    return {"ok": False, "timed_out": True, "reason": "timeout", "error": r_pmux.get("error_tail")}
                if r_pmux.get("cancelled") or _should_abort():
                    return {"ok": False, "cancelled": True}
                return {"ok": False, "error": r_pmux.get("error_tail") or "3s FUSE preview mux failed"}

            ts = int(time.time() * 1000)
            return {
                "ok": True,
                "file_path": out_path,
                "url": f"/temp/{out_name}?t={ts}",
                "orig_video_url": "" if include_audio else f"/temp/{orig_name}?t={ts}",
            }

        af_parts: list[str] = []
        if emit_audio and not use_vocal_iso:
            af_parts = build_audio_chain_for_job(
                job_cfg=job_cfg,
                effective_speed=eff_spd,
                include_reverse=bool(job_cfg.get("reverse_audio")),
                pad_reverb_tail=(has_aud and dur <= 3.5),
            )

        vf_parts, enc_hints = build_video_ruin_filters(
            video_mode="shredder",
            quick_raw=None,
            shred_raw=v_params,
            eff_w=pw,
            eff_h=ph,
            src_fps=src_fps,
            single_frame=False,
            duration=min(dur, 3.5) if has_vid else 3.0,
            is_hdr=is_hdr,
            effective_speed=eff_spd,
            include_reverse=bool(job_cfg.get("reverse_video")),
            max_dim=480,
            include_bitrate_starve=True,
        )
        if not vf_parts:
            vf_parts = [
                f"scale='min(480,iw)':'min(480,ih)':force_original_aspect_ratio=decrease",
                "scale='max(16,trunc(min(iw,480)/2)*2)':'max(16,trunc(min(ih,480)/2)*2)',format=yuv420p",
            ]
        merged_vf = ",".join(vf_parts)

        if use_vocal_iso:
            try:
                voc_wav, bg_wav = _ensure_vocal_stems_for_job(
                    input_path=media_info["path"],
                    vocal_mode=eff_vocal_mode,
                    ffmpeg_bin=ffmpeg,
                    abort_check=_should_abort,
                )
            except Exception as exc:
                self.cancel_and_cleanup()
                if _should_abort():
                    return {"ok": False, "cancelled": True}
                return {"ok": False, "error": str(exc)}

            slice_win = f"{max(3.5, round(3.2 * max(1.0, eff_spd), 2))}"
            audio_fc = build_vocal_remix_filter_complex(
                voc_in_idx=1,
                bg_in_idx=2,
                job_cfg=job_cfg,
                bg_mix=eff_bg_mix,
                effective_speed=eff_spd,
                include_reverse=bool(job_cfg.get("reverse_audio")),
                pad_reverb_tail=(has_aud and dur <= 3.5),
                out_label="aout",
                vocal_mode=eff_vocal_mode,
            )
            cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
            if has_vid:
                cmd.extend(["-ss", str(start_sec), "-t", slice_win, "-i", media_info["path"]])
            else:
                cmd.extend(["-f", "lavfi", "-i", f"testsrc2=duration=3:size={pw}x{ph}:rate=24"])
            cmd.extend([
                "-ss", str(start_sec), "-t", slice_win, "-i", voc_wav,
                "-ss", str(start_sec), "-t", slice_win, "-i", bg_wav,
                "-filter_complex", f"[0:v]{merged_vf}[vout];{audio_fc}",
                "-map", "[vout]",
                "-map", "[aout]",
                "-t", "3.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-fps_mode", "cfr",
                "-metadata:s:v:0", "rotate=",
            ])
            if enc_hints.get("bv_kbps") is not None:
                kbps = int(enc_hints["bv_kbps"])
                cmd.extend([
                    "-b:v", f"{kbps}k",
                    "-maxrate", f"{int(kbps * 1.2)}k",
                    "-bufsize", f"{int(kbps * 2)}k",
                ])
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", out_path])
        else:
            cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
            if has_vid:
                cmd.extend(["-ss", str(start_sec), "-i", media_info["path"]])
            else:
                cmd.extend(["-f", "lavfi", "-i", f"testsrc2=duration=3:size={pw}x{ph}:rate=24"])
                if emit_audio:
                    synth = (
                        "0.30*sin(2*PI*t*(196+98*mod(floor(t*4),3)))"
                        "+0.22*sin(2*PI*t*392)"
                    )
                    cmd.extend(["-f", "lavfi", "-i", f"aevalsrc='{synth}':s=48000:d=3.0"])

            cmd.extend([
                "-t", "3.0",
                "-vf", merged_vf,
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-fps_mode", "cfr",
                "-metadata:s:v:0", "rotate=",
            ])
            if enc_hints.get("bv_kbps") is not None:
                kbps = int(enc_hints["bv_kbps"])
                cmd.extend([
                    "-b:v", f"{kbps}k",
                    "-maxrate", f"{int(kbps * 1.2)}k",
                    "-bufsize", f"{int(kbps * 2)}k",
                ])

            if emit_audio:
                if af_parts:
                    cmd.extend(["-af", ",".join(af_parts)])
                cmd.extend(["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
            else:
                cmd.append("-an")

            cmd.extend(["-movflags", "+faststart", out_path])

        r_main = PROC_MANAGER.run_logged(
            cmd=cmd,
            category="preview",
            timeout=15.0,
            cleanup_paths=[out_path] + ([] if include_audio else [orig_path]),
            abort_check=_should_abort,
        )

        if not r_main.get("ok") or not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
            self.cancel_and_cleanup()
            if r_main.get("timed_out"):
                return {"ok": False, "timed_out": True, "reason": "timeout", "error": r_main.get("error_tail")}
            if r_main.get("cancelled") or _should_abort():
                return {"ok": False, "cancelled": True}
            return {"ok": False, "error": r_main.get("error_tail") or "3s preview failed"}

        ts = int(time.time() * 1000)
        return {
            "ok": True,
            "file_path": out_path,
            "url": f"/temp/{out_name}?t={ts}",
            "orig_video_url": "" if include_audio else f"/temp/{orig_name}?t={ts}",
        }


# ==============================================================================
# Live Progress-Streaming, Deadlock-Free & Abortable Render Controller (v2.1)
# ==============================================================================

def _parse_out_time_seconds(line: str) -> Optional[float]:
    if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
        val = line.split("=", 1)[1].strip()
        if val.lstrip("-").isdigit():
            return max(0.0, int(val) / 1_000_000.0)
    elif line.startswith("out_time="):
        val = line.split("=", 1)[1].strip()
        parts = val.split(":")
        if len(parts) == 3:
            try:
                return max(0.0, int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]))
            except ValueError:
                return None
    return None


class RenderController:
    """
    v2.1 Deadlock-free export controller backed by `PROC_MANAGER`:
    - Disk free-space precheck + same-drive hidden temp workspace + read-only Desktop fallback
    - Accurate `expected_duration = input_duration / effective_speed` progress (`1%..99%` -> `100%`)
    - 3-Stage Seamless Segmented Reverse for `> 30s` videos (constant ~1GB RAM, zero 15s seam pops)
    - Instant Cancel / Close-Window abort with `proc.kill(); proc.wait(timeout=2)` and zero leftover files
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._aborted = False
        self._active_cleanup_paths: list[str] = []

    def is_aborted(self) -> bool:
        with self._lock:
            return self._aborted

    def abort(self) -> bool:
        with self._lock:
            self._aborted = True
            paths = list(self._active_cleanup_paths)
            self._active_cleanup_paths.clear()

        PROC_MANAGER.kill_procs(category="export")
        for p in paths:
            _safe_remove_path(p)
        return True

    def _execute_segmented_reverse(
        self,
        ffmpeg: str,
        media_info: dict[str, Any],
        plan: dict[str, Any],
        ws: dict[str, Any],
        on_progress: Optional[Callable[[int], None]],
        on_stage: Optional[Callable[[dict[str, Any]], None]],
        t0: float,
    ) -> dict[str, Any]:
        """Step 3.3 & v2.1.1 Step 2: Three-stage 48kHz/CFR seamless segmented reverse with live 5->20->85->99->100% progress."""
        seg_dir = ws["temp_seg_dir"]
        temp_out = ws["temp_out_path"]
        os.makedirs(seg_dir, exist_ok=True)

        exp_dur = max(0.2, float(plan.get("expected_duration") or 1.0))
        has_audio = bool(plan.get("has_audio"))
        reverse_audio = bool(plan.get("reverse_audio"))
        vbv = plan.get("final_vbv_hints") or {}
        target_fps = int(plan.get("target_fps") or 30)
        timescale = max(1000, target_fps * 1000)

        last_pct = 0

        def _emit_pct(p: int) -> None:
            nonlocal last_pct
            clamped_p = min(99, max(1, int(p)))
            if clamped_p > last_pct:
                last_pct = clamped_p
                if on_progress:
                    on_progress(clamped_p)

        if on_stage:
            on_stage({"stage": "slice"})
        _emit_pct(5)

        # ---- Stage 1 (5% -> 20%): Non-reverse filters + 12s .mov CFR segmentation (48kHz stereo PCM audio) ----
        seg_pattern = os.path.join(seg_dir, "seg_%04d.mov")
        stage1_vf_cfr = f"{plan['stage1_vf']},fps={target_fps}"
        stage1_stems = plan.get("vocal_stems")
        stage1_audio_fc = plan.get("stage1_audio_fc")

        if stage1_stems and stage1_audio_fc:
            voc_s1, bg_s1 = stage1_stems
            cmd_s1 = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostats",
                "-progress",
                "pipe:1",
                "-stats_period",
                "0.15",
                "-y",
                "-i",
                media_info["path"],
                "-i",
                voc_s1,
                "-i",
                bg_s1,
                "-filter_complex",
                f"[0:v:0]{stage1_vf_cfr}[vout];{stage1_audio_fc}",
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-fps_mode",
                "cfr",
                "-r",
                str(target_fps),
                "-video_track_timescale",
                str(timescale),
                "-force_key_frames",
                "expr:gte(t,n_forced*12)",
                "-metadata:s:v:0",
                "rotate=",
                "-c:a",
                "pcm_s16le",
                "-ar",
                "48000",
                "-ac",
                "2",
            ]
        else:
            cmd_s1 = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostats",
                "-progress",
                "pipe:1",
                "-stats_period",
                "0.15",
                "-y",
                "-i",
                media_info["path"],
                "-vf",
                stage1_vf_cfr,
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "18",
                "-pix_fmt",
                "yuv420p",
                "-fps_mode",
                "cfr",
                "-r",
                str(target_fps),
                "-video_track_timescale",
                str(timescale),
                "-force_key_frames",
                "expr:gte(t,n_forced*12)",
                "-metadata:s:v:0",
                "rotate=",
            ]
            if has_audio:
                s1_af = plan.get("stage1_af") or AUDIO_STEREO_NORM
                cmd_s1.extend(["-af", s1_af, "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2"])
            else:
                cmd_s1.append("-an")

        cmd_s1.extend(["-f", "segment", "-segment_time", "12", "-reset_timestamps", "1", seg_pattern])

        def _on_s1_line(line: str) -> None:
            t_sec = _parse_out_time_seconds(line)
            if t_sec is not None:
                ratio = min(1.0, max(0.0, t_sec / exp_dur))
                _emit_pct(5 + int(round(ratio * 15.0)))

        r1 = PROC_MANAGER.run_logged(
            cmd=cmd_s1,
            category="export",
            timeout=None,
            cleanup_paths=[seg_dir, temp_out],
            on_stdout_line=_on_s1_line,
            abort_check=self.is_aborted,
        )
        if not r1.get("ok"):
            _safe_remove_path(seg_dir)
            _safe_remove_path(temp_out)
            if r1.get("cancelled") or self.is_aborted():
                return {"ok": False, "aborted": True, "reason": "aborted"}
            return {
                "ok": False,
                "reason": "ffmpeg_error",
                "error": r1.get("error_tail") or "Segmented reverse Stage 1 failed",
                "tech_log": f"Stage 1 Command:\n{' '.join(cmd_s1)}\n\nError:\n{r1.get('error_tail', '')}",
            }

        _emit_pct(20)

        # ---- Stage 2 (20% -> 85%): Reverse segments from last -> 0 with CFR & 48kHz stereo, live sub_progress ----
        seg_files = sorted(
            os.path.join(seg_dir, f)
            for f in os.listdir(seg_dir)
            if f.startswith("seg_") and f.endswith(".mov")
        )
        if not seg_files:
            _safe_remove_path(seg_dir)
            return {"ok": False, "reason": "ffmpeg_error", "error": "No segments produced in Stage 1"}

        rev_v_files: list[str] = []
        rev_a_files: list[str] = []
        total_segs = len(seg_files)
        avg_seg_dur = max(1.0, min(12.0, exp_dur / max(1, total_segs)))

        for idx, orig_seg in enumerate(reversed(seg_files)):
            if self.is_aborted():
                _safe_remove_path(seg_dir)
                _safe_remove_path(temp_out)
                return {"ok": False, "aborted": True, "reason": "aborted"}

            if on_stage:
                on_stage({"stage": "chunk", "current": idx + 1, "total": total_segs})
            _emit_pct(20 + int((idx / total_segs) * 65))

            seg_probe = probe_media(orig_seg)
            seg_dur = max(0.4, float(seg_probe.get("duration") or avg_seg_dur))

            rev_v_seg = os.path.join(seg_dir, f"rev_v_{idx:04d}.mov")
            rev_a_seg = os.path.join(seg_dir, f"rev_a_{idx:04d}.wav")
            cmd_s2: list[str] = [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostats",
                "-progress",
                "pipe:1",
                "-stats_period",
                "0.15",
                "-y",
                "-i",
                orig_seg,
                "-an",
                "-vf",
                f"reverse,fps={target_fps},format=yuv420p",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-fps_mode",
                "cfr",
                "-r",
                str(target_fps),
                "-video_track_timescale",
                str(timescale),
            ]
            if vbv.get("bv_kbps") is not None:
                kbps = int(vbv["bv_kbps"])
                cmd_s2.extend([
                    "-b:v",
                    f"{kbps}k",
                    "-maxrate",
                    f"{int(kbps * 1.2)}k",
                    "-bufsize",
                    f"{int(kbps * 2)}k",
                ])
            else:
                cmd_s2.extend(["-preset", "veryfast", "-crf", "20"])
            cmd_s2.append(rev_v_seg)

            if has_audio and seg_probe.get("has_audio"):
                s2_af = f"{AUDIO_STEREO_NORM},areverse" if reverse_audio else AUDIO_STEREO_NORM
                cmd_s2.extend(["-vn", "-af", s2_af, "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", rev_a_seg])

            def _make_s2_handler(chunk_idx: int, chunk_dur: float) -> Callable[[str], None]:
                def _on_s2_line(line: str) -> None:
                    t_sec = _parse_out_time_seconds(line)
                    if t_sec is not None:
                        sub_prog = min(0.99, max(0.0, t_sec / chunk_dur))
                        _emit_pct(20 + int(((chunk_idx + sub_prog) / total_segs) * 65))
                return _on_s2_line

            r2 = PROC_MANAGER.run_logged(
                cmd=cmd_s2,
                category="export",
                timeout=None,
                cleanup_paths=[seg_dir, temp_out],
                on_stdout_line=_make_s2_handler(idx, seg_dur),
                abort_check=self.is_aborted,
            )
            if not r2.get("ok"):
                _safe_remove_path(seg_dir)
                _safe_remove_path(temp_out)
                if r2.get("cancelled") or self.is_aborted():
                    return {"ok": False, "aborted": True, "reason": "aborted"}
                return {
                    "ok": False,
                    "reason": "ffmpeg_error",
                    "error": r2.get("error_tail") or f"Segmented reverse Stage 2 failed on chunk {idx}",
                    "tech_log": f"Stage 2 Command:\n{' '.join(cmd_s2)}\n\nError:\n{r2.get('error_tail', '')}",
                }

            # Immediately remove source segment so peak disk usage never doubles!
            _safe_remove_path(orig_seg)
            rev_v_files.append(rev_v_seg)
            if os.path.isfile(rev_a_seg):
                rev_a_files.append(rev_a_seg)
            _emit_pct(20 + int(((idx + 1) / total_segs) * 65))

        # ---- Stage 3 (85% -> 99% -> 100%): Separate pure-video CFR concat + pure-PCM audio concat -> MP4 ----
        if on_stage:
            on_stage({"stage": "mux"})
        _emit_pct(85)

        concat_v_txt = os.path.join(seg_dir, "concat_v.txt")
        with open(concat_v_txt, "w", encoding="utf-8") as cfp:
            for rf in rev_v_files:
                safe_p = os.path.abspath(rf).replace("\\", "/").replace("'", "'\\''")
                cfp.write(f"file '{safe_p}'\n")

        use_audio_concat = bool(has_audio and rev_a_files)
        concat_a_txt = os.path.join(seg_dir, "concat_a.txt")
        if use_audio_concat:
            with open(concat_a_txt, "w", encoding="utf-8") as afp:
                for af_seg in rev_a_files:
                    safe_ap = os.path.abspath(af_seg).replace("\\", "/").replace("'", "'\\''")
                    afp.write(f"file '{safe_ap}'\n")

        cmd_s3: list[str] = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostats",
            "-progress",
            "pipe:1",
            "-stats_period",
            "0.15",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            concat_v_txt,
        ]
        if use_audio_concat:
            cmd_s3.extend(["-f", "concat", "-safe", "0", "-i", concat_a_txt, "-map", "0:v:0", "-map", "1:a:0"])
            cmd_s3.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"])
        else:
            cmd_s3.extend(["-c:v", "copy", "-an"])
        cmd_s3.extend(["-movflags", "+faststart", temp_out])

        def _on_s3_line(line: str) -> None:
            t_sec = _parse_out_time_seconds(line)
            if t_sec is not None:
                ratio = min(1.0, max(0.0, t_sec / exp_dur))
                _emit_pct(85 + int(round(ratio * 14.0)))

        r3 = PROC_MANAGER.run_logged(
            cmd=cmd_s3,
            category="export",
            timeout=None,
            cleanup_paths=[seg_dir, temp_out],
            on_stdout_line=_on_s3_line,
            abort_check=self.is_aborted,
        )
        _safe_remove_path(seg_dir)

        if not r3.get("ok") or not os.path.isfile(temp_out) or os.path.getsize(temp_out) == 0:
            _safe_remove_path(temp_out)
            if r3.get("cancelled") or self.is_aborted():
                return {"ok": False, "aborted": True, "reason": "aborted"}
            return {
                "ok": False,
                "reason": "ffmpeg_error",
                "error": r3.get("error_tail") or "Segmented reverse Stage 3 concat failed",
                "tech_log": f"Stage 3 Command:\n{' '.join(cmd_s3)}\n\nError:\n{r3.get('error_tail', '')}",
            }

        final_out = atomic_finalize_output(
            temp_out_path=temp_out,
            input_path=media_info["path"],
            target_dir=ws["final_dir"],
            is_audio_only=False,
        )
        if on_progress:
            on_progress(100)

        elapsed = round(time.perf_counter() - t0, 2)
        out_size = os.path.getsize(final_out)
        return {
            "ok": True,
            "segmented_reverse": True,
            "readonly_fallback": ws["readonly_fallback"],
            "output_path": final_out,
            "output_name": os.path.basename(final_out),
            "output_dir": os.path.dirname(final_out),
            "output_size": format_size(out_size),
            "elapsed_sec": elapsed,
            "video_codec": plan["video_codec"],
            "merged_vf": plan["merged_vf"],
            "merged_af": plan["merged_af"],
        }

    def _execute_fuse_export(
        self,
        ffmpeg: str,
        media_info: dict[str, Any],
        job_cfg: dict[str, Any],
        plan: dict[str, Any],
        ws: dict[str, Any],
        on_progress: Optional[Callable[[int], None]],
        on_stage: Optional[Callable[[dict[str, Any]], None]],
        t0: float,
    ) -> dict[str, Any]:
        """
        v2.4 Two-Segment FUSE Delayed Detonation Export:
        - Pure-audio input (`is_audio_only`): `seg_a.wav + seg_b.wav -> libmp3lame -q:a 2`
        - Video with audio-only Fast-Path (`audio_fast_path`): `-c:v copy` (100% original video & HDR) + `seg_a.wav + seg_b.wav -> aac 192k 48kHz stereo`
        - Video + A/V modification: locked SPS/PPS (`COMMON_FUSE_X264_FLAGS`) `seg_a_v.mp4` + `seg_b_v.mp4` (with >30s segmented reverse support) + lossless PCM audio concat -> single AAC 192k 48kHz encode.
        """
        seg_dir = ws["temp_seg_dir"]
        temp_out = ws["temp_out_path"]
        os.makedirs(seg_dir, exist_ok=True)

        eff_fuse = float(plan["fuse_sec"])
        rem_dur = max(0.5, float(plan["rem_duration"]))
        eff_spd = max(0.1, float(plan["effective_speed"]))
        exp_b_dur = max(0.2, rem_dur / eff_spd)
        exp_total_dur = max(0.2, float(plan["expected_duration"]))
        is_audio_only = bool(plan["is_audio_only"])
        has_video = bool(plan["has_video"])
        has_audio = bool(plan["has_audio"])
        audio_fast_path = bool(plan["audio_fast_path"])
        eff_vocal_mode = str(plan["vocal_mode"])
        eff_bg_mix = float(plan["bg_mix"])
        vocal_stems = plan.get("vocal_stems")
        want_reverse_video = bool(plan["want_reverse_video"])
        want_reverse_audio = bool(plan["want_reverse_audio"])

        last_pct = 0

        def _emit_pct(p: int) -> None:
            nonlocal last_pct
            clamped_p = min(99, max(1, int(p)))
            if clamped_p > last_pct:
                last_pct = clamped_p
                if on_progress:
                    on_progress(clamped_p)

        def _fail_or_abort(run_res: dict[str, Any], cmd_used: list[str], label: str) -> dict[str, Any]:
            _safe_remove_path(seg_dir)
            _safe_remove_path(temp_out)
            if run_res.get("cancelled") or self.is_aborted():
                return {"ok": False, "aborted": True, "reason": "aborted"}
            cmd_str = " ".join(f'"{c}"' if " " in c else c for c in cmd_used)
            err_tail = run_res.get("error_tail") or f"{label} failed"
            return {
                "ok": False,
                "reason": "ffmpeg_error",
                "error": err_tail,
                "tech_log": f"{label} Command:\n{cmd_str}\n\nError:\n{err_tail}",
            }

        def _build_audio_segments(pct_start: int, pct_span: int) -> tuple[Optional[dict[str, Any]], str]:
            """Render `seg_a.wav` (`[0, eff_fuse]`) and `seg_b.wav` (`[eff_fuse, end]`) as 48kHz stereo PCM16 and return `(err_dict, a_list_txt)`."""
            seg_a_wav = os.path.join(seg_dir, "seg_a.wav")
            seg_b_wav = os.path.join(seg_dir, "seg_b.wav")
            a_list_txt = os.path.join(seg_dir, "a_list.txt")

            if self.is_aborted():
                _safe_remove_path(seg_dir)
                _safe_remove_path(temp_out)
                return {"ok": False, "aborted": True, "reason": "aborted"}, ""

            cmd_aa = [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                "-t", f"{eff_fuse:.3f}", "-i", media_info["path"],
                "-vn", "-af", AUDIO_STEREO_NORM,
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_a_wav,
            ]
            span_a = max(2, int(round(pct_span * (eff_fuse / exp_total_dur))))

            def _on_aa(line: str) -> None:
                ts_val = _parse_out_time_seconds(line)
                if ts_val is not None:
                    _emit_pct(pct_start + int(round(min(1.0, ts_val / max(0.1, eff_fuse)) * span_a)))

            r_aa = PROC_MANAGER.run_logged(
                cmd=cmd_aa,
                category="export",
                timeout=None,
                cleanup_paths=[seg_dir, temp_out],
                on_stdout_line=_on_aa,
                abort_check=self.is_aborted,
            )
            if not r_aa.get("ok") or not os.path.isfile(seg_a_wav):
                return _fail_or_abort(r_aa, cmd_aa, "FUSE Audio Segment A"), ""

            if self.is_aborted():
                _safe_remove_path(seg_dir)
                _safe_remove_path(temp_out)
                return {"ok": False, "aborted": True, "reason": "aborted"}, ""

            if eff_vocal_mode in ("vocals", "bg") and vocal_stems is not None:
                voc_wav, bg_wav = vocal_stems
                audio_fc = build_vocal_remix_filter_complex(
                    voc_in_idx=0,
                    bg_in_idx=1,
                    job_cfg=job_cfg,
                    bg_mix=eff_bg_mix,
                    effective_speed=eff_spd,
                    include_reverse=want_reverse_audio,
                    pad_reverb_tail=False,
                    out_label="aout",
                    vocal_mode=eff_vocal_mode,
                )
                cmd_ab = [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                    "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                    "-ss", f"{eff_fuse:.3f}", "-i", voc_wav,
                    "-ss", f"{eff_fuse:.3f}", "-i", bg_wav,
                    "-vn", "-filter_complex", audio_fc, "-map", "[aout]",
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_b_wav,
                ]
            else:
                af_b = build_audio_chain_for_job(
                    job_cfg=job_cfg,
                    effective_speed=eff_spd,
                    include_reverse=want_reverse_audio,
                    pad_reverb_tail=False,
                )
                af_b_str = ",".join(af_b) if af_b else AUDIO_STEREO_NORM
                cmd_ab = [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                    "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                    "-ss", f"{eff_fuse:.3f}", "-i", media_info["path"],
                    "-vn", "-af", af_b_str,
                    "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", seg_b_wav,
                ]

            span_b = max(2, pct_span - span_a)
            base_b = pct_start + span_a

            def _on_ab(line: str) -> None:
                ts_val = _parse_out_time_seconds(line)
                if ts_val is not None:
                    _emit_pct(base_b + int(round(min(1.0, ts_val / exp_b_dur) * span_b)))

            r_ab = PROC_MANAGER.run_logged(
                cmd=cmd_ab,
                category="export",
                timeout=None,
                cleanup_paths=[seg_dir, temp_out],
                on_stdout_line=_on_ab,
                abort_check=self.is_aborted,
            )
            if not r_ab.get("ok") or not os.path.isfile(seg_b_wav):
                return _fail_or_abort(r_ab, cmd_ab, "FUSE Audio Segment B"), ""

            if self.is_aborted():
                _safe_remove_path(seg_dir)
                _safe_remove_path(temp_out)
                return {"ok": False, "aborted": True, "reason": "aborted"}, ""

            with open(a_list_txt, "w", encoding="utf-8") as afp:
                for ap in (seg_a_wav, seg_b_wav):
                    safe_ap = os.path.abspath(ap).replace("\\", "/").replace("'", "'\\''")
                    afp.write(f"file '{safe_ap}'\n")
            return None, a_list_txt

        _emit_pct(3)

        # ---- Branch 1: Pure Audio Input (`seg_a.wav + seg_b.wav -> libmp3lame -q:a 2`) ----
        if is_audio_only:
            err_a, a_list_txt = _build_audio_segments(pct_start=4, pct_span=72)
            if err_a is not None:
                return err_a

            if on_stage:
                on_stage({"stage": "mux"})
            _emit_pct(78)

            cmd_mp3 = [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                "-f", "concat", "-safe", "0", "-i", a_list_txt,
                "-vn", "-c:a", "libmp3lame", "-q:a", "2", temp_out,
            ]

            def _on_mp3(line: str) -> None:
                ts_val = _parse_out_time_seconds(line)
                if ts_val is not None:
                    _emit_pct(78 + int(round(min(1.0, ts_val / exp_total_dur) * 21)))

            r_mp3 = PROC_MANAGER.run_logged(
                cmd=cmd_mp3,
                category="export",
                timeout=None,
                cleanup_paths=[seg_dir, temp_out],
                on_stdout_line=_on_mp3,
                abort_check=self.is_aborted,
            )
            if not r_mp3.get("ok") or not os.path.isfile(temp_out) or os.path.getsize(temp_out) == 0:
                return _fail_or_abort(r_mp3, cmd_mp3, "FUSE Pure Audio MP3 Mux")

            _safe_remove_path(seg_dir)
            final_out = atomic_finalize_output(
                temp_out_path=temp_out,
                input_path=media_info["path"],
                target_dir=ws["final_dir"],
                is_audio_only=True,
            )
            if on_progress:
                on_progress(100)
            elapsed = round(time.perf_counter() - t0, 2)
            return {
                "ok": True,
                "segmented_reverse": False,
                "fuse_sec": eff_fuse,
                "readonly_fallback": ws["readonly_fallback"],
                "output_path": final_out,
                "output_name": os.path.basename(final_out),
                "output_dir": os.path.dirname(final_out),
                "output_size": format_size(os.path.getsize(final_out)),
                "elapsed_sec": elapsed,
                "video_codec": "none",
                "merged_vf": None,
                "merged_af": plan["merged_af"],
            }

        # ---- Branch 2: Video Input with Pure-Audio Fast-Path (`-c:v copy` + stitched AAC) ----
        if audio_fast_path and has_video and has_audio:
            err_a, a_list_txt = _build_audio_segments(pct_start=4, pct_span=72)
            if err_a is not None:
                return err_a

            if on_stage:
                on_stage({"stage": "mux"})
            _emit_pct(78)

            cmd_fast = [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                "-i", media_info["path"],
                "-f", "concat", "-safe", "0", "-i", a_list_txt,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart",
                temp_out,
            ]

            def _on_fast(line: str) -> None:
                ts_val = _parse_out_time_seconds(line)
                if ts_val is not None:
                    _emit_pct(78 + int(round(min(1.0, ts_val / exp_total_dur) * 21)))

            r_fast = PROC_MANAGER.run_logged(
                cmd=cmd_fast,
                category="export",
                timeout=None,
                cleanup_paths=[temp_out],
                on_stdout_line=_on_fast,
                abort_check=self.is_aborted,
            )
            if r_fast.get("cancelled") or self.is_aborted():
                _safe_remove_path(seg_dir)
                _safe_remove_path(temp_out)
                return {"ok": False, "aborted": True, "reason": "aborted"}

            if r_fast.get("ok") and os.path.isfile(temp_out) and os.path.getsize(temp_out) > 0:
                _safe_remove_path(seg_dir)
                final_out = atomic_finalize_output(
                    temp_out_path=temp_out,
                    input_path=media_info["path"],
                    target_dir=ws["final_dir"],
                    is_audio_only=False,
                )
                if on_progress:
                    on_progress(100)
                elapsed = round(time.perf_counter() - t0, 2)
                return {
                    "ok": True,
                    "segmented_reverse": False,
                    "fuse_sec": eff_fuse,
                    "readonly_fallback": ws["readonly_fallback"],
                    "output_path": final_out,
                    "output_name": os.path.basename(final_out),
                    "output_dir": os.path.dirname(final_out),
                    "output_size": format_size(os.path.getsize(final_out)),
                    "elapsed_sec": elapsed,
                    "video_codec": "copy",
                    "merged_vf": None,
                    "merged_af": plan["merged_af"],
                }
            # If source container had an MP4-incompatible video stream, clean temp_out and fall through to Branch 3
            _safe_remove_path(temp_out)

        # ---- Branch 3: Full Dual A/V Two-Segment Splicing (Locked SPS/PPS Main@L4.1) ----
        disp_w = int(plan["disp_w"])
        disp_h = int(plan["disp_h"])
        src_fps = float(plan["src_fps"])
        is_hdr = bool(plan["is_hdr"])
        v_params = plan["v_params"]

        cap_scale = min(1.0, 1920.0 / max(1.0, float(max(disp_w, disp_h))))
        W_A = min(1920, max(64, (int(round(disp_w * cap_scale)) // 2) * 2))
        H_A = min(1920, max(64, (int(round(disp_h * cap_scale)) // 2) * 2))
        fps_A = _cap_cfr_fps_for_h264_l41(
            W_A,
            H_A,
            _resolve_cfr_target_fps(src_fps=src_fps, fps_eff=src_fps, fps_drop_active=False),
        )

        # 1. Video Segment A (`[0, eff_fuse]`, `-an`, `-crf 18`, forward 1.0x)
        seg_a_v = os.path.join(seg_dir, "seg_a_v.mp4")
        vf_a_parts: list[str] = []
        if is_hdr and has_zscale():
            vf_a_parts.append(
                "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease,"
                "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p"
            )
        vf_a_parts.append(f"scale={W_A}:{H_A},setsar=1,fps={fps_A},format=yuv420p")

        cmd_va = (
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                "-t", f"{eff_fuse:.3f}", "-i", media_info["path"],
                "-an", "-vf", ",".join(vf_a_parts),
            ]
            + list(COMMON_FUSE_X264_FLAGS)
            + ["-crf", "18", "-fps_mode", "cfr", "-r", str(fps_A), "-metadata:s:v:0", "rotate=", seg_a_v]
        )

        pct_a_end = max(12, min(40, int(round(5 + 60.0 * (eff_fuse / exp_total_dur)))))

        def _on_va(line: str) -> None:
            ts_val = _parse_out_time_seconds(line)
            if ts_val is not None:
                ratio = min(1.0, ts_val / max(0.1, eff_fuse))
                _emit_pct(5 + int(round(ratio * (pct_a_end - 5))))

        r_va = PROC_MANAGER.run_logged(
            cmd=cmd_va,
            category="export",
            timeout=None,
            cleanup_paths=[seg_dir, temp_out],
            on_stdout_line=_on_va,
            abort_check=self.is_aborted,
        )
        if not r_va.get("ok") or not os.path.isfile(seg_a_v):
            return _fail_or_abort(r_va, cmd_va, "FUSE Video Segment A")

        if self.is_aborted():
            _safe_remove_path(seg_dir)
            _safe_remove_path(temp_out)
            return {"ok": False, "aborted": True, "reason": "aborted"}

        _emit_pct(pct_a_end)

        # 2. Video Segment B (`[eff_fuse, end]`, `-an`, full Video Lab / speed / reverse / >30s segmented reverse)
        use_seg_b_long_rev = bool(want_reverse_video and rem_dur > 30.0)
        vf_b_core, enc_hints_b = build_video_ruin_filters(
            video_mode="shredder",
            quick_raw=None,
            shred_raw=v_params,
            eff_w=W_A,
            eff_h=H_A,
            src_fps=src_fps,
            single_frame=False,
            duration=rem_dur,
            is_hdr=is_hdr,
            effective_speed=eff_spd,
            include_reverse=(want_reverse_video and not use_seg_b_long_rev),
            max_dim=1920,
            include_bitrate_starve=(not use_seg_b_long_rev),
        )
        vf_b_list: list[str] = ["setpts=PTS-STARTPTS"]
        if vf_b_core:
            vf_b_list.extend(vf_b_core)
        elif is_hdr and has_zscale():
            vf_b_list.append(
                "scale='min(1920,iw)':'min(1920,ih)':force_original_aspect_ratio=decrease,"
                "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=reinhard,zscale=t=bt709,format=yuv420p"
            )

        if float(v_params.get("fps_drop", 0.0)) > 0.5 or use_seg_b_long_rev:
            vf_b_list.append(f"fps={fps_A}")

        if float(v_params.get("wide_stretch", 0.0)) > 0.5:
            vf_b_list.append(
                f"scale={W_A}:{H_A}:force_original_aspect_ratio=decrease,"
                f"pad={W_A}:{H_A}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,format=yuv420p"
            )
        else:
            n_flag = ":flags=neighbor" if enc_hints_b.get("uses_neighbor") else ""
            vf_b_list.append(f"scale={W_A}:{H_A}{n_flag},setsar=1,format=yuv420p")

        v_concat_segments: list[str] = [seg_a_v]
        pct_v_done = 70 if has_audio else 86

        if use_seg_b_long_rev:
            _, vbv_b_final = build_video_ruin_filters(
                video_mode="shredder",
                quick_raw=None,
                shred_raw=v_params,
                eff_w=W_A,
                eff_h=H_A,
                src_fps=src_fps,
                single_frame=False,
                duration=rem_dur,
                is_hdr=is_hdr,
                effective_speed=eff_spd,
                include_reverse=False,
                max_dim=1920,
                include_bitrate_starve=True,
            )
            if on_stage:
                on_stage({"stage": "slice"})
            b_seg_pat = os.path.join(seg_dir, "b_seg_%04d.mov")
            cmd_bs1 = [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                "-ss", f"{eff_fuse:.3f}", "-i", media_info["path"],
                "-an", "-vf", ",".join(vf_b_list),
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
                "-fps_mode", "cfr", "-r", str(fps_A), "-video_track_timescale", "90000",
                "-force_key_frames", "expr:gte(t,n_forced*12)",
                "-metadata:s:v:0", "rotate=",
                "-f", "segment", "-segment_time", "12", "-reset_timestamps", "1", b_seg_pat,
            ]
            pct_bs1_end = pct_a_end + 12

            def _on_bs1(line: str) -> None:
                ts_val = _parse_out_time_seconds(line)
                if ts_val is not None:
                    _emit_pct(pct_a_end + int(round(min(1.0, ts_val / exp_b_dur) * 12)))

            r_bs1 = PROC_MANAGER.run_logged(
                cmd=cmd_bs1,
                category="export",
                timeout=None,
                cleanup_paths=[seg_dir, temp_out],
                on_stdout_line=_on_bs1,
                abort_check=self.is_aborted,
            )
            if not r_bs1.get("ok"):
                return _fail_or_abort(r_bs1, cmd_bs1, "FUSE Segmented Reverse Stage 1")

            b_chunks = sorted(
                os.path.join(seg_dir, fn)
                for fn in os.listdir(seg_dir)
                if fn.startswith("b_seg_") and fn.endswith(".mov")
            )
            if not b_chunks:
                _safe_remove_path(seg_dir)
                return {"ok": False, "reason": "ffmpeg_error", "error": "No video segments produced for FUSE Segment B"}

            tot_b = len(b_chunks)
            rev_span = max(8, pct_v_done - pct_bs1_end)
            for b_idx, orig_b_chunk in enumerate(reversed(b_chunks)):
                if self.is_aborted():
                    _safe_remove_path(seg_dir)
                    _safe_remove_path(temp_out)
                    return {"ok": False, "aborted": True, "reason": "aborted"}
                if on_stage:
                    on_stage({"stage": "chunk", "current": b_idx + 1, "total": tot_b})
                rev_b_mp4 = os.path.join(seg_dir, f"seg_b_rev_{b_idx:04d}.mp4")
                cmd_bs2 = (
                    [
                        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                        "-i", orig_b_chunk, "-an",
                        "-vf", f"reverse,fps={fps_A},setsar=1,format=yuv420p",
                    ]
                    + list(COMMON_FUSE_X264_FLAGS)
                    + ["-fps_mode", "cfr", "-r", str(fps_A), "-metadata:s:v:0", "rotate="]
                )
                if vbv_b_final.get("bv_kbps") is not None:
                    kbps_bf = int(vbv_b_final["bv_kbps"])
                    cmd_bs2.extend(["-b:v", f"{kbps_bf}k", "-maxrate", f"{int(kbps_bf * 1.2)}k", "-bufsize", f"{int(kbps_bf * 2)}k"])
                else:
                    cmd_bs2.extend(["-crf", "20"])
                cmd_bs2.append(rev_b_mp4)

                r_bs2 = PROC_MANAGER.run_logged(
                    cmd=cmd_bs2,
                    category="export",
                    timeout=None,
                    cleanup_paths=[seg_dir, temp_out],
                    abort_check=self.is_aborted,
                )
                if not r_bs2.get("ok") or not os.path.isfile(rev_b_mp4):
                    return _fail_or_abort(r_bs2, cmd_bs2, f"FUSE Segmented Reverse Chunk {b_idx}")
                _safe_remove_path(orig_b_chunk)
                v_concat_segments.append(rev_b_mp4)
                _emit_pct(pct_bs1_end + int(round(((b_idx + 1) / tot_b) * rev_span)))
        else:
            seg_b_v = os.path.join(seg_dir, "seg_b_v.mp4")
            cmd_vb = (
                [
                    ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
                    "-progress", "pipe:1", "-stats_period", "0.15", "-y",
                    "-ss", f"{eff_fuse:.3f}", "-i", media_info["path"],
                    "-an", "-vf", ",".join(vf_b_list),
                ]
                + list(COMMON_FUSE_X264_FLAGS)
                + ["-fps_mode", "cfr", "-r", str(fps_A), "-metadata:s:v:0", "rotate="]
            )
            if enc_hints_b.get("bv_kbps") is not None:
                kbps_b = int(enc_hints_b["bv_kbps"])
                cmd_vb.extend(["-b:v", f"{kbps_b}k", "-maxrate", f"{int(kbps_b * 1.2)}k", "-bufsize", f"{int(kbps_b * 2)}k"])
            else:
                cmd_vb.extend(["-crf", "20"])
            cmd_vb.append(seg_b_v)

            vb_span = max(8, pct_v_done - pct_a_end)

            def _on_vb(line: str) -> None:
                ts_val = _parse_out_time_seconds(line)
                if ts_val is not None:
                    _emit_pct(pct_a_end + int(round(min(1.0, ts_val / exp_b_dur) * vb_span)))

            r_vb = PROC_MANAGER.run_logged(
                cmd=cmd_vb,
                category="export",
                timeout=None,
                cleanup_paths=[seg_dir, temp_out],
                on_stdout_line=_on_vb,
                abort_check=self.is_aborted,
            )
            if not r_vb.get("ok") or not os.path.isfile(seg_b_v):
                return _fail_or_abort(r_vb, cmd_vb, "FUSE Video Segment B")
            v_concat_segments.append(seg_b_v)

        if self.is_aborted():
            _safe_remove_path(seg_dir)
            _safe_remove_path(temp_out)
            return {"ok": False, "aborted": True, "reason": "aborted"}

        _emit_pct(pct_v_done)

        # 3. Audio Segments (when `has_audio == True`) + Final Lossless Video Concat & Single-Pass AAC Mux
        a_list_txt = ""
        if has_audio:
            err_a, a_list_txt = _build_audio_segments(pct_start=pct_v_done, pct_span=16)
            if err_a is not None:
                return err_a

        v_list_txt = os.path.join(seg_dir, "v_list.txt")
        with open(v_list_txt, "w", encoding="utf-8") as vfp:
            for v_seg in v_concat_segments:
                safe_vp = os.path.abspath(v_seg).replace("\\", "/").replace("'", "'\\''")
                vfp.write(f"file '{safe_vp}'\n")

        if on_stage:
            on_stage({"stage": "mux"})
        _emit_pct(87)

        cmd_mux = [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-nostats",
            "-progress", "pipe:1", "-stats_period", "0.15", "-y",
            "-f", "concat", "-safe", "0", "-i", v_list_txt,
        ]
        if has_audio and a_list_txt:
            cmd_mux.extend([
                "-f", "concat", "-safe", "0", "-i", a_list_txt,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            ])
        else:
            cmd_mux.extend(["-c:v", "copy", "-an"])
        cmd_mux.extend(["-movflags", "+faststart", temp_out])

        def _on_mux(line: str) -> None:
            ts_val = _parse_out_time_seconds(line)
            if ts_val is not None:
                _emit_pct(87 + int(round(min(1.0, ts_val / exp_total_dur) * 12)))

        r_mux = PROC_MANAGER.run_logged(
            cmd=cmd_mux,
            category="export",
            timeout=None,
            cleanup_paths=[seg_dir, temp_out],
            on_stdout_line=_on_mux,
            abort_check=self.is_aborted,
        )
        if not r_mux.get("ok") or not os.path.isfile(temp_out) or os.path.getsize(temp_out) == 0:
            return _fail_or_abort(r_mux, cmd_mux, "FUSE Final Container Mux")

        _safe_remove_path(seg_dir)
        final_out = atomic_finalize_output(
            temp_out_path=temp_out,
            input_path=media_info["path"],
            target_dir=ws["final_dir"],
            is_audio_only=False,
        )
        if on_progress:
            on_progress(100)
        elapsed = round(time.perf_counter() - t0, 2)
        return {
            "ok": True,
            "segmented_reverse": use_seg_b_long_rev,
            "fuse_sec": eff_fuse,
            "readonly_fallback": ws["readonly_fallback"],
            "output_path": final_out,
            "output_name": os.path.basename(final_out),
            "output_dir": os.path.dirname(final_out),
            "output_size": format_size(os.path.getsize(final_out)),
            "elapsed_sec": elapsed,
            "video_codec": "libx264",
            "merged_vf": ",".join(vf_b_list),
            "merged_af": plan["merged_af"],
        }

    def execute(
        self,
        media_info: dict[str, Any],
        job_cfg: dict[str, Any],
        custom_out_dir: Optional[str] = None,
        on_progress: Optional[Callable[[int], None]] = None,
        on_stage: Optional[Callable[[dict[str, Any]], None]] = None,
        force_readonly_test: bool = False,
        min_free_override_bytes: Optional[int] = None,
        vocal_mode: Optional[str] = None,
        bg_mix: Optional[float] = None,
        fuse_sec: Optional[float] = None,
    ) -> dict[str, Any]:
        bins = find_binaries()
        ffmpeg = bins["ffmpeg"]
        if not ffmpeg:
            return {"ok": False, "reason": "ffmpeg_missing", "error": "FFmpeg binary not found"}

        is_audio = media_info["kind"] == "audio" or not bool(media_info.get("has_video", False))
        has_audio = bool(media_info.get("has_audio", True))
        duration = float(media_info.get("duration") or 0.0)
        eff_fuse_sec = resolve_job_fuse_sec(job_cfg, duration, fuse_sec=fuse_sec)
        is_long_rev = (not is_audio) and (
            (duration > 30.0 and bool(job_cfg.get("reverse_video")))
            or eff_fuse_sec > 0.0
        )
        eff_vocal_mode, eff_bg_mix = resolve_job_vocal_config(job_cfg, vocal_mode=vocal_mode, bg_mix=bg_mix)

        # Step 1.4: Same-drive hidden temp workspace + read-only Desktop fallback + disk free-space guard
        ws = prepare_export_workspace(
            input_path=media_info["path"],
            input_size=int(media_info.get("file_size") or media_info.get("size_bytes") or 0),
            is_audio_only=is_audio,
            is_long_reverse=is_long_rev,
            custom_out_dir=custom_out_dir,
            force_readonly_test=force_readonly_test,
            min_free_override_bytes=min_free_override_bytes,
        )
        if not ws.get("ok"):
            return ws

        temp_out = ws["temp_out_path"]
        temp_seg_dir = ws["temp_seg_dir"]

        with self._lock:
            self._aborted = False
            self._active_cleanup_paths = [temp_out, temp_seg_dir]

        t0 = time.perf_counter()
        try:
            vocal_stems: Optional[tuple[str, str]] = None
            if eff_vocal_mode in ("vocals", "bg") and has_audio:
                # Quick validation pre-pass before invoking ONNX if uncached
                pre_plan = build_v2_ffmpeg_plan(
                    ffmpeg,
                    media_info,
                    job_cfg,
                    temp_out,
                    vocal_mode=eff_vocal_mode,
                    bg_mix=eff_bg_mix,
                    vocal_stems=None,
                    fuse_sec=eff_fuse_sec,
                )
                if not pre_plan.get("ok"):
                    return pre_plan

                def _on_sep_pct(pct: int) -> None:
                    if pct < 100 and on_stage:
                        on_stage({"stage": "vocal_sep", "mode": eff_vocal_mode, "pct": pct})
                    if on_progress and pct < 100:
                        on_progress(max(1, min(14, int(round(1 + pct * 0.13)))))

                try:
                    vocal_stems = _ensure_vocal_stems_for_job(
                        input_path=media_info["path"],
                        vocal_mode=eff_vocal_mode,
                        ffmpeg_bin=ffmpeg,
                        abort_check=self.is_aborted,
                        progress_cb=_on_sep_pct,
                    )
                except Exception as exc:
                    if self.is_aborted():
                        return {"ok": False, "aborted": True, "reason": "aborted"}
                    return {
                        "ok": False,
                        "reason": "vocal_sep_error",
                        "error": str(exc),
                        "tech_log": f"VocalSeparator ({eff_vocal_mode}) failed:\n{exc}",
                    }
                if on_stage:
                    on_stage({})

            plan = build_v2_ffmpeg_plan(
                ffmpeg,
                media_info,
                job_cfg,
                temp_out,
                vocal_mode=eff_vocal_mode,
                bg_mix=eff_bg_mix,
                vocal_stems=vocal_stems,
                fuse_sec=eff_fuse_sec,
            )
            if not plan.get("ok"):
                return plan

            if plan.get("fuse_export"):
                return self._execute_fuse_export(
                    ffmpeg=ffmpeg,
                    media_info=media_info,
                    job_cfg=job_cfg,
                    plan=plan,
                    ws=ws,
                    on_progress=on_progress,
                    on_stage=on_stage,
                    t0=t0,
                )

            if plan.get("segmented_reverse"):
                return self._execute_segmented_reverse(
                    ffmpeg=ffmpeg,
                    media_info=media_info,
                    plan=plan,
                    ws=ws,
                    on_progress=on_progress,
                    on_stage=on_stage,
                    t0=t0,
                )

            exp_dur = max(0.1, float(plan.get("expected_duration") or 1.0))
            last_pct = 0
            if on_progress:
                on_progress(1)

            def _on_progress_line(line: str) -> None:
                nonlocal last_pct
                t_sec = _parse_out_time_seconds(line)
                if t_sec is not None and exp_dur > 0:
                    pct = min(99, max(1, int(round((t_sec / exp_dur) * 100.0))))
                    if pct > last_pct:
                        last_pct = pct
                        if on_progress:
                            on_progress(pct)

            run_res = PROC_MANAGER.run_logged(
                cmd=plan["cmd"],
                category="export",
                timeout=None,
                cleanup_paths=[temp_out],
                on_stdout_line=_on_progress_line,
                abort_check=self.is_aborted,
            )

            if run_res.get("cancelled") or self.is_aborted():
                _safe_remove_path(temp_out)
                return {"ok": False, "aborted": True, "reason": "aborted"}

            if not run_res.get("ok") or not os.path.isfile(temp_out) or os.path.getsize(temp_out) == 0:
                _safe_remove_path(temp_out)
                cmd_preview = " ".join(f'"{a}"' if " " in a else a for a in plan["cmd"])
                err_tail = run_res.get("error_tail") or f"FFmpeg exited with code {run_res.get('returncode')}"
                tech_log = f"Command:\n{cmd_preview}\n\nReturn Code: {run_res.get('returncode')}\n\nFFmpeg Error Tail:\n{err_tail}"
                return {
                    "ok": False,
                    "reason": "ffmpeg_error",
                    "error": err_tail,
                    "tech_log": tech_log,
                }

            final_out = atomic_finalize_output(
                temp_out_path=temp_out,
                input_path=media_info["path"],
                target_dir=ws["final_dir"],
                is_audio_only=is_audio,
            )
            if on_progress:
                on_progress(100)

            elapsed = round(time.perf_counter() - t0, 2)
            out_size = os.path.getsize(final_out)
            return {
                "ok": True,
                "segmented_reverse": False,
                "readonly_fallback": ws["readonly_fallback"],
                "output_path": final_out,
                "output_name": os.path.basename(final_out),
                "output_dir": os.path.dirname(final_out),
                "output_size": format_size(out_size),
                "elapsed_sec": elapsed,
                "video_codec": plan["video_codec"],
                "merged_vf": plan["merged_vf"],
                "merged_af": plan["merged_af"],
            }
        finally:
            with self._lock:
                self._active_cleanup_paths.clear()

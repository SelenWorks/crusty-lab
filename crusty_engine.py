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
import threading
import time
import uuid
import wave
from typing import Any, Callable, Optional

from user_store import get_exe_dir, get_resource_path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
ILLEGAL_FILENAME_RE = re.compile(r'[\\/:*?"<>|\r\n\t]+')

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
        "af_tpl": "volume=24dB,bass=g=18:f=80:w=0.6,acompressor=threshold=-20dB:ratio=12:attack=5:release=50,alimiter=limit=0.98",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 58,
    },
    {
        "id": "deep_fried",
        "category": "boom",
        "suffix": "DEEPFRIED",
        "af_tpl": "volume=20dB,bass=g=16:f=90,treble=g=8:f=4000,acrusher=level_in=4:level_out=1:bits=6:mode=log:aa=1,alimiter=limit=0.98",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 64,
    },
    {
        "id": "megaphone",
        "category": "boom",
        "suffix": "MEGAPHONE",
        "af_tpl": "highpass=f=500,lowpass=f=3200,volume=18dB,acrusher=level_in=3:level_out=1:bits=8:mode=log,aecho=0.8:0.7:120:0.45,alimiter=limit=0.98",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 50,
    },
    {
        "id": "sub_quake",
        "category": "boom",
        "suffix": "SUBQUAKE",
        "af_tpl": "bass=g=28:f=55:w=0.8,lowpass=f=4500,volume=14dB,alimiter=limit=0.98",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 60,
    },
    {
        "id": "emp_rip",
        "category": "boom",
        "suffix": "EMPRIP",
        "af_tpl": "volume=22dB,acrusher=level_in=8:level_out=1:bits=4:mode=log:aa=0,treble=g=12:f=5000,alimiter=limit=0.98",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 72,
    },
    {
        "id": "thermonuclear",
        "category": "boom",
        "suffix": "THERMONUCLEAR",
        "af_tpl": "volume=35dB,bass=g=26:f=70:w=0.7,treble=g=12:f=3500,acrusher=level_in=10:level_out=1:bits=4:mode=log:aa=0,alimiter=limit=0.99",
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
        "af_tpl": "aresample=8000,highpass=f=350,lowpass=f=3100,acrusher=bits=7:mode=log,aresample={sr},volume=8dB",
        "sync_vf": None,
        "speed_factor": 1.0,
        "danger": 35,
    },
    {
        "id": "bad_bt",
        "category": "ruin",
        "suffix": "BADBT",
        "af_tpl": "aresample=11025,highpass=f=250,lowpass=f=3800,acrusher=bits=8:mode=lin,aresample={sr},volume=6dB",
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
        "af_tpl": "lowpass=f=420,aecho=0.8:0.7:80:0.3,tremolo=f=2.5:d=0.35",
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
    "crush": 0.0,        # 0 ~ 100 %
    "echo": 0.0,         # 0 ~ 1000 ms
    "tremolo": 0.0,      # 0 ~ 40 Hz
    "pan": 0.0,          # 0 ~ 15 Hz
    "phase_flip": False, # bool
}

DEFAULT_QUICK_RUIN: dict[str, float] = {
    "deep_fry": 0.0,     # 0 ~ 100 %
    "blur": 0.0,         # 0 ~ 100 %
    "pixelate": 0.0,     # 0 ~ 100 %
}

DEFAULT_SHREDDER: dict[str, Any] = {
    "deep_fry": 0.0,     # 0 ~ 100 % (Primary #1 - synced with Quick Ruin)
    "blur": 0.0,         # 0 ~ 100 % (Primary #2 - synced with Quick Ruin)
    "pixelate": 0.0,     # 0 ~ 100 % (Primary #3 - synced with Quick Ruin & resolution)
    "resolution": 0.0,   # 0 ~ 100 % (Alias synced 1:1 with pixelate)
    "fps_drop": 0.0,     # 0 ~ 100 % (Primary #4)
    "bitrate": 0.0,      # 0 ~ 100 % (Advanced)
    "stretch": 0.0,      # 0 ~ 100 % (Advanced)
    "hue": 0.0,          # 0 ~ 360 deg (Advanced)
    "glitch": 0.0,       # 0 ~ 100 % (Advanced)
    "invert": False,     # bool (Advanced)
    "flip": False,       # bool (Advanced)
}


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


def init_temp_janitor() -> str:
    """Clean orphan temp/<dead_pid> folders on startup and ensure temp/<my_pid> exists."""
    root = get_temp_root()
    my_pid = os.getpid()
    try:
        for entry in os.listdir(root):
            full = os.path.join(root, entry)
            if os.path.isdir(full) and entry.isdigit():
                pid = int(entry)
                if pid != my_pid and not _is_pid_alive(pid):
                    shutil.rmtree(full, ignore_errors=True)
    except Exception:
        pass
    return get_pid_temp_dir()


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


def inspect_input_file(file_path: str) -> dict[str, Any]:
    """Probe media file thoroughly (duration, sample rate, rotation-aware resolution, audio/video tracks)."""
    if not file_path:
        return {"ok": False, "reason": "empty", "error": "No file path provided"}

    norm_path = os.path.abspath(file_path)
    if not os.path.isfile(norm_path):
        return {"ok": False, "reason": "not_found", "error": f"File not found: {norm_path}"}

    filename = os.path.basename(norm_path)
    stem, ext = os.path.splitext(filename)
    ext_lower = ext.lower()

    if ext_lower in AUDIO_EXTENSIONS:
        kind = "audio"
    elif ext_lower in VIDEO_EXTENSIONS:
        kind = "video"
    else:
        return {"ok": False, "reason": "bad_format", "error": f"Unsupported file extension: {ext}"}

    size_bytes = os.path.getsize(norm_path)
    bins = find_binaries()
    ffprobe = bins["ffprobe"]

    duration = 0.0
    has_video = kind == "video"
    has_audio = True
    raw_w, raw_h = 640, 360
    rotation = 0
    fps = 30.0
    sample_rate = 44100

    if ffprobe:
        try:
            proc = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration:stream=index,codec_type,codec_name,width,height,r_frame_rate,sample_rate,tags:stream_side_data=rotation",
                    "-of",
                    "json",
                    norm_path,
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
                timeout=12,
            )
            if proc.returncode == 0 and proc.stdout:
                pdata = json.loads(proc.stdout)
                fmt = pdata.get("format", {})
                if fmt.get("duration"):
                    duration = max(0.0, float(fmt["duration"]))

                streams = pdata.get("streams", [])
                v_streams = [
                    s for s in streams
                    if s.get("codec_type") == "video"
                    and s.get("codec_name") not in ("mjpeg", "png", "webp", "bmp")
                ]
                # Fallback if video file truly uses mjpeg/png codec (e.g. .mov animation)
                if kind == "video" and not v_streams:
                    v_streams = [s for s in streams if s.get("codec_type") == "video"]

                a_streams = [s for s in streams if s.get("codec_type") == "audio"]
                has_video = (kind == "video") and len(v_streams) > 0
                has_audio = len(a_streams) > 0

                if v_streams:
                    vs = v_streams[0]
                    raw_w = int(vs.get("width") or 640)
                    raw_h = int(vs.get("height") or 360)
                    fps = _parse_fps(str(vs.get("r_frame_rate", "30/1")))
                    # Check stream tags or side_data_list for rotation
                    tags = vs.get("tags") or {}
                    if "rotate" in tags:
                        try:
                            rotation = int(float(tags["rotate"]))
                        except Exception:
                            pass
                    for sd in vs.get("side_data_list") or []:
                        if "rotation" in sd:
                            try:
                                rotation = int(round(float(sd["rotation"])))
                            except Exception:
                                pass

                if a_streams:
                    asr = int(a_streams[0].get("sample_rate") or 44100)
                    if 8000 <= asr <= 192000:
                        sample_rate = asr
        except Exception:
            pass

    if kind == "audio":
        has_video = False

    # Swap display dimensions if portrait rotation (+/-90 or 270) is present
    if abs(rotation) % 180 == 90:
        disp_w, disp_h = raw_h, raw_w
    else:
        disp_w, disp_h = raw_w, raw_h

    return {
        "ok": True,
        "path": norm_path,
        "filename": filename,
        "stem": stem,
        "ext": ext_lower,
        "ext_badge": (ext_lower.lstrip(".") or "MEDIA").upper(),
        "kind": kind,
        "has_video": has_video,
        "has_audio": has_audio,
        "width": disp_w,
        "height": disp_h,
        "raw_width": raw_w,
        "raw_height": raw_h,
        "rotation": rotation,
        "fps": fps,
        "sample_rate": sample_rate,
        "duration": round(duration, 2),
        "duration_mmss": format_mmss(duration),
        "size_bytes": size_bytes,
        "size_text": format_size(size_bytes),
    }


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
# Filter Chain Builders (Audio Presets, Audio Lab, Reverse, Quick Ruin, Shredder)
# ==============================================================================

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


def sanitize_audio_lab(raw: Optional[dict[str, Any]]) -> dict[str, Any]:
    src = raw or {}
    return {
        "gain": round(clamp(src.get("gain", 0.0), -20.0, 60.0), 2),
        "bass": round(clamp(src.get("bass", 0.0), -20.0, 40.0), 2),
        "pitch": round(clamp(src.get("pitch", 1.0), 0.50, 2.00), 3),
        "speed": round(clamp(src.get("speed", 1.0), 0.50, 2.00), 3),
        "treble": round(clamp(src.get("treble", 0.0), -30.0, 35.0), 2),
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
        or c["crush"] > 0.1
        or c["echo"] > 0.5
        or c["tremolo"] > 0.05
        or c["pan"] > 0.04
        or c["phase_flip"]
    )


def build_audio_lab_filters(lab_raw: dict[str, Any], sr: int = 44100) -> tuple[list[str], Optional[str], float]:
    """Return `(af_parts, sync_vf_or_none, speed_factor)` for Audio Lab expert parameters."""
    c = sanitize_audio_lab(lab_raw)
    af: list[str] = []
    sync_vf: Optional[str] = None
    speed = c["speed"]
    pitch = c["pitch"]

    if c["phase_flip"]:
        af.append("aformat=channel_layouts=stereo,pan=stereo|c0=c0|c1=-1*c1")

    if abs(c["gain"]) > 0.01:
        af.append(f"volume={c['gain']:.2f}dB")

    if abs(c["bass"]) > 0.01:
        af.append(f"bass=g={c['bass']:.2f}:f=80:w=0.6")

    if abs(c["treble"]) > 0.01:
        af.append(f"treble=g={c['treble']:.2f}:f=4000")

    if c["crush"] > 0.1:
        t = c["crush"] / 100.0
        bits = round(16.0 - 14.0 * t, 2)
        samples = max(1, int(round(1.0 + 19.0 * t)))
        lvl_in = round(1.0 + 5.0 * t, 2)
        af.append(f"acrusher=level_in={lvl_in}:level_out=1:bits={bits}:samples={samples}:mode=log:aa=1")

    if abs(pitch - 1.0) > 0.005:
        af.append(f"asetrate={sr}*{pitch:.4f},aresample={sr}")
        # Compensate pitch speed change combined with Speed slider
        af.extend(_build_atempo_chain(speed / pitch))
    elif abs(speed - 1.0) > 0.005:
        af.extend(_build_atempo_chain(speed))

    if abs(speed - 1.0) > 0.005:
        sync_vf = f"setpts=PTS/{speed:.4f}"

    if c["echo"] >= 1.0:
        ms = max(1, min(1000, int(round(c["echo"]))))
        af.append(f"aecho=0.8:0.85:{ms}:0.45")

    if c["tremolo"] >= 0.1:
        hz = clamp(c["tremolo"], 0.1, 40.0)
        af.append(f"tremolo=f={hz:.2f}:d=0.8")

    if c["pan"] >= 0.05:
        hz = clamp(c["pan"], 0.05, 15.0)
        af.append(f"apulsator=mode=sine:hz={hz:.2f}:amount=0.95")

    if c["gain"] > 0.5 or c["bass"] > 0.5 or c["treble"] > 0.5 or c["crush"] > 0.1:
        af.append("alimiter=limit=0.98")

    return af, sync_vf, speed


def sanitize_quick_ruin(raw: Optional[dict[str, Any]]) -> dict[str, float]:
    src = raw or {}
    return {
        "deep_fry": round(clamp(src.get("deep_fry", 0.0), 0.0, 100.0), 1),
        "blur": round(clamp(src.get("blur", 0.0), 0.0, 100.0), 1),
        "pixelate": round(clamp(src.get("pixelate", 0.0), 0.0, 100.0), 1),
    }


def sanitize_shredder(raw: Optional[dict[str, Any]], quick_fallback: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    src = raw or {}
    q = quick_fallback or {}
    pix_val = src.get("pixelate", None)
    res_val = src.get("resolution", None)
    if pix_val is not None and res_val is not None:
        merged_pix = max(float(pix_val), float(res_val))
    elif pix_val is not None:
        merged_pix = float(pix_val)
    elif res_val is not None:
        merged_pix = float(res_val)
    else:
        merged_pix = float(q.get("pixelate", 0.0))

    clean_pix = round(clamp(merged_pix, 0.0, 100.0), 1)
    raw_df = src.get("deep_fry", q.get("deep_fry", 0.0))
    raw_bl = src.get("blur", q.get("blur", 0.0))
    return {
        "deep_fry": round(clamp(raw_df if raw_df is not None else 0.0, 0.0, 100.0), 1),
        "blur": round(clamp(raw_bl if raw_bl is not None else 0.0, 0.0, 100.0), 1),
        "pixelate": clean_pix,
        "resolution": clean_pix,
        "fps_drop": round(clamp(src.get("fps_drop", 0.0), 0.0, 100.0), 1),
        "bitrate": round(clamp(src.get("bitrate", 0.0), 0.0, 100.0), 1),
        "stretch": round(clamp(src.get("stretch", 0.0), 0.0, 100.0), 1),
        "hue": round(clamp(src.get("hue", 0.0), 0.0, 360.0), 1),
        "glitch": round(clamp(src.get("glitch", 0.0), 0.0, 100.0), 1),
        "invert": bool(src.get("invert", False)),
        "flip": bool(src.get("flip", False)),
    }


def _deep_fry_vf_parts(pct: float) -> list[str]:
    if pct <= 0.1:
        return []
    t = clamp(pct, 0.0, 100.0) / 100.0
    sat = 1.0 + 2.5 * t
    con = 1.0 + 1.2 * t
    sharp = round(2.5 * t, 3)
    noise_s = max(1, int(round(35.0 * t)))
    return [
        f"eq=saturation={sat:.3f}:contrast={con:.3f}",
        f"unsharp=5:5:{sharp:.3f}:5:5:0",
        f"noise=alls={noise_s}:allf=t",
    ]


def build_video_ruin_filters(
    video_mode: str,
    quick_raw: Optional[dict[str, Any]],
    shred_raw: Optional[dict[str, Any]],
    eff_w: int = 640,
    eff_h: int = 360,
    src_fps: float = 30.0,
    single_frame: bool = False,
) -> tuple[list[str], dict[str, Any]]:
    """
    Build video degradation `-vf` parts and encoding hints (`crf`, `bv_kbps`, `uses_neighbor`).
    Strictly preserves original portrait/landscape orientation via `eff_w, eff_h`.
    """
    even_w = max(16, (int(eff_w) // 2) * 2)
    even_h = max(16, (int(eff_h) // 2) * 2)
    vf: list[str] = []
    enc_hints: dict[str, Any] = {"crf": None, "bv_kbps": None, "uses_neighbor": False}

    if video_mode == "shredder":
        s = sanitize_shredder(shred_raw, quick_fallback=quick_raw)
        vf.extend(_deep_fry_vf_parts(s["deep_fry"]))

        if abs(s["hue"]) >= 0.5 and abs(s["hue"] - 360.0) >= 0.5:
            vf.append(f"hue=h={s['hue']:.1f}")

        if s["glitch"] > 0.5:
            t = s["glitch"] / 100.0
            sh = max(2, int(round(22.0 * t)))
            sv = max(1, int(round(6.0 * t)))
            vf.append(f"rgbashift=rh=-{sh}:bh={sh}:rv={sv}:bv=-{sv}")
            if not single_frame:
                op = round(0.25 + 0.55 * t, 2)
                vf.append(f"tblend=all_mode=average:all_opacity={op:.2f}")

        if s["invert"]:
            vf.append("negate")

        if s["flip"]:
            vf.append("vflip")

        if s["fps_drop"] > 0.5 and not single_frame:
            t = s["fps_drop"] / 100.0
            base_fps = clamp(src_fps, 10.0, 60.0)
            target_fps = max(4.0, round(base_fps - (base_fps - 4.0) * t, 1))
            vf.append(f"fps={target_fps:.1f}")

        if s["blur"] > 0.5:
            t = s["blur"] / 100.0
            factor = 1.0 - 0.82 * t
            bw = max(16, int(round(even_w * factor / 2.0)) * 2)
            bh = max(16, int(round(even_h * factor / 2.0)) * 2)
            rad = max(1, int(round(1.0 + 5.0 * t)))
            vf.append(
                f"scale={bw}:{bh}:flags=bilinear,scale={even_w}:{even_h}:flags=bilinear,boxblur={rad}:1"
            )

        if s["pixelate"] > 0.5:
            t = s["pixelate"] / 100.0
            short_px = max(16, int(round((320.0 - 296.0 * t) / 2.0)) * 2)
            if even_w <= even_h:
                vf.append(f"scale={short_px}:-2:flags=neighbor,scale={even_w}:{even_h}:flags=neighbor")
            else:
                vf.append(f"scale=-2:{short_px}:flags=neighbor,scale={even_w}:{even_h}:flags=neighbor")
            enc_hints["uses_neighbor"] = True

        if s["stretch"] > 0.5:
            t = s["stretch"] / 100.0
            sw = max(16, int(round(even_w * (1.0 + 0.85 * t) / 2.0)) * 2)
            sh_h = max(16, int(round(even_h * (1.0 - 0.35 * t) / 2.0)) * 2)
            vf.append(f"scale={sw}:{sh_h}:flags=bilinear,setsar=1")

        if s["bitrate"] > 0.5:
            t = s["bitrate"] / 100.0
            enc_hints["crf"] = int(round(28.0 + 23.0 * t))        # 28 -> 51
            enc_hints["bv_kbps"] = max(18, int(round(420.0 * ((1.0 - t) ** 1.6) + 18.0)))

    else:
        # Quick Ruin (三连包浆)
        q = sanitize_quick_ruin(quick_raw)
        vf.extend(_deep_fry_vf_parts(q["deep_fry"]))

        if q["blur"] > 0.5:
            # Smooth bilinear downscale + smooth bilinear upscale + boxblur (STRICTLY NO flags=neighbor!)
            t = q["blur"] / 100.0
            factor = 1.0 - 0.82 * t
            bw = max(16, int(round(even_w * factor / 2.0)) * 2)
            bh = max(16, int(round(even_h * factor / 2.0)) * 2)
            rad = max(1, int(round(1.0 + 5.0 * t)))
            vf.append(
                f"scale={bw}:{bh}:flags=bilinear,scale={even_w}:{even_h}:flags=bilinear,boxblur={rad}:1"
            )

        if q["pixelate"] > 0.5:
            # Hard mosaic blocks: linear short-edge 320px -> 24px with flags=neighbor
            t = q["pixelate"] / 100.0
            short_px = max(16, int(round((320.0 - 296.0 * t) / 2.0)) * 2)
            if even_w <= even_h:
                vf.append(f"scale={short_px}:-2:flags=neighbor,scale={even_w}:{even_h}:flags=neighbor")
            else:
                vf.append(f"scale=-2:{short_px}:flags=neighbor,scale={even_w}:{even_h}:flags=neighbor")
            enc_hints["uses_neighbor"] = True

    return vf, enc_hints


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

def build_v2_ffmpeg_plan(
    ffmpeg_bin: str,
    media_info: dict[str, Any],
    job_cfg: dict[str, Any],
    temp_out_path: str,
) -> dict[str, Any]:
    """
    Assemble single-pass FFmpeg command list for `job_cfg`:
      audio_mode: 'presets' | 'lab'
      preset_id: str | None (or custom recipe params)
      audio_lab: dict
      reverse_audio: bool
      reverse_video: bool
      video_mode: 'quick' | 'shredder'
      quick_ruin: dict
      shredder: dict
    """
    is_audio_input = media_info["kind"] == "audio"
    has_audio = bool(media_info.get("has_audio", True))
    sr = int(media_info.get("sample_rate") or 44100)

    af_parts: list[str] = []
    vf_parts: list[str] = []
    suffix_tags: list[str] = []
    speed_factor = 1.0

    # ---- 1. Audio Chain (Single Source of Truth: audio_source overrides legacy audio_mode) ----
    audio_source = job_cfg.get("audio_source")
    if not audio_source:
        # Backward-compatible fallback for engine unit tests
        if job_cfg.get("audio_mode") == "lab":
            audio_source = "lab"
        elif job_cfg.get("custom_audio_params"):
            audio_source = "custom"
        elif job_cfg.get("preset_id"):
            audio_source = "preset"
        else:
            audio_source = "none"

    if has_audio:
        if audio_source == "lab":
            lab_params = job_cfg.get("audio_lab") or {}
            if is_audio_lab_active(lab_params):
                lab_af, lab_vf, lab_spd = build_audio_lab_filters(lab_params, sr=sr)
                af_parts.extend(lab_af)
                if lab_vf and not is_audio_input:
                    vf_parts.append(lab_vf)
                speed_factor *= lab_spd
                suffix_tags.append(sanitize_filename_token(job_cfg.get("audio_recipe_name") or "AUDIOLAB"))
        elif audio_source == "custom":
            custom_audio = job_cfg.get("custom_audio_params")
            if custom_audio and isinstance(custom_audio, dict) and is_audio_lab_active(custom_audio):
                lab_af, lab_vf, lab_spd = build_audio_lab_filters(custom_audio, sr=sr)
                af_parts.extend(lab_af)
                if lab_vf and not is_audio_input:
                    vf_parts.append(lab_vf)
                speed_factor *= lab_spd
                suffix_tags.append(sanitize_filename_token(job_cfg.get("custom_audio_name") or "MYPOISON"))
        elif audio_source == "preset":
            preset_id = job_cfg.get("preset_id")
            if preset_id and preset_id in AUDIO_PRESET_MAP:
                p = AUDIO_PRESET_MAP[preset_id]
                af_parts.append(p["af_tpl"].format(sr=sr))
                if p["sync_vf"] and not is_audio_input:
                    vf_parts.append(p["sync_vf"])
                speed_factor *= float(p["speed_factor"])
                suffix_tags.append(p["suffix"])

        if job_cfg.get("reverse_audio"):
            af_parts.append("areverse")
            suffix_tags.append("REV")

    # ---- 2. Video Chain (Skipped completely for pure audio inputs!) ----
    enc_hints: dict[str, Any] = {"crf": None, "bv_kbps": None, "uses_neighbor": False}
    if not is_audio_input:
        if job_cfg.get("reverse_video"):
            vf_parts.append("reverse")
            if "REV" not in suffix_tags:
                suffix_tags.append("VREV")

        video_source = job_cfg.get("video_source")
        if not video_source:
            video_source = job_cfg.get("video_mode", "quick")

        if video_source in ("quick", "shredder"):
            v_ruin_parts, enc_hints = build_video_ruin_filters(
                video_mode=video_source,
                quick_raw=job_cfg.get("quick_ruin"),
                shred_raw=job_cfg.get("shredder"),
                eff_w=media_info.get("width", 640),
                eff_h=media_info.get("height", 360),
                src_fps=media_info.get("fps", 30.0),
                single_frame=False,
            )
            if v_ruin_parts or enc_hints["bv_kbps"] is not None:
                vf_parts.extend(v_ruin_parts)
                v_tag = job_cfg.get("video_recipe_name") or ("SHRED" if video_source == "shredder" else "RUIN")
                suffix_tags.append(sanitize_filename_token(v_tag))

    # Validation checks
    has_any_audio_effect = len(af_parts) > 0
    has_any_video_effect = (not is_audio_input) and (len(vf_parts) > 0 or enc_hints["bv_kbps"] is not None)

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

    cmd: list[str] = [
        ffmpeg_bin,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-progress",
        "pipe:1",
        "-y",
        "-i",
        media_info["path"],
    ]

    # Case A: Pure audio -> .mp3
    if is_audio_input:
        cmd.append("-vn")
        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.extend(["-c:a", "libmp3lame", "-q:a", "2", temp_out_path])
        return {
            "ok": True,
            "cmd": cmd,
            "suffix_tags": suffix_tags,
            "expected_duration": max(0.2, media_info["duration"] / max(0.1, speed_factor)),
            "video_codec": "none",
            "merged_vf": None,
            "merged_af": ",".join(af_parts) if af_parts else None,
        }

    # Case B: .mp4 input with ZERO video filters & ZERO bitrate starve -> instant stream copy!
    is_mp4_in = media_info["ext"] == ".mp4"
    needs_video_encode = (not is_mp4_in) or len(vf_parts) > 0 or (enc_hints["bv_kbps"] is not None)

    if not needs_video_encode:
        cmd.extend(["-c:v", "copy"])
        if has_audio:
            if af_parts:
                cmd.extend(["-af", ",".join(af_parts)])
            cmd.extend(["-c:a", "aac", "-b:a", "192k"])
        cmd.extend(["-movflags", "+faststart", temp_out_path])
        return {
            "ok": True,
            "cmd": cmd,
            "suffix_tags": suffix_tags,
            "expected_duration": max(0.2, media_info["duration"] / max(0.1, speed_factor)),
            "video_codec": "copy",
            "merged_vf": None,
            "merged_af": ",".join(af_parts) if af_parts else None,
        }

    # Case C: Video re-encode -> libx264 + yuv420p + even dimensions + clear stale rotation metadata
    even_tail = (
        "scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=neighbor"
        if enc_hints["uses_neighbor"]
        else "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    )
    full_vf_list = list(vf_parts) + [even_tail]
    merged_vf = ",".join(full_vf_list)

    cmd.extend([
        "-vf",
        merged_vf,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-metadata:s:v:0",
        "rotate=",
    ])
    if enc_hints["crf"] is not None:
        cmd.extend(["-crf", str(enc_hints["crf"])])
    if enc_hints["bv_kbps"] is not None:
        bv = f"{enc_hints['bv_kbps']}k"
        maxr = f"{int(enc_hints['bv_kbps'] * 1.35)}k"
        bufs = f"{int(enc_hints['bv_kbps'] * 2)}k"
        cmd.extend(["-b:v", bv, "-maxrate", maxr, "-bufsize", bufs])

    if has_audio:
        if af_parts:
            cmd.extend(["-af", ",".join(af_parts)])
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    else:
        cmd.append("-an")

    cmd.extend(["-movflags", "+faststart", temp_out_path])
    return {
        "ok": True,
        "cmd": cmd,
        "suffix_tags": suffix_tags,
        "expected_duration": max(0.2, media_info["duration"] / max(0.1, speed_factor)),
        "video_codec": "libx264",
        "merged_vf": merged_vf,
        "merged_af": ",".join(af_parts) if af_parts else None,
    }


# ==============================================================================
# Live Preview Engines (3s Audio Lab Preview + Waveform Peaks & 16:9 Shredder Frame)
# ==============================================================================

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
        # Stride for fast peak binning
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
) -> dict[str, Any]:
    """
    Generate a 3s (or 2s built-in synth if no audio loaded) WAV preview in temp/<pid>/
    and return `{ok, wav_filename, peaks}` without touching export volume.
    """
    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    if not ffmpeg:
        return {"ok": False, "error": "FFmpeg not found"}

    pid_dir = get_pid_temp_dir()
    wav_name = "audio_preview.wav"
    wav_path = os.path.join(pid_dir, wav_name)

    has_real_audio = bool(media_info and media_info.get("ok") and media_info.get("has_audio"))
    sr = int(media_info.get("sample_rate", 44100)) if has_real_audio else 44100

    af_parts: list[str] = []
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
        lab_af, _, _ = build_audio_lab_filters(job_cfg.get("audio_lab") or {}, sr=sr)
        af_parts.extend(lab_af)
    elif audio_source == "custom" and isinstance(job_cfg.get("custom_audio_params"), dict):
        lab_af, _, _ = build_audio_lab_filters(job_cfg["custom_audio_params"], sr=sr)
        af_parts.extend(lab_af)
    elif audio_source == "preset":
        pid = job_cfg.get("preset_id")
        if pid in AUDIO_PRESET_MAP:
            af_parts.append(AUDIO_PRESET_MAP[pid]["af_tpl"].format(sr=sr))
    if job_cfg.get("reverse_audio"):
        af_parts.append("areverse")

    cmd: list[str] = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
    if has_real_audio:
        dur = float(media_info.get("duration") or 3.0)
        start_sec = max(0.0, round(dur * 0.5 - 1.5, 2)) if dur > 3.4 else 0.0
        if start_sec > 0:
            cmd.extend(["-ss", str(start_sec)])
        cmd.extend(["-t", "3.0", "-i", media_info["path"], "-vn"])
    else:
        # Built-in 2s synth chord + percussive pulse when no file is loaded
        synth = (
            "0.30*sin(2*PI*t*(196+98*mod(floor(t*4),3)))"
            "+0.22*sin(2*PI*t*392)"
            "+0.18*sin(2*PI*t*98)*exp(-3*mod(t,0.5))"
        )
        cmd.extend(["-f", "lavfi", "-i", f"aevalsrc='{synth}':s=44100:d=2.2"])

    if af_parts:
        cmd.extend(["-af", ",".join(af_parts)])
    cmd.extend(["-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", wav_path])

    proc = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    if proc.returncode != 0 or not os.path.isfile(wav_path):
        return {"ok": False, "error": (proc.stderr or "Preview failed")[-300:]}

    peaks = _compute_wav_peaks(wav_path, num_bins=88)
    return {
        "ok": True,
        "url": f"/temp/{wav_name}?t={int(time.time() * 1000)}",
        "peaks": peaks,
    }


def ensure_reference_frame(media_info: Optional[dict[str, Any]]) -> dict[str, Any]:
    """Extract midpoint reference PNG frame from loaded video, or retro TV color bars if none."""
    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    if not ffmpeg:
        return {"ok": False, "error": "FFmpeg not found"}

    pid_dir = get_pid_temp_dir()
    has_vid = bool(media_info and media_info.get("ok") and media_info.get("has_video"))

    if has_vid:
        src_hash = uuid.uuid5(uuid.NAMESPACE_URL, f"{media_info['path']}:{media_info['size_bytes']}").hex[:10]
        ref_name = f"ref_{src_hash}.png"
        ref_path = os.path.join(pid_dir, ref_name)
        if not os.path.isfile(ref_path):
            dur = float(media_info.get("duration") or 1.0)
            seek = max(0.0, round(dur * 0.45, 2)) if dur > 0.6 else 0.0
            cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
            if seek > 0:
                cmd.extend(["-ss", str(seek)])
            cmd.extend([
                "-i",
                media_info["path"],
                "-frames:v",
                "1",
                "-vf",
                "scale='min(640,iw)':-2",
                ref_path,
            ])
            subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            # Fallback to frame 0 if midpoint seek hit EOF
            if not os.path.isfile(ref_path):
                subprocess.run(
                    [
                        ffmpeg,
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-y",
                        "-i",
                        media_info["path"],
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale='min(640,iw)':-2",
                        ref_path,
                    ],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
        w = media_info.get("width", 640)
        h = media_info.get("height", 360)
    else:
        ref_name = "ref_tvbars.png"
        ref_path = os.path.join(pid_dir, ref_name)
        if not os.path.isfile(ref_path):
            subprocess.run(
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
                stdin=subprocess.DEVNULL,
                capture_output=True,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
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
) -> dict[str, Any]:
    """Run real single-frame FFmpeg video degradation preview (debounced 0.3s from UI)."""
    ref = ensure_reference_frame(media_info)
    if not ref.get("ok"):
        return ref

    bins = find_binaries()
    ffmpeg = bins["ffmpeg"]
    assert ffmpeg is not None
    pid_dir = get_pid_temp_dir()

    # Scale preview dimensions cleanly around max 640px for ultra-fast <80ms turnaround
    rw, rh = int(ref["width"]), int(ref["height"])
    scale_r = min(1.0, 640.0 / max(1, max(rw, rh)))
    pw = max(32, int(round(rw * scale_r / 2.0)) * 2)
    ph = max(32, int(round(rh * scale_r / 2.0)) * 2)

    vf_parts, enc_hints = build_video_ruin_filters(
        video_mode=video_mode,
        quick_raw=quick_raw,
        shred_raw=shred_raw,
        eff_w=pw,
        eff_h=ph,
        src_fps=30.0,
        single_frame=True,
    )

    if not vf_parts and enc_hints["bv_kbps"] is None:
        return {
            "ok": True,
            "orig_url": ref["orig_url"],
            "ruin_url": ref["orig_url"],
        }

    even_tail = (
        "scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=neighbor"
        if enc_hints["uses_neighbor"]
        else "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    )
    merged_vf = ",".join(vf_parts + [even_tail])
    out_jpg = os.path.join(pid_dir, "preview_shred.jpg")

    if enc_hints["crf"] is not None:
        # Simulate severe H.264 macroblock starvation via 1-frame H.264 -> JPG roundtrip
        tmp_mp4 = os.path.join(pid_dir, "preview_1f.mp4")
        subprocess.run(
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
                str(enc_hints["crf"]),
                tmp_mp4,
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if os.path.isfile(tmp_mp4):
            subprocess.run(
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
                stdin=subprocess.DEVNULL,
                capture_output=True,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
    else:
        subprocess.run(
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
            stdin=subprocess.DEVNULL,
            capture_output=True,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

    if not os.path.isfile(out_jpg):
        return {"ok": True, "orig_url": ref["orig_url"], "ruin_url": ref["orig_url"]}

    ts = int(time.time() * 1000)
    return {
        "ok": True,
        "orig_url": ref["orig_url"],
        "ruin_url": f"/temp/preview_shred.jpg?t={ts}",
    }


class PreviewController:
    """
    Abortable 3-second dynamic video / A+V preview manager (<= 480px width).
    Supports both Normal Mode A+V 3s popover preview (with safe volume) and
    Shredder Pro 3s muted dynamic loop with real-time Hold-Original motion comparison.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._temp_files: set[str] = set()
        self._cancelled = False

    def cancel_and_cleanup(self) -> bool:
        with self._lock:
            self._cancelled = True
            proc = self._proc
            files_to_clean = list(self._temp_files)
            self._temp_files.clear()

        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                try:
                    proc.wait(timeout=0.8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=0.8)
            except Exception:
                pass

        for fp in files_to_clean:
            if fp and os.path.exists(fp):
                try:
                    os.remove(fp)
                except OSError:
                    pass
        return True

    def render_dynamic_3s(
        self,
        media_info: Optional[dict[str, Any]],
        job_cfg: dict[str, Any],
        include_audio: bool = False,
    ) -> dict[str, Any]:
        self.cancel_and_cleanup()

        bins = find_binaries()
        ffmpeg = bins["ffmpeg"]
        if not ffmpeg:
            return {"ok": False, "error": "FFmpeg not found"}

        pid_dir = get_pid_temp_dir()
        uid = uuid.uuid4().hex[:8]
        out_name = f"preview_dyn3s_{uid}.mp4"
        out_path = os.path.join(pid_dir, out_name)

        has_vid = bool(media_info and media_info.get("ok") and media_info.get("has_video"))
        has_aud = bool(media_info and media_info.get("ok") and media_info.get("has_audio"))
        sr = int(media_info.get("sample_rate", 44100)) if has_aud else 44100
        src_fps = float(media_info.get("fps", 24.0)) if has_vid else 24.0

        if has_vid:
            rw = int(media_info.get("width", 640))
            rh = int(media_info.get("height", 360))
            scale_r = min(1.0, 480.0 / max(1, rw))
            pw = max(32, int(round(rw * scale_r / 2.0)) * 2)
            ph = max(32, int(round(rh * scale_r / 2.0)) * 2)
            dur = float(media_info.get("duration") or 3.0)
            start_sec = max(0.0, round(dur * 0.45 - 1.5, 2)) if dur > 3.3 else 0.0
        else:
            # Built-in 480x270 moving blocks + rolling timecode dynamic test bars
            pw, ph = 480, 270
            start_sec = 0.0

        # Ensure a clean 3s original reference video exists for Hold-Original comparison
        orig_name = f"preview_orig3s_{uid}.mp4"
        orig_path = os.path.join(pid_dir, orig_name)

        with self._lock:
            self._cancelled = False
            self._temp_files.add(out_path)
            self._temp_files.add(orig_path)

        orig_cmd: list[str] = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
        if has_vid:
            if start_sec > 0:
                orig_cmd.extend(["-ss", str(start_sec)])
            orig_cmd.extend([
                "-t", "3.0", "-i", media_info["path"],
                "-vf", f"scale={pw}:{ph}",
                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-metadata:s:v:0", "rotate=",
                orig_path,
            ])
        else:
            orig_cmd.extend([
                "-f", "lavfi", "-i", f"testsrc2=duration=3:size={pw}x{ph}:rate=24",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                orig_path,
            ])

        try:
            p_orig = subprocess.Popen(
                orig_cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            with self._lock:
                self._proc = p_orig
                if self._cancelled:
                    p_orig.kill()
            p_orig.wait()
        finally:
            with self._lock:
                self._proc = None

        if self._cancelled or not os.path.isfile(orig_path):
            self.cancel_and_cleanup()
            return {"ok": False, "cancelled": True}

        # Build video & audio filter chains for the 3s dynamic preview
        vf_parts: list[str] = [f"scale={pw}:{ph}"]
        af_parts: list[str] = []

        audio_source = job_cfg.get("audio_source") or "none"
        if include_audio:
            if audio_source == "lab":
                lab_af, lab_vf, _ = build_audio_lab_filters(job_cfg.get("audio_lab") or {}, sr=sr)
                af_parts.extend(lab_af)
                if lab_vf:
                    vf_parts.append(lab_vf)
            elif audio_source == "custom" and isinstance(job_cfg.get("custom_audio_params"), dict):
                lab_af, lab_vf, _ = build_audio_lab_filters(job_cfg["custom_audio_params"], sr=sr)
                af_parts.extend(lab_af)
                if lab_vf:
                    vf_parts.append(lab_vf)
            elif audio_source == "preset":
                pid = job_cfg.get("preset_id")
                if pid in AUDIO_PRESET_MAP:
                    p = AUDIO_PRESET_MAP[pid]
                    af_parts.append(p["af_tpl"].format(sr=sr))
                    if p["sync_vf"]:
                        vf_parts.append(p["sync_vf"])

            if job_cfg.get("reverse_audio"):
                af_parts.append("areverse")

        if job_cfg.get("reverse_video"):
            vf_parts.append("reverse")

        video_source = job_cfg.get("video_source") or job_cfg.get("video_mode", "quick")
        enc_hints: dict[str, Any] = {"crf": None, "bv_kbps": None, "uses_neighbor": False}
        if video_source in ("quick", "shredder"):
            v_ruin, enc_hints = build_video_ruin_filters(
                video_mode=video_source,
                quick_raw=job_cfg.get("quick_ruin"),
                shred_raw=job_cfg.get("shredder"),
                eff_w=pw,
                eff_h=ph,
                src_fps=src_fps,
                single_frame=False,
            )
            vf_parts.extend(v_ruin)

        even_tail = (
            "scale=trunc(iw/2)*2:trunc(ih/2)*2:flags=neighbor"
            if enc_hints["uses_neighbor"]
            else "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        )
        vf_parts.append(even_tail)
        merged_vf = ",".join(vf_parts)

        emit_audio = bool(include_audio and (has_aud or not has_vid))
        cmd: list[str] = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
        if has_vid:
            if start_sec > 0:
                cmd.extend(["-ss", str(start_sec)])
            cmd.extend(["-t", "3.0", "-i", media_info["path"]])
        else:
            cmd.extend(["-f", "lavfi", "-i", f"testsrc2=duration=3:size={pw}x{ph}:rate=24"])
            if emit_audio:
                synth = (
                    "0.30*sin(2*PI*t*(196+98*mod(floor(t*4),3)))"
                    "+0.22*sin(2*PI*t*392)"
                )
                cmd.extend(["-f", "lavfi", "-i", f"aevalsrc='{synth}':s=44100:d=3.0"])

        cmd.extend([
            "-vf", merged_vf,
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-metadata:s:v:0", "rotate=",
        ])
        if enc_hints["crf"] is not None:
            cmd.extend(["-crf", str(enc_hints["crf"])])
        if enc_hints["bv_kbps"] is not None:
            bv = f"{enc_hints['bv_kbps']}k"
            cmd.extend(["-b:v", bv, "-maxrate", bv, "-bufsize", f"{enc_hints['bv_kbps']*2}k"])

        if emit_audio:
            if af_parts:
                cmd.extend(["-af", ",".join(af_parts)])
            cmd.extend(["-c:a", "aac", "-b:a", "128k", "-shortest"])
        else:
            cmd.append("-an")

        cmd.extend(["-movflags", "+faststart", out_path])

        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            with self._lock:
                self._proc = proc
                if self._cancelled:
                    proc.kill()
            _, err_txt = proc.communicate()
        finally:
            with self._lock:
                self._proc = None

        if self._cancelled:
            self.cancel_and_cleanup()
            return {"ok": False, "cancelled": True}

        if proc.returncode != 0 or not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
            self.cancel_and_cleanup()
            return {"ok": False, "error": (err_txt or "3s preview failed")[-300:]}

        ts = int(time.time() * 1000)
        return {
            "ok": True,
            "url": f"/temp/{out_name}?t={ts}",
            "orig_video_url": f"/temp/{orig_name}?t={ts}",
        }


# ==============================================================================
# Live Progress-Streaming & Abortable Render Controller
# ==============================================================================

def _parse_out_time_seconds(line: str) -> Optional[float]:
    if line.startswith("out_time_us="):
        val = line.split("=", 1)[1].strip()
        if val.lstrip("-").isdigit():
            return max(0.0, int(val) / 1_000_000.0)
    elif line.startswith("out_time="):
        # HH:MM:SS.mmmmmm
        val = line.split("=", 1)[1].strip()
        parts = val.split(":")
        if len(parts) == 3:
            try:
                return max(0.0, int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2]))
            except ValueError:
                return None
    return None


class RenderController:
    """Thread-safe controller supporting real-time FFmpeg progress & instant ABORT with zero leftover files."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._temp_file: Optional[str] = None
        self._aborted = False

    def abort(self) -> bool:
        with self._lock:
            self._aborted = True
            proc = self._proc
            tmp = self._temp_file

        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                try:
                    proc.wait(timeout=1.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=1.5)
            except Exception:
                pass

        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        return True

    def execute(
        self,
        media_info: dict[str, Any],
        job_cfg: dict[str, Any],
        custom_out_dir: Optional[str] = None,
        on_progress: Optional[Callable[[int], None]] = None,
    ) -> dict[str, Any]:
        bins = find_binaries()
        ffmpeg = bins["ffmpeg"]
        if not ffmpeg:
            return {"ok": False, "reason": "ffmpeg_missing", "error": "FFmpeg binary not found"}

        is_audio = media_info["kind"] == "audio"
        tmp_ext = ".mp3" if is_audio else ".mp4"
        temp_out = os.path.join(get_pid_temp_dir(), f"render_{uuid.uuid4().hex[:10]}{tmp_ext}")

        plan = build_v2_ffmpeg_plan(ffmpeg, media_info, job_cfg, temp_out)
        if not plan.get("ok"):
            return plan

        final_out = resolve_safe_output_path(
            input_path=media_info["path"],
            suffix_tokens=plan["suffix_tags"],
            is_audio_only=is_audio,
            custom_out_dir=custom_out_dir,
        )

        with self._lock:
            self._aborted = False
            self._temp_file = temp_out

        t0 = time.perf_counter()
        stderr_chunks: list[str] = []

        try:
            proc = subprocess.Popen(
                plan["cmd"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            with self._lock:
                self._proc = proc
                if self._aborted:
                    proc.kill()

            def _drain_stderr() -> None:
                assert proc.stderr is not None
                for sline in proc.stderr:
                    stderr_chunks.append(sline)

            err_thread = threading.Thread(target=_drain_stderr, daemon=True)
            err_thread.start()

            exp_dur = float(plan.get("expected_duration") or 1.0)
            last_pct = 0
            if on_progress:
                on_progress(1)

            assert proc.stdout is not None
            for line in proc.stdout:
                s = line.strip()
                t_sec = _parse_out_time_seconds(s)
                if t_sec is not None and exp_dur > 0:
                    pct = min(99, max(1, int(round((t_sec / exp_dur) * 100.0))))
                    if pct > last_pct:
                        last_pct = pct
                        if on_progress:
                            on_progress(pct)

            proc.wait()
            err_thread.join(timeout=1.5)
        except Exception as exc:
            if os.path.exists(temp_out):
                try:
                    os.remove(temp_out)
                except OSError:
                    pass
            return {"ok": False, "reason": "exception", "error": str(exc)}
        finally:
            with self._lock:
                self._proc = None

        if self._aborted:
            if os.path.exists(temp_out):
                try:
                    os.remove(temp_out)
                except OSError:
                    pass
            return {"ok": False, "aborted": True, "reason": "aborted"}

        elapsed = round(time.perf_counter() - t0, 2)
        stderr_full = "".join(stderr_chunks).strip()

        if proc.returncode != 0 or not os.path.isfile(temp_out) or os.path.getsize(temp_out) == 0:
            if os.path.exists(temp_out):
                try:
                    os.remove(temp_out)
                except OSError:
                    pass
            cmd_preview = " ".join(f'"{a}"' if " " in a else a for a in plan["cmd"])
            tech_log = f"Command:\n{cmd_preview}\n\nReturn Code: {proc.returncode}\n\nFFmpeg Output:\n{stderr_full}"
            return {
                "ok": False,
                "reason": "ffmpeg_error",
                "error": stderr_full[-400:] or f"FFmpeg exited with code {proc.returncode}",
                "tech_log": tech_log,
            }

        # Re-verify final_out uniqueness right before atomic move
        if os.path.exists(final_out):
            final_out = resolve_safe_output_path(
                input_path=media_info["path"],
                suffix_tokens=plan["suffix_tags"],
                is_audio_only=is_audio,
                custom_out_dir=custom_out_dir,
            )

        shutil.move(temp_out, final_out)
        if on_progress:
            on_progress(100)

        out_size = os.path.getsize(final_out)
        return {
            "ok": True,
            "output_path": final_out,
            "output_name": os.path.basename(final_out),
            "output_dir": os.path.dirname(final_out),
            "output_size": format_size(out_size),
            "elapsed_sec": elapsed,
            "video_codec": plan["video_codec"],
            "merged_vf": plan["merged_vf"],
            "merged_af": plan["merged_af"],
        }

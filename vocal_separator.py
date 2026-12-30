# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.4 — Standalone Offline Vocal & Background Separator Backend
Pure ONNX Runtime (DirectML + CPU fallback) + NumPy + SciPy + bundled FFmpeg.
Zero PyTorch / torchaudio dependency.

Single unified model:
- `Kim_Vocal_2.onnx` (UVR-MDX-NET) chunked STFT -> ONNX -> iSTFT stereo
  overlap-add pipeline with phase-aligned polyphase 48 kHz <-> 44.1 kHz resampling
  and `bg = original - vocals`.
- `separate(..., mode=...)` accepts `"vocals"`, `"bg"`, and legacy aliases `"speech"` / `"music"`,
  mapping all of them to a single unified stem cache key (`<file_hash>_kim_vocal_2`) so
  switching between `VOCALS` and `BG` or changing `fuse_sec` hits 100% cache with zero re-inference.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from typing import Callable, Optional

import numpy as np
import onnxruntime as ort
import scipy.io.wavfile as wavfile
import scipy.signal

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
TARGET_SR = 48000
MDX_SR = 44100

UNIFIED_CACHE_MODEL_KEY = "kim_vocal_2"
SUPPORTED_SEPARATION_MODES = ("vocals", "bg", "speech", "music")
VOCAL_MODEL_CANDIDATES = (
    "Kim_Vocal_2.onnx",
    "kim_vocal_2.onnx",
)


class SeparationCancelledError(RuntimeError):
    """Raised when `cancel_event` is set during audio extraction or ONNX separation."""


# ==============================================================================
# Resource & Binary Path Resolution (Dev + PyInstaller --onedir / --onefile)
# ==============================================================================

def get_app_base_dir() -> str:
    """Return portable application root directory (`exe` dir when frozen, module dir in dev)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def resolve_resource_path(rel_path: str) -> str:
    """
    Resolve bundled resource paths across both dev (`./models/`) and PyInstaller
    bundles (`<exe_dir>/models/` or `sys._MEIPASS/models/`).
    """
    app_candidate = os.path.join(get_app_base_dir(), rel_path)
    if os.path.exists(app_candidate):
        return os.path.abspath(app_candidate)

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mei_candidate = os.path.join(meipass, rel_path)
        if os.path.exists(mei_candidate):
            return os.path.abspath(mei_candidate)

    mod_candidate = os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_path)
    return os.path.abspath(mod_candidate)


def resolve_ffmpeg_path(ffmpeg_path: Optional[str] = None) -> str:
    """Resolve `ffmpeg.exe` from explicit path, app directory, `sys._MEIPASS`, `dist/`, or `PATH`."""
    if ffmpeg_path:
        cand = os.path.abspath(ffmpeg_path)
        if os.path.isfile(cand):
            return cand
        which_cand = shutil.which(ffmpeg_path)
        if which_cand and os.path.isfile(which_cand):
            return os.path.abspath(which_cand)
        raise FileNotFoundError(f"Specified ffmpeg binary not found: {ffmpeg_path}")

    search_candidates = [
        resolve_resource_path("ffmpeg.exe"),
        os.path.join(get_app_base_dir(), "dist", "CRUSTY LAB", "ffmpeg.exe"),
    ]
    which_ff = shutil.which("ffmpeg")
    if which_ff:
        search_candidates.append(which_ff)

    for cand in search_candidates:
        if cand and os.path.isfile(cand):
            return os.path.abspath(cand)

    raise FileNotFoundError("Could not locate bundled ffmpeg.exe or system ffmpeg on PATH.")


def get_default_stem_cache_dir() -> str:
    """Default stem cache root: `<app_dir>/user_data/stem_cache`."""
    return os.path.join(get_app_base_dir(), "user_data", "stem_cache")


# ==============================================================================
# Stem Cache Housekeeping
# ==============================================================================

def _safe_remove(path: str) -> None:
    if not path:
        return
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        elif os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _dir_tree_stats(folder: str) -> tuple[int, float]:
    """Return `(total_bytes, latest_mtime)` for a cache subdirectory."""
    total_bytes = 0
    latest_mtime = 0.0
    try:
        latest_mtime = os.path.getmtime(folder)
    except OSError:
        pass
    for root, _dirs, files in os.walk(folder):
        for fn in files:
            fp = os.path.join(root, fn)
            try:
                st = os.stat(fp)
                total_bytes += st.st_size
                if st.st_mtime > latest_mtime:
                    latest_mtime = st.st_mtime
            except OSError:
                pass
    return total_bytes, latest_mtime


def cleanup_cache(
    max_mb: float = 500.0,
    max_age_hours: float = 24.0,
    cache_dir: Optional[str] = None,
) -> dict[str, int]:
    """
    Prune expired (`> max_age_hours`) and oldest excess (`> max_mb`) stem cache folders
    inside `user_data/stem_cache/`.
    """
    root = os.path.abspath(cache_dir) if cache_dir else get_default_stem_cache_dir()
    if not os.path.isdir(root):
        return {"removed_entries": 0, "freed_bytes": 0, "remaining_bytes": 0}

    now = time.time()
    max_age_sec = max(0.0, float(max_age_hours)) * 3600.0
    max_bytes = max(0, int(float(max_mb) * 1024 * 1024))

    removed_entries = 0
    freed_bytes = 0
    kept: list[tuple[float, int, str]] = []

    try:
        names = os.listdir(root)
    except OSError:
        return {"removed_entries": 0, "freed_bytes": 0, "remaining_bytes": 0}

    for name in names:
        full = os.path.join(root, name)
        if not os.path.isdir(full):
            continue
        sz, mtime = _dir_tree_stats(full)
        is_stale_tmp = name.startswith(".tmp_") and (now - mtime) > 600.0
        is_expired = max_age_sec > 0 and (now - mtime) > max_age_sec
        if is_stale_tmp or is_expired:
            _safe_remove(full)
            if not os.path.exists(full):
                removed_entries += 1
                freed_bytes += sz
        elif not name.startswith(".tmp_"):
            kept.append((mtime, sz, full))

    # Enforce total disk cap (evict oldest entries first)
    kept.sort(key=lambda item: item[0])
    remaining_bytes = sum(item[1] for item in kept)
    for _mtime, sz, full in kept:
        if remaining_bytes <= max_bytes:
            break
        _safe_remove(full)
        if not os.path.exists(full):
            removed_entries += 1
            freed_bytes += sz
            remaining_bytes = max(0, remaining_bytes - sz)

    return {
        "removed_entries": removed_entries,
        "freed_bytes": freed_bytes,
        "remaining_bytes": remaining_bytes,
    }


# ==============================================================================
# Core VocalSeparator Class (Single Unified Kim_Vocal_2.onnx Engine)
# ==============================================================================

class VocalSeparator:
    """
    Offline ONNX-based Vocal & Background Separator powered solely by `Kim_Vocal_2.onnx` (UVR-MDX-NET).
    Supports `mode` values `"vocals"`, `"bg"`, and legacy aliases `"speech"`, `"music"`,
    all sharing a single file-hash stem cache (`<sha256_prefix>_kim_vocal_2`).
    """

    def __init__(
        self,
        models_dir: Optional[str] = None,
        cache_dir: Optional[str] = None,
        providers: Optional[list[str]] = None,
    ) -> None:
        self.models_dir = os.path.abspath(models_dir) if models_dir else resolve_resource_path("models")
        self.cache_dir = os.path.abspath(cache_dir) if cache_dir else get_default_stem_cache_dir()
        self.requested_providers = list(providers) if providers else [
            "DmlExecutionProvider",
            "CPUExecutionProvider",
        ]
        self._sessions: dict[str, ort.InferenceSession] = {}
        self._active_providers: dict[str, list[str]] = {}
        self._lock = threading.Lock()
        self._key_locks_guard = threading.Lock()
        self._key_locks: dict[str, threading.Lock] = {}

    def _get_key_lock(self, cache_key: str) -> threading.Lock:
        with self._key_locks_guard:
            lk = self._key_locks.get(cache_key)
            if lk is None:
                lk = threading.Lock()
                self._key_locks[cache_key] = lk
            return lk

    def cleanup_cache(self, max_mb: float = 500.0, max_age_hours: float = 24.0) -> dict[str, int]:
        """Lightweight stem cache janitor (`max_mb=500`, `max_age_hours=24`)."""
        return cleanup_cache(max_mb=max_mb, max_age_hours=max_age_hours, cache_dir=self.cache_dir)

    def _resolve_model_file(self) -> str:
        for name in VOCAL_MODEL_CANDIDATES:
            direct = os.path.join(self.models_dir, name)
            if os.path.isfile(direct):
                return os.path.abspath(direct)
            res = resolve_resource_path(os.path.join("models", name))
            if os.path.isfile(res):
                return os.path.abspath(res)
        raise FileNotFoundError(
            f"Missing ONNX model Kim_Vocal_2.onnx. Checked {VOCAL_MODEL_CANDIDATES} inside {self.models_dir}"
        )

    def get_session(self, force_cpu: bool = False) -> ort.InferenceSession:
        """Load or retrieve cached `onnxruntime.InferenceSession` with DirectML -> CPU fallback."""
        sess_key = f"{UNIFIED_CACHE_MODEL_KEY}:cpu" if force_cpu else UNIFIED_CACHE_MODEL_KEY
        with self._lock:
            if sess_key in self._sessions:
                return self._sessions[sess_key]

            model_path = self._resolve_model_file()
            available = set(ort.get_available_providers())
            if force_cpu:
                prov_list = ["CPUExecutionProvider"]
            else:
                prov_list = [p for p in self.requested_providers if p in available]
                if "CPUExecutionProvider" not in prov_list:
                    prov_list.append("CPUExecutionProvider")

            sess = self._create_ort_session_with_fallback(model_path, prov_list)
            self._sessions[sess_key] = sess
            self._active_providers[sess_key] = sess.get_providers()
            return sess

    @staticmethod
    def _create_ort_session_with_fallback(
        model_path: str,
        providers: list[str],
    ) -> ort.InferenceSession:
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.log_severity_level = 3
        if "DmlExecutionProvider" in providers:
            opts.enable_mem_pattern = False
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL

        try:
            return ort.InferenceSession(model_path, sess_options=opts, providers=providers)
        except Exception:
            if providers != ["CPUExecutionProvider"]:
                cpu_opts = ort.SessionOptions()
                cpu_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                cpu_opts.log_severity_level = 3
                return ort.InferenceSession(
                    model_path,
                    sess_options=cpu_opts,
                    providers=["CPUExecutionProvider"],
                )
            raise

    def _run_ort(
        self,
        feed: dict[str, np.ndarray],
        output_names: Optional[list[str]] = None,
    ) -> list[np.ndarray]:
        """Execute ONNX forward pass with automatic runtime fallback to CPU if DirectML fails."""
        sess = self.get_session(force_cpu=False)
        try:
            return sess.run(output_names, feed)
        except Exception:
            if "DmlExecutionProvider" in sess.get_providers():
                cpu_sess = self.get_session(force_cpu=True)
                with self._lock:
                    self._sessions[UNIFIED_CACHE_MODEL_KEY] = cpu_sess
                    self._active_providers[UNIFIED_CACHE_MODEL_KEY] = cpu_sess.get_providers()
                return cpu_sess.run(output_names, feed)
            raise

    @staticmethod
    def compute_cache_key(input_path: str, mode: str = UNIFIED_CACHE_MODEL_KEY) -> str:
        """
        Build unified `<sha256_prefix_of_file_size_mtime>_kim_vocal_2` stem cache directory name.
        `mode` is intentionally unified so `"vocals"`, `"bg"`, `"speech"`, and `"music"` share 100% cache.
        """
        _ = mode
        abs_norm = os.path.normcase(os.path.abspath(input_path))
        st = os.stat(abs_norm)
        payload = f"{abs_norm}|{st.st_size}|{st.st_mtime_ns}".encode("utf-8")
        digest_prefix = hashlib.sha256(payload).hexdigest()[:16]
        return f"{digest_prefix}_{UNIFIED_CACHE_MODEL_KEY}"

    @staticmethod
    def _emit_progress(progress_cb: Optional[Callable[[int], None]], pct: float) -> None:
        if progress_cb is not None:
            clamped = max(0, min(100, int(round(pct))))
            progress_cb(clamped)

    @staticmethod
    def _check_cancel(cancel_event: Optional[threading.Event]) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise SeparationCancelledError("Vocal separation cancelled by caller.")

    def _extract_stereo_48k_float32(
        self,
        input_path: str,
        ffmpeg_bin: str,
        out_wav_path: str,
        cancel_event: Optional[threading.Event],
    ) -> np.ndarray:
        """Extract input media audio stream via bundled `ffmpeg` to 48 kHz stereo float32 WAV."""
        self._check_cancel(cancel_event)
        cmd = [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            os.path.abspath(input_path),
            "-vn",
            "-ac",
            "2",
            "-ar",
            str(TARGET_SR),
            "-c:a",
            "pcm_f32le",
            "-bitexact",
            "-map_metadata",
            "-1",
            "-f",
            "wav",
            out_wav_path,
        ]

        proc = subprocess.Popen(
            cmd,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        try:
            while proc.poll() is None:
                if cancel_event is not None and cancel_event.is_set():
                    try:
                        proc.kill()
                        proc.wait(timeout=2.0)
                    except Exception:
                        pass
                    _safe_remove(out_wav_path)
                    raise SeparationCancelledError("Vocal separation cancelled during FFmpeg extraction.")
                time.sleep(0.04)

            stderr_bytes = proc.stderr.read() if proc.stderr is not None else b""
        finally:
            if proc.stderr is not None:
                try:
                    proc.stderr.close()
                except Exception:
                    pass

        if proc.returncode != 0 or not os.path.isfile(out_wav_path):
            err_msg = stderr_bytes.decode("utf-8", errors="replace").strip()
            _safe_remove(out_wav_path)
            raise RuntimeError(
                f"FFmpeg failed to extract 48 kHz stereo audio (code {proc.returncode}): {err_msg}"
            )

        sr, data = wavfile.read(out_wav_path)
        if sr != TARGET_SR:
            raise RuntimeError(f"Expected {TARGET_SR} Hz WAV from FFmpeg, got {sr} Hz")

        if data.dtype == np.float32:
            audio = data.copy()
        elif data.dtype == np.float64:
            audio = data.astype(np.float32)
        elif np.issubdtype(data.dtype, np.integer):
            info = np.iinfo(data.dtype)
            scale = float(max(abs(info.min), abs(info.max)))
            audio = (data.astype(np.float32)) / scale
        else:
            audio = data.astype(np.float32)

        if audio.ndim == 1:
            audio = np.stack([audio, audio], axis=1)
        elif audio.shape[1] == 1:
            audio = np.repeat(audio, 2, axis=1)
        elif audio.shape[1] > 2:
            audio = audio[:, :2]

        if audio.shape[0] == 0:
            raise ValueError("Extracted audio stream contains 0 samples.")

        np.nan_to_num(audio, copy=False, nan=0.0, posinf=1.0, neginf=-1.0)
        return np.ascontiguousarray(audio, dtype=np.float32)

    # --------------------------------------------------------------------------
    # Kim_Vocal_2.onnx (UVR-MDX-NET) Stereo Vocal & Background Separation
    # --------------------------------------------------------------------------

    def _separate_kim_vocal_2(
        self,
        original_48k: np.ndarray,
        progress_cb: Optional[Callable[[int], None]],
        cancel_event: Optional[threading.Event],
    ) -> tuple[np.ndarray, np.ndarray]:
        """
        UVR-MDX-NET (`Kim_Vocal_2.onnx`) chunked STFT -> ONNX -> iSTFT stereo overlap-add
        pipeline at native 44.1 kHz, followed by zero-phase polyphase resampling back to
        48 kHz and phase-verified subtraction `bg = original - vocals`.
        """
        self._check_cancel(cancel_event)
        n_samples_48k = int(original_48k.shape[0])

        # Kim_Vocal_2.onnx is trained at 44.1 kHz (exact rational ratio 147 / 160 from 48 kHz)
        mix_44k = scipy.signal.resample_poly(original_48k, 147, 160, axis=0).astype(np.float32)
        self._emit_progress(progress_cb, 20.0)
        self._check_cancel(cancel_event)

        # Transpose to [2, T] for STFT framing
        mix_ch = np.ascontiguousarray(mix_44k.T, dtype=np.float32)
        peak = float(np.max(np.abs(mix_ch)))
        if peak < 1e-8:
            return np.zeros_like(original_48k), original_48k.copy()

        # Scale down only if hot > 1.0 to keep BatchNorm/TDF activations in nominal [-1, 1] range
        norm_scale = peak if peak > 1.0 else 1.0
        if norm_scale != 1.0:
            mix_ch = mix_ch / norm_scale

        # Kim_Vocal_2.onnx architecture constants
        n_fft = 7680
        hop = 1024
        dim_f = 3072
        dim_t = 256
        compensate = 1.009

        n_bins = n_fft // 2 + 1
        trim = n_fft // 2
        chunk_size = hop * (dim_t - 1)          # 261120 samples (~5.92s at 44.1 kHz)
        gen_size = chunk_size - 2 * trim        # 253440 samples reflection-free interior
        overlap = 0.25
        step = int(round((1.0 - overlap) * gen_size))

        # Periodic Hann window matching `torch.hann_window(7680, periodic=True)`
        hann_win = np.hanning(n_fft + 1)[:-1].astype(np.float32)
        padded_stft_len = chunk_size + n_fft
        win_sq = hann_win * hann_win
        cola_norm = np.zeros(padded_stft_len, dtype=np.float32)
        for f_idx in range(dim_t):
            st = f_idx * hop
            cola_norm[st : st + n_fft] += win_sq
        cola_trimmed = cola_norm[trim : trim + chunk_size]

        # Tukey overlap window restricted to the clean interior [trim : chunk_size - trim]
        interior_taper = scipy.signal.windows.tukey(gen_size, alpha=overlap * 2.0).astype(np.float32)
        interior_taper = np.maximum(interior_taper, 1e-4)

        n_44 = mix_ch.shape[1]
        tail_pad = gen_size + trim
        mixture = np.pad(mix_ch, ((0, 0), (trim, tail_pad)), mode="constant")
        out_acc = np.zeros((2, mixture.shape[1]), dtype=np.float32)
        weight_acc = np.zeros(mixture.shape[1], dtype=np.float32)

        starts = list(range(0, n_44 + step, step))
        starts = [s for s in starts if s < n_44 + trim]
        if not starts:
            starts = [0]

        sess = self.get_session(force_cpu=False)
        in_name = sess.get_inputs()[0].name

        total_chunks = len(starts)
        for idx, start in enumerate(starts):
            self._check_cancel(cancel_event)
            seg = mixture[:, start : start + chunk_size]
            if seg.shape[1] < chunk_size:
                seg = np.pad(seg, ((0, 0), (0, chunk_size - seg.shape[1])), mode="constant")

            # STFT (center=True reflect pad -> [1, 4, dim_f, dim_t])
            stft_padded = np.pad(seg, ((0, 0), (trim, trim)), mode="reflect")
            frames = np.lib.stride_tricks.sliding_window_view(
                stft_padded, n_fft, axis=-1
            )[:, ::hop, :][:, :dim_t, :]
            spec = np.fft.rfft(frames * hann_win, n=n_fft, axis=-1)[:, :, :dim_f]
            spec = np.transpose(spec, (0, 2, 1)).astype(np.complex64)
            spek = np.stack(
                [spec[0].real, spec[0].imag, spec[1].real, spec[1].imag],
                axis=0,
            )[None, ...]
            # UVR MDX-NET DC / sub-rumble bin suppression
            spek[:, :, :3, :] = 0.0

            pred = self._run_ort(feed={in_name: spek})[0][0]

            # iSTFT (pad frequency back to n_bins -> irfft -> COLA normalize)
            full_spec = np.zeros((2, n_bins, dim_t), dtype=np.complex64)
            full_spec[0, :dim_f, :] = pred[0] + 1j * pred[1]
            full_spec[1, :dim_f, :] = pred[2] + 1j * pred[3]
            time_frames = (
                np.fft.irfft(np.transpose(full_spec, (0, 2, 1)), n=n_fft, axis=-1).astype(np.float32)
                * hann_win
            )
            istft_buf = np.zeros((2, padded_stft_len), dtype=np.float32)
            for f_idx in range(dim_t):
                st = f_idx * hop
                istft_buf[:, st : st + n_fft] += time_frames[:, f_idx, :]
            chunk_wave = istft_buf[:, trim : trim + chunk_size] / cola_trimmed[None, :]

            # Overlap-add only the reflection-free interior [trim : trim + gen_size]
            interior_wave = chunk_wave[:, trim : trim + gen_size]
            dst_start = start + trim
            dst_end = dst_start + gen_size
            out_acc[:, dst_start:dst_end] += interior_wave * interior_taper[None, :]
            weight_acc[dst_start:dst_end] += interior_taper

            self._emit_progress(
                progress_cb,
                20.0 + 65.0 * ((idx + 1) / float(total_chunks)),
            )

        self._check_cancel(cancel_event)
        valid_slice = slice(trim, trim + n_44)
        denom = np.maximum(weight_acc[valid_slice], 1e-6)
        vocals_44k = ((out_acc[:, valid_slice] / denom[None, :]) * (norm_scale * compensate)).T

        # Resample 44.1 kHz -> 48 kHz (exact linear-phase rational polyphase 160 / 147)
        vocals_48k = scipy.signal.resample_poly(vocals_44k, 160, 147, axis=0).astype(np.float32)
        if vocals_48k.shape[0] >= n_samples_48k:
            vocals_48k = vocals_48k[:n_samples_48k]
        else:
            vocals_48k = np.pad(
                vocals_48k,
                ((0, n_samples_48k - vocals_48k.shape[0]), (0, 0)),
                mode="constant",
            )

        # MDX-NET is phase-aligned in STFT domain, so bg = original - vocals cancels cleanly
        bg_48k = original_48k - vocals_48k
        self._emit_progress(progress_cb, 92.0)
        return vocals_48k, bg_48k

    # --------------------------------------------------------------------------
    # Public Entry Point: separate()
    # --------------------------------------------------------------------------

    @staticmethod
    def _write_pcm16_wav(path: str, stereo_float32: np.ndarray, sr: int = TARGET_SR) -> None:
        clipped = np.clip(stereo_float32, -1.0, 1.0)
        pcm16 = np.round(clipped * 32767.0).astype(np.int16)
        wavfile.write(path, sr, pcm16)

    def separate(
        self,
        input_path: str,
        mode: str = "vocals",
        ffmpeg_path: Optional[str] = None,
        progress_cb: Optional[Callable[[int], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> tuple[str, str]:
        """
        Separate `input_path` into 48 kHz stereo PCM16 `(vocals_wav_path, bg_wav_path)`
        cached inside `user_data/stem_cache/<sha256_prefix_of_file_size_mtime>_kim_vocal_2/`.
        Accepts `"vocals"`, `"bg"`, and legacy aliases `"speech"`, `"music"`, all hitting the
        exact same unified cache entry.
        """
        if not input_path or not os.path.isfile(input_path):
            raise FileNotFoundError(f"Input media file not found: {input_path}")

        mode_norm = (mode or "").strip().lower()
        if mode_norm not in SUPPORTED_SEPARATION_MODES:
            raise ValueError(
                f"Unsupported separation mode '{mode}'. Expected one of {SUPPORTED_SEPARATION_MODES}."
            )

        self._check_cancel(cancel_event)

        os.makedirs(self.cache_dir, exist_ok=True)
        cache_key = self.compute_cache_key(input_path)
        entry_dir = os.path.join(self.cache_dir, cache_key)
        vocals_path = os.path.join(entry_dir, "vocals.wav")
        bg_path = os.path.join(entry_dir, "bg.wav")

        def _is_cached() -> bool:
            return (
                os.path.isfile(vocals_path)
                and os.path.isfile(bg_path)
                and os.path.getsize(vocals_path) > 44
                and os.path.getsize(bg_path) > 44
            )

        # Fast lock-free cache hit
        if _is_cached():
            now = time.time()
            for p in (vocals_path, bg_path, entry_dir):
                try:
                    os.utime(p, (now, now))
                except OSError:
                    pass
            self._emit_progress(progress_cb, 100)
            return vocals_path, bg_path

        # Serialize concurrent requests for the same input file so background pre-isolation
        # and live preview/export share work instead of running duplicate ONNX passes.
        key_lock = self._get_key_lock(cache_key)
        while not key_lock.acquire(timeout=0.05):
            self._check_cancel(cancel_event)

        try:
            self._check_cancel(cancel_event)
            if _is_cached():
                now = time.time()
                for p in (vocals_path, bg_path, entry_dir):
                    try:
                        os.utime(p, (now, now))
                    except OSError:
                        pass
                self._emit_progress(progress_cb, 100)
                return vocals_path, bg_path

            # Validate model & ffmpeg upfront before allocating temp workspace
            _ = self._resolve_model_file()
            ff_bin = resolve_ffmpeg_path(ffmpeg_path)

            self._emit_progress(progress_cb, 2)
            work_dir = os.path.join(self.cache_dir, f".tmp_{uuid.uuid4().hex[:12]}")
            os.makedirs(work_dir, exist_ok=True)

            try:
                raw_wav = os.path.join(work_dir, "extracted_48k_f32.wav")
                original = self._extract_stereo_48k_float32(
                    input_path=input_path,
                    ffmpeg_bin=ff_bin,
                    out_wav_path=raw_wav,
                    cancel_event=cancel_event,
                )
                _safe_remove(raw_wav)
                self._emit_progress(progress_cb, 12)

                vocals, bg = self._separate_kim_vocal_2(original, progress_cb, cancel_event)

                self._check_cancel(cancel_event)

                tmp_vocals = os.path.join(work_dir, "vocals.wav")
                tmp_bg = os.path.join(work_dir, "bg.wav")
                self._write_pcm16_wav(tmp_vocals, vocals, sr=TARGET_SR)
                self._write_pcm16_wav(tmp_bg, bg, sr=TARGET_SR)

                self._check_cancel(cancel_event)

                os.makedirs(entry_dir, exist_ok=True)
                os.replace(tmp_vocals, vocals_path)
                os.replace(tmp_bg, bg_path)

                # Opportunistic background-safe cache cleanup after populating entry
                self.cleanup_cache()

                self._emit_progress(progress_cb, 100)
                return vocals_path, bg_path
            except BaseException:
                if os.path.isdir(entry_dir) and not (
                    os.path.isfile(vocals_path) and os.path.isfile(bg_path)
                ):
                    _safe_remove(entry_dir)
                raise
            finally:
                _safe_remove(work_dir)
        finally:
            key_lock.release()

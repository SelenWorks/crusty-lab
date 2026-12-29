# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.3 — Standalone Offline Vocal Separator Backend
Pure ONNX Runtime (DirectML + CPU fallback) + NumPy + SciPy + bundled FFmpeg.
Zero PyTorch / torchaudio dependency.

Modes:
- "speech": DeepFilterNet3 (48 kHz) with zero-phase speech-band FFT cross-correlation
  lookahead/sub-sample latency compensation prior to `bg = original - aligned_vocals`.
- "music" : Kim_Vocal_2.onnx (UVR-MDX-NET) chunked STFT -> ONNX -> iSTFT stereo
  overlap-add pipeline with phase-aligned polyphase 48 kHz <-> 44.1 kHz resampling.
"""

from __future__ import annotations

import hashlib
import math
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

SPEECH_MODEL_CANDIDATES = (
    "DeepFilterNet3.onnx",
    "deepfilternet3.onnx",
    "deepfilter.onnx",
)
MUSIC_MODEL_CANDIDATES = (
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
# DeepFilterNet3 (48 kHz) Pure-NumPy/SciPy DSP Tables & Helpers
# ==============================================================================

def _make_dfn3_erb_tables(
    sr: int = 48000,
    fft_size: int = 960,
    erb_bands: int = 32,
    min_erb_freqs: int = 2,
) -> tuple[np.ndarray, np.ndarray]:
    """Build canonical `libDF` disjoint forward `[481, 32]` and inverse `[32, 481]` ERB matrices."""
    def freq_to_erb(freq: float) -> float:
        return 9.265 * math.log1p(freq / (24.7 * 9.265))

    def erb_to_freq(erb: float) -> float:
        return 24.7 * 9.265 * (math.exp(erb / 9.265) - 1.0)

    nyquist = sr / 2.0
    bin_width = sr / float(fft_size)
    erb_low = freq_to_erb(0.0)
    erb_high = freq_to_erb(nyquist)
    step = (erb_high - erb_low) / float(erb_bands)

    widths: list[int] = []
    prev_bin = 0
    carried = 0
    for band in range(1, erb_bands + 1):
        freq = erb_to_freq(erb_low + band * step)
        boundary_bin = int(round(freq / bin_width))
        w = boundary_bin - prev_bin - carried
        if w < min_erb_freqs:
            carried = min_erb_freqs - w
            w = min_erb_freqs
        else:
            carried = 0
        widths.append(w)
        prev_bin = boundary_bin

    freq_bins = fft_size // 2 + 1
    widths[-1] += 1
    excess = sum(widths) - freq_bins
    if excess > 0:
        widths[-1] -= excess

    forward = np.zeros((freq_bins, erb_bands), dtype=np.float32)
    inverse = np.zeros((erb_bands, freq_bins), dtype=np.float32)
    offset = 0
    for b, w in enumerate(widths):
        forward[offset : offset + w, b] = 1.0 / float(w)
        inverse[b, offset : offset + w] = 1.0
        offset += w
    return forward, inverse


def _make_vorbis_window(fft_size: int = 960) -> np.ndarray:
    idx = np.arange(fft_size, dtype=np.float64)
    inner = np.sin(np.pi * (idx + 0.5) / float(fft_size))
    return np.sin(0.5 * np.pi * inner * inner).astype(np.float32)


_DFN3_ERB_FB, _DFN3_INV_ERB_FB = _make_dfn3_erb_tables()
_DFN3_VORBIS_WIN = _make_vorbis_window(960)


# ==============================================================================
# Phase / Lookahead Latency Alignment Helper (Cross-Correlation)
# ==============================================================================

def align_vocals_to_reference(
    original: np.ndarray,
    vocals: np.ndarray,
    sr: int = TARGET_SR,
    max_lag_ms: float = 100.0,
) -> tuple[np.ndarray, float]:
    """
    Measure and compensate model lookahead / phase delay of `vocals` against `original`
    via zero-phase speech-band (150-4500 Hz) FFT cross-correlation + parabolic sub-sample
    refinement, preventing hollow comb-filtering when computing `bg = original - aligned_vocals`.

    Returns `(aligned_vocals, detected_delay_samples)` where positive delay means
    `vocals` arrived later than `original` and was shifted left to align.
    """
    n_samples = original.shape[0]
    if n_samples < 256:
        return vocals.copy(), 0.0

    orig_mono = 0.5 * (original[:, 0] + original[:, 1]) if original.ndim == 2 else original
    voc_mono = 0.5 * (vocals[:, 0] + vocals[:, 1]) if vocals.ndim == 2 else vocals

    if float(np.max(np.abs(voc_mono))) < 1e-5 or float(np.max(np.abs(orig_mono))) < 1e-5:
        return vocals.copy(), 0.0

    # Focus on the most active <= 30s speech region for high-SNR lag estimation
    win_len = min(n_samples, sr * 30)
    if n_samples > win_len:
        hop_est = sr
        best_start = 0
        best_energy = -1.0
        for s in range(0, n_samples - win_len + 1, hop_est):
            seg = voc_mono[s : s + win_len]
            e = float(np.dot(seg, seg))
            if e > best_energy:
                best_energy = e
                best_start = s
        sl = slice(best_start, best_start + win_len)
    else:
        sl = slice(0, n_samples)

    orig_seg = orig_mono[sl].astype(np.float64)
    voc_seg = voc_mono[sl].astype(np.float64)

    # Zero-phase bandpass filter (150..4500 Hz) isolates speech transients/formants from DC/sub-bass/hiss
    if len(orig_seg) > 128:
        sos = scipy.signal.butter(2, [150.0, 4500.0], btype="bandpass", fs=float(sr), output="sos")
        orig_bp = scipy.signal.sosfiltfilt(sos, orig_seg)
        voc_bp = scipy.signal.sosfiltfilt(sos, voc_seg)
    else:
        orig_bp = orig_seg
        voc_bp = voc_seg

    norm_prod = float(np.linalg.norm(orig_bp) * np.linalg.norm(voc_bp))
    if norm_prod < 1e-9:
        return vocals.copy(), 0.0

    # corr[k] corresponds to lag = k - (L - 1), positive when `orig` leads and `voc` is early,
    # negative when `voc` is delayed relative to `orig`.
    L = len(orig_bp)
    corr = scipy.signal.correlate(voc_bp, orig_bp, mode="full", method="fft")
    max_lag = min(int(round(sr * max_lag_ms / 1000.0)), L - 2)
    center = L - 1
    lo = center - max_lag
    hi = center + max_lag + 1
    sub_corr = corr[lo:hi]

    peak_rel = int(np.argmax(sub_corr))
    peak_idx = lo + peak_rel
    peak_corr_norm = float(corr[peak_idx]) / norm_prod

    # Guard against unvoiced / pure-noise clips with negligible correlation
    if peak_corr_norm < 0.03:
        return vocals.copy(), 0.0

    int_delay = peak_idx - center  # > 0 means vocals is delayed by `int_delay` samples

    # 3-point parabolic sub-sample interpolation around peak
    frac_delay = 0.0
    if 0 < peak_idx < len(corr) - 1:
        c_prev = float(corr[peak_idx - 1])
        c_curr = float(corr[peak_idx])
        c_next = float(corr[peak_idx + 1])
        denom = 2.0 * (2.0 * c_curr - c_prev - c_next)
        if abs(denom) > 1e-12:
            delta = (c_next - c_prev) / denom
            if -0.5 <= delta <= 0.5:
                frac_delay = delta

    total_delay = float(int_delay) + frac_delay

    # 1. Integer sample shift
    aligned = np.zeros_like(vocals, dtype=np.float32)
    if int_delay > 0:
        if int_delay < n_samples:
            aligned[: n_samples - int_delay] = vocals[int_delay:]
    elif int_delay < 0:
        shift = -int_delay
        if shift < n_samples:
            aligned[shift:] = vocals[: n_samples - shift]
    else:
        aligned[:] = vocals

    # 2. Sub-sample fractional delay compensation via linear-phase FFT ramp when noticeable
    if abs(frac_delay) >= 0.015 and n_samples >= 64:
        n_fft_align = int(2 ** math.ceil(math.log2(n_samples + 64)))
        freqs = np.fft.rfftfreq(n_fft_align, d=1.0).astype(np.float64)
        # Positive frac_delay means `aligned` is still delayed by +frac_delay samples -> advance by +frac_delay
        phase_ramp = np.exp(1j * 2.0 * np.pi * freqs * frac_delay).astype(np.complex64)
        if aligned.ndim == 2:
            spec = np.fft.rfft(aligned, n=n_fft_align, axis=0)
            aligned = np.fft.irfft(spec * phase_ramp[:, None], n=n_fft_align, axis=0)[:n_samples].astype(np.float32)
        else:
            spec = np.fft.rfft(aligned, n=n_fft_align)
            aligned = np.fft.irfft(spec * phase_ramp, n=n_fft_align)[:n_samples].astype(np.float32)

    return aligned, total_delay


# ==============================================================================
# Core VocalSeparator Class
# ==============================================================================

class VocalSeparator:
    """
    Offline ONNX-based Vocal Separator supporting:
    - `mode="speech"`: DeepFilterNet3 (48 kHz) speech isolation + cross-correlation phase alignment
    - `mode="music"` : Kim_Vocal_2.onnx (UVR-MDX-NET) stereo vocal extraction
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

    def _resolve_model_file(self, mode: str) -> str:
        candidates = SPEECH_MODEL_CANDIDATES if mode == "speech" else MUSIC_MODEL_CANDIDATES
        for name in candidates:
            direct = os.path.join(self.models_dir, name)
            if os.path.isfile(direct):
                return os.path.abspath(direct)
            res = resolve_resource_path(os.path.join("models", name))
            if os.path.isfile(res):
                return os.path.abspath(res)
        raise FileNotFoundError(
            f"Missing ONNX model for mode='{mode}'. Checked {candidates} inside {self.models_dir}"
        )

    def get_session(self, mode: str, force_cpu: bool = False) -> ort.InferenceSession:
        """Load or retrieve cached `onnxruntime.InferenceSession` with DirectML -> CPU fallback."""
        mode_key = f"{mode}:cpu" if force_cpu else mode
        with self._lock:
            if mode_key in self._sessions:
                return self._sessions[mode_key]

            model_path = self._resolve_model_file(mode)
            available = set(ort.get_available_providers())
            if force_cpu:
                prov_list = ["CPUExecutionProvider"]
            else:
                prov_list = [p for p in self.requested_providers if p in available]
                if "CPUExecutionProvider" not in prov_list:
                    prov_list.append("CPUExecutionProvider")

            sess = self._create_ort_session_with_fallback(model_path, prov_list)
            self._sessions[mode_key] = sess
            self._active_providers[mode_key] = sess.get_providers()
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
            # Required by DirectML EP for dynamic frame axes & sequential memory reuse stability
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
        mode: str,
        feed: dict[str, np.ndarray],
        output_names: Optional[list[str]] = None,
    ) -> list[np.ndarray]:
        """Execute ONNX forward pass with automatic runtime fallback to CPU if DirectML fails."""
        sess = self.get_session(mode, force_cpu=False)
        try:
            return sess.run(output_names, feed)
        except Exception:
            if "DmlExecutionProvider" in sess.get_providers():
                cpu_sess = self.get_session(mode, force_cpu=True)
                with self._lock:
                    self._sessions[mode] = cpu_sess
                    self._active_providers[mode] = cpu_sess.get_providers()
                return cpu_sess.run(output_names, feed)
            raise

    @staticmethod
    def compute_cache_key(input_path: str, mode: str) -> str:
        """Build `<sha256_prefix_of_file_size_mtime>_<mode>` stem cache directory name."""
        abs_norm = os.path.normcase(os.path.abspath(input_path))
        st = os.stat(abs_norm)
        payload = f"{abs_norm}|{st.st_size}|{st.st_mtime_ns}".encode("utf-8")
        digest_prefix = hashlib.sha256(payload).hexdigest()[:16]
        return f"{digest_prefix}_{mode}"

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
    # SPEECH Mode: DeepFilterNet3 (48 kHz)
    # --------------------------------------------------------------------------

    def _dfn3_infer_mono_segment(self, mono_seg: np.ndarray) -> np.ndarray:
        """Run exact `libDF`-compatible 48 kHz DeepFilterNet3 batch inference on a 1D mono segment."""
        n = int(mono_seg.shape[0])
        if n == 0:
            return np.zeros(0, dtype=np.float32)

        fft_size = 960
        hop = 480
        num_frames = (n + fft_size) // hop

        padded = np.zeros((fft_size - hop) + n + fft_size, dtype=np.float32)
        padded[fft_size - hop : fft_size - hop + n] = mono_seg

        frames = np.lib.stride_tricks.sliding_window_view(padded, fft_size)[::hop][:num_frames]
        spec = (
            np.fft.rfft(frames * _DFN3_VORBIS_WIN, n=fft_size, axis=-1) * (1.0 / float(fft_size))
        ).astype(np.complex64)

        alpha = 0.99
        b_coef = np.array([1.0 - alpha], dtype=np.float64)
        a_coef = np.array([1.0, -alpha], dtype=np.float64)

        power = (spec.real * spec.real + spec.imag * spec.imag) @ _DFN3_ERB_FB
        x_db = (10.0 * np.log10(power + 1e-10)).astype(np.float64)
        mean_init = np.linspace(-60.0, -90.0, 32, dtype=np.float64)
        mean_state, _ = scipy.signal.lfilter(
            b_coef,
            a_coef,
            x_db,
            axis=0,
            zi=(mean_init * alpha)[None, :],
        )
        feat_erb = (((x_db - mean_state) / 40.0).astype(np.float32))[None, None, :, :]

        spec_df = spec[:, :96]
        mag = np.abs(spec_df).astype(np.float64)
        unit_init = np.linspace(0.001, 0.0001, 96, dtype=np.float64)
        unit_state, _ = scipy.signal.lfilter(
            b_coef,
            a_coef,
            mag,
            axis=0,
            zi=(unit_init * alpha)[None, :],
        )
        denom = np.sqrt(np.maximum(unit_state, 1e-12)).astype(np.float32)
        feat_spec = np.stack([spec_df.real / denom, spec_df.imag / denom], axis=0)[None, :, :, :]

        erb_mask, df_coefs = self._run_ort(
            mode="speech",
            feed={"feat_erb": feat_erb, "feat_spec": feat_spec},
            output_names=["erb_mask", "df_coefs"],
        )

        gains = erb_mask[0, 0] @ _DFN3_INV_ERB_FB
        enh_spec = spec * gains

        w_complex = df_coefs[0, ..., 0] + 1j * df_coefs[0, ..., 1]  # [5, T, 96]
        padded_low = np.pad(spec_df, ((2, 2), (0, 0)), mode="constant")
        df_accum = np.zeros_like(spec_df, dtype=np.complex64)
        for tap in range(5):
            df_accum += padded_low[tap : tap + num_frames] * w_complex[tap]
        enh_spec[:, :96] = df_accum

        time_frames = (
            np.fft.irfft(enh_spec, n=fft_size, axis=-1, norm="forward").astype(np.float32)
            * _DFN3_VORBIS_WIN
        )
        raw_len = num_frames * hop + (fft_size - hop)
        out = np.zeros(raw_len, dtype=np.float32)
        out[: num_frames * hop] += time_frames[:, :hop].reshape(-1)
        out[hop : (num_frames + 1) * hop] += time_frames[:, hop:].reshape(-1)

        delay = fft_size - hop
        return out[delay : delay + n].copy()

    def _dfn3_process_channel(
        self,
        channel: np.ndarray,
        progress_start: float,
        progress_span: float,
        progress_cb: Optional[Callable[[int], None]],
        cancel_event: Optional[threading.Event],
    ) -> np.ndarray:
        """
        Process a 48 kHz mono channel in bounded 30s chunks with 1.5s warmup context
        and 20ms raised-cosine crossfades so memory stays flat even on hour-long files.
        """
        total = int(channel.shape[0])
        chunk_samples = TARGET_SR * 30        # 30.0s valid stride
        warmup_samples = int(TARGET_SR * 1.5) # 1.5s EMA + GRU warmup prefix
        xfade_samples = int(TARGET_SR * 0.02) # 20ms smooth stitch crossfade

        if total <= chunk_samples + warmup_samples:
            self._check_cancel(cancel_event)
            out = self._dfn3_infer_mono_segment(channel)
            self._emit_progress(progress_cb, progress_start + progress_span)
            return out

        result = np.zeros(total, dtype=np.float32)
        num_steps = math.ceil(total / float(chunk_samples))
        fade_in = (0.5 - 0.5 * np.cos(np.pi * np.linspace(0.0, 1.0, xfade_samples, dtype=np.float32)))
        fade_out = 1.0 - fade_in

        pos = 0
        step_idx = 0
        while pos < total:
            self._check_cancel(cancel_event)
            seg_end = min(total, pos + chunk_samples)
            ctx_start = max(0, pos - warmup_samples - (xfade_samples if pos > 0 else 0))
            seg_in = channel[ctx_start:seg_end]
            seg_out = self._dfn3_infer_mono_segment(seg_in)

            if pos == 0:
                result[0:seg_end] = seg_out[0:seg_end]
            else:
                xf_start = pos - xfade_samples
                local_xf_start = xf_start - ctx_start
                local_body_start = pos - ctx_start
                result[xf_start:pos] = (
                    result[xf_start:pos] * fade_out
                    + seg_out[local_xf_start:local_body_start] * fade_in
                )
                result[pos:seg_end] = seg_out[local_body_start:]

            pos = seg_end
            step_idx += 1
            self._emit_progress(
                progress_cb,
                progress_start + progress_span * min(1.0, step_idx / float(num_steps)),
            )

        return result

    def _separate_speech(
        self,
        original: np.ndarray,
        progress_cb: Optional[Callable[[int], None]],
        cancel_event: Optional[threading.Event],
    ) -> tuple[np.ndarray, np.ndarray]:
        """Run DeepFilterNet3 on stereo 48 kHz waveform + cross-correlation phase alignment."""
        is_dual_mono = float(np.max(np.abs(original[:, 0] - original[:, 1]))) < 1e-5
        if is_dual_mono:
            voc_mono = self._dfn3_process_channel(
                original[:, 0],
                progress_start=15.0,
                progress_span=70.0,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
            )
            raw_vocals = np.stack([voc_mono, voc_mono], axis=1)
        else:
            voc_l = self._dfn3_process_channel(
                original[:, 0],
                progress_start=15.0,
                progress_span=35.0,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
            )
            voc_r = self._dfn3_process_channel(
                original[:, 1],
                progress_start=50.0,
                progress_span=35.0,
                progress_cb=progress_cb,
                cancel_event=cancel_event,
            )
            raw_vocals = np.stack([voc_l, voc_r], axis=1)

        self._check_cancel(cancel_event)
        aligned_vocals, _delay_samples = align_vocals_to_reference(
            original=original,
            vocals=raw_vocals,
            sr=TARGET_SR,
        )
        bg = original - aligned_vocals
        self._emit_progress(progress_cb, 92.0)
        return aligned_vocals, bg

    # --------------------------------------------------------------------------
    # MUSIC Mode: Kim_Vocal_2.onnx (UVR-MDX-NET)
    # --------------------------------------------------------------------------

    def _separate_music(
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

        sess = self.get_session("music", force_cpu=False)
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

            pred = self._run_ort(mode="music", feed={in_name: spek})[0][0]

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
        mode: str = "speech",
        ffmpeg_path: Optional[str] = None,
        progress_cb: Optional[Callable[[int], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> tuple[str, str]:
        """
        Separate `input_path` into 48 kHz stereo PCM16 `(vocals_wav_path, bg_wav_path)`
        cached inside `user_data/stem_cache/<sha256_prefix_of_file_size_mtime>_<mode>/`.
        """
        if not input_path or not os.path.isfile(input_path):
            raise FileNotFoundError(f"Input media file not found: {input_path}")

        mode_norm = (mode or "").strip().lower()
        if mode_norm not in ("speech", "music"):
            raise ValueError(f"Unsupported separation mode '{mode}'. Expected 'speech' or 'music'.")

        self._check_cancel(cancel_event)

        os.makedirs(self.cache_dir, exist_ok=True)
        cache_key = self.compute_cache_key(input_path, mode_norm)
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

        # Serialize concurrent requests for the same (file, mode) so background pre-isolation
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
            _ = self._resolve_model_file(mode_norm)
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

                if mode_norm == "speech":
                    vocals, bg = self._separate_speech(original, progress_cb, cancel_event)
                else:
                    vocals, bg = self._separate_music(original, progress_cb, cancel_event)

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
                # Ensure partial entry dir is removed if not already populated
                if os.path.isdir(entry_dir) and not (
                    os.path.isfile(vocals_path) and os.path.isfile(bg_path)
                ):
                    _safe_remove(entry_dir)
                raise
            finally:
                _safe_remove(work_dir)
        finally:
            key_lock.release()

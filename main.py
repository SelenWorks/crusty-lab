# -*- coding: utf-8 -*-
"""
CRUSTY LAB // 包浆音效厂 v2.0
Windows Desktop Application Entrypoint (Python + PyWebView + WinForms Native Bridge)
"""

from __future__ import annotations

import atexit
import base64
import ctypes
from ctypes import wintypes
import json
import mimetypes
import os
import sys
import threading
import time
import webbrowser
from typing import Any, Optional

# Enable Per-Monitor HiDPI awareness on Windows BEFORE loading GUI frameworks
if os.name == "nt":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import bottle
import webview
from webview.dom import DOMEventHandler, _dnd_state

from crusty_engine import (
    AUDIO_CATEGORIES,
    AUDIO_EXTENSIONS,
    AUDIO_PRESETS,
    DEFAULT_AUDIO_LAB,
    DEFAULT_QUICK_RUIN,
    DEFAULT_SHREDDER,
    DEFAULT_VIDEO_PARAMS,
    PROC_MANAGER,
    VIDEO_EXTENSIONS,
    VIDEO_PRESETS,
    PreviewController,
    RenderController,
    _safe_remove_path,
    cleanup_own_temp_dir,
    ensure_reference_frame,
    find_binaries,
    generate_builtin_demo_clip,
    get_pid_temp_dir,
    get_vocal_separator,
    init_temp_janitor,
    normalize_bg_mix,
    normalize_fuse_sec,
    normalize_vocal_mode,
    probe_media,
    purge_all_preview_temp_files,
    render_audio_preview_3s,
    render_video_preview_frame,
)
from vocal_separator import SeparationCancelledError
from user_store import (
    SUPPORTED_LANGS,
    UserStore,
    decode_share_code,
    encode_share_code,
    get_resource_path,
)

NORMAL_WIDTH = 460
EXPERT_WIDTH = 820
WINDOW_HEIGHT = 700
EXPERT_HEIGHT = 720
GITHUB_REPO_URL = "https://github.com/crusty-lab/crusty-lab"


# ==============================================================================
# Win32 & WinForms Native Helpers (Explorer Select, Clipboard FileDrop, OLE DragOut, Window Drag/Shake)
# ==============================================================================

def reveal_in_explorer(target_path: str) -> bool:
    """Open Windows Explorer and highlight target_path safely (handles Unicode, spaces, commas)."""
    norm_path = os.path.abspath(target_path)
    folder = norm_path if os.path.isdir(norm_path) else os.path.dirname(norm_path)

    if os.name == "nt" and os.path.isfile(norm_path):
        try:
            ole32 = ctypes.windll.ole32
            shell32 = ctypes.windll.shell32
            ole32.CoInitialize.argtypes = [ctypes.c_void_p]
            ole32.CoInitialize.restype = ctypes.c_long
            shell32.ILCreateFromPathW.argtypes = [ctypes.c_wchar_p]
            shell32.ILCreateFromPathW.restype = ctypes.c_void_p
            shell32.SHOpenFolderAndSelectItems.argtypes = [
                ctypes.c_void_p,
                ctypes.c_uint,
                ctypes.c_void_p,
                ctypes.c_ulong,
            ]
            shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
            shell32.ILFree.argtypes = [ctypes.c_void_p]
            shell32.ILFree.restype = None

            ole32.CoInitialize(None)
            pidl = shell32.ILCreateFromPathW(norm_path)
            if pidl:
                try:
                    if shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0) == 0:
                        return True
                finally:
                    shell32.ILFree(pidl)
        except Exception:
            pass

    if os.path.isdir(folder):
        os.startfile(folder)
        return True
    return False


def _invoke_on_form(window: Optional[webview.Window], fn: Any, async_call: bool = False) -> Any:
    """Execute `fn(form)` safely on the WinForms STA UI thread."""
    if not window or not getattr(window, "native", None):
        return None
    form = window.native
    try:
        import clr
        from System import Action

        result_box: dict[str, Any] = {"val": None}

        def _runner() -> None:
            result_box["val"] = fn(form)

        if form.InvokeRequired:
            if async_call:
                form.BeginInvoke(Action(_runner))
                return True
            form.Invoke(Action(_runner))
        else:
            _runner()
        return result_box["val"]
    except Exception:
        return None


def validate_saved_position(x: Optional[int], y: Optional[int], width: int, height: int) -> Optional[tuple[int, int]]:
    """Verify saved (x, y) is visible on at least one connected display; return None to center if off-screen."""
    if x is None or y is None:
        return None
    try:
        import clr
        clr.AddReference("System.Windows.Forms")
        import System.Windows.Forms as WinForms

        ix, iy = int(x), int(y)
        for scr in WinForms.Screen.AllScreens:
            wa = scr.WorkingArea
            # Require at least a 120x60 header region inside a monitor's working area
            overlap_x = min(ix + width, wa.Right) - max(ix, wa.Left)
            overlap_y = min(iy + 80, wa.Bottom) - max(iy, wa.Top)
            if overlap_x >= 120 and overlap_y >= 40:
                return (ix, iy)
    except Exception:
        pass
    return None


def apply_win11_frameless_polish(window: webview.Window) -> None:
    """Enable Windows 11 DWM rounded corners & taskbar minimize/restore on frameless window."""
    if os.name != "nt" or not getattr(window, "native", None):
        return

    def _polish(form: Any) -> None:
        hwnd = form.Handle.ToInt32()
        # DWMWA_WINDOW_CORNER_PREFERENCE (33) = DWMWCP_ROUND (2)
        try:
            val = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                wintypes.HWND(hwnd),
                wintypes.DWORD(33),
                ctypes.byref(val),
                ctypes.sizeof(val),
            )
        except Exception:
            pass
        # Normalize exact initial physical size after WinForms FormBorderStyle.None transition
        try:
            GWL_STYLE = -16
            WS_MINIMIZEBOX = 0x00020000
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_STYLE)
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_STYLE, style | WS_MINIMIZEBOX)
            scale = getattr(form, "_scale", 1.0) or 1.0
            ctypes.windll.user32.SetWindowPos(
                hwnd,
                0,
                0,
                0,
                int(NORMAL_WIDTH * scale),
                int(WINDOW_HEIGHT * scale),
                0x0002 | 0x0004 | 0x0010,  # SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE
            )
        except Exception:
            pass

    _invoke_on_form(window, _polish)


# ==============================================================================
# Bottle Local UI & Dynamic Asset Server
# ==============================================================================

def create_ui_app(store: UserStore) -> bottle.Bottle:
    app = bottle.Bottle()
    ui_dir = get_resource_path("ui")
    locales_dir = get_resource_path("locales")

    @app.route("/")
    def index() -> Any:
        resp = bottle.static_file("index.html", root=ui_dir)
        resp.set_header("Cache-Control", "no-store")
        return resp

    @app.route("/locales/<lang_file>")
    def serve_locale(lang_file: str) -> Any:
        resp = bottle.static_file(lang_file, root=locales_dir)
        resp.set_header("Cache-Control", "no-store")
        return resp

    @app.route("/user_avatar")
    def serve_user_avatar() -> Any:
        if store.has_custom_avatar():
            resp = bottle.static_file("avatar.png", root=store.data_dir)
            resp.set_header("Cache-Control", "no-store")
            return resp
        bottle.abort(404, "No custom avatar")

    @app.route("/temp/<filename:path>")
    def serve_temp_file(filename: str) -> Any:
        pid_dir = get_pid_temp_dir()
        resp = bottle.static_file(filename, root=pid_dir)
        resp.set_header("Cache-Control", "no-store")
        return resp

    @app.route("/<filepath:path>")
    def static_assets(filepath: str) -> Any:
        resp = bottle.static_file(filepath, root=ui_dir)
        resp.set_header("Cache-Control", "no-store")
        return resp

    return app


# ==============================================================================
# PyWebView JS Bridge API
# ==============================================================================

class CrustyV2Api:
    def __init__(self, store: UserStore) -> None:
        self.store = store
        self._window: Optional[webview.Window] = None
        self._last_dir: str = self._default_initial_dir()
        self._renderer = RenderController()
        self._previewer = PreviewController()
        self._render_lock = threading.Lock()
        self._gen_lock = threading.Lock()
        self.preview_gen: int = 0
        self._is_expert_expanded = False
        self._current_media: Optional[dict[str, Any]] = None
        self._probe_seq = 0

        # v2.3 Background Vocal Isolation Manager + Startup Cache Housekeeping
        self._vocal_separator = get_vocal_separator()
        try:
            self._vocal_separator.cleanup_cache(max_mb=500, max_age_hours=24)
        except Exception:
            pass
        self._vocal_lock = threading.Lock()
        self._vocal_cancel_event: Optional[threading.Event] = None
        self._vocal_job_id: int = 0
        self._vocal_state: dict[str, Any] = {
            "status": "idle",
            "mode": "full",
            "progress": 0,
            "error": "",
            "input_path": "",
        }

    def bump_preview_gen(self, kill_previews: bool = True) -> int:
        """Increment monotonic generation token `preview_gen` to invalidate stale async preview callbacks."""
        with self._gen_lock:
            self.preview_gen += 1
            gen = self.preview_gen
        if kill_previews:
            self._previewer.cancel_and_cleanup()
        return gen

    def is_gen_current(self, gen: int) -> bool:
        with self._gen_lock:
            return gen == self.preview_gen

    @staticmethod
    def _default_initial_dir() -> str:
        for d in (
            os.path.join(os.path.expanduser("~"), "Videos"),
            os.path.join(os.path.expanduser("~"), "Desktop"),
            os.path.expanduser("~"),
        ):
            if os.path.isdir(d):
                return d
        return os.getcwd()

    def attach_window(self, window: webview.Window) -> None:
        self._window = window

    def _load_locale_dict(self, lang: str) -> dict[str, Any]:
        code = lang if lang in SUPPORTED_LANGS else "en"
        loc_path = get_resource_path(os.path.join("locales", f"{code}.json"))
        with open(loc_path, "r", encoding="utf-8") as fp:
            return json.load(fp)

    def get_bootstrap_data(self) -> dict[str, Any]:
        settings = self.store.load_settings()
        stats = self.store.load_stats()
        recipes = self.store.load_recipes()
        bins = find_binaries()
        locale = self._load_locale_dict(settings["language"])

        all_locales_meta = []
        for code in SUPPORTED_LANGS:
            d = self._load_locale_dict(code)
            all_locales_meta.append(d["meta"])

        return {
            "settings": settings,
            "stats": stats,
            "recipes": recipes,
            "has_avatar": self.store.has_custom_avatar(),
            "avatar_url": f"/user_avatar?t={int(time.time() * 1000)}" if self.store.has_custom_avatar() else "",
            "locale": locale,
            "languages": all_locales_meta,
            "categories": AUDIO_CATEGORIES,
            "presets": [
                {
                    "id": p["id"],
                    "category": p["category"],
                    "suffix": p["suffix"],
                    "danger": p["danger"],
                    "has_sync_vf": bool(p["sync_vf"]),
                }
                for p in AUDIO_PRESETS
            ],
            "video_presets": VIDEO_PRESETS,
            "defaults": {
                "audio_lab": DEFAULT_AUDIO_LAB,
                "video_params": DEFAULT_VIDEO_PARAMS,
                "quick_ruin": DEFAULT_QUICK_RUIN,
                "shredder": DEFAULT_SHREDDER,
            },
            "ffmpeg": {
                "ready": bins["ready"],
                "source": bins["source"],
                "path": bins["ffmpeg"] or "",
            },
        }

    # ---- Window Controls & Dynamic Dual-Column Sizing ----
    def start_window_drag(self) -> bool:
        if os.name != "nt" or not self._window or not getattr(self._window, "native", None):
            return False

        def _drag(form: Any) -> bool:
            hwnd = form.Handle.ToInt32()
            ctypes.windll.user32.ReleaseCapture()
            ctypes.windll.user32.SendMessageW(hwnd, 0x00A1, 2, 0)  # WM_NCLBUTTONDOWN, HTCAPTION
            return True

        _invoke_on_form(self._window, _drag, async_call=True)
        return True

    def minimize_window(self) -> bool:
        if self._window:
            self._window.minimize()
            return True
        return False

    def shutdown_all_workers(self) -> None:
        self.cancel_vocal_separation()
        self.bump_preview_gen(kill_previews=True)
        self._renderer.abort()
        PROC_MANAGER.kill_all_procs()
        purge_all_preview_temp_files()

    def close_window(self) -> bool:
        self.save_window_position()
        self.shutdown_all_workers()
        if self._window:
            self._window.destroy()
            return True
        return False

    def save_window_position(self) -> None:
        if not self._window:
            return
        try:
            x, y = int(self._window.x), int(self._window.y)
            # Ignore minimized off-screen coordinates (-32000, -32000)
            if x > -15000 and y > -15000:
                self.store.save_settings({"window_x": x, "window_y": y})
        except Exception:
            pass

    def set_window_expanded(self, expanded: bool) -> dict[str, Any]:
        """
        Switch between Normal (460x700) and Pro (820x720) while strictly locking
        the top-left (X, Y) window anchor via SWP_NOMOVE so coordinates never jump!
        """
        target_w = EXPERT_WIDTH if expanded else NORMAL_WIDTH
        target_h = EXPERT_HEIGHT if expanded else WINDOW_HEIGHT
        self._is_expert_expanded = bool(expanded)
        if not self._window:
            return {"ok": False}

        def _resize(form: Any) -> tuple[int, int]:
            scale = getattr(form, "_scale", 1.0) or 1.0
            new_phys_w = int(target_w * scale)
            new_phys_h = int(target_h * scale)
            hwnd = form.Handle.ToInt32()

            SWP_NOMOVE = 0x0002
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            ctypes.windll.user32.SetWindowPos(
                hwnd,
                0,
                0,
                0,
                new_phys_w,
                new_phys_h,
                SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE,
            )
            return (int(form.Location.X), int(form.Location.Y))

        loc = _invoke_on_form(self._window, _resize) or (0, 0)
        return {"ok": True, "width": target_w, "height": target_h, "anchor_x": loc[0], "anchor_y": loc[1]}

    def trigger_window_recoil(self) -> bool:
        """120ms physical micro-recoil shake on detonation."""
        if not self._window or not getattr(self._window, "native", None):
            return False

        def _shake_worker() -> None:
            form = self._window.native
            if not form:
                return
            hwnd = form.Handle.ToInt32()
            rect = wintypes.RECT()
            if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return
            ox, oy = rect.left, rect.top
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            flags = SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE
            offsets = [(-4, 2), (4, -3), (-3, -2), (3, 2), (-2, 1), (0, 0)]
            for dx, dy in offsets:
                ctypes.windll.user32.SetWindowPos(hwnd, 0, ox + dx, oy + dy, 0, 0, flags)
                time.sleep(0.02)

        threading.Thread(target=_shake_worker, daemon=True).start()
        return True

    # ---- Settings & Localization ----
    def set_language(self, lang_code: str) -> dict[str, Any]:
        cfg = self.store.save_settings({"language": lang_code})
        locale = self._load_locale_dict(cfg["language"])
        return {"ok": True, "settings": cfg, "locale": locale}

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        cfg = self.store.save_settings(updates)
        if "always_on_top" in updates and self._window and getattr(self._window, "native", None):
            flag = bool(cfg["always_on_top"])
            _invoke_on_form(self._window, lambda f: setattr(f, "TopMost", flag))
        return {"ok": True, "settings": cfg}

    def pick_output_folder(self) -> Optional[str]:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.FileDialog.FOLDER,
            directory=self._last_dir,
            allow_multiple=False,
        )
        if not res:
            return None
        folder = os.path.abspath(res[0] if isinstance(res, (list, tuple)) else str(res))
        self.store.save_settings({"out_dir_mode": "custom", "custom_out_dir": folder})
        return folder

    def reset_all_settings(self) -> dict[str, Any]:
        cfg = self.store.reset_all_settings()
        if self._window and getattr(self._window, "native", None):
            _invoke_on_form(self._window, lambda f: setattr(f, "TopMost", False))
        locale = self._load_locale_dict(cfg["language"])
        return {"ok": True, "settings": cfg, "locale": locale, "has_avatar": False}

    def open_external_url(self, url: str) -> bool:
        webbrowser.open(url or GITHUB_REPO_URL)
        return True

    # ---- Custom Operator Avatar ----
    def pick_avatar_image(self) -> Optional[dict[str, Any]]:
        if not self._window:
            return None
        res = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=self._last_dir,
            allow_multiple=False,
            file_types=("Image Files (*.png;*.jpg;*.jpeg;*.webp;*.bmp)", "All Files (*.*)"),
        )
        if not res:
            return None
        img_path = os.path.abspath(res[0] if isinstance(res, (list, tuple)) else str(res))
        if not os.path.isfile(img_path):
            return None
        mime, _ = mimetypes.guess_type(img_path)
        mime = mime or "image/png"
        with open(img_path, "rb") as fp:
            b64 = base64.b64encode(fp.read()).decode("ascii")
        return {"ok": True, "data_url": f"data:{mime};base64,{b64}"}

    def save_cropped_avatar(self, data_url: str, scanline: str) -> dict[str, Any]:
        ok = self.store.save_avatar_data_url(data_url)
        cfg = self.store.save_settings({"scanline": scanline})
        return {
            "ok": ok,
            "settings": cfg,
            "has_avatar": self.store.has_custom_avatar(),
            "avatar_url": f"/user_avatar?t={int(time.time() * 1000)}" if ok else "",
        }

    def clear_custom_avatar(self) -> dict[str, Any]:
        self.store.clear_avatar()
        return {"ok": True, "has_avatar": False, "avatar_url": ""}

    # ---- File Loading, Security Inspection, & Post-Export Closed-Loop State Machine ----
    @staticmethod
    def _decorate_media_flags(info: dict[str, Any], multi_dropped: bool, reset_combo: bool) -> dict[str, Any]:
        info["multi_dropped"] = bool(multi_dropped)
        info["reset_combo"] = bool(reset_combo)
        if info.get("ok"):
            dur = float(info.get("duration") or 0.0)
            fsize = int(info.get("file_size") or info.get("size_bytes") or 0)
            info["is_large_media"] = bool(dur > 600.0 or fsize > 500 * 1024 * 1024)
        else:
            info["is_large_media"] = False
        return info

    def _emit_media_rejected(self, reason: str, error: str = "") -> dict[str, Any]:
        payload = {"valid": False, "ok": False, "reason": reason, "error": error, "preserve_current": True}
        if self._window:
            try:
                self._window.evaluate_js(
                    f"window.__onMediaRejected && window.__onMediaRejected({json.dumps(payload, ensure_ascii=False)});"
                )
            except Exception:
                pass
        return payload

    def _begin_async_probe(self, path: str, multi_dropped: bool = False, reset_combo: bool = True) -> dict[str, Any]:
        norm = os.path.abspath(path)
        if os.path.isdir(norm):
            return self._emit_media_rejected("is_directory", "Folders are not supported")
        if not os.path.isfile(norm):
            return self._emit_media_rejected("not_found", f"File not found: {norm}")
        try:
            if os.path.getsize(norm) <= 0:
                return self._emit_media_rejected("zero_byte", "File is empty (0 bytes)")
        except OSError as exc:
            return self._emit_media_rejected("not_found", str(exc))

        ext = os.path.splitext(norm)[1].lower()
        if ext not in VIDEO_EXTENSIONS and ext not in AUDIO_EXTENSIONS:
            return self._emit_media_rejected("bad_format", f"Unsupported extension: {ext}")

        # Step 4.3: First line of valid file load increments preview_gen and kills active previews
        gen = self.bump_preview_gen(kill_previews=True)
        fname = os.path.basename(norm)
        self._probe_seq += 1
        seq = self._probe_seq

        if self._window:
            start_payload = json.dumps(
                {
                    "filename": fname,
                    "path": norm,
                    "multi_dropped": multi_dropped,
                    "reset_combo": reset_combo,
                    "preview_gen": gen,
                },
                ensure_ascii=False,
            )
            try:
                self._window.evaluate_js(f"window.__onMediaProbeStart && window.__onMediaProbeStart({start_payload});")
            except Exception:
                pass

        def _bg_probe_and_warmup() -> None:
            info = probe_media(norm)
            if seq != self._probe_seq:
                return
            self._decorate_media_flags(info, multi_dropped=multi_dropped, reset_combo=reset_combo)
            if info.get("valid"):
                self._current_media = info
                if os.path.isdir(os.path.dirname(info["path"])):
                    self._last_dir = os.path.dirname(info["path"])
            else:
                # Never clobber an already loaded valid media file when a corrupted clip is dropped
                info["preserve_current"] = True

            if self._window:
                ready_payload = json.dumps(info, ensure_ascii=False)
                try:
                    self._window.evaluate_js(f"window.__onMediaProbeReady && window.__onMediaProbeReady({ready_payload});")
                except Exception:
                    pass

            if info.get("valid") and info.get("has_video") and seq == self._probe_seq:
                try:
                    ensure_reference_frame(info)
                except Exception:
                    pass

        threading.Thread(target=_bg_probe_and_warmup, daemon=True).start()
        return {"ok": True, "probing": True, "filename": fname, "path": norm, "preview_gen": gen}

    def pick_media_file(self) -> Optional[dict[str, Any]]:
        if not self._window:
            return None
        exts = ";".join(f"*{e}" for e in sorted(VIDEO_EXTENSIONS | AUDIO_EXTENSIONS))
        res = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=self._last_dir,
            allow_multiple=False,
            file_types=(f"Media Files ({exts})", "All Files (*.*)"),
        )
        if not res:
            return None
        chosen = os.path.abspath(res[0] if isinstance(res, (list, tuple)) else str(res))
        return self._begin_async_probe(chosen, multi_dropped=False, reset_combo=True)

    def load_file_by_path(self, path: str, multi_dropped: bool = False, reset_combo: bool = True) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        info = probe_media(path)
        self._decorate_media_flags(info, multi_dropped=multi_dropped, reset_combo=reset_combo)
        info["preview_gen"] = gen
        if info.get("valid"):
            self._current_media = info
            if os.path.isdir(os.path.dirname(info["path"])):
                self._last_dir = os.path.dirname(info["path"])
            if info.get("has_video"):
                threading.Thread(target=lambda: ensure_reference_frame(info), daemon=True).start()
        else:
            info["preserve_current"] = True
        return info

    def load_builtin_demo(self) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        if self._window:
            p = json.dumps({"filename": "demo_sample.mp4", "path": "", "multi_dropped": False, "reset_combo": True, "preview_gen": gen})
            try:
                self._window.evaluate_js(f"window.__onMediaProbeStart && window.__onMediaProbeStart({p});")
            except Exception:
                pass
        info = generate_builtin_demo_clip()
        self._decorate_media_flags(info, multi_dropped=False, reset_combo=True)
        info["preview_gen"] = gen
        if info.get("valid"):
            self._current_media = info
            info["is_builtin_demo"] = True
            threading.Thread(target=lambda: ensure_reference_frame(info), daemon=True).start()
        return info

    def reset_for_new_file(self) -> dict[str, Any]:
        """Step 5.1: Complete post-export reset (`Done / New File`): bumps preview_gen, kills previews, wipes temp & current_file."""
        self.cancel_vocal_separation()
        gen = self.bump_preview_gen(kill_previews=True)
        self._probe_seq += 1
        purge_all_preview_temp_files()
        self._current_media = None
        return {"ok": True, "preview_gen": gen}

    def stack_buff_load(self, output_path: str) -> dict[str, Any]:
        """
        Step 5.2: `Stack More Buffs` unified loader:
        - Verifies `os.path.exists(output_path)` first; if deleted/moved externally, resets cleanly and returns `missing=True`.
        - Otherwise bumps `preview_gen`, cleans preview temps, and loads the output file through standard `probe_media`.
        """
        norm = os.path.abspath(output_path) if output_path else ""
        if not norm or not os.path.isfile(norm) or os.path.getsize(norm) <= 0:
            gen = self.bump_preview_gen(kill_previews=True)
            self._probe_seq += 1
            purge_all_preview_temp_files()
            self._current_media = None
            return {"ok": False, "missing": True, "reason": "output_missing", "preview_gen": gen}

        purge_all_preview_temp_files()
        return self.load_file_by_path(norm, multi_dropped=False, reset_combo=False)

    def read_clipboard_text(self) -> dict[str, Any]:
        """Lightweight text-only clipboard reader for focus-throttled CRUSTY3/CRUSTY2 patch sniffer."""
        def _get_txt(_form: Any) -> str:
            import clr
            clr.AddReference("System.Windows.Forms")
            import System.Windows.Forms as WinForms

            if WinForms.Clipboard.ContainsText():
                return str(WinForms.Clipboard.GetText() or "").strip()
            return ""

        txt = _invoke_on_form(self._window, _get_txt) or ""
        return {"ok": True, "text": txt}

    def save_specimen_card(
        self,
        data_url: str,
        suggested_name: str = "CRUSTY_SPECIMEN.png",
        direct_path: Optional[str] = None,
    ) -> dict[str, Any]:
        """Save 1080x1440 HD Specimen Card PNG exported from frontend Canvas."""
        if not data_url or "," not in data_url:
            return {"ok": False, "error": "Invalid image data URL"}
        try:
            raw_png = base64.b64decode(data_url.split(",", 1)[1])
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if len(raw_png) < 64:
            return {"ok": False, "error": "Empty PNG payload"}

        clean_suggest = (suggested_name or "CRUSTY_SPECIMEN.png").strip()
        if not clean_suggest.lower().endswith(".png"):
            clean_suggest += ".png"

        if direct_path:
            target = os.path.abspath(direct_path)
        else:
            if not self._window:
                return {"ok": False, "error": "No active window"}
            res = self._window.create_file_dialog(
                webview.FileDialog.SAVE,
                directory=self._last_dir,
                save_filename=clean_suggest,
                file_types=("PNG Image (*.png)", "All Files (*.*)"),
            )
            if not res:
                return {"ok": False, "cancelled": True}
            target = os.path.abspath(res[0] if isinstance(res, (list, tuple)) else str(res))

        os.makedirs(os.path.dirname(target), exist_ok=True)
        tmp_p = f"{target}.tmp"
        with open(tmp_p, "wb") as fp:
            fp.write(raw_png)
        os.replace(tmp_p, target)
        return {"ok": True, "path": target, "bytes": len(raw_png)}

    def paste_from_clipboard(self) -> dict[str, Any]:
        """Handle global Ctrl+V: checks Windows FileDropList first, then CRUSTY3 / CRUSTY2 share code text."""
        def _read_clip(_form: Any) -> dict[str, Any]:
            import clr
            clr.AddReference("System.Windows.Forms")
            import System.Windows.Forms as WinForms

            if WinForms.Clipboard.ContainsFileDropList():
                fcol = WinForms.Clipboard.GetFileDropList()
                paths = [str(p) for p in fcol]
                return {"type": "files", "paths": paths}
            if WinForms.Clipboard.ContainsText():
                txt = str(WinForms.Clipboard.GetText() or "").strip()
                return {"type": "text", "text": txt}
            return {"type": "empty"}

        clip = _invoke_on_form(self._window, _read_clip) or {"type": "empty"}
        if clip.get("type") == "files":
            paths = clip.get("paths") or []
            return self._dispatch_dropped_or_pasted_paths(paths)
        if clip.get("type") == "text":
            txt = clip.get("text", "")
            up = txt.upper()
            if "CRUSTY//" in up or "CL-A-" in up or "CL-V-" in up or "CL-X-" in up:
                return {"mode": "crusty3", "ok": True, "text": txt}
            if "CRUSTY2-A:" in txt or "CRUSTY2-V:" in txt:
                idx_a = txt.find("CRUSTY2-A:")
                idx_v = txt.find("CRUSTY2-V:")
                start = idx_a if idx_a >= 0 else idx_v
                token_str = txt[start:].split()[0].strip("[]()\"'")
                return self.import_share_code(token_str)
            unq = txt.strip('"').strip("'")
            if os.path.exists(unq):
                return self._dispatch_dropped_or_pasted_paths([unq])
        return {"mode": "none"}

    def _dispatch_dropped_or_pasted_paths(self, paths: list[str]) -> dict[str, Any]:
        if not paths:
            return {"mode": "none"}

        multi = len(paths) > 1
        first_rejection_reason = "bad_format"
        candidates: list[str] = []

        for raw_p in paths:
            if not raw_p:
                continue
            p = os.path.abspath(raw_p)
            if os.path.isdir(p):
                if first_rejection_reason == "bad_format":
                    first_rejection_reason = "is_directory"
                continue
            if not os.path.isfile(p):
                if first_rejection_reason == "bad_format":
                    first_rejection_reason = "not_found"
                continue
            ext = os.path.splitext(p)[1].lower()
            if ext not in VIDEO_EXTENSIONS and ext not in AUDIO_EXTENSIONS:
                continue
            try:
                if os.path.getsize(p) <= 0:
                    first_rejection_reason = "zero_byte"
                    continue
            except OSError:
                continue
            candidates.append(p)

        if not candidates:
            rej = self._emit_media_rejected(first_rejection_reason)
            return {"mode": "rejected", "media": rej}

        if len(candidates) == 1:
            started = self._begin_async_probe(candidates[0], multi_dropped=multi, reset_combo=True)
            return {"mode": "probing", "started": started}

        # Multiple candidates dropped: pick the first truly valid media file asynchronously
        gen = self.bump_preview_gen(kill_previews=True)
        self._probe_seq += 1
        seq = self._probe_seq
        first_name = os.path.basename(candidates[0])
        if self._window:
            sp = json.dumps({"filename": first_name, "path": candidates[0], "multi_dropped": True, "reset_combo": True, "preview_gen": gen}, ensure_ascii=False)
            try:
                self._window.evaluate_js(f"window.__onMediaProbeStart && window.__onMediaProbeStart({sp});")
            except Exception:
                pass

        def _multi_probe_worker() -> None:
            chosen_info: Optional[dict[str, Any]] = None
            last_fail: Optional[dict[str, Any]] = None
            for cand in candidates:
                if seq != self._probe_seq:
                    return
                pr = probe_media(cand)
                if pr.get("valid"):
                    chosen_info = pr
                    break
                last_fail = pr

            if seq != self._probe_seq:
                return
            final_info = chosen_info if chosen_info is not None else (last_fail or {"valid": False, "ok": False, "reason": "corrupted"})
            self._decorate_media_flags(final_info, multi_dropped=True, reset_combo=True)
            if final_info.get("valid"):
                self._current_media = final_info
                if os.path.isdir(os.path.dirname(final_info["path"])):
                    self._last_dir = os.path.dirname(final_info["path"])
            else:
                final_info["preserve_current"] = True

            if self._window:
                try:
                    self._window.evaluate_js(
                        f"window.__onMediaProbeReady && window.__onMediaProbeReady({json.dumps(final_info, ensure_ascii=False)});"
                    )
                except Exception:
                    pass

            if final_info.get("valid") and final_info.get("has_video") and seq == self._probe_seq:
                try:
                    ensure_reference_frame(final_info)
                except Exception:
                    pass

        threading.Thread(target=_multi_probe_worker, daemon=True).start()
        return {"mode": "probing", "started": {"ok": True, "probing": True, "filename": first_name, "preview_gen": gen}}

    # ---- Recipes, Share Codes, & JSON Import/Export ----
    def save_custom_recipe(self, kind: str, name: str, params: dict[str, Any]) -> dict[str, Any]:
        entry = self.store.save_recipe(kind, name, params)
        return {"ok": True, "entry": entry, "recipes": self.store.load_recipes()}

    def delete_custom_recipe(self, kind: str, recipe_id: str) -> dict[str, Any]:
        recipes = self.store.delete_recipe(kind, recipe_id)
        return {"ok": True, "recipes": recipes}

    def clear_custom_recipes(self) -> dict[str, Any]:
        recipes = self.store.clear_recipes()
        return {"ok": True, "recipes": recipes}

    def copy_recipe_share_code(self, kind: str, name: str, params: dict[str, Any]) -> dict[str, Any]:
        code = encode_share_code(kind, name, params)
        self.copy_text_to_clipboard(code)
        return {"ok": True, "code": code}

    def import_share_code(self, raw_code: Optional[str] = None) -> dict[str, Any]:
        text = (raw_code or "").strip()
        if not text:
            def _get_txt(_f: Any) -> str:
                import System.Windows.Forms as WinForms
                return str(WinForms.Clipboard.GetText() or "").strip() if WinForms.Clipboard.ContainsText() else ""
            text = _invoke_on_form(self._window, _get_txt) or ""
        try:
            decoded = decode_share_code(text)
            entry = self.store.save_recipe(decoded["kind"], decoded["name"], decoded["params"])
            return {
                "ok": True,
                "mode": "recipe",
                "entry": entry,
                "recipes": self.store.load_recipes(),
            }
        except Exception as exc:
            return {"ok": False, "mode": "recipe", "error": str(exc)}

    def export_recipes_json(self) -> dict[str, Any]:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            directory=self._last_dir,
            save_filename="crusty_lab_v2_recipes.json",
            file_types=("JSON Files (*.json)", "All Files (*.*)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        target = os.path.abspath(res[0] if isinstance(res, (list, tuple)) else str(res))
        self.store.export_recipes_file(target)
        return {"ok": True, "path": target}

    def import_recipes_json(self) -> dict[str, Any]:
        if not self._window:
            return {"ok": False}
        res = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=self._last_dir,
            allow_multiple=False,
            file_types=("JSON Files (*.json)", "All Files (*.*)"),
        )
        if not res:
            return {"ok": False, "cancelled": True}
        src = os.path.abspath(res[0] if isinstance(res, (list, tuple)) else str(res))
        out = self.store.import_recipes_file(src)
        return {"ok": True, "added": out["added"], "recipes": out["recipes"]}

    # ---- v2.4 Pro Lab Background Vocal/BG Isolation API ----
    def start_vocal_separation(self, input_path: Optional[str] = None, mode: str = "vocals") -> dict[str, Any]:
        """Start daemon worker isolating vocals/bg stems for `vocals` or `bg`, sharing unified `kim_vocal_2` stem cache."""
        mode_norm = normalize_vocal_mode(mode)
        if mode_norm not in ("vocals", "bg"):
            return self.cancel_vocal_separation()

        raw_target = input_path or (self._current_media.get("path") if self._current_media else "")
        target_path = os.path.abspath(raw_target) if raw_target else ""
        if not target_path or not os.path.isfile(target_path):
            with self._vocal_lock:
                self._vocal_job_id += 1
                if self._vocal_cancel_event is not None:
                    self._vocal_cancel_event.set()
                    self._vocal_cancel_event = None
                self._vocal_state = {
                    "status": "idle",
                    "mode": mode_norm,
                    "progress": 0,
                    "error": "",
                    "input_path": "",
                }
                return {"ok": True, **dict(self._vocal_state)}

        if (
            self._current_media
            and os.path.normcase(os.path.abspath(self._current_media.get("path", ""))) == os.path.normcase(target_path)
            and not bool(self._current_media.get("has_audio", True))
        ):
            with self._vocal_lock:
                self._vocal_job_id += 1
                if self._vocal_cancel_event is not None:
                    self._vocal_cancel_event.set()
                    self._vocal_cancel_event = None
                self._vocal_state = {
                    "status": "error",
                    "mode": mode_norm,
                    "progress": 0,
                    "error": "No audio track in loaded media",
                    "input_path": target_path,
                }
                return {"ok": False, **dict(self._vocal_state)}

        # Unified `kim_vocal_2` stem cache check: switching VOCALS <-> BG hits 100% cache in 0ms
        with self._vocal_lock:
            same_file = (
                os.path.normcase(str(self._vocal_state.get("input_path") or "")) == os.path.normcase(target_path)
            )
            if same_file and self._vocal_state.get("status") == "running":
                self._vocal_state["mode"] = mode_norm
                return {"ok": True, **dict(self._vocal_state)}

            try:
                ck = self._vocal_separator.compute_cache_key(target_path)
                ed = os.path.join(self._vocal_separator.cache_dir, ck)
                voc_f = os.path.join(ed, "vocals.wav")
                bg_f = os.path.join(ed, "bg.wav")
                if os.path.isfile(voc_f) and os.path.isfile(bg_f) and os.path.getsize(voc_f) > 44 and os.path.getsize(bg_f) > 44:
                    self._vocal_state = {
                        "status": "ready",
                        "mode": mode_norm,
                        "progress": 100,
                        "error": "",
                        "input_path": target_path,
                    }
                    return {"ok": True, **dict(self._vocal_state)}
            except Exception:
                pass

            if self._vocal_cancel_event is not None:
                self._vocal_cancel_event.set()
            self._vocal_job_id += 1
            job_id = self._vocal_job_id
            cancel_ev = threading.Event()
            self._vocal_cancel_event = cancel_ev
            self._vocal_state = {
                "status": "running",
                "mode": mode_norm,
                "progress": 0,
                "error": "",
                "input_path": target_path,
            }
            initial_snap = dict(self._vocal_state)

        def _bg_vocal_worker() -> None:
            bins = find_binaries()
            ff_bin = bins.get("ffmpeg")

            def _on_pct(pct: int) -> None:
                with self._vocal_lock:
                    if self._vocal_job_id == job_id and not cancel_ev.is_set():
                        self._vocal_state["progress"] = max(0, min(100, int(pct)))

            try:
                self._vocal_separator.separate(
                    input_path=target_path,
                    mode=mode_norm,
                    ffmpeg_path=ff_bin,
                    progress_cb=_on_pct,
                    cancel_event=cancel_ev,
                )
                with self._vocal_lock:
                    if self._vocal_job_id == job_id and not cancel_ev.is_set():
                        self._vocal_state["status"] = "ready"
                        self._vocal_state["progress"] = 100
                        self._vocal_state["error"] = ""
            except SeparationCancelledError:
                with self._vocal_lock:
                    if self._vocal_job_id == job_id:
                        self._vocal_state["status"] = "idle"
                        self._vocal_state["progress"] = 0
                        self._vocal_state["error"] = ""
            except Exception as exc:
                with self._vocal_lock:
                    if self._vocal_job_id == job_id:
                        self._vocal_state["status"] = "error"
                        self._vocal_state["error"] = str(exc)

        threading.Thread(target=_bg_vocal_worker, daemon=True).start()
        return {"ok": True, **initial_snap}

    def get_vocal_separation_status(self) -> dict[str, Any]:
        """Lightweight status polling for Pro Lab Target Strip progress & LED."""
        with self._vocal_lock:
            return {"ok": True, **dict(self._vocal_state)}

    def cancel_vocal_separation(self) -> dict[str, Any]:
        """Cooperatively cancel any in-flight vocal separation job and reset status to 'idle'."""
        with self._vocal_lock:
            self._vocal_job_id += 1
            if self._vocal_cancel_event is not None:
                self._vocal_cancel_event.set()
                self._vocal_cancel_event = None
            self._vocal_state = {
                "status": "idle",
                "mode": "full",
                "progress": 0,
                "error": "",
                "input_path": "",
            }
            return {"ok": True, **dict(self._vocal_state)}

    # ---- Previews (Generation-Token Guarded: Audio 3s WAV, Shredder 1-Frame, & Dynamic 3s Video/A+V) ----
    def cancel_all_previews(self) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        return {"ok": True, "preview_gen": gen}

    def preview_audio_3s(self, job_cfg: dict[str, Any]) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        cfg = dict(job_cfg or {})
        v_mode = normalize_vocal_mode(cfg.get("vocal_mode", "full"))
        b_mix = normalize_bg_mix(cfg.get("bg_mix", 1.0))
        dur = float(self._current_media.get("duration") or 0.0) if self._current_media else 0.0
        f_sec = normalize_fuse_sec(cfg.get("fuse_sec", 0.0), dur)
        res = render_audio_preview_3s(
            self._current_media,
            cfg,
            abort_check=lambda: not self.is_gen_current(gen),
            vocal_mode=v_mode,
            bg_mix=b_mix,
            fuse_sec=f_sec,
        )
        if not self.is_gen_current(gen):
            if res.get("file_path"):
                _safe_remove_path(res["file_path"])
            return {"ok": False, "stale": True, "cancelled": True, "preview_gen": gen}
        res["preview_gen"] = gen
        return res

    def get_video_reference_frame(self) -> dict[str, Any]:
        return ensure_reference_frame(self._current_media)

    def preview_video_shredder(
        self,
        video_mode: str,
        quick_ruin: dict[str, Any],
        shredder: dict[str, Any],
    ) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        res = render_video_preview_frame(
            self._current_media,
            video_mode,
            quick_ruin,
            shredder,
            abort_check=lambda: not self.is_gen_current(gen),
        )
        if not self.is_gen_current(gen):
            if res.get("file_path"):
                _safe_remove_path(res["file_path"])
            return {"ok": False, "stale": True, "cancelled": True, "preview_gen": gen}
        res["preview_gen"] = gen
        return res

    def preview_dynamic_3s(self, job_cfg: dict[str, Any], include_audio: bool = False) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        cfg = dict(job_cfg or {})
        v_mode = normalize_vocal_mode(cfg.get("vocal_mode", "full"))
        b_mix = normalize_bg_mix(cfg.get("bg_mix", 1.0))
        dur = float(self._current_media.get("duration") or 0.0) if self._current_media else 0.0
        f_sec = normalize_fuse_sec(cfg.get("fuse_sec", 0.0), dur)
        res = self._previewer.render_dynamic_3s(
            self._current_media,
            cfg,
            include_audio=bool(include_audio),
            abort_check=lambda: not self.is_gen_current(gen),
            vocal_mode=v_mode,
            bg_mix=b_mix,
            fuse_sec=f_sec,
        )
        if not self.is_gen_current(gen):
            self._previewer.cancel_and_cleanup()
            return {"ok": False, "stale": True, "cancelled": True, "preview_gen": gen}
        res["preview_gen"] = gen
        return res

    def stop_dynamic_preview(self) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        return {"ok": True, "preview_gen": gen}

    # ---- Main Detonation Render, Live Progress, Abort, & Safe Combo Stacking ----
    def start_detonation(self, job_cfg: dict[str, Any]) -> dict[str, Any]:
        self.bump_preview_gen(kill_previews=True)
        input_path = job_cfg.get("input_path")
        media = probe_media(input_path) if input_path else self._current_media
        if not media or not media.get("ok"):
            return {"ok": False, "reason": "no_file", "error": "No valid media loaded"}
        self._current_media = media

        settings = self.store.load_settings()
        custom_dir = (
            settings["custom_out_dir"]
            if (settings.get("out_dir_mode") == "custom" and settings.get("custom_out_dir"))
            else None
        )

        last_push_t = 0.0
        cur_stage: dict[str, Any] = {}

        def _push_to_ui(pct: int, force: bool = False) -> None:
            nonlocal last_push_t
            now_t = time.monotonic()
            if not force and 5 < pct < 99 and (now_t - last_push_t) < 0.15:
                return
            last_push_t = now_t
            if self._window:
                stage_json = json.dumps(cur_stage, ensure_ascii=False) if cur_stage else "null"
                try:
                    self._window.evaluate_js(
                        f"window.__onRenderProgress && window.__onRenderProgress({int(pct)}, {stage_json});"
                    )
                except Exception:
                    pass

        def _on_stage(st: dict[str, Any]) -> None:
            cur_stage.clear()
            if st:
                cur_stage.update(st)
            if self._window:
                stage_json = json.dumps(cur_stage, ensure_ascii=False)
                try:
                    self._window.evaluate_js(
                        f"window.__onRenderStage && window.__onRenderStage({stage_json});"
                    )
                except Exception:
                    pass

        def _push_progress(pct: int) -> None:
            _push_to_ui(int(pct), force=(pct <= 5 or pct >= 99))

        v_mode = normalize_vocal_mode(job_cfg.get("vocal_mode", "full"))
        b_mix = normalize_bg_mix(job_cfg.get("bg_mix", 1.0))
        f_sec = normalize_fuse_sec(job_cfg.get("fuse_sec", 0.0), float(media.get("duration") or 0.0))
        with self._render_lock:
            res = self._renderer.execute(
                media_info=media,
                job_cfg=job_cfg,
                custom_out_dir=custom_dir,
                on_progress=_push_progress,
                on_stage=_on_stage,
                vocal_mode=v_mode,
                bg_mix=b_mix,
                fuse_sec=f_sec,
            )

        if res.get("ok"):
            combo_num = max(1, int(job_cfg.get("combo_count") or 1))
            stats = self.store.record_destruction(combo_num)
            res["stats"] = stats
            res["combo_count"] = combo_num

            # Safe intermediate cleanup during Buff Stacking (NEVER delete original_source_path!)
            orig_src = job_cfg.get("original_source_path")
            prev_inter = job_cfg.get("previous_intermediate_path")
            if (
                combo_num >= 2
                and settings.get("clean_combo_intermediate", True)
                and prev_inter
                and orig_src
            ):
                abs_prev = os.path.abspath(prev_inter)
                abs_orig = os.path.abspath(orig_src)
                abs_out = os.path.abspath(res["output_path"])
                if (
                    abs_prev.lower() != abs_orig.lower()
                    and abs_prev.lower() != abs_out.lower()
                    and os.path.isfile(abs_prev)
                ):
                    try:
                        os.remove(abs_prev)
                        res["cleaned_intermediate"] = abs_prev
                    except OSError:
                        pass

            if settings.get("auto_open_folder"):
                reveal_in_explorer(res["output_path"])

        return res

    def abort_detonation(self) -> dict[str, Any]:
        gen = self.bump_preview_gen(kill_previews=True)
        self._renderer.abort()
        PROC_MANAGER.kill_all_procs()
        return {"ok": True, "preview_gen": gen}

    # ---- Output Capsule Actions: Open Folder, Copy File to Clipboard, Native Drag-Out ----
    def open_output_location(self, path: str) -> dict[str, Any]:
        return {"ok": reveal_in_explorer(path)}

    def copy_text_to_clipboard(self, text: str) -> bool:
        def _set_txt(_f: Any) -> bool:
            import System.Windows.Forms as WinForms
            WinForms.Clipboard.SetText(str(text or ""))
            return True

        return bool(_invoke_on_form(self._window, _set_txt))

    def copy_output_file_to_clipboard(self, path: str) -> dict[str, Any]:
        norm = os.path.abspath(path)
        if not os.path.isfile(norm):
            return {"ok": False}

        def _set_file(_f: Any) -> bool:
            import clr
            clr.AddReference("System.Windows.Forms")
            clr.AddReference("System.Collections.Specialized")
            import System.Windows.Forms as WinForms
            from System.Collections.Specialized import StringCollection

            col = StringCollection()
            col.Add(norm)
            WinForms.Clipboard.SetFileDropList(col)
            return True

        ok = bool(_invoke_on_form(self._window, _set_file))
        return {"ok": ok}

    def start_native_file_drag(self, path: str) -> dict[str, Any]:
        """Initiate native Windows OLE CF_HDROP drag-out so user can drop directly into WeChat/QQ/Desktop."""
        norm = os.path.abspath(path)
        if not os.path.isfile(norm):
            return {"ok": False}

        def _do_drag(form: Any) -> bool:
            import clr
            clr.AddReference("System.Windows.Forms")
            import System
            import System.Windows.Forms as WinForms

            arr = System.Array[System.String]([norm])
            data_obj = WinForms.DataObject(WinForms.DataFormats.FileDrop, arr)
            form.DoDragDrop(data_obj, WinForms.DragDropEffects.Copy)
            return True

        _invoke_on_form(self._window, _do_drag, async_call=True)
        return {"ok": True}


# ==============================================================================
# Window Event Binding & Packaged Self-Check Mode
# ==============================================================================

def setup_window_handlers(
    window: webview.Window,
    api: CrustyV2Api,
    self_check_out: Optional[str] = None,
) -> None:
    window.events.shown.wait(5.0)
    apply_win11_frameless_polish(window)

    settings = api.store.load_settings()
    if settings.get("always_on_top") and getattr(window, "native", None):
        _invoke_on_form(window, lambda f: setattr(f, "TopMost", True))

    def on_dragover(_e: dict[str, Any]) -> None:
        pass

    def on_drop(e: dict[str, Any]) -> None:
        files = e.get("dataTransfer", {}).get("files", [])
        resolved_paths: list[str] = []
        if files:
            for f in files:
                fp = f.get("pywebviewFullPath")
                if (not fp or not os.path.exists(fp)) and _dnd_state["paths"]:
                    raw_name = f.get("name")
                    for bname, raw_full in list(_dnd_state["paths"]):
                        if bname == raw_name and os.path.exists(raw_full):
                            fp = raw_full
                            break
                if fp:
                    resolved_paths.append(os.path.abspath(fp))
        elif _dnd_state["paths"]:
            for _bname, raw_full in list(_dnd_state["paths"]):
                if raw_full and os.path.exists(raw_full):
                    resolved_paths.append(os.path.abspath(raw_full))

        _dnd_state["paths"].clear()
        if resolved_paths:
            api._dispatch_dropped_or_pasted_paths(resolved_paths)

    window.dom.document.events.dragover += DOMEventHandler(on_dragover, prevent_default=True)
    window.dom.document.events.drop += DOMEventHandler(on_drop, prevent_default=True)

    window.events.closing += lambda: (
        api.save_window_position(),
        api.shutdown_all_workers(),
    )
    window.events.closed += cleanup_own_temp_dir

    if self_check_out:
        _run_v2_packaged_self_check(window, api, self_check_out)


def _run_v2_packaged_self_check(
    window: webview.Window,
    api: CrustyV2Api,
    report_path: str,
) -> None:
    """Comprehensive automated live GUI check for packaged .exe verification."""
    for _ in range(50):
        ready = window.evaluate_js("Boolean(window.__crustyBooted)")
        if ready:
            break
        time.sleep(0.1)
    time.sleep(0.25)

    report: dict[str, Any] = {"ok": False}
    try:
        boot = api.get_bootstrap_data()
        pid_temp = get_pid_temp_dir()

        # 1. Load built-in 3s demo clip
        window.evaluate_js("window.__testHooks.loadDemo()")
        for _ in range(50):
            has_f = window.evaluate_js("Boolean(window.__testHooks.getState().currentFile)")
            if has_f:
                break
            time.sleep(0.1)

        x_before, y_before = int(window.x), int(window.y)

        # 2. Switch Global Mode to PRO -> verify window expands to 760 AND top-left anchor does not jump!
        window.evaluate_js("window.__testHooks.switchGlobalMode('pro')")
        time.sleep(0.25)
        w_expanded = window.evaluate_js("window.innerWidth")
        x_pro, y_pro = int(window.x), int(window.y)

        # 3. Switch Global Mode back to NORMAL -> verify window shrinks to 460 AND top-left anchor stays fixed!
        window.evaluate_js("window.__testHooks.switchGlobalMode('normal')")
        time.sleep(0.25)
        w_normal = window.evaluate_js("window.innerWidth")
        x_norm, y_norm = int(window.x), int(window.y)

        ui_snap = window.evaluate_js("window.__testHooks.getDiagnosticSnapshot()")

        report = {
            "ok": bool(
                boot["ffmpeg"]["ready"]
                and ui_snap
                and ui_snap.get("defaultLang") == "en"
                and ui_snap.get("defaultTheme") == "obsidian"
                and ui_snap.get("hasNoBuiltinAvatarPhoto") is True
                and ui_snap.get("presetsCount") == 24
                and w_expanded >= 795
                and 445 <= w_normal <= 475
                and x_before == x_pro == x_norm
                and y_before == y_pro == y_norm
                and os.path.isdir(pid_temp)
                and os.path.isdir(api.store.data_dir)
                and _dnd_state["num_listeners"] >= 1
            ),
            "frozen": bool(getattr(sys, "frozen", False)),
            "meipass": getattr(sys, "_MEIPASS", None),
            "ffmpeg": boot["ffmpeg"],
            "user_data_dir": api.store.data_dir,
            "pid_temp_dir": pid_temp,
            "w_normal": w_normal,
            "w_expanded": w_expanded,
            "anchor_fixed": (x_before == x_pro == x_norm and y_before == y_pro == y_norm),
            "dnd_listeners": _dnd_state["num_listeners"],
            "ui_snap": ui_snap,
        }
    except Exception as exc:
        report = {"ok": False, "error": str(exc)}
    finally:
        with open(report_path, "w", encoding="utf-8") as fp:
            json.dump(report, fp, ensure_ascii=False, indent=2)
        window.destroy()


def main() -> None:
    init_temp_janitor()
    atexit.register(cleanup_own_temp_dir)

    self_check_out: Optional[str] = None
    if len(sys.argv) >= 3 and sys.argv[1] == "--self-check":
        self_check_out = os.path.abspath(sys.argv[2])

    store = UserStore()
    settings = store.load_settings()
    pos = validate_saved_position(
        settings.get("window_x"),
        settings.get("window_y"),
        NORMAL_WIDTH,
        WINDOW_HEIGHT,
    )

    api = CrustyV2Api(store)
    ui_app = create_ui_app(store)
    icon_path = get_resource_path(os.path.join("assets", "icon.ico"))

    win_kwargs: dict[str, Any] = {
        "title": "CRUSTY LAB v2.4",
        "url": ui_app,
        "js_api": api,
        "width": NORMAL_WIDTH,
        "height": WINDOW_HEIGHT,
        "resizable": False,
        "frameless": True,
        "easy_drag": False,
        "shadow": True,
        "background_color": "#0B0B0D",
        "text_select": False,
    }
    if pos is not None:
        win_kwargs["x"], win_kwargs["y"] = pos

    window = webview.create_window(**win_kwargs)
    api.attach_window(window)

    webview.start(
        func=setup_window_handlers,
        args=(window, api, self_check_out),
        gui="edgechromium",
        http_server=True,
        icon=icon_path if os.path.isfile(icon_path) else None,
        debug=False,
    )


if __name__ == "__main__":
    main()

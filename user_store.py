# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.0 — Portable user_data Store, Recipe Share Codes, and Telemetry.
All user settings, custom cropped avatar, custom recipes, and career stats live in `<exe_dir>/user_data/`.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
import uuid
import zlib
from typing import Any, Optional

SUPPORTED_LANGS = ("en", "zh_CN", "ja", "ko", "es", "ru", "pt_BR")
SUPPORTED_THEMES = ("obsidian", "silver")
SUPPORTED_SCANLINES = ("off", "light", "heavy")

DEFAULT_SETTINGS: dict[str, Any] = {
    "language": "en",                # Strictly default to English on first cold boot (no OS auto-detect)
    "theme": "obsidian",             # Default: Stealth Obsidian
    "nickname": "",                  # Empty -> uses localized default_badge
    "scanline": "light",             # off | light | heavy
    "ui_sfx": True,                  # Hardware micro-switch click sound
    "reverse_sync_video": True,      # Sync video reverse by default (v2.1 seamless >30s segmented reverse)
    "out_dir_mode": "same",          # same | custom
    "custom_out_dir": "",
    "clean_combo_intermediate": True,
    "auto_open_folder": False,
    "always_on_top": False,
    "window_x": None,
    "window_y": None,
}

DEFAULT_STATS: dict[str, int] = {
    "destroyed": 0,
    "max_combo": 0,
}


def get_exe_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def get_resource_path(rel_path: str) -> str:
    exe_candidate = os.path.join(get_exe_dir(), rel_path)
    if os.path.exists(exe_candidate):
        return exe_candidate
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        mei_candidate = os.path.join(meipass, rel_path)
        if os.path.exists(mei_candidate):
            return mei_candidate
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_path)


def get_user_data_dir() -> str:
    d = os.path.join(get_exe_dir(), "user_data")
    os.makedirs(d, exist_ok=True)
    return d


def _atomic_write_json(path: str, payload: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fp:
        json.dump(payload, fp, ensure_ascii=False, indent=2)
    os.replace(tmp_path, path)


class UserStore:
    """Manages portable user_data/settings.json, recipes.json, stats.json, and avatar.png."""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.data_dir = base_dir if base_dir else get_user_data_dir()
        os.makedirs(self.data_dir, exist_ok=True)
        self.settings_path = os.path.join(self.data_dir, "settings.json")
        self.recipes_path = os.path.join(self.data_dir, "recipes.json")
        self.stats_path = os.path.join(self.data_dir, "stats.json")
        self.avatar_path = os.path.join(self.data_dir, "avatar.png")

    def load_settings(self) -> dict[str, Any]:
        cfg = dict(DEFAULT_SETTINGS)
        if os.path.isfile(self.settings_path):
            try:
                with open(self.settings_path, "r", encoding="utf-8") as fp:
                    loaded = json.load(fp)
                if isinstance(loaded, dict):
                    cfg.update(loaded)
            except Exception:
                pass

        if cfg.get("language") not in SUPPORTED_LANGS:
            cfg["language"] = "en"
        if cfg.get("theme") not in SUPPORTED_THEMES:
            cfg["theme"] = "obsidian"
        if cfg.get("scanline") not in SUPPORTED_SCANLINES:
            cfg["scanline"] = "light"
        if cfg.get("out_dir_mode") not in ("same", "custom"):
            cfg["out_dir_mode"] = "same"
        return cfg

    def save_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        cfg = self.load_settings()
        for k, v in updates.items():
            if k in DEFAULT_SETTINGS:
                cfg[k] = v
        if cfg["language"] not in SUPPORTED_LANGS:
            cfg["language"] = "en"
        if cfg["theme"] not in SUPPORTED_THEMES:
            cfg["theme"] = "obsidian"
        if cfg["scanline"] not in SUPPORTED_SCANLINES:
            cfg["scanline"] = "light"
        _atomic_write_json(self.settings_path, cfg)
        return cfg

    def reset_all_settings(self) -> dict[str, Any]:
        cfg = dict(DEFAULT_SETTINGS)
        _atomic_write_json(self.settings_path, cfg)
        if os.path.isfile(self.avatar_path):
            try:
                os.remove(self.avatar_path)
            except OSError:
                pass
        return cfg

    def has_custom_avatar(self) -> bool:
        return os.path.isfile(self.avatar_path) and os.path.getsize(self.avatar_path) > 0

    def save_avatar_data_url(self, data_url: str) -> bool:
        if not data_url or "," not in data_url:
            return False
        b64_part = data_url.split(",", 1)[1]
        raw = base64.b64decode(b64_part)
        if len(raw) < 32:
            return False
        with open(self.avatar_path, "wb") as fp:
            fp.write(raw)
        return True

    def clear_avatar(self) -> bool:
        if os.path.isfile(self.avatar_path):
            try:
                os.remove(self.avatar_path)
            except OSError:
                return False
        return True

    # ---- Stats ----
    def load_stats(self) -> dict[str, int]:
        st = dict(DEFAULT_STATS)
        if os.path.isfile(self.stats_path):
            try:
                with open(self.stats_path, "r", encoding="utf-8") as fp:
                    loaded = json.load(fp)
                if isinstance(loaded, dict):
                    st["destroyed"] = int(loaded.get("destroyed", 0))
                    st["max_combo"] = int(loaded.get("max_combo", 0))
            except Exception:
                pass
        return st

    def record_destruction(self, combo_count: int) -> dict[str, int]:
        st = self.load_stats()
        st["destroyed"] += 1
        if combo_count > st["max_combo"]:
            st["max_combo"] = combo_count
        _atomic_write_json(self.stats_path, st)
        return st

    # ---- Custom Recipes (Audio "MY LAB" & Video "MY RUIN") ----
    def load_recipes(self) -> dict[str, list[dict[str, Any]]]:
        base: dict[str, list[dict[str, Any]]] = {"audio": [], "video": []}
        if os.path.isfile(self.recipes_path):
            try:
                with open(self.recipes_path, "r", encoding="utf-8") as fp:
                    loaded = json.load(fp)
                if isinstance(loaded, dict):
                    if isinstance(loaded.get("audio"), list):
                        base["audio"] = loaded["audio"]
                    if isinstance(loaded.get("video"), list):
                        upgraded_vid = []
                        for item in loaded["video"]:
                            if isinstance(item, dict):
                                copy_item = dict(item)
                                if isinstance(copy_item.get("params"), dict):
                                    copy_item["params"] = upgrade_legacy_video_params(copy_item["params"])
                                upgraded_vid.append(copy_item)
                        base["video"] = upgraded_vid
            except Exception:
                pass
        return base

    def save_recipe(self, kind: str, name: str, params: dict[str, Any]) -> dict[str, Any]:
        if kind not in ("audio", "video"):
            raise ValueError("kind must be 'audio' or 'video'")
        clean_name = (name or "").strip()[:40] or ("Custom Poison" if kind == "audio" else "Custom Ruin")
        norm_params = upgrade_legacy_video_params(params) if kind == "video" else dict(params or {})
        vault = self.load_recipes()
        entry = {
            "id": f"usr_{uuid.uuid4().hex[:10]}",
            "kind": kind,
            "name": clean_name,
            "params": norm_params,
            "created_at": int(time.time()),
        }
        vault[kind].insert(0, entry)
        _atomic_write_json(self.recipes_path, vault)
        return entry

    def delete_recipe(self, kind: str, recipe_id: str) -> dict[str, list[dict[str, Any]]]:
        vault = self.load_recipes()
        if kind in vault:
            vault[kind] = [r for r in vault[kind] if r.get("id") != recipe_id]
            _atomic_write_json(self.recipes_path, vault)
        return vault

    def clear_recipes(self) -> dict[str, list[dict[str, Any]]]:
        vault = {"audio": [], "video": []}
        _atomic_write_json(self.recipes_path, vault)
        return vault

    def export_recipes_file(self, target_path: str) -> None:
        vault = self.load_recipes()
        payload = {
            "app": "CRUSTY_LAB_V2",
            "version": "2.3",
            "audio": vault["audio"],
            "video": vault["video"],
        }
        _atomic_write_json(target_path, payload)

    def import_recipes_file(self, source_path: str) -> dict[str, Any]:
        with open(source_path, "r", encoding="utf-8") as fp:
            loaded = json.load(fp)
        if not isinstance(loaded, dict):
            raise ValueError("Invalid recipe JSON format")
        vault = self.load_recipes()
        added = 0
        for kind in ("audio", "video"):
            items = loaded.get(kind, [])
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict) and isinstance(item.get("params"), dict):
                        norm_p = upgrade_legacy_video_params(item["params"]) if kind == "video" else dict(item["params"])
                        vault[kind].append(
                            {
                                "id": f"usr_{uuid.uuid4().hex[:10]}",
                                "kind": kind,
                                "name": str(item.get("name", "Imported"))[:40],
                                "params": norm_p,
                                "created_at": int(time.time()),
                            }
                        )
                        added += 1
        _atomic_write_json(self.recipes_path, vault)
        return {"added": added, "recipes": vault}


def upgrade_legacy_video_params(raw: Optional[dict[str, Any]]) -> dict[str, Any]:
    """
    v2.0 -> v2.1 Video Recipe Backward-Compatibility Shim (Step 2.4):
    - Maps legacy `deep_fry` into both `saturation` and `contrast_burn` when new fields are absent.
    - Translates v2.0 field names (`bitrate`, `stretch`, `hue`, `glitch`, `invert`, `resolution`) into v2.1 schema.
    """
    p = dict(raw or {})
    if "deep_fry" in p and "saturation" not in p and "contrast_burn" not in p:
        p["saturation"] = p["deep_fry"]
        p["contrast_burn"] = p["deep_fry"]
    if "bitrate" in p and "bitrate_starve" not in p:
        p["bitrate_starve"] = p["bitrate"]
    if "stretch" in p and "wide_stretch" not in p:
        p["wide_stretch"] = p["stretch"]
    if "glitch" in p and "rgb_glitch" not in p:
        p["rgb_glitch"] = p["glitch"]
    if "invert" in p and "cursed_invert" not in p:
        p["cursed_invert"] = p["invert"]
    if "hue" in p and "alien_hue" not in p:
        try:
            deg = float(p["hue"]) % 360.0
            p["alien_hue"] = round(max(0.0, min(100.0, deg / 3.0)), 1)
        except (TypeError, ValueError):
            p["alien_hue"] = 0.0
    if "resolution" in p and ("pixelate" not in p or not p.get("pixelate")):
        p["pixelate"] = p["resolution"]
    return p


def encode_share_code(kind: str, name: str, params: dict[str, Any]) -> str:
    """Encode custom audio/video recipe into compact `CRUSTY2-A:...` or `CRUSTY2-V:...` string."""
    prefix = "CRUSTY2-A:" if kind == "audio" else "CRUSTY2-V:"
    clean_p = upgrade_legacy_video_params(params) if kind == "video" else dict(params or {})
    blob = json.dumps({"n": (name or "")[:40], "p": clean_p}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(blob, level=9)
    token = base64.urlsafe_b64encode(compressed).decode("ascii").rstrip("=")
    return f"{prefix}{token}"


def decode_share_code(code_text: str) -> dict[str, Any]:
    """Decode `CRUSTY2-A:...` or `CRUSTY2-V:...` string back into `{kind, name, params}` (auto-upgrading v2.0 `deep_fry`)."""
    s = (code_text or "").strip()
    if s.startswith("CRUSTY2-A:"):
        kind = "audio"
        token = s[len("CRUSTY2-A:") :].strip()
    elif s.startswith("CRUSTY2-V:"):
        kind = "video"
        token = s[len("CRUSTY2-V:") :].strip()
    else:
        raise ValueError("Missing CRUSTY2-A: or CRUSTY2-V: header")

    pad = "=" * ((4 - len(token) % 4) % 4)
    compressed = base64.urlsafe_b64decode(token + pad)
    raw = zlib.decompress(compressed).decode("utf-8")
    obj = json.loads(raw)
    if not isinstance(obj, dict) or not isinstance(obj.get("p"), dict):
        raise ValueError("Malformed recipe payload")
    params = upgrade_legacy_video_params(obj["p"]) if kind == "video" else obj["p"]
    return {
        "kind": kind,
        "name": str(obj.get("n") or ("Shared Poison" if kind == "audio" else "Shared Ruin"))[:40],
        "params": params,
        "vocal_mode": "full",
        "bg_mix": 1.0,
    }

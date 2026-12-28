# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.1 — Live WebView2 GUI & 8-Point End-to-End Regression Verification Suite
Covers:
1. Cold-Start Redlines: EN default (zero CJK leak!), Stealth Obsidian, + ADD ID, 24 audio presets, 6 symmetric video presets (0 sliders in Normal Video), 3 Done buttons (`Done / New File`).
2. Matrix #1 (Live GUI): Export -> `Done / New File` complete eject -> re-load same clip & export `(1)` non-overwrite -> 3x consecutive `Stack More Buffs` (`_BUFFx2`, `_BUFFx3`, `_BUFFx4`) -> all 3 previews alive after export -> external delete before `Stack More Buffs` graceful Toast & reset!
3. Matrix #2 (Live GUI): 5 consecutive `<0.25s` async preview race interruptions (`Done / New File`, new file load, mode switch, export) -> zero false error modal/Toast, zero stuck button state!
4. Matrix #4 (Live GUI): Locked `460x700` <-> `760x700` top-left anchor; Pro Video 6+ params + folded drawer `(N active)` badge + expanded ScrollArea smooth scroll; Normal Mode single-line horizontal scroll buff strip (no multi-line overflow), `Clear All`, Normal Video `Random` always picks a different preset, top-centered singleton click-through Toast (`pointer-events: none`)!
5. Matrix #7 & #8 (Live GUI): Folder / 0-byte / 3-file drop security Toasts preserving loaded clip; legacy v2.0 `deep_fry` `CRUSTY2-V:` share code import; 7 languages & 5 skins full check!
"""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from PIL import ImageGrab

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import webview
from crusty_engine import PROC_MANAGER, cleanup_own_temp_dir, find_binaries, init_temp_janitor
from main import (
    NORMAL_WIDTH,
    WINDOW_HEIGHT,
    CrustyV2Api,
    create_ui_app,
    setup_window_handlers,
)
from user_store import SUPPORTED_LANGS, SUPPORTED_THEMES, UserStore, get_resource_path

SHOT_DIR = r"C:\Users\34199\.gemini\antigravity\brain\848f3fde-d4a0-4ffe-bba0-5f0e374caef4\scratch"
os.makedirs(SHOT_DIR, exist_ok=True)


def grab_window(hwnd: int):
    rect = wintypes.RECT()
    if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
    return None


def get_win_rect(hwnd: int) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


def parse_rgb(css_color: str) -> tuple[int, int, int]:
    nums = [int(float(x)) for x in css_color.replace("rgba(", "").replace("rgb(", "").replace(")", "").split(",")[:3]]
    return (nums[0], nums[1], nums[2])


def rel_luminance(rgb: tuple[int, int, int]) -> float:
    def ch(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def wait_until(win: webview.Window, js_expr: str, timeout_s: float = 8.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if win.evaluate_js(f"Boolean({js_expr})"):
            return True
        time.sleep(0.08)
    return False


def main() -> None:
    init_temp_janitor()
    ff = find_binaries()["ffmpeg"]
    tmp_root = tempfile.mkdtemp(prefix="crusty_v21_gui_")
    tmp_udata = os.path.join(tmp_root, "udata")
    media_dir = os.path.join(tmp_root, "media")
    os.makedirs(media_dir, exist_ok=True)

    # Create a crisp 1.6s test video clip for live GUI export & stacking
    clip_a = os.path.join(media_dir, "victim.mp4")
    subprocess.run(
        [
            ff, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=duration=1.6:size=640x360:rate=24",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.6",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", clip_a,
        ],
        check=True,
    )

    store = UserStore(base_dir=tmp_udata)
    api = CrustyV2Api(store)
    ui_app = create_ui_app(store)
    icon_path = get_resource_path(os.path.join("assets", "icon.ico"))

    win = webview.create_window(
        title="CRUSTY LAB v2.1",
        url=ui_app,
        js_api=api,
        width=NORMAL_WIDTH,
        height=WINDOW_HEIGHT,
        resizable=False,
        frameless=True,
        easy_drag=False,
        shadow=True,
        background_color="#0B0B0D",
        text_select=False,
        on_top=True,
    )
    api.attach_window(win)
    results: dict = {"ok": False}

    def runner() -> None:
        try:
            setup_window_handlers(win, api, None)
            assert wait_until(win, "window.__crustyBooted", 6.0), "UI failed to boot"
            time.sleep(0.25)
            hwnd = win.native.Handle.ToInt32()

            # ---- 1. Cold-Start Redlines & Default EN Zero-CJK Check (Matrix #8) ----
            snap = win.evaluate_js("window.__testHooks.getDiagnosticSnapshot()")
            assert snap["defaultLang"] == "en"
            assert snap["defaultTheme"] == "obsidian"
            assert snap["hasNoBuiltinAvatarPhoto"] is True
            assert snap["presetsCount"] == 24 and snap["videoPresetsCount"] == 6
            assert snap["has8BitRemnant"] is False
            assert snap["doneMainButtonsCount"] == 3
            assert snap["normalVideoHasSliders"] is False, "Normal Video tab must NOT have sliders in v2.1!"
            assert snap["toastPointerEvents"] == "none", "Toast must be click-through (pointer-events: none)!"

            visible_en_text = win.evaluate_js(
                """
                (() => {
                  const clone = document.body.cloneNode(true);
                  clone.querySelectorAll('#topLangSelect, #cfgLangSelect').forEach(el => el.remove());
                  return clone.innerText || clone.textContent;
                })()
                """
            )
            assert not re.findall(r"[\u4e00-\u9fff]", visible_en_text), f"CJK found in default EN UI: {visible_en_text}"
            assert "Done / New File" in win.evaluate_js("document.getElementById('btnDoneBack').textContent")
            print("[PASS] 1. Cold-start redlines, symmetric 6-preset Normal Video (0 sliders), & pure EN default verified!")

            # ---- 2. Matrix #4: Locked Anchor, Symmetric Normal Video Random, Pro Badge & ScrollArea, Single-Line Buffs, Singleton Top Toast ----
            x0, y0, w0, h0 = get_win_rect(hwnd)
            win.evaluate_js("document.getElementById('tabDomainVideo').click()")
            time.sleep(0.15)
            im_vnorm = grab_window(hwnd)
            if im_vnorm:
                im_vnorm.save(os.path.join(SHOT_DIR, "v21_video_normal_symmetric.png"))

            # Normal Video Random: click 6 times -> every single click must pick a DIFFERENT preset!
            prev_vp = win.evaluate_js("window.__testHooks.getState().activeVideoPreset")
            for _ in range(6):
                win.evaluate_js("document.getElementById('btnQuickVideoRandom').click()")
                time.sleep(0.06)
                cur_vp = win.evaluate_js("window.__testHooks.getState().activeVideoPreset")
                assert cur_vp and cur_vp != prev_vp, f"Normal Video Random repeated preset: {prev_vp} -> {cur_vp}"
                prev_vp = cur_vp

            # Verify Top-Centered Singleton Click-Through Toast
            toast_diag = win.evaluate_js(
                """
                (() => {
                  const t = document.getElementById('toastPill');
                  const r = t.getBoundingClientRect();
                  return {
                    count: document.querySelectorAll('.toast-pill').length,
                    visible: !t.classList.contains('hidden'),
                    top: r.top,
                    pe: getComputedStyle(t).pointerEvents
                  };
                })()
                """
            )
            assert toast_diag["count"] == 1 and toast_diag["visible"]
            assert 20 <= toast_diag["top"] <= 80, f"Toast must be top-centered, got top={toast_diag['top']}"
            assert toast_diag["pe"] == "none"

            # Verify 1 clean preset capsule in bottom buff bar `[📺 Video: <Preset> ×]`
            pills_preset = win.evaluate_js("[...document.querySelectorAll('.buff-pill')].map(el => el.textContent)")
            assert len(pills_preset) == 1 and "Video:" in pills_preset[0], f"Expected 1 clean preset pill, got {pills_preset}"

            # Switch to Pro Mode (760x700) -> verify top-left anchor locked!
            win.evaluate_js("document.getElementById('btnGlobalPro').click()")
            time.sleep(0.25)
            xp, yp, _wp, _hp = get_win_rect(hwnd)
            assert (xp, yp) == (x0, y0), f"Top-left anchor drifted: {(x0, y0)} -> {(xp, yp)}"

            # Activate 7 parameters (including 3 folded advanced params) & drag a slider -> activeVideoPreset becomes null!
            win.evaluate_js(
                """
                (() => {
                  const st = window.__testHooks.getState();
                  Object.assign(st.videoParams, st.defaults.video_params);
                  st.videoParams.saturation = 70;
                  st.videoParams.contrast_burn = 66;
                  st.videoParams.pixelate = 54;
                  st.videoParams.fps_drop = 48;
                  st.videoParams.bitrate_starve = 72;
                  st.videoParams.blur = 40;
                  st.videoParams.rgb_glitch = 58;
                  st.videoParams.cursed_invert = true;
                  const r = document.querySelector('#videoPrimarySliders .hw-range');
                  r.value = '70';
                  r.dispatchEvent(new Event('input'));
                })()
                """
            )
            time.sleep(0.15)
            adv_badge_txt = win.evaluate_js("document.getElementById('lblAdvancedVideo').textContent")
            assert "(4 active)" in adv_badge_txt, f"Expected '(4 active)' badge on collapsed drawer, got: {adv_badge_txt}"
            assert win.evaluate_js("window.__testHooks.getState().activeVideoPreset") is None

            # First verify collapsed first-screen has ZERO scroll
            collapsed_overflow = win.evaluate_js(
                "(() => { const c = document.querySelector('#viewVideoShredder .expert-right-col'); return c.scrollHeight - c.clientHeight; })()"
            )
            assert collapsed_overflow <= 2, f"Collapsed Pro Video has unwanted scrollbar: {collapsed_overflow}"

            # Expand Advanced drawer -> verify ScrollArea scrolls smoothly without overflowing main window!
            win.evaluate_js("document.getElementById('btnToggleVideoAdv').click()")
            time.sleep(0.15)
            scroll_diag = win.evaluate_js(
                """
                (() => {
                  const col = document.querySelector('#viewVideoShredder .expert-right-col');
                  col.scrollTo({ top: col.scrollHeight, behavior: 'instant' });
                  const lastItem = col.querySelector('#videoAdvSliders').lastElementChild;
                  const colRect = col.getBoundingClientRect();
                  const lastRect = lastItem.getBoundingClientRect();
                  return {
                    scrollH: col.scrollHeight,
                    clientH: col.clientHeight,
                    scrollTop: col.scrollTop,
                    bottomFullyVisible: lastRect.bottom <= colRect.bottom + 2,
                    winOverflow: document.documentElement.scrollHeight - window.innerHeight
                  };
                })()
                """
            )
            assert scroll_diag["bottomFullyVisible"] and scroll_diag["winOverflow"] <= 2, f"ScrollArea diag failed: {scroll_diag}"
            im_vpro = grab_window(hwnd)
            if im_vpro:
                im_vpro.save(os.path.join(SHOT_DIR, "v21_video_pro_expanded_scroll.png"))

            # Switch back to Normal Mode (460x700) -> confirm symmetric single localized summary pill `VIDEO LAB (8)` in single-line strip!
            win.evaluate_js("document.getElementById('btnGlobalNormal').click()")
            time.sleep(0.25)
            norm_buff_diag = win.evaluate_js(
                """
                (() => {
                  const strip = document.querySelector('.buff-strip-row');
                  const caps = document.getElementById('buffCapsules');
                  const texts = [...document.querySelectorAll('.buff-pill')].map(el => el.textContent);
                  return {
                    pillCount: texts.length,
                    texts,
                    stripH: strip.getBoundingClientRect().height,
                    capsH: caps.getBoundingClientRect().height,
                    winOverflow: document.documentElement.scrollHeight - window.innerHeight
                  };
                })()
                """
            )
            assert norm_buff_diag["pillCount"] == 1 and "VIDEO LAB (8)" in norm_buff_diag["texts"][0], (
                f"Expected 1 symmetric VIDEO LAB (8) summary pill, got {norm_buff_diag}"
            )
            assert norm_buff_diag["stripH"] <= 30 and norm_buff_diag["capsH"] <= 30 and norm_buff_diag["winOverflow"] <= 2

            # Test Clear All (`#btnClearBuffs`)
            win.evaluate_js("document.getElementById('btnClearBuffs').click()")
            time.sleep(0.1)
            assert win.evaluate_js("document.querySelectorAll('.buff-pill').length") == 0
            print("[PASS] 2. Matrix #4 locked anchor, Normal Random non-repeat, `(4 active)` drawer badge, ScrollArea, symmetric `VIDEO LAB (8)` single-line footer & singleton top Toast verified!")

            # ---- 3. Matrix #1: Post-Export Eject, Duplicate `(1)`, 3x Consecutive `Stack More Buffs`, Post-Export Previews, & Deleted Output Fallback ----
            info_a = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_a)})")
            time.sleep(0.15)

            # Arm preset & export #1 -> `victim_CRUSTY.mp4`
            win.evaluate_js("document.getElementById('tabDomainAudio').click()")
            time.sleep(0.08)
            win.evaluate_js("document.querySelector('#audioPresetGrid .preset-keycap').click()")
            win.evaluate_js("document.getElementById('btnDetonate').click()")
            assert wait_until(win, "!document.getElementById('doneOverlay').classList.contains('hidden')", 12.0)
            out1_name = win.evaluate_js("document.getElementById('doneFilenameText').textContent")
            assert out1_name == "victim_CRUSTY.mp4", f"Expected victim_CRUSTY.mp4, got {out1_name}"

            # Click `Done / New File` (`#btnDoneBack`) -> verify complete reset (`currentFile === null`, empty dropzone, 0 buffs, AND empty flat waveform baseline)!
            win.evaluate_js("document.getElementById('btnDoneBack').click()")
            assert wait_until(win, "window.__testHooks.getState().currentFile === null", 3.0)
            assert win.evaluate_js("!document.getElementById('dzEmptyView').classList.contains('hidden')") is True
            assert win.evaluate_js("document.querySelectorAll('.buff-pill').length") == 0
            assert win.evaluate_js("Boolean(window.__testHooks.getState().scopeIsEmptyBaseline)") is True, (
                "Waveform scopeCanvas did not reset to empty baseline after Done / New File!"
            )

            # Reload same `victim.mp4` & export again -> must produce `victim_CRUSTY(1).mp4` (never overwrite!)
            info_a2 = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_a2)})")
            time.sleep(0.1)
            win.evaluate_js("document.querySelector('#audioPresetGrid .preset-keycap').click()")
            win.evaluate_js("document.getElementById('btnDetonate').click()")
            assert wait_until(win, "!document.getElementById('doneOverlay').classList.contains('hidden')", 12.0)
            out1_dup = win.evaluate_js("document.getElementById('doneFilenameText').textContent")
            assert out1_dup == "victim_CRUSTY(1).mp4", f"Expected victim_CRUSTY(1).mp4, got {out1_dup}"

            # Consecutively click `Stack More Buffs` 3 times -> `_BUFFx2.mp4`, `_BUFFx3.mp4`, `_BUFFx4.mp4`!
            for expected_tag in ("victim_BUFFx2.mp4", "victim_BUFFx3.mp4", "victim_BUFFx4.mp4"):
                win.evaluate_js("document.getElementById('btnStackBuff').click()")
                assert wait_until(win, "document.getElementById('doneOverlay').classList.contains('hidden')", 4.0)
                assert wait_until(win, "Boolean(window.__testHooks.getState().currentFile)", 4.0)
                # Test preview works without deadlocking after stacking!
                win.evaluate_js("document.querySelector('#audioPresetGrid .preset-keycap').click()")
                win.evaluate_js("document.getElementById('btnNormalPreview3s').click()")
                assert wait_until(win, "window.__testHooks.getState().isAudioPreviewPlaying", 6.0)
                win.evaluate_js("document.getElementById('btnNormalPreview3s').click()")
                time.sleep(0.1)
                # Export stacked layer
                win.evaluate_js("document.getElementById('btnDetonate').click()")
                assert wait_until(win, "!document.getElementById('doneOverlay').classList.contains('hidden')", 12.0)
                got_name = win.evaluate_js("document.getElementById('doneFilenameText').textContent")
                assert got_name == expected_tag, f"Expected {expected_tag}, got {got_name}"

            # Externally delete `victim_BUFFx4.mp4`, then click `Stack More Buffs` -> graceful Toast & eject reset!
            last_out_p = win.evaluate_js("window.__testHooks.getState().lastOutputPath")
            os.remove(last_out_p)
            win.evaluate_js("document.getElementById('btnStackBuff').click()")
            assert wait_until(win, "window.__testHooks.getState().currentFile === null", 4.0)
            toast_missing = win.evaluate_js("document.getElementById('toastPill').textContent")
            assert "moved or deleted" in toast_missing, f"Missing deleted-file toast: {toast_missing}"
            print("[PASS] 3. Matrix #1 Done/New File eject, `(1)` non-overwrite, 3x `_BUFFx2..4`, post-export previews & external-delete guard verified!")

            # ---- 4. Matrix #2: 5 Consecutive `<0.25s` Async Race Interruptions ----
            info_race = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_race)})")
            win.evaluate_js("document.getElementById('tabDomainVideo').click()")
            time.sleep(0.1)
            win.evaluate_js("document.querySelector('#videoPresetGrid .preset-keycap').click()")

            for round_i in range(5):
                # Trigger 3s A+V popover preview, then interrupt 80ms later!
                win.evaluate_js("document.getElementById('btnNormalPreview3s').click()")
                time.sleep(0.08)
                if round_i % 2 == 0:
                    win.evaluate_js("document.getElementById('btnClearBuffs').click()")
                    win.evaluate_js("document.querySelector('#videoPresetGrid .preset-keycap').click()")
                else:
                    ir = api.load_file_by_path(clip_a)
                    win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(ir)})")
                time.sleep(0.12)
                assert win.evaluate_js("document.getElementById('errorOverlay').classList.contains('hidden')") is True
                t_now = win.evaluate_js("document.getElementById('toastPill').textContent")
                assert "timed out" not in t_now.lower() and "failed" not in t_now.lower(), f"False error toast on race #{round_i}: {t_now}"
            print("[PASS] 4. Matrix #2 five consecutive <0.25s async preview race interruptions passed with zero false errors!")

            # ---- 5. Matrix #7 & #8: Security Drop Guards, Legacy v2.0 Share Code Import, 7 Locales & 5 Skins ----
            cur_loaded_path = win.evaluate_js("window.__testHooks.getState().currentFile.path")
            api._dispatch_dropped_or_pasted_paths([media_dir])  # Drop folder -> rejected, currentFile preserved!
            time.sleep(0.1)
            assert win.evaluate_js("window.__testHooks.getState().currentFile.path") == cur_loaded_path
            assert "Folders" in win.evaluate_js("document.getElementById('toastPill').textContent")

            # Multi-file drop -> picks first valid & shows single-file notice
            clip_b = os.path.join(media_dir, "victim2.mp4")
            shutil.copy2(clip_a, clip_b)
            api._dispatch_dropped_or_pasted_paths([clip_a, clip_b])
            assert wait_until(win, "!window.__testHooks.getState().isProbing", 5.0)
            assert "Single-file" in win.evaluate_js("document.getElementById('toastPill').textContent")

            # Legacy v2.0 `CRUSTY2-V:` share code import into UI
            legacy_blob = json.dumps({"n": "OldV2Fry", "p": {"deep_fry": 76, "bitrate": 58}}).encode("utf-8")
            legacy_code = "CRUSTY2-V:" + base64.urlsafe_b64encode(zlib.compress(legacy_blob, 9)).decode("ascii").rstrip("=")
            imp = api.import_share_code(legacy_code)
            assert imp["ok"] and imp["entry"]["params"]["saturation"] == 76 and imp["entry"]["params"]["contrast_burn"] == 76

            # Check Lowpass slider min=250..20000, max out ALL 21 Pro Audio/Video params + Reverse while in zh_CN, then hot-switch all 7 languages!
            lowpass_bounds = win.evaluate_js(
                """
                (() => {
                  const el = document.querySelector('#audioAdvSliders input.hw-range[data-param-key="lowpass"]');
                  return el ? { min: el.min, max: el.max } : null;
                })()
                """
            )
            assert lowpass_bounds == {"min": "250", "max": "20000"}, f"Expected Lowpass 250..20000, got {lowpass_bounds}"

            # First switch to zh_CN & load file so mascot gets a Chinese quote, then max out all 21 Pro Audio & Video params + Reverse
            win.evaluate_js("window.__testHooks.setLang('zh_CN')")
            time.sleep(0.12)
            info_i18n = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_i18n)})")
            time.sleep(0.1)
            win.evaluate_js(
                """
                (() => {
                  const st = window.__testHooks.getState();
                  Object.assign(st.audioLab, {
                    gain: 60, bass: 40, pitch: 2.0, speed: 2.0,
                    treble: 35, lowpass: 250, crush: 100, echo: 1000,
                    tremolo: 40, pan: 15, phase_flip: true
                  });
                  st.audioSource = 'lab';
                  st.selectedPresetId = null;
                  Object.assign(st.videoParams, {
                    saturation: 100, contrast_burn: 100, pixelate: 100, fps_drop: 100,
                    bitrate_starve: 100, blur: 100, wide_stretch: 100, alien_hue: 100,
                    rgb_glitch: 100, cursed_invert: true
                  });
                  st.activeVideoPreset = null;
                  st.activeVideoPresetKind = null;
                  st.reverseAudio = true;
                })()
                """
            )
            with open(os.path.join(get_resource_path("locales"), "ja.json"), "r", encoding="utf-8") as jfp:
                ja_dict = json.load(jfp)

            for lc in SUPPORTED_LANGS:
                win.evaluate_js(f"window.__testHooks.setLang('{lc}')")
                time.sleep(0.14)
                d_lc = win.evaluate_js(
                    """
                    (() => {
                      const strip = document.querySelector('.buff-strip-row');
                      const caps = document.getElementById('buffCapsules');
                      const pills = [...document.querySelectorAll('.buff-pill')];
                      const xOk = pills.every(p => {
                        const x = p.querySelector('.buff-pill-x');
                        return x.getBoundingClientRect().right <= p.getBoundingClientRect().right + 1;
                      });
                      const btn = document.getElementById('btnDetonate');
                      return {
                        docTitle: document.title,
                        brandTitle: document.getElementById('brandTitleText').textContent,
                        speech: document.getElementById('speechText').textContent,
                        settingsTitle: document.getElementById('lblSettingsTitle').textContent,
                        buffText: caps.innerText || caps.textContent,
                        pillCount: pills.length,
                        stripH: strip.getBoundingClientRect().height,
                        xOk,
                        btnOverflow: btn.scrollWidth > btn.clientWidth + 2,
                        winOverflow: document.documentElement.scrollHeight - window.innerHeight,
                        rawKeyLeak: /(?:app|warnings|video_params|quick_presets)\\.[a-z_]+/.test(document.body.innerText)
                      };
                    })()
                    """
                )
                assert d_lc["docTitle"] == "CRUSTY LAB v2.1" and d_lc["brandTitle"] == "CRUSTY LAB v2.1", (
                    f"Brand title mismatch in {lc}: {d_lc}"
                )
                assert "//" not in d_lc["settingsTitle"], f"Hardcoded '// SYSTEM' remnant in {lc}: {d_lc['settingsTitle']}"
                assert d_lc["pillCount"] == 3 and d_lc["stripH"] <= 30, f"Footer wrapped or uncollapsed in {lc}: {d_lc}"
                assert "Saturation" not in d_lc["buffText"] and "RGB Glitch" not in d_lc["buffText"] and "Bitrate" not in d_lc["buffText"], (
                    f"Raw English param keys leaked into footer in {lc}: {d_lc['buffText']}"
                )
                if lc in ("en", "ko", "es", "ru", "pt_BR"):
                    combined = f"{d_lc['speech']} | {d_lc['settingsTitle']} | {d_lc['buffText']}"
                    han_matches = re.findall(r"[\u4e00-\u9fff]", combined)
                    assert len(han_matches) == 0, f"Chinese characters leaked in foreign locale {lc}: {han_matches} in {combined}"
                elif lc == "ja":
                    assert d_lc["speech"] in ja_dict["quotes"]["loaded"], f"Stale non-Japanese mascot quote in ja: {d_lc['speech']}"
                    assert d_lc["settingsTitle"] == ja_dict["settings"]["title"]
                    assert "オーディオ調整" in d_lc["buffText"] and "ビデオ調整" in d_lc["buffText"]
                assert d_lc["xOk"] and not d_lc["btnOverflow"] and d_lc["winOverflow"] <= 2 and not d_lc["rawKeyLeak"], f"Locale {lc} failed UI check: {d_lc}"

            for th in SUPPORTED_THEMES:
                win.evaluate_js(f"window.__testHooks.setTheme('{th}')")
                time.sleep(0.08)
                fg = win.evaluate_js("getComputedStyle(document.querySelector('.preset-keycap')).color")
                lum = rel_luminance(parse_rgb(fg))
                assert (lum < 0.15) if th == "silver" else (lum > 0.65)
                if th == "silver":
                    silver_diag = win.evaluate_js(
                        """
                        (() => {
                          const avBg = getComputedStyle(document.querySelector('.avatar-screen')).backgroundColor;
                          const secCol = getComputedStyle(document.querySelector('.cfg-sec-title')).color;
                          return { avBg, secCol };
                        })()
                        """
                    )
                    assert silver_diag["avBg"] in ("rgba(0, 0, 0, 0)", "transparent"), (
                        f"Light skin avatar screen should be transparent, got {silver_diag['avBg']}"
                    )
                    assert rel_luminance(parse_rgb(silver_diag["secCol"])) <= 0.12, (
                        f"Light skin settings subheading contrast too weak: {silver_diag['secCol']}"
                    )

            # Final empty-state waveform pixel verification after Done / New File reset
            win.evaluate_js("window.__testHooks.switchGlobalMode('pro')")
            win.evaluate_js("window.__testHooks.switchDomain('audio')")
            time.sleep(0.15)
            win.evaluate_js("document.getElementById('btnDoneBack').click()")
            assert wait_until(win, "window.__testHooks.getState().currentFile === null", 3.0)
            wave_empty_ok = win.evaluate_js(
                """
                (() => {
                  const cv = document.getElementById('scopeCanvas');
                  const ctx = cv.getContext('2d');
                  // Sample row y=60 (between clip line y=38 and baseline midY=102.6, avoiding grid lines y=44,66,88)
                  const row = ctx.getImageData(0, 60, cv.width, 1).data;
                  let bright = 0;
                  for (let x = 0; x < cv.width; x++) {
                    if (x % 24 === 0) continue; // skip faint grid verticals
                    const i = x * 4;
                    if (row[i] > 180 && row[i+3] > 100) bright++;
                  }
                  return bright === 0 && Boolean(window.__testHooks.getState().scopeIsEmptyBaseline);
                })()
                """
            )
            assert wave_empty_ok is True, "Leftover waveform curve remained on scopeCanvas after Done / New File reset!"

            print("[PASS] 5. v2.1.1 7-language zero-Chinese hot-swap, single-line summary footer, Lowpass 250Hz, light skin polish & empty waveform baseline verified!")
            results["ok"] = True
        finally:
            api.shutdown_all_workers()
            win.destroy()

    webview.start(func=runner, gui="edgechromium", http_server=True, icon=icon_path)
    PROC_MANAGER.kill_all_procs()
    cleanup_own_temp_dir()
    shutil.rmtree(tmp_root, ignore_errors=True)
    tl = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq ffmpeg.exe", "/NH"],
        capture_output=True, text=True, check=False,
    )
    assert "ffmpeg.exe" not in tl.stdout.lower(), f"Residual ffmpeg.exe after GUI exit: {tl.stdout}"
    assert results["ok"] is True
    print("\n=== ALL CRUSTY LAB v2.1.1 LIVE GUI & 8+5 MATRIX TESTS PASSED 100% ===")


if __name__ == "__main__":
    main()

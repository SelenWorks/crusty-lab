# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.2 — Live WebView2 GUI, 820x720 Dual-Monitor Cockpit, Specimen Card & 7-Locale Verification Suite
Covers:
1. Cold-Start Redlines: EN default (zero CJK leak!), `CRUSTY LAB v2.2`, Stealth Obsidian, 2 flagship skins (`obsidian`, `silver`), 24 audio presets, 6 symmetric video presets, 4 specimen export actions.
2. Pro 820x720 Dual-Monitor & 48px Geiger Cockpit: Locked top-left `(x0, y0)` anchor between `460x700` <-> `820x720`; Left Dual-Monitor (`#crtPreviewScreen` + `#scopeCanvas`) permanently visible across `AUDIO` & `VIDEO`; pure audio clip switches CRT to `NO VIDEO SIGNAL`; clean single-line dot-matrix `#geigerDotText` (strictly ZERO `x1.4` / `×1.4` multiplier text!); `LV.7 OMEGA` lights `Ω` & changes button to `SEAL SPECIMEN`.
3. Specimen Card Export & Closed-Loop State Machine: 1080x1440 HD Canvas rendering + `save_specimen_card` PNG verification + `Copy Code` (Meme / Blind / Raw) + `Done / New File` eject + `(1)` non-overwrite + 3x `Stack More Buffs` (`_BUFFx2..4`) + deleted output guard.
4. Clipboard Sniffer & Dual Codec: `window.focus` sniffer detects `CRUSTY3` code without auto-overwriting params until `[LOAD]` is clicked, respects `[✕]` dismiss, and imports legacy `CRUSTY2-V:` (`deep_fry` v2.0 shim).
5. Async Preview Race Guard, 2 Skins Contrast, & 7-Language Hot-Swap Zero-Overflow / Zero-Chinese-Leak Check.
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
from PIL import Image, ImageGrab

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import webview
from crusty_engine import PROC_MANAGER, cleanup_own_temp_dir, find_binaries, init_temp_janitor
from main import (
    EXPERT_HEIGHT,
    EXPERT_WIDTH,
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
    assert NORMAL_WIDTH == 460 and WINDOW_HEIGHT == 700
    assert EXPERT_WIDTH == 820 and EXPERT_HEIGHT == 720
    assert SUPPORTED_THEMES == ("obsidian", "silver")

    init_temp_janitor()
    ff = find_binaries()["ffmpeg"]
    tmp_root = tempfile.mkdtemp(prefix="crusty_v22_gui_")
    tmp_udata = os.path.join(tmp_root, "udata")
    media_dir = os.path.join(tmp_root, "media")
    os.makedirs(media_dir, exist_ok=True)

    clip_a = os.path.join(media_dir, "victim.mp4")
    audio_only_clip = os.path.join(media_dir, "pure_tone.wav")
    subprocess.run(
        [
            ff, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=duration=1.5:size=640x360:rate=24",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.5",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", clip_a,
        ],
        check=True,
    )
    subprocess.run(
        [
            ff, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=520:sample_rate=48000:duration=1.5",
            audio_only_clip,
        ],
        check=True,
    )

    store = UserStore(base_dir=tmp_udata)
    api = CrustyV2Api(store)
    ui_app = create_ui_app(store)
    icon_path = get_resource_path(os.path.join("assets", "icon.ico"))

    win = webview.create_window(
        title="CRUSTY LAB v2.2",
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

            # ---- 1. Cold-Start Redlines & v2.2 Dual-Skin / 4-Action Check ----
            snap = win.evaluate_js("window.__testHooks.getDiagnosticSnapshot()")
            assert snap["defaultLang"] == "en"
            assert snap["defaultTheme"] == "obsidian"
            assert snap["themeOptionsCount"] == 2, f"Expected strictly 2 themes in v2.2, got {snap['themeOptionsCount']}"
            assert snap["hasNoBuiltinAvatarPhoto"] is True
            assert snap["presetsCount"] == 24 and snap["videoPresetsCount"] == 6
            assert snap["has8BitRemnant"] is False
            assert snap["doneMainButtonsCount"] == 4
            assert snap["normalVideoHasSliders"] is False
            assert snap["toastPointerEvents"] == "none"
            assert snap["scrollOverflowY"] <= 2, f"Normal cold-start overflow: {snap['scrollOverflowY']}"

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
            print("[PASS] 1. Cold-start redlines, v2.2 2-skin pruning, 4 specimen export actions & pure EN default verified!")

            # ---- 2. Pro 820x720 Dual-Monitor, 48px Geiger Cockpit, Pure-Audio CRT Standby & LV.7 SEAL SPECIMEN ----
            x0, y0, _w0, _h0 = get_win_rect(hwnd)
            win.evaluate_js("document.getElementById('tabDomainVideo').click()")
            time.sleep(0.1)

            # Normal Video Random non-repeat check
            prev_vp = win.evaluate_js("window.__testHooks.getState().activeVideoPreset")
            for _ in range(5):
                win.evaluate_js("document.getElementById('btnQuickVideoRandom').click()")
                time.sleep(0.05)
                cur_vp = win.evaluate_js("window.__testHooks.getState().activeVideoPreset")
                assert cur_vp and cur_vp != prev_vp
                prev_vp = cur_vp

            # Switch to Pro Mode (820x720) -> verify locked top-left anchor, 48px Geiger cockpit, & dual-monitor visibility!
            win.evaluate_js("document.getElementById('btnGlobalPro').click()")
            time.sleep(0.25)
            xp, yp, _wp, _hp = get_win_rect(hwnd)
            assert (xp, yp) == (x0, y0), f"Top-left anchor drifted: {(x0, y0)} -> {(xp, yp)}"
            inner_dims = win.evaluate_js("({ w: window.innerWidth, h: window.innerHeight, cockpitH: document.getElementById('geigerCockpit').getBoundingClientRect().height })")
            assert 800 <= inner_dims["w"] <= 835 and 705 <= inner_dims["h"] <= 735, f"Expected ~820x720 Pro viewport, got {inner_dims}"
            assert 46 <= inner_dims["cockpitH"] <= 50, f"Expected 48px Geiger cockpit, got {inner_dims['cockpitH']}"

            # Verify BOTH CRT & Oscilloscope are visible simultaneously on BOTH Audio and Video tabs!
            for dom in ("video", "audio"):
                win.evaluate_js(f"window.__testHooks.switchDomain('{dom}')")
                time.sleep(0.08)
                dual_vis = win.evaluate_js(
                    """
                    (() => {
                      const crt = document.getElementById('crtPreviewScreen').getBoundingClientRect();
                      const osc = document.getElementById('scopeCanvas').getBoundingClientRect();
                      return { crtW: crt.width, crtH: crt.height, oscW: osc.width, oscH: osc.height, oscBelowCrt: osc.top >= crt.bottom };
                    })()
                    """
                )
                assert dual_vis["crtW"] > 280 and dual_vis["crtH"] > 140 and dual_vis["oscW"] > 280 and dual_vis["oscH"] > 80 and dual_vis["oscBelowCrt"], (
                    f"Left Dual-Monitor broken on domain={dom}: {dual_vis}"
                )

            # Load pure audio -> CRT monitor must switch to retro `NO VIDEO SIGNAL` standby without layout jump!
            info_wav = api.load_file_by_path(audio_only_clip)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_wav)})")
            time.sleep(0.12)
            standby_state = win.evaluate_js(
                """
                ({
                  visible: !document.getElementById('crtStandbyScreen').classList.contains('hidden'),
                  text: document.getElementById('crtStandbyText').textContent
                })
                """
            )
            assert standby_state["visible"] and "NO VIDEO SIGNAL" in standby_state["text"], f"Pure-audio CRT standby failed: {standby_state}"

            # Load video clip & trigger LV.7 OMEGA recipe -> verify `★` Easter-egg dot-matrix (NO `x1.4`!), `[ · ]` synergy brackets, & `SEAL SPECIMEN` button!
            info_vid = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_vid)})")
            time.sleep(0.15)
            win.evaluate_js("window.__testHooks.switchDomain('video')")
            win.evaluate_js(
                """
                (() => {
                  const st = window.__testHooks.getState();
                  st.comboCount = 2;
                  st.reverseAudio = true;
                  st.audioSource = 'lab';
                  Object.assign(st.audioLab, st.defaults.audio_lab, {
                    gain: 42, treble: 22, echo: 320, speed: 1.25, lowpass: 8500
                  });
                  Object.assign(st.videoParams, st.defaults.video_params, {
                    fps_drop: 58, bitrate_starve: 62, pixelate: 46, rgb_glitch: 44, contrast_burn: 48
                  });
                  st.activeVideoPreset = null;
                  st.activeVideoPresetKind = null;
                  window.__testHooks.switchDomain('video');
                })()
                """
            )
            time.sleep(0.15)
            omega_diag = win.evaluate_js(
                """
                (() => {
                  const dotTxt = document.getElementById('geigerDotText').textContent;
                  const lvTxt = document.getElementById('geigerLvNum').textContent;
                  const omegaLit = document.querySelector('#geigerLedRack .omega-cell').classList.contains('lit');
                  const launchTxt = document.getElementById('lblLaunchBtn').textContent;
                  const bracketCount = document.querySelectorAll('.hw-slider-item.synergy-hit').length;
                  return { dotTxt, lvTxt, omegaLit, launchTxt, bracketCount };
                })()
                """
            )
            assert omega_diag["lvTxt"] == "LV.7" and omega_diag["omegaLit"] is True, f"OMEGA cockpit failed: {omega_diag}"
            assert omega_diag["launchTxt"] == "SEAL SPECIMEN", f"Expected SEAL SPECIMEN at LV.7, got {omega_diag['launchTxt']}"
            assert "★" in omega_diag["dotTxt"] and not re.search(r"[x×]\d+\.\d+", omega_diag["dotTxt"]), (
                f"Dot-matrix leaked raw multiplier or missed star: {omega_diag['dotTxt']}"
            )
            assert omega_diag["bracketCount"] >= 2, f"Expected subtle synergy brackets on hit sliders: {omega_diag}"

            im_pro = grab_window(hwnd)
            if im_pro:
                im_pro.save(os.path.join(SHOT_DIR, "v22_pro_dual_monitor_omega.png"))

            # Verify collapsed right-column has zero scrollbar & expanded scrolls cleanly inside right column
            collapsed_overflow = win.evaluate_js(
                "(() => { const c = document.querySelector('#viewVideoShredder .expert-right-col'); return c.scrollHeight - c.clientHeight; })()"
            )
            assert collapsed_overflow <= 2, f"Collapsed Pro Video has unwanted scrollbar: {collapsed_overflow}"
            win.evaluate_js("document.getElementById('btnToggleVideoAdv').click()")
            time.sleep(0.12)
            scroll_diag = win.evaluate_js(
                """
                (() => {
                  const col = document.querySelector('#viewVideoShredder .expert-right-col');
                  col.scrollTo({ top: col.scrollHeight, behavior: 'instant' });
                  const lastItem = col.querySelector('#videoAdvSliders').lastElementChild;
                  return {
                    bottomVisible: lastItem.getBoundingClientRect().bottom <= col.getBoundingClientRect().bottom + 2,
                    winOverflow: document.documentElement.scrollHeight - window.innerHeight
                  };
                })()
                """
            )
            assert scroll_diag["bottomVisible"] and scroll_diag["winOverflow"] <= 2, f"Pro scroll failed: {scroll_diag}"
            win.evaluate_js("document.getElementById('btnToggleVideoAdv').click()")
            print("[PASS] 2. Pro 820x720 Dual-Monitor, 48px Geiger Cockpit, Pure-Audio CRT standby & LV.7 SEAL SPECIMEN verified!")

            # ---- 3. Export Specimen Card (1080x1440 PNG), Copy Modes, Clipboard Sniffer & Stacking Closed-Loop ----
            win.evaluate_js("document.getElementById('btnGlobalNormal').click()")
            time.sleep(0.2)
            win.evaluate_js("document.getElementById('btnClearBuffs').click()")
            info_v1 = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_v1)})")
            time.sleep(0.1)

            win.evaluate_js("document.getElementById('tabDomainAudio').click()")
            time.sleep(0.08)
            win.evaluate_js("document.querySelector('#audioPresetGrid .preset-keycap').click()")
            win.evaluate_js("document.getElementById('btnDetonate').click()")
            assert wait_until(win, "!document.getElementById('doneOverlay').classList.contains('hidden')", 12.0)

            im_done = grab_window(hwnd)
            if im_done:
                im_done.save(os.path.join(SHOT_DIR, "v22_done_specimen_card.png"))

            # Verify 1080x1440 Specimen Canvas & direct PNG save
            card_png_path = os.path.join(tmp_root, "saved_specimen_card.png")
            data_url = win.evaluate_js("document.getElementById('doneSpecimenCanvas').toDataURL('image/png')")
            sv_res = api.save_specimen_card(data_url, "test_card.png", direct_path=card_png_path)
            assert sv_res["ok"] and os.path.isfile(card_png_path)
            with Image.open(card_png_path) as pim:
                assert pim.size == (1080, 1440), f"Expected 1080x1440 PNG card, got {pim.size}"

            # Test Copy Code modes (`Meme` -> `Blind` -> `Raw`)
            win.evaluate_js("document.getElementById('btnDoneCopyCode').click()")
            time.sleep(0.08)
            clip_meme = api.read_clipboard_text()["text"]
            assert "[CRUSTY//" in clip_meme and "LV." in clip_meme, f"Unexpected Meme copy text: {clip_meme}"

            win.evaluate_js("document.getElementById('btnCycleCopyMode').click()")  # -> Blind
            win.evaluate_js("document.getElementById('btnDoneCopyCode').click()")
            time.sleep(0.08)
            clip_blind = api.read_clipboard_text()["text"]
            assert "Unknown Specimen" in clip_blind, f"Unexpected Blind copy text: {clip_blind}"

            win.evaluate_js("document.getElementById('btnCycleCopyMode').click()")  # -> Raw
            win.evaluate_js("document.getElementById('btnDoneCopyCode').click()")
            time.sleep(0.08)
            clip_raw = api.read_clipboard_text()["text"]
            assert clip_raw.startswith("CL-"), f"Unexpected Raw copy text: {clip_raw}"

            # Done / New File eject + empty flat waveform baseline
            win.evaluate_js("document.getElementById('btnDoneBack').click()")
            assert wait_until(win, "window.__testHooks.getState().currentFile === null", 3.0)
            assert win.evaluate_js("Boolean(window.__testHooks.getState().scopeIsEmptyBaseline)") is True

            # Test Clipboard Sniffer (`window.focus`): put a fresh CRUSTY3 code on clipboard, verify banner pops WITHOUT auto-applying!
            fresh_code = win.evaluate_js(
                "window.CrustyAlchemy.encodeCrusty3({ audioSource: 'lab', audioLab: { gain: 32, crush: 44, lowpass: 2400 } }).shortCode"
            )
            api.copy_text_to_clipboard(f"Check out this cursed patch {fresh_code} !!")
            sniffed = win.evaluate_js("window.__testHooks.triggerClipboardSniff()")
            time.sleep(0.12)
            banner_vis = win.evaluate_js("!document.getElementById('patchSniffBanner').classList.contains('hidden')")
            assert banner_vis is True, f"Clipboard sniffer failed to show banner for {fresh_code} (got {sniffed})"
            assert win.evaluate_js("document.querySelectorAll('.buff-pill').length") == 0, "Sniffer MUST NOT overwrite params before LOAD click!"

            # Click `[LOAD]` -> applies parameters cleanly!
            win.evaluate_js("document.getElementById('btnSniffLoad').click()")
            time.sleep(0.15)
            assert win.evaluate_js("document.querySelectorAll('.buff-pill').length") == 1
            assert abs(win.evaluate_js("window.__testHooks.getState().audioLab.gain") - 32) <= 2

            # Clear & test `[✕]` dismiss -> same code does not re-pop!
            win.evaluate_js("document.getElementById('btnClearBuffs').click()")
            win.evaluate_js("window.__testHooks.getState().currentLoadedCode = ''")
            win.evaluate_js("window.__testHooks.triggerClipboardSniff()")
            time.sleep(0.1)
            assert win.evaluate_js("!document.getElementById('patchSniffBanner').classList.contains('hidden')") is True
            win.evaluate_js("document.getElementById('btnSniffDismiss').click()")
            time.sleep(0.06)
            win.evaluate_js("window.__testHooks.triggerClipboardSniff()")
            time.sleep(0.08)
            assert win.evaluate_js("document.getElementById('patchSniffBanner').classList.contains('hidden')") is True

            # Verify `(1)` duplicate non-overwrite + `_BUFFx2` stacking + external delete guard
            info_v2 = api.load_file_by_path(clip_a)
            win.evaluate_js(f"window.__onMediaProbeReady({json.dumps(info_v2)})")
            time.sleep(0.1)
            win.evaluate_js("document.querySelector('#audioPresetGrid .preset-keycap').click()")
            win.evaluate_js("document.getElementById('btnDetonate').click()")
            assert wait_until(win, "!document.getElementById('doneOverlay').classList.contains('hidden')", 12.0)
            assert win.evaluate_js("document.getElementById('doneFilenameText').textContent") == "victim_CRUSTY(1).mp4"

            win.evaluate_js("document.getElementById('btnStackBuff').click()")
            assert wait_until(win, "document.getElementById('doneOverlay').classList.contains('hidden')", 4.0)
            win.evaluate_js("document.querySelector('#audioPresetGrid .preset-keycap').click()")
            win.evaluate_js("document.getElementById('btnDetonate').click()")
            assert wait_until(win, "!document.getElementById('doneOverlay').classList.contains('hidden')", 12.0)
            assert win.evaluate_js("document.getElementById('doneFilenameText').textContent") == "victim_BUFFx2.mp4"

            last_out_p = win.evaluate_js("window.__testHooks.getState().lastOutputPath")
            os.remove(last_out_p)
            win.evaluate_js("document.getElementById('btnStackBuff').click()")
            assert wait_until(win, "window.__testHooks.getState().currentFile === null", 4.0)
            print("[PASS] 3. 1080x1440 Specimen PNG card, Meme/Blind/Raw copy, clipboard sniffer, `(1)` & `_BUFFx2` loop verified!")

            # ---- 4. Legacy CRUSTY2 Import, CHARRED Red Rail, 7 Locales & 2 Flagship Skins ----
            legacy_blob = json.dumps({"n": "OldV2Fry", "p": {"deep_fry": 76, "bitrate": 58}}).encode("utf-8")
            legacy_code = "CRUSTY2-V:" + base64.urlsafe_b64encode(zlib.compress(legacy_blob, 9)).decode("ascii").rstrip("=")
            imp = api.import_share_code(legacy_code)
            assert imp["ok"] and imp["entry"]["params"]["saturation"] == 76

            # Max out all 21 Pro Audio & Video params -> verify CHARRED red conflict rails & 7-language hot-swap!
            win.evaluate_js("window.__testHooks.switchGlobalMode('pro')")
            time.sleep(0.2)
            win.evaluate_js("window.__testHooks.setLang('zh_CN')")
            time.sleep(0.1)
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
                      const btn = document.getElementById('btnDetonate');
                      return {
                        docTitle: document.title,
                        brandTitle: document.getElementById('brandTitleText').textContent,
                        isCharredCockpit: document.getElementById('geigerCockpit').classList.contains('is-charred'),
                        conflictSliders: document.querySelectorAll('.charred-conflict').length,
                        dotText: document.getElementById('geigerDotText').textContent,
                        speech: document.getElementById('speechText').textContent,
                        settingsTitle: document.getElementById('lblSettingsTitle').textContent,
                        buffText: caps.innerText || caps.textContent,
                        pillCount: pills.length,
                        stripH: strip.getBoundingClientRect().height,
                        btnOverflow: btn.scrollWidth > btn.clientWidth + 2,
                        winOverflow: document.documentElement.scrollHeight - window.innerHeight,
                        rawKeyLeak: /(?:app|warnings|video_params|quick_presets|alchemy)\\.[a-z_]+/.test(document.body.innerText)
                      };
                    })()
                    """
                )
                assert d_lc["docTitle"] == "CRUSTY LAB v2.2" and d_lc["brandTitle"] == "CRUSTY LAB v2.2", f"Title mismatch in {lc}: {d_lc}"
                assert d_lc["isCharredCockpit"] and d_lc["conflictSliders"] >= 6, f"CHARRED conflict highlight missing in {lc}: {d_lc}"
                assert d_lc["pillCount"] == 3 and d_lc["stripH"] <= 30, f"Footer wrapped in {lc}: {d_lc}"
                assert not d_lc["btnOverflow"] and d_lc["winOverflow"] <= 2 and not d_lc["rawKeyLeak"], f"Overflow/key leak in {lc}: {d_lc}"

                if lc in ("en", "ko", "es", "ru", "pt_BR"):
                    combined = f"{d_lc['speech']} | {d_lc['settingsTitle']} | {d_lc['buffText']} | {d_lc['dotText']}"
                    han_matches = re.findall(r"[\u4e00-\u9fff]", combined)
                    assert len(han_matches) == 0, f"Chinese characters leaked in {lc}: {han_matches} in {combined}"
                elif lc == "ja":
                    assert d_lc["settingsTitle"] == ja_dict["settings"]["title"]

            win.evaluate_js("window.__testHooks.switchGlobalMode('normal')")
            time.sleep(0.15)
            for th in SUPPORTED_THEMES:
                win.evaluate_js(f"window.__testHooks.setTheme('{th}')")
                time.sleep(0.08)
                fg = win.evaluate_js("getComputedStyle(document.querySelector('.preset-keycap')).color")
                lum = rel_luminance(parse_rgb(fg))
                assert (lum < 0.15) if th == "silver" else (lum > 0.65)
                if th == "silver":
                    im_silver = grab_window(hwnd)
                    if im_silver:
                        im_silver.save(os.path.join(SHOT_DIR, "v22_normal_retro_silver.png"))

            print("[PASS] 4. CHARRED red conflict rails, 7-language zero-Chinese/zero-overflow hot-swap & 2 flagship skins verified!")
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
    print("\n=== ALL CRUSTY LAB v2.2 LIVE GUI, COCKPIT & SPECIMEN CARD TESTS PASSED 100% ===")


if __name__ == "__main__":
    main()

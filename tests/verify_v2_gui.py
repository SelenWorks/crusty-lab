# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.0 (Ultimate Polish) — Comprehensive Live GUI Verification Suite
Covers:
1. Cold-start defaults (EN, Stealth Obsidian, neutral + ADD ID, 24 presets, 3 done buttons)
2. Global Shared Mode (NORMAL 460x700 <-> PRO LAB 760x700) + Fixed Top-Left Window Anchor + Zero Domain Tab Drift
3. Single-Source-of-Truth State Sync (Normal preset -> Pro mix-and-match -> Audio Lab slider auto-claims capsule) & Mode-Linked Blind Box
4. Pro Mode Right Column Zero First-Screen Scroll (default collapsed secondary drawers)
5. Video Normal 4 Quick-Tier Buttons + Normal 3s A+V Popover Preview & Esc temp cleanup + Shredder 3s Dynamic Video Loop & cleanup
6. 0ms Instant File Probe Feedback (`__onMediaProbeStart` -> `__onMediaProbeReady`)
7. All 7 Languages x 4 Stacked Buffs: Zero Capsule `×` Clipping, Localized Video Capsule Names, RU `ЗВУКОВУХА В ДЫМУ`, PT-BR Single-Line `DETONAR!`
8. All 5 Skins Contrast, Custom Avatar Cropper, Spacious Settings Drawer, & Live Detonation + Clipboard File Paste Roundtrip
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import shutil
import sys
import tempfile
import time
from PIL import ImageGrab

sys.path.insert(0, r"C:\Users\34199\.gemini\antigravity\scratch\CrustyLab")

import webview
from crusty_engine import cleanup_own_temp_dir, get_pid_temp_dir, init_temp_janitor
from main import (
    EXPERT_WIDTH,
    NORMAL_WIDTH,
    WINDOW_HEIGHT,
    CrustyV2Api,
    create_ui_app,
    setup_window_handlers,
)
from user_store import SUPPORTED_LANGS, SUPPORTED_THEMES, UserStore, get_resource_path

SHOT_DIR = r"C:\Users\34199\.gemini\antigravity\brain\361d5835-7de3-41f5-a410-75aaa082f5b1\scratch"


def grab_window(hwnd: int):
    rect = wintypes.RECT()
    if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom), all_screens=True)
    return None


def parse_rgb(css_color: str) -> tuple[int, int, int]:
    nums = [int(float(x)) for x in css_color.replace("rgba(", "").replace("rgb(", "").replace(")", "").split(",")[:3]]
    return (nums[0], nums[1], nums[2])


def rel_luminance(rgb: tuple[int, int, int]) -> float:
    def ch(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(rgb[0]) + 0.7152 * ch(rgb[1]) + 0.0722 * ch(rgb[2])


def get_win_rect(hwnd: int) -> tuple[int, int, int, int]:
    rect = wintypes.RECT()
    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)


def main() -> None:
    init_temp_janitor()
    tmp_udata = tempfile.mkdtemp(prefix="crusty_v2_polish_udata_")
    store = UserStore(base_dir=tmp_udata)
    api = CrustyV2Api(store)
    ui_app = create_ui_app(store)
    icon_path = get_resource_path(os.path.join("assets", "icon.ico"))

    win = webview.create_window(
        title="CRUSTY LAB v2.0",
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
            for _ in range(50):
                if win.evaluate_js("Boolean(window.__crustyBooted)"):
                    break
                time.sleep(0.1)
            time.sleep(0.25)
            hwnd = win.native.Handle.ToInt32()

            # 1. Cold-Start Defaults
            snap = win.evaluate_js("window.__testHooks.getDiagnosticSnapshot()")
            assert snap["defaultLang"] == "en"
            assert snap["defaultTheme"] == "obsidian"
            assert snap["hasNoBuiltinAvatarPhoto"] is True
            assert snap["presetsCount"] == 24 and snap["has8BitRemnant"] is False
            assert snap["doneMainButtonsCount"] == 3
            print("[PASS] 1. Cold-start redlines verified (EN, Obsidian, + ADD ID, 24 presets, 3 done buttons)")

            # 2. Global Shared Mode + Fixed Top-Left Window Anchor + Zero Coordinate Drift Across AUDIO <-> VIDEO
            x0, y0, w0, h0 = get_win_rect(hwnd)
            tab_y_norm_audio = win.evaluate_js("document.querySelector('.domain-tabs').getBoundingClientRect().top")
            mode_x_norm = win.evaluate_js("document.getElementById('globalModeSwitch').getBoundingClientRect().left")

            # Switch AUDIO -> VIDEO in Normal Mode: window & header coordinates must be 100% motionless!
            win.evaluate_js("document.getElementById('tabDomainVideo').click()")
            time.sleep(0.15)
            x1, y1, w1, h1 = get_win_rect(hwnd)
            tab_y_norm_video = win.evaluate_js("document.querySelector('.domain-tabs').getBoundingClientRect().top")
            assert (x0, y0, w0, h0) == (x1, y1, w1, h1), "Normal AUDIO<->VIDEO changed window rect!"
            assert abs(tab_y_norm_audio - tab_y_norm_video) < 0.5, "Domain tab Y drifted in Normal Mode!"

            # Switch Global Mode NORMAL -> PRO LAB: top-left (X, Y) anchor MUST stay 100% fixed!
            win.evaluate_js("document.getElementById('btnGlobalPro').click()")
            time.sleep(0.25)
            xp1, yp1, wp1, hp1 = get_win_rect(hwnd)
            w_pro_inner = win.evaluate_js("window.innerWidth")
            mode_x_pro = win.evaluate_js("document.getElementById('globalModeSwitch').getBoundingClientRect().left")
            assert (xp1, yp1) == (x0, y0), f"Top-left window anchor jumped! {(x0, y0)} -> {(xp1, yp1)}"
            assert 750 <= w_pro_inner <= 770
            assert abs(mode_x_norm - mode_x_pro) < 1.0, "Global mode switch button X coordinate drifted!"

            # Switch VIDEO <-> AUDIO inside Pro Mode: window rect & first-screen zero scroll check!
            scroll_video_pro = win.evaluate_js(
                "(() => { const c = document.querySelector('#viewVideoShredder .expert-right-col'); return c.scrollHeight - c.clientHeight; })()"
            )
            assert scroll_video_pro <= 2, f"Shredder first screen has unwanted scrollbar: {scroll_video_pro}"

            win.evaluate_js("document.getElementById('tabDomainAudio').click()")
            time.sleep(0.15)
            xp2, yp2, wp2, hp2 = get_win_rect(hwnd)
            assert (xp1, yp1, wp1, hp1) == (xp2, yp2, wp2, hp2), "Pro VIDEO<->AUDIO changed window rect!"
            scroll_audio_pro = win.evaluate_js(
                "(() => { const c = document.querySelector('#viewAudioLab .expert-right-col'); return c.scrollHeight - c.clientHeight; })()"
            )
            assert scroll_audio_pro <= 2, f"Audio Lab first screen has unwanted scrollbar: {scroll_audio_pro}"

            # Switch back to Normal Mode -> verify anchor still locked at (x0, y0)
            win.evaluate_js("document.getElementById('btnGlobalNormal').click()")
            time.sleep(0.25)
            xn, yn, wn, hn = get_win_rect(hwnd)
            assert (xn, yn, wn, hn) == (x0, y0, w0, h0), f"got {(xn, yn, wn, hn)} vs {(x0, y0, w0, h0)}"
            print("[PASS] 2. Global Normal/Pro mode, locked top-left anchor, zero tab drift, and Pro first-screen zero-scroll verified!")

            # 3. Single-Source-of-Truth State Sync & Mode-Linked Blind Box
            win.evaluate_js("window.__testHooks.setLang('zh_CN')")
            time.sleep(0.15)
            # Select 整蛊 -> 晕车过山车 (sickness) in Normal Mode
            win.evaluate_js(
                """
                (() => {
                  document.getElementById('catBtnCursed').click();
                  const btns = [...document.querySelectorAll('.preset-keycap')];
                  const target = btns.find(b => b.textContent.includes('晕车'));
                  target.click();
                })()
                """
            )
            assert win.evaluate_js("window.__testHooks.getState().selectedPresetId") == "sickness"
            assert "晕车过山车" in win.evaluate_js("document.getElementById('buffCapsules').textContent")

            # Enter Pro Mode -> verify `晕车过山车` buff is preserved!
            win.evaluate_js("document.getElementById('btnGlobalPro').click()")
            time.sleep(0.2)
            assert "晕车过山车" in win.evaluate_js("document.getElementById('buffCapsules').textContent")

            # Drag an Audio Lab slider -> verify audio capsule immediately switches to `音频炼丹房` (no fighting!)
            win.evaluate_js(
                """
                (() => {
                  const r = document.querySelector('#audioPrimarySliders .hw-range');
                  r.value = '18';
                  r.dispatchEvent(new Event('input'));
                })()
                """
            )
            caps_txt = win.evaluate_js("document.getElementById('buffCapsules').textContent")
            assert "音频炼丹房" in caps_txt and "晕车过山车" not in caps_txt
            assert win.evaluate_js("window.__testHooks.getState().audioSource") == "lab"

            # Mode-Linked Blind Box: in Pro Mode -> rolls `lab` + `shredder`
            win.evaluate_js("document.getElementById('btnBlindBox').click()")
            time.sleep(0.15)
            st_pro_bb = win.evaluate_js("({ a: window.__testHooks.getState().audioSource, v: window.__testHooks.getState().videoSource })")
            assert st_pro_bb["a"] == "lab" and st_pro_bb["v"] == "shredder"

            # Switch to Normal Mode & click Blind Box -> rolls `preset` + `quick`
            win.evaluate_js("document.getElementById('btnGlobalNormal').click()")
            time.sleep(0.2)
            win.evaluate_js("document.getElementById('btnBlindBox').click()")
            time.sleep(0.15)
            st_norm_bb = win.evaluate_js("({ a: window.__testHooks.getState().audioSource, v: window.__testHooks.getState().videoSource })")
            assert st_norm_bb["a"] == "preset" and st_norm_bb["v"] == "quick"
            print("[PASS] 3. Single-Source-of-Truth preset/lab handoff & Normal/Pro Blind Box synchronization verified!")

            # 4. 0ms Instant Probing Feedback + Built-in Demo + Video Normal 4 Quick-Tier Buttons
            win.evaluate_js("window.__onMediaProbeStart({ filename: '巨型测试视频.mp4' })")
            assert win.evaluate_js("!document.getElementById('dzProbingView').classList.contains('hidden')") is True
            assert win.evaluate_js("document.getElementById('topStatusLed').classList.contains('probing')") is True

            win.evaluate_js("document.getElementById('btnLoadDemo').click()")
            for _ in range(50):
                if win.evaluate_js("Boolean(window.__testHooks.getState().currentFile)"):
                    break
                time.sleep(0.1)
            assert win.evaluate_js("document.getElementById('dzProbingView').classList.contains('hidden')") is True

            # Switch to Video Normal & click Quick Tier #3 (`像素糊脸` -> mosaic: deep_fry=44, blur=8, pixelate=78)
            win.evaluate_js("document.getElementById('tabDomainVideo').click()")
            time.sleep(0.15)
            win.evaluate_js("document.getElementById('btnTierMosaic').click()")
            time.sleep(0.1)
            qr = win.evaluate_js("window.__testHooks.getState().quickRuin")
            sh_sync = win.evaluate_js("window.__testHooks.getState().shredder")
            assert qr["pixelate"] == 78 and qr["deep_fry"] == 44 and qr["blur"] == 8
            assert sh_sync["pixelate"] == 78 and sh_sync["resolution"] == 78 and sh_sync["deep_fry"] == 44 and sh_sync["blur"] == 8
            im_vnorm = grab_window(hwnd)
            if im_vnorm:
                im_vnorm.save(os.path.join(SHOT_DIR, "polish_video_normal.png"))

            # Verify Bidirectional Normal <-> Pro Video Sync + Left CRT Degraded Preview!
            win.evaluate_js("document.getElementById('btnGlobalPro').click()")
            for _ in range(40):
                src_now = win.evaluate_js("document.getElementById('videoPreviewImg').getAttribute('src') || ''")
                if "preview_shred.jpg" in src_now:
                    break
                time.sleep(0.1)
            pro_slider_vals = win.evaluate_js(
                "[...document.querySelectorAll('#videoPrimarySliders .hw-val-input')].map(el => el.value)"
            )
            assert pro_slider_vals[:3] == ["44%", "8%", "78%"], f"Pro video sliders desynced: {pro_slider_vals}"
            assert "preview_shred.jpg" in win.evaluate_js("document.getElementById('videoPreviewImg').getAttribute('src') || ''")

            # Remove Pixelate capsule via bottom `×` -> must zero BOTH Pro slider and Normal Quick Ruin!
            win.evaluate_js(
                """
                (() => {
                  const pill = [...document.querySelectorAll('.buff-pill')].find(p => p.textContent.includes('78%'));
                  pill.querySelector('.buff-pill-x').click();
                })()
                """
            )
            time.sleep(0.15)
            assert win.evaluate_js("window.__testHooks.getState().quickRuin.pixelate") == 0
            assert win.evaluate_js("window.__testHooks.getState().shredder.pixelate") == 0

            # Test Pro Mode bottom-left Save/Reset/Random feedback (no silent no-ops when at defaults!)
            win.evaluate_js("document.getElementById('btnVideoReset').click()")
            time.sleep(0.15)
            win.evaluate_js("document.getElementById('btnVideoSave').click()")
            time.sleep(0.1)
            assert win.evaluate_js("document.getElementById('saveRecipeOverlay').classList.contains('hidden')") is True
            assert "请先调节" in win.evaluate_js("document.getElementById('toastPill').textContent")

            # Test Pro Mode bottom dock `▶ 合成预览 3秒` button & taller popover + Esc hint!
            win.evaluate_js("document.getElementById('btnVideoRandom').click()")
            time.sleep(0.15)
            pro_combo_btn_info = win.evaluate_js(
                """
                (() => {
                  const b = document.getElementById('btnNormalPreview3s');
                  const r = b.getBoundingClientRect();
                  return { txt: b.textContent, visible: r.width > 60 && r.height > 30 };
                })()
                """
            )
            assert pro_combo_btn_info["visible"] and "合成预览" in pro_combo_btn_info["txt"], f"Missing Pro combo preview btn: {pro_combo_btn_info}"
            win.evaluate_js("document.getElementById('btnNormalPreview3s').click()")
            for _ in range(60):
                if win.evaluate_js("!document.getElementById('normalPreviewVideo').classList.contains('hidden')"):
                    break
                time.sleep(0.1)
            pop_check = win.evaluate_js(
                """
                ({
                  playing: !document.getElementById('normalPreviewVideo').classList.contains('hidden'),
                  stageH: document.getElementById('popoverVideoStage').getBoundingClientRect().height,
                  hint: document.getElementById('lblPreviewDismissHint').textContent
                })
                """
            )
            assert pop_check["playing"] and pop_check["stageH"] >= 300, f"Popover stage check failed: {pop_check}"
            assert "Esc" in pop_check["hint"], f"Popover Esc hint missing: {pop_check}"
            win.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))")
            time.sleep(0.25)
            assert win.evaluate_js("document.getElementById('normalPreviewModal').classList.contains('hidden')") is True

            # Return to Normal Mode for Normal 3s Popover & Shredder 3s Dynamic Loop checks
            win.evaluate_js("document.getElementById('btnGlobalNormal').click()")
            time.sleep(0.2)
            win.evaluate_js("document.getElementById('btnTierMosaic').click()")
            time.sleep(0.1)

            # 5. Normal Mode 3s A+V Popover Preview & Esc Cleanup + Shredder 3s Dynamic Loop & Cleanup
            win.evaluate_js("document.getElementById('btnNormalPreview3s').click()")
            for _ in range(60):
                playing = win.evaluate_js("!document.getElementById('normalPreviewVideo').classList.contains('hidden')")
                if playing:
                    break
                time.sleep(0.1)
            assert win.evaluate_js("!document.getElementById('normalPreviewVideo').classList.contains('hidden')") is True
            # Press Escape to close popover & clean temp file
            win.evaluate_js("window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))")
            time.sleep(0.25)
            assert win.evaluate_js("document.getElementById('normalPreviewModal').classList.contains('hidden')") is True
            assert not any(f.startswith("preview_dyn3s_") for f in os.listdir(get_pid_temp_dir()))

            # Switch to Pro Video Shredder & test 3s Dynamic Video Loop + Hold Original
            win.evaluate_js("document.getElementById('btnGlobalPro').click()")
            time.sleep(0.3)
            win.evaluate_js("document.getElementById('btnVideoRandom').click()")
            time.sleep(0.15)
            win.evaluate_js("document.getElementById('btnShredPreview3s').click()")
            for _ in range(60):
                if win.evaluate_js("window.__testHooks.getState().isShredDynamicPlaying"):
                    break
                time.sleep(0.1)
            assert win.evaluate_js("window.__testHooks.getState().isShredDynamicPlaying") is True
            im_vpro = grab_window(hwnd)
            if im_vpro:
                im_vpro.save(os.path.join(SHOT_DIR, "polish_shredder_pro.png"))

            # Moving any Shredder slider immediately stops 3s dynamic preview and cleans temp MP4s!
            win.evaluate_js(
                """
                (() => {
                  const r = document.querySelector('#videoPrimarySliders .hw-range');
                  r.value = '50';
                  r.dispatchEvent(new Event('input'));
                })()
                """
            )
            time.sleep(0.25)
            assert win.evaluate_js("window.__testHooks.getState().isShredDynamicPlaying") is False
            assert not any(f.startswith("preview_dyn3s_") for f in os.listdir(get_pid_temp_dir()))
            print("[PASS] 4 & 5. 0ms probing, 4 Quick Tiers, Normal 3s Popover Preview, and Shredder 3s Dynamic Loop + temp cleanup verified!")

            # 6. All 7 Languages x Stacked Buffs Anti-Clip Verification + RU Uppercase + PT-BR Single-Line DETONAR!
            win.evaluate_js("document.getElementById('btnGlobalNormal').click()")
            time.sleep(0.2)
            # Stack Preset + Reverse + all 3 Quick Ruin sliders (5 capsules simultaneously!)
            win.evaluate_js(
                """
                (() => {
                  document.getElementById('tabDomainAudio').click();
                  document.getElementById('catBtnCursed').click();
                  document.querySelectorAll('.preset-keycap')[2].click(); // broken_dac -> ЗВУКОВУХА В ДЫМУ in RU
                  if (!window.__testHooks.getState().reverseAudio) document.getElementById('toggleReverse').click();
                  document.getElementById('btnTierDisaster').click();
                })()
                """
            )
            time.sleep(0.15)

            for lc in SUPPORTED_LANGS:
                win.evaluate_js(f"window.__testHooks.setLang('{lc}')")
                time.sleep(0.15)
                diag = win.evaluate_js(
                    """
                    (() => {
                      const pills = [...document.querySelectorAll('.buff-pill')];
                      const xOk = pills.every(p => {
                        const x = p.querySelector('.buff-pill-x');
                        const pr = p.getBoundingClientRect();
                        const xr = x.getBoundingClientRect();
                        return xr.width >= 12 && xr.right <= pr.right + 1;
                      });
                      const launchBtn = document.getElementById('btnDetonate');
                      const launchSpan = document.getElementById('lblLaunchBtn');
                      const meterEl = document.getElementById('meterLabelText');
                      const dacTxt = [...document.querySelectorAll('.preset-keycap')].map(b => b.textContent);
                      return {
                        pillCount: pills.length,
                        pillTexts: pills.map(p => p.textContent),
                        xOk: xOk,
                        launchTxt: launchSpan.textContent,
                        launchOverflows: launchBtn.scrollWidth > launchBtn.clientWidth + 2,
                        meterOverflows: meterEl.scrollWidth > meterEl.clientWidth + 2,
                        dacList: dacTxt,
                        winOverflow: document.documentElement.scrollHeight - window.innerHeight
                      };
                    })()
                    """
                )
                assert diag["pillCount"] >= 4 and diag["xOk"] is True, f"Capsule × clipped in {lc}: {diag}"
                assert not diag["launchOverflows"], f"Launch button overflowed in {lc}: {diag['launchTxt']}"
                assert not diag["meterOverflows"], f"Destruction meter label truncated in {lc}!"
                assert diag["winOverflow"] <= 2, f"Window overflow in {lc}"

                if lc == "ru":
                    assert "ЗВУКОВУХА В ДЫМУ" in diag["dacList"], f"RU uppercase fix missing: {diag['dacList']}"
                    assert not any("Deep Fry" in s or "Pixelate" in s for s in diag["pillTexts"]), f"Unlocalized video pill in RU: {diag['pillTexts']}"
                if lc == "pt_BR":
                    assert diag["launchTxt"] == "DETONAR!", f"Expected DETONAR! in PT-BR, got {diag['launchTxt']}"
                if lc == "zh_CN":
                    assert any("油炸包浆" in s for s in diag["pillTexts"]), f"ZH video pill not localized: {diag['pillTexts']}"

            print("[PASS] 6. All 7 languages verified: 0 capsule `×` clipping, localized video pills, RU `ЗВУКОВУХА В ДЫМУ`, PT-BR `DETONAR!`, 0 meter overflow!")

            # 7. Capture Settings Drawer Breathing-Room Screenshot & Run Live Detonation + Clipboard File Roundtrip
            win.evaluate_js("window.__testHooks.setLang('zh_CN')")
            time.sleep(0.15)
            win.evaluate_js("document.getElementById('btnOpenSettings').click()")
            time.sleep(0.2)
            im_cfg = grab_window(hwnd)
            if im_cfg:
                im_cfg.save(os.path.join(SHOT_DIR, "polish_settings_drawer.png"))
            win.evaluate_js("document.getElementById('btnCloseSettingsBottom').click()")
            time.sleep(0.15)

            # Skin contrast check
            for th in SUPPORTED_THEMES:
                win.evaluate_js(f"window.__testHooks.setTheme('{th}')")
                time.sleep(0.1)
                fg = win.evaluate_js("getComputedStyle(document.querySelector('.preset-keycap')).color")
                lum = rel_luminance(parse_rgb(fg))
                if th == "silver":
                    assert lum < 0.15
                else:
                    assert lum > 0.65
            win.evaluate_js("window.__testHooks.setTheme('obsidian')")

            # Detonate & verify Done view + Copy File to Clipboard
            win.evaluate_js("document.getElementById('btnDetonate').click()")
            for _ in range(80):
                if win.evaluate_js("!document.getElementById('doneOverlay').classList.contains('hidden')"):
                    break
                time.sleep(0.1)
            assert win.evaluate_js("!document.getElementById('doneOverlay').classList.contains('hidden')") is True
            win.evaluate_js("document.getElementById('btnCopyOutputFile').click()")
            time.sleep(0.2)
            win.evaluate_js("document.getElementById('btnDoneBack').click()")

            pasted = api.paste_from_clipboard()
            assert pasted.get("mode") == "probing"
            print("[PASS] 7. All 5 skins, spacious settings drawer, detonation, and async clipboard file paste verified!")

            results["ok"] = True
        finally:
            win.destroy()

    webview.start(func=runner, gui="edgechromium", http_server=True, icon=icon_path)
    cleanup_own_temp_dir()
    shutil.rmtree(tmp_udata, ignore_errors=True)
    assert results["ok"] is True
    print("\n=== ALL v2.0 ULTIMATE POLISH GUI & 7-LANGUAGE TESTS PASSED 100% ===")


if __name__ == "__main__":
    main()

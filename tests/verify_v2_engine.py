# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.0 — Section 8.A Full Automated Engine, Filter, Rotation, Faststart & Boundary Test Suite
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, r"C:\Users\34199\.gemini\antigravity\scratch\CrustyLab")

from crusty_engine import (
    AUDIO_PRESETS,
    PreviewController,
    RenderController,
    build_video_ruin_filters,
    find_binaries,
    generate_builtin_demo_clip,
    get_pid_temp_dir,
    init_temp_janitor,
    inspect_input_file,
    render_audio_preview_3s,
    render_video_preview_frame,
)
from user_store import UserStore, decode_share_code, encode_share_code


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def check_mp4_faststart(path: str) -> bool:
    """Parse top-level ISO BMFF atoms to verify `moov` appears BEFORE `mdat`."""
    moov_pos = None
    mdat_pos = None
    size = os.path.getsize(path)
    pos = 0
    with open(path, "rb") as fp:
        while pos + 8 <= size:
            fp.seek(pos)
            hdr = fp.read(8)
            if len(hdr) < 8:
                break
            box_size, box_type = struct.unpack(">I4s", hdr)
            bname = box_type.decode("latin1", errors="ignore")
            if bname == "moov" and moov_pos is None:
                moov_pos = pos
            elif bname == "mdat" and mdat_pos is None:
                mdat_pos = pos
            if box_size == 1:
                ext = fp.read(8)
                if len(ext) < 8:
                    break
                box_size = struct.unpack(">Q", ext)[0]
            elif box_size == 0:
                break
            if box_size < 8:
                break
            pos += box_size
    return moov_pos is not None and mdat_pos is not None and moov_pos < mdat_pos


def main() -> None:
    init_temp_janitor()
    bins = find_binaries()
    assert bins["ready"] and bins["ffmpeg"] and bins["ffprobe"], "FFmpeg & FFprobe required"
    ff = bins["ffmpeg"]

    # Redline static check: NO 8-bit preset, strictly 24 presets, NO overdrive filter anywhere
    assert len(AUDIO_PRESETS) == 24, f"Expected 24 presets, got {len(AUDIO_PRESETS)}"
    for p in AUDIO_PRESETS:
        assert "8bit" not in p["id"] and "bit8" not in p["id"], "8-bit preset must be permanently deleted!"
        assert "overdrive" not in p["af_tpl"], "overdrive filter is strictly forbidden!"
    ruin_list = [p for p in AUDIO_PRESETS if p["category"] == "ruin"]
    assert len(ruin_list) == 6, f"RUIN category must have strictly 6 presets, got {len(ruin_list)}"

    # Verify 100% key schema alignment across all 7 locale JSON files
    locales_dir = r"C:\Users\34199\.gemini\antigravity\scratch\CrustyLab\locales"
    locale_files = sorted(f for f in os.listdir(locales_dir) if f.endswith(".json"))
    assert len(locale_files) == 7, f"Expected 7 locale JSON files, found {locale_files}"

    def _flatten_keys(obj: dict, prefix: str = "") -> set[str]:
        keys: set[str] = set()
        for k, v in obj.items():
            full = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                keys |= _flatten_keys(v, full)
            else:
                keys.add(full)
        return keys

    with open(os.path.join(locales_dir, "en.json"), "r", encoding="utf-8") as fp:
        en_keys = _flatten_keys(json.load(fp))
    for lf in locale_files:
        with open(os.path.join(locales_dir, lf), "r", encoding="utf-8") as fp:
            lk = _flatten_keys(json.load(fp))
        diff = lk ^ en_keys
        assert not diff, f"Locale key mismatch in {lf}: {diff}"
    print(f"[PASS] Redline static check: 24 presets, 6 RUIN presets, 0 8-bit, 0 overdrive, 7 locales x {len(en_keys)} keys 100% aligned!")

    tmp_root = tempfile.mkdtemp(prefix="crusty_v2_qa_")
    try:
        work_dir = os.path.join(tmp_root, "测试 目录 (1)")
        os.makedirs(work_dir, exist_ok=True)

        # ① Standard 1080p MP4 with audio
        mp4_1080 = os.path.join(work_dir, "测试 视频 (1).mp4")
        subprocess.run(
            [
                ff, "-y",
                "-f", "lavfi", "-i", "testsrc2=duration=1.2:size=1920x1080:rate=24",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.2",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", mp4_1080,
            ],
            check=True, capture_output=True,
        )
        orig_1080_hash = sha256_file(mp4_1080)

        # ② Silent MP4 (NO audio track)
        mp4_silent = os.path.join(work_dir, "静音 视频 (1).mp4")
        subprocess.run(
            [
                ff, "-y",
                "-f", "lavfi", "-i", "testsrc2=duration=1.0:size=640x360:rate=24",
                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                mp4_silent,
            ],
            check=True, capture_output=True,
        )

        # ③ Portrait MP4 with rotate=90 displaymatrix metadata (raw 1920x1080 + rotation 90 -> upright 1080x1920)
        mp4_rot90 = os.path.join(work_dir, "竖屏 手机 (1).mp4")
        subprocess.run(
            [ff, "-y", "-display_rotation:v:0", "90", "-i", mp4_1080, "-c", "copy", mp4_rot90],
            check=True, capture_output=True,
        )

        # ④ Pure audio MP3
        mp3_pure = os.path.join(work_dir, "纯音频 样本 (1).mp3")
        subprocess.run(
            [
                ff, "-y",
                "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=44100:duration=1.4",
                "-c:a", "libmp3lame", "-q:a", "2", mp3_pure,
            ],
            check=True, capture_output=True,
        )

        info_1080 = inspect_input_file(mp4_1080)
        info_silent = inspect_input_file(mp4_silent)
        info_rot90 = inspect_input_file(mp4_rot90)
        info_mp3 = inspect_input_file(mp3_pure)

        assert info_1080["ok"] and info_1080["width"] == 1920 and info_1080["height"] == 1080 and info_1080["has_audio"]
        assert info_silent["ok"] and info_silent["has_video"] and not info_silent["has_audio"]
        assert info_rot90["ok"] and info_rot90["width"] == 1080 and info_rot90["height"] == 1920
        assert info_mp3["ok"] and info_mp3["kind"] == "audio" and not info_mp3["has_video"]
        print("[PASS] 4 media samples generated & probed (1080p, silent, rotate=90->1080x1920, pure MP3)")

        rc = RenderController()
        out_preset_dir = os.path.join(tmp_root, "presets_out")
        os.makedirs(out_preset_dir, exist_ok=True)

        # 2. Run ALL 24 Audio Presets
        for p in AUDIO_PRESETS:
            res = rc.execute(
                media_info=info_1080,
                job_cfg={"audio_mode": "presets", "preset_id": p["id"]},
                custom_out_dir=out_preset_dir,
            )
            assert res.get("ok"), f"Preset {p['id']} failed: {res}"
            out_info = inspect_input_file(res["output_path"])
            assert out_info["ok"]

            # Verify pure-audio presets preserve exact original video stream (1920x1080, stream copy)
            if p["id"] in ("deep_fried", "thermonuclear", "nokia_3g"):
                assert res["video_codec"] == "copy", f"{p['id']} must NOT re-encode video!"
                assert out_info["width"] == 1920 and out_info["height"] == 1080

            # Verify chipmunk_15x & slowed_doom sync video + audio duration accurately while keeping 1080p
            if p["id"] == "chipmunk_15x":
                assert abs(out_info["duration"] - (1.2 / 1.5)) < 0.18, f"Chipmunk duration mismatch: {out_info['duration']}"
                assert out_info["width"] == 1920 and out_info["height"] == 1080
            if p["id"] == "slowed_doom":
                assert abs(out_info["duration"] - (1.2 / 0.65)) < 0.22, f"Slowed doom duration mismatch: {out_info['duration']}"
                assert out_info["width"] == 1920 and out_info["height"] == 1080

        print("[PASS] All 24 audio presets executed with exit code 0; pure-audio & time-sync rules verified!")

        # 3. Audio Lab Extreme Boundary Values Test
        extreme_cases = [
            {"gain": 60, "bass": 40, "pitch": 0.50, "speed": 0.50, "treble": 35, "crush": 100, "echo": 1000, "tremolo": 40, "pan": 15, "phase_flip": True},
            {"gain": 60, "bass": 40, "pitch": 2.00, "speed": 2.00, "treble": -30, "crush": 100, "echo": 1000, "tremolo": 40, "pan": 15, "phase_flip": True},
            {"gain": 30, "bass": 20, "pitch": 0.50, "speed": 2.00, "treble": 15, "crush": 50, "echo": 500, "tremolo": 12, "pan": 8, "phase_flip": True},
        ]
        for idx, lab_cfg in enumerate(extreme_cases):
            res = rc.execute(
                media_info=info_1080,
                job_cfg={
                    "audio_mode": "lab",
                    "audio_lab": lab_cfg,
                    "reverse_audio": True,
                    "reverse_video": True,
                },
                custom_out_dir=out_preset_dir,
            )
            assert res.get("ok"), f"Audio Lab extreme case #{idx} failed: {res}"
        print("[PASS] Audio Lab extreme max-out tests (+60dB/+40dB/0.5x..2.0x/all secondary + PhaseFlip + Reverse) passed!")

        # 4. Video Quick Ruin & Shredder + Portrait rotate=90 + faststart verification
        vf_blur, _ = build_video_ruin_filters("quick", {"deep_fry": 0, "blur": 80, "pixelate": 0}, None, 1080, 1920)
        assert any("flags=bilinear" in x and "boxblur=" in x for x in vf_blur)
        assert not any("flags=neighbor" in x for x in vf_blur), "Blur must NEVER use flags=neighbor!"

        vf_pix, _ = build_video_ruin_filters("quick", {"deep_fry": 0, "blur": 0, "pixelate": 85}, None, 1080, 1920)
        assert any("flags=neighbor" in x for x in vf_pix), "Pixelate MUST use flags=neighbor!"

        # Render portrait rotate=90 through Quick Ruin
        res_rot_quick = rc.execute(
            media_info=info_rot90,
            job_cfg={
                "audio_mode": "presets",
                "preset_id": "earrape",
                "video_mode": "quick",
                "quick_ruin": {"deep_fry": 70, "blur": 35, "pixelate": 65},
            },
            custom_out_dir=out_preset_dir,
        )
        assert res_rot_quick.get("ok"), f"Portrait Quick Ruin failed: {res_rot_quick}"
        out_rot_info = inspect_input_file(res_rot_quick["output_path"])
        assert out_rot_info["width"] == 1080 and out_rot_info["height"] == 1920, f"Portrait rotated sideways! {out_rot_info}"
        assert out_rot_info["rotation"] == 0, f"Stale rotation metadata not cleared: {out_rot_info['rotation']}"
        assert check_mp4_faststart(res_rot_quick["output_path"]), "MP4 missing faststart (moov before mdat)!"

        # Render full Shredder (all 6 sliders + Invert + Flip)
        res_shred = rc.execute(
            media_info=info_rot90,
            job_cfg={
                "audio_mode": "presets",
                "preset_id": None,
                "video_mode": "shredder",
                "shredder": {
                    "deep_fry": 80,
                    "bitrate": 85,
                    "fps_drop": 75,
                    "stretch": 40,
                    "hue": 145,
                    "glitch": 70,
                    "invert": True,
                    "flip": True,
                },
            },
            custom_out_dir=out_preset_dir,
        )
        assert res_shred.get("ok"), f"Full Shredder failed: {res_shred}"
        assert check_mp4_faststart(res_shred["output_path"]), "Shredder MP4 missing faststart!"
        print("[PASS] Quick Ruin, Full Shredder, Portrait rotate=90 upright preservation, and MP4 +faststart verified!")

        # 5. Foolproofing & Boundary Tests
        # 5a. Silent MP4 with audio-only effect -> intercepted cleanly
        res_silent = rc.execute(
            media_info=info_silent,
            job_cfg={"audio_mode": "presets", "preset_id": "earrape"},
            custom_out_dir=out_preset_dir,
        )
        assert not res_silent["ok"] and res_silent.get("reason") == "silent_audio_only"

        # 5b. Pure MP3 with heavy video shredder settings -> skips video filters cleanly and outputs .mp3
        res_mp3 = rc.execute(
            media_info=info_mp3,
            job_cfg={
                "audio_mode": "presets",
                "preset_id": "bathroom",
                "video_mode": "quick",
                "quick_ruin": {"deep_fry": 100, "blur": 100, "pixelate": 100},
            },
            custom_out_dir=out_preset_dir,
        )
        assert res_mp3["ok"] and res_mp3["output_path"].endswith(".mp3")

        # 5c. Duplicate output naming -> _(2).mp4, _(3).mp4
        dup_dir = os.path.join(tmp_root, "dup_test")
        os.makedirs(dup_dir, exist_ok=True)
        d1 = rc.execute(info_1080, {"audio_mode": "presets", "preset_id": "earrape"}, custom_out_dir=dup_dir)
        d2 = rc.execute(info_1080, {"audio_mode": "presets", "preset_id": "earrape"}, custom_out_dir=dup_dir)
        d3 = rc.execute(info_1080, {"audio_mode": "presets", "preset_id": "earrape"}, custom_out_dir=dup_dir)
        assert d1["ok"] and d2["ok"] and d3["ok"]
        assert d2["output_name"].endswith("_(2).mp4"), f"Expected _(2).mp4, got {d2['output_name']}"
        assert d3["output_name"].endswith("_(3).mp4"), f"Expected _(3).mp4, got {d3['output_name']}"

        # 5d. Mid-render ABORT -> kills FFmpeg instantly and leaves 0 temp/partial files
        long_src = os.path.join(work_dir, "long_abort_src.mp4")
        subprocess.run(
            [
                ff, "-y",
                "-f", "lavfi", "-i", "testsrc2=duration=25:size=1280x720:rate=30",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=25",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                long_src,
            ],
            check=True, capture_output=True,
        )
        info_long = inspect_input_file(long_src)
        abort_rc = RenderController()
        abort_dir = os.path.join(tmp_root, "abort_out")
        os.makedirs(abort_dir, exist_ok=True)
        abort_res_box: dict = {}

        def _heavy_job() -> None:
            abort_res_box["res"] = abort_rc.execute(
                media_info=info_long,
                job_cfg={
                    "audio_mode": "presets",
                    "preset_id": "thermonuclear",
                    "video_mode": "quick",
                    "quick_ruin": {"deep_fry": 90, "blur": 80, "pixelate": 70},
                },
                custom_out_dir=abort_dir,
            )

        th = threading.Thread(target=_heavy_job)
        th.start()
        time.sleep(0.45)
        abort_rc.abort()
        th.join(timeout=4.0)
        assert not th.is_alive(), "Aborted render thread must terminate promptly!"
        assert abort_res_box["res"].get("aborted") is True
        assert len(os.listdir(abort_dir)) == 0, "Aborted render must leave 0 partial files in output dir!"
        leftover_renders = [f for f in os.listdir(get_pid_temp_dir()) if f.startswith("render_")]
        assert len(leftover_renders) == 0, f"Leftover temp render files: {leftover_renders}"

        # 5e. 3-Round Stack More Buffs + 260-char path guard + original file SHA256 safety
        combo_dir = os.path.join(tmp_root, "combo_out_" + "长路径压力测试" * 8)
        os.makedirs(combo_dir, exist_ok=True)
        store = UserStore(base_dir=os.path.join(tmp_root, "u_data"))
        cur_media = info_1080
        prev_inter = None
        for round_idx in (1, 2, 3):
            r_combo = rc.execute(
                media_info=cur_media,
                job_cfg={"audio_mode": "presets", "preset_id": "thermonuclear"},
                custom_out_dir=combo_dir,
            )
            assert r_combo["ok"]
            assert len(r_combo["output_path"]) < 255, f"Path exceeded safe limit: {len(r_combo['output_path'])}"
            if round_idx >= 2 and prev_inter and prev_inter != mp4_1080:
                os.remove(prev_inter)
            prev_inter = r_combo["output_path"]
            cur_media = inspect_input_file(prev_inter)
            store.record_destruction(round_idx)

        assert sha256_file(mp4_1080) == orig_1080_hash, "Original 1080p file was modified!"
        st = store.load_stats()
        assert st["destroyed"] == 3 and st["max_combo"] == 3

        # 5f. Preview generators (3s audio with/without file, video preview with/without file, builtin demo clip)
        demo = generate_builtin_demo_clip()
        assert demo["ok"] and demo["duration"] >= 2.8
        prev_no_file = render_audio_preview_3s(None, {"audio_mode": "lab", "audio_lab": {"gain": 20}})
        prev_with_file = render_audio_preview_3s(info_1080, {"audio_mode": "presets", "preset_id": "earrape"})
        assert prev_no_file["ok"] and len(prev_no_file["peaks"]) == 88
        assert prev_with_file["ok"] and len(prev_with_file["peaks"]) == 88
        vprev_bars = render_video_preview_frame(None, "shredder", None, {"deep_fry": 75, "resolution": 65, "bitrate": 70, "glitch": 50})
        vprev_vid = render_video_preview_frame(info_rot90, "shredder", None, {"deep_fry": 75, "resolution": 65, "bitrate": 70, "glitch": 50})
        assert vprev_bars["ok"] and vprev_vid["ok"]

        # 5f-2. Dynamic 3s Video / A+V Preview Controller (moving testsrc2 fallback + real clip + temp cleanup)
        pc = PreviewController()
        dyn_no_file = pc.render_dynamic_3s(
            None,
            {
                "video_source": "shredder",
                "shredder": {"deep_fry": 60, "resolution": 55, "fps_drop": 70, "glitch": 45},
            },
            include_audio=False,
        )
        assert dyn_no_file["ok"] and "preview_dyn3s_" in dyn_no_file["url"]
        pc.cancel_and_cleanup()
        assert not any(f.startswith("preview_dyn3s_") for f in os.listdir(get_pid_temp_dir())), "Dynamic 3s preview temp files must be cleaned!"

        dyn_av = pc.render_dynamic_3s(
            info_1080,
            {
                "audio_source": "preset",
                "preset_id": "earrape",
                "video_source": "quick",
                "quick_ruin": {"deep_fry": 50, "blur": 20, "pixelate": 60},
            },
            include_audio=True,
        )
        assert dyn_av["ok"]
        pc.cancel_and_cleanup()
        assert not any(f.startswith("preview_dyn3s_") for f in os.listdir(get_pid_temp_dir()))

        # 5g. Share codes & JSON export/import roundtrip
        code_a = encode_share_code("audio", "耳膜核弹", {"gain": 35, "bass": 25})
        dec_a = decode_share_code(code_a)
        assert dec_a["kind"] == "audio" and dec_a["name"] == "耳膜核弹" and dec_a["params"]["gain"] == 35
        code_v = encode_share_code("video", "绿光老片", {"deep_fry": 88, "glitch": 44})
        dec_v = decode_share_code(code_v)
        assert dec_v["kind"] == "video" and dec_v["params"]["deep_fry"] == 88

        print("[PASS] Silent guard, MP3 bypass, _(2)/_(3) non-overwrite, instant ABORT, 3x Combo Stacking, Previews, and Share Codes ALL PASSED!")
        print("\n=== ALL SECTION 8.A ENGINE & BOUNDARY TESTS PASSED 100% ===")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()

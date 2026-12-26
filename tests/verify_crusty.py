"""
Comprehensive QA & Bug Verification Suite for CRUSTY LAB // 包浆音效厂 v1.0
Verifies all requirements in Section 四 & 五.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, r"C:\Users\34199\.gemini\antigravity\scratch\CrustyLab")

from crusty_engine import (
    PIXEL_MODES,
    PRESETS,
    build_ffmpeg_command,
    find_ffmpeg,
    run_crusty_job,
)


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def probe_media(ffprobe_bin: str, path: str) -> dict:
    r = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,width,height,pix_fmt,duration",
            "-show_entries",
            "format=duration,size",
            "-of",
            "json",
            path,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(r.stdout)


def main() -> None:
    ffmpeg_bin, src_mode = find_ffmpeg()
    assert ffmpeg_bin and os.path.isfile(ffmpeg_bin), "FFmpeg must be found in PATH"
    ffprobe_bin = os.path.join(os.path.dirname(ffmpeg_bin), "ffprobe.exe")
    assert os.path.isfile(ffprobe_bin), "ffprobe.exe must exist alongside ffmpeg.exe"
    print(f"[PASS] System PATH FFmpeg detected: {ffmpeg_bin} (mode={src_mode})")

    tmp_root = tempfile.mkdtemp(prefix="crusty_qa_")
    try:
        # 1. Test FFmpeg priority: local sibling ffmpeg.exe vs system PATH fallback
        empty_dir = os.path.join(tmp_root, "no_local_ff")
        os.makedirs(empty_dir)
        fb_bin, fb_mode = find_ffmpeg(custom_dir=empty_dir)
        assert fb_mode == "path" and fb_bin == ffmpeg_bin

        fake_local_dir = os.path.join(tmp_root, "with_local_ff")
        os.makedirs(fake_local_dir)
        fake_ff = os.path.join(fake_local_dir, "ffmpeg.exe")
        with open(fake_ff, "wb") as fp:
            fp.write(b"MZ")
        loc_bin, loc_mode = find_ffmpeg(custom_dir=fake_local_dir)
        assert loc_mode == "local" and loc_bin == fake_ff
        print("[PASS] FFmpeg priority probe: local sibling ffmpeg.exe > system PATH fallback")

        # 2. Static matrix check across ALL 16 presets x 4 pixel modes (64 combinations!)
        for preset in PRESETS:
            for pix in PIXEL_MODES:
                cmd, _, meta = build_ffmpeg_command(
                    ffmpeg_bin,
                    os.path.join(tmp_root, "Dr. Dre and Snoop Dogg.mp4"),
                    preset["id"],
                    pix["id"],
                )
                assert cmd.count("-vf") <= 1, f"Duplicate -vf in {preset['id']} + {pix['id']}"
                assert cmd.count("-af") == 1, f"Missing/duplicate -af in {preset['id']}"
                assert cmd.count("-b:v") <= 1, f"Duplicate -b:v in {preset['id']} + {pix['id']}"
        print("[PASS] All 64 (16x4) preset/pixel command combinations have single merged -vf/-af/-b:v")

        # 3. Prepare test folder with Chinese, spaces, dots, and parentheses!
        work_dir = os.path.join(tmp_root, "包浆实测目录 Space & 中文 (v1)")
        os.makedirs(work_dir)

        mp4_src = os.path.join(work_dir, "Dr. Dre and Snoop Dogg.mp4")
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc=duration=1.8:size=480x360:rate=24",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:sample_rate=48000:duration=1.8",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                mp4_src,
            ],
            check=True,
            capture_output=True,
        )
        orig_hash = sha256_of(mp4_src)

        # Odd-dimension .mov source (351x241 with raw/png or qtrle/mpeg4/h264-444) to test non-mp4 + odd resolution!
        mov_odd_src = os.path.join(work_dir, "奇数分辨率测试 clip 351x241.mov")
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc=duration=1.2:size=351x241:rate=20",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=520:sample_rate=44100:duration=1.2",
                "-c:v",
                "png",
                "-c:a",
                "aac",
                mov_odd_src,
            ],
            check=True,
            capture_output=True,
        )

        # Pure audio .wav source with Chinese & spaces
        wav_src = os.path.join(work_dir, "受害纯音频 Dr. Dre 测试.wav")
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=330:sample_rate=44100:duration=1.5",
                wav_src,
            ],
            check=True,
            capture_output=True,
        )

        # === COMBO 1: Normal .mp4 + Audio-only effect (极限炸音 + 原画) -> -c:v copy & A/V sync ===
        res1 = run_crusty_job(mp4_src, "extreme_nuke", "orig")
        assert res1["ok"], f"Combo 1 failed: {res1}"
        assert res1["meta"]["video_codec"] == "copy"
        assert res1["output_name"] == "Dr. Dre and Snoop Dogg_极限炸音.mp4"
        p1 = probe_media(ffprobe_bin, res1["output_path"])
        streams1 = {s["codec_type"]: s for s in p1["streams"]}
        assert "video" in streams1 and "audio" in streams1
        v_dur = float(streams1["video"].get("duration") or p1["format"]["duration"])
        a_dur = float(streams1["audio"].get("duration") or p1["format"]["duration"])
        assert abs(v_dur - a_dur) < 0.15, f"A/V sync drift: v={v_dur}, a={a_dur}"
        print(f"[PASS] Combo 1 (.mp4 + audio-only -> -c:v copy): {res1['output_name']} (v={v_dur:.2f}s, a={a_dur:.2f}s)")

        # === COMBO 2A: .mp4 + 花栗鼠升调 + 中度 144p -> merged -vf, neighbor mosaic, even dims ===
        res2a = run_crusty_job(mp4_src, "chipmunk", "p144")
        assert res2a["ok"], f"Combo 2A failed: {res2a}"
        assert res2a["output_name"] == "Dr. Dre and Snoop Dogg_花栗鼠_144p.mp4"
        assert "setpts=PTS/1.5,scale=96:-2,fps=12,scale=640:-2:flags=neighbor" in res2a["meta"]["merged_vf"]
        p2a = probe_media(ffprobe_bin, res2a["output_path"])
        vs2a = [s for s in p2a["streams"] if s["codec_type"] == "video"][0]
        assert vs2a["width"] % 2 == 0 and vs2a["height"] % 2 == 0
        print(f"[PASS] Combo 2A (.mp4 + 花栗鼠 + 144p): {res2a['output_name']} ({vs2a['width']}x{vs2a['height']})")

        # === COMBO 2B: .mp4 + 全程倒放 + 极刑 48p -> merged -vf reverse + 48p PPT ===
        res2b = run_crusty_job(mp4_src, "full_reverse", "p48")
        assert res2b["ok"], f"Combo 2B failed: {res2b}"
        assert res2b["output_name"] == "Dr. Dre and Snoop Dogg_全程倒放_极刑PPT.mp4"
        p2b = probe_media(ffprobe_bin, res2b["output_path"])
        vs2b = [s for s in p2b["streams"] if s["codec_type"] == "video"][0]
        assert vs2b["width"] % 2 == 0 and vs2b["height"] % 2 == 0
        print(f"[PASS] Combo 2B (.mp4 + 全程倒放 + 极刑48p): {res2b['output_name']} ({vs2b['width']}x{vs2b['height']})")

        # === COMBO 3A: Non-.mp4 odd-dimension video (351x241 .mov) -> libx264 yuv420p .mp4 ===
        res3a = run_crusty_job(mov_odd_src, "campus_horn", "orig")
        assert res3a["ok"], f"Combo 3A failed: {res3a}"
        assert res3a["output_name"].endswith("_大喇叭.mp4")
        p3a = probe_media(ffprobe_bin, res3a["output_path"])
        vs3a = [s for s in p3a["streams"] if s["codec_type"] == "video"][0]
        assert vs3a["codec_name"] == "h264" and vs3a["pix_fmt"] == "yuv420p"
        assert vs3a["width"] == 350 and vs3a["height"] == 240
        print(f"[PASS] Combo 3A (Odd 351x241 .mov fallback -> h264 yuv420p 350x240 .mp4): {res3a['output_name']}")

        # === COMBO 3B: Pure audio (.wav) + low-pixel p48 active -> auto-skips video filters & outputs .mp3 ===
        res3b = run_crusty_job(wav_src, "toilet_echo", "p48")
        assert res3b["ok"], f"Combo 3B failed: {res3b}"
        assert res3b["output_name"] == "受害纯音频 Dr. Dre 测试_厕所混响.mp3"
        p3b = probe_media(ffprobe_bin, res3b["output_path"])
        assert len(p3b["streams"]) == 1 and p3b["streams"][0]["codec_name"] == "mp3"
        print(f"[PASS] Combo 3B (Pure audio .wav -> skips pixel switch -> .mp3): {res3b['output_name']}")

        # === COMBO 4: Duplicate output auto-increment (_1, _2) without touching original file ===
        dup1 = run_crusty_job(mp4_src, "extreme_nuke", "orig")
        dup2 = run_crusty_job(mp4_src, "extreme_nuke", "orig")
        assert dup1["ok"] and dup2["ok"]
        assert dup1["output_name"] == "Dr. Dre and Snoop Dogg_极限炸音_1.mp4"
        assert dup2["output_name"] == "Dr. Dre and Snoop Dogg_极限炸音_2.mp4"
        assert os.path.isfile(res1["output_path"])
        assert os.path.isfile(dup1["output_path"])
        assert os.path.isfile(dup2["output_path"])
        assert sha256_of(mp4_src) == orig_hash, "Original file must NEVER be modified!"
        print(f"[PASS] Combo 4 (Auto-increment non-overwrite): {dup1['output_name']}, {dup2['output_name']} (orig SHA256 intact)")

        print("\nALL ENGINE & EDGE-CASE TESTS PASSED 100%!")
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    main()

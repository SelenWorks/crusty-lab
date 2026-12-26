# -*- coding: utf-8 -*-
"""
CRUSTY LAB // 包浆音效厂 v2.0
Portable --onedir --noupx PyInstaller Packaging & Clean-Environment Verification Script
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pefile

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_ROOT = os.path.join(PROJECT_DIR, "dist")
BUILD_ROOT = os.path.join(PROJECT_DIR, "build")
APP_FOLDER_NAME = "包浆音效厂_CrustyLab_v2"
EXE_NAME = f"{APP_FOLDER_NAME}.exe"
ZIP_NAME = "包浆音效厂_CrustyLab_v2.0_Win64便携版.zip"


def find_system_ffmpeg_pair() -> tuple[str, str]:
    ff = shutil.which("ffmpeg")
    if not ff or not os.path.isfile(ff):
        raise FileNotFoundError("Cannot find ffmpeg.exe in development PATH!")
    ff_abs = os.path.abspath(ff)
    fp_cand = os.path.join(os.path.dirname(ff_abs), "ffprobe.exe")
    fp_which = shutil.which("ffprobe")
    fp_abs = fp_cand if os.path.isfile(fp_cand) else (os.path.abspath(fp_which) if fp_which else "")
    if not fp_abs or not os.path.isfile(fp_abs):
        raise FileNotFoundError("Cannot find ffprobe.exe to bundle alongside ffmpeg.exe!")
    return ff_abs, fp_abs


def main() -> None:
    os.chdir(PROJECT_DIR)
    sys_ffmpeg, sys_ffprobe = find_system_ffmpeg_pair()
    print(f"[1/6] Located binaries:\n  ffmpeg : {sys_ffmpeg}\n  ffprobe: {sys_ffprobe}")

    # Close any running previous instance holding DLL locks inside dist/
    subprocess.run(
        ["taskkill", "/F", "/IM", EXE_NAME],
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
    )
    import time as _time
    _time.sleep(0.5)

    if os.path.exists(DIST_ROOT):
        shutil.rmtree(DIST_ROOT)
    if os.path.exists(BUILD_ROOT):
        shutil.rmtree(BUILD_ROOT)

    icon_ico = os.path.join(PROJECT_DIR, "assets", "icon.ico")
    assert os.path.isfile(icon_ico), f"Missing multi-size icon: {icon_ico}"
    # Redline #3 check: Ensure NO built-in avatar.png exists in assets/ or ui/!
    assert not os.path.exists(os.path.join(PROJECT_DIR, "assets", "avatar.png")), "Redline violation: avatar.png in assets!"
    assert not os.path.exists(os.path.join(PROJECT_DIR, "ui", "avatar.png")), "Redline violation: avatar.png in ui!"

    print("[2/6] Running PyInstaller (--onedir --noupx --noconsole)...")
    pyi_cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--noupx",
        "--noconsole",
        "--name",
        APP_FOLDER_NAME,
        "--icon",
        icon_ico,
        "--add-data",
        "ui;ui",
        "--add-data",
        "locales;locales",
        "--add-data",
        "assets;assets",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "main.py",
    ]
    subprocess.run(pyi_cmd, check=True)

    app_dir = os.path.join(DIST_ROOT, APP_FOLDER_NAME)
    exe_path = os.path.join(app_dir, EXE_NAME)
    assert os.path.isfile(exe_path), f"Packaged exe not found: {exe_path}"

    print("[3/6] Bundling ffmpeg.exe, ffprobe.exe, icon assets, and open-source notices...")
    shutil.copy2(sys_ffmpeg, os.path.join(app_dir, "ffmpeg.exe"))
    shutil.copy2(sys_ffprobe, os.path.join(app_dir, "ffprobe.exe"))

    out_assets = os.path.join(app_dir, "assets")
    os.makedirs(out_assets, exist_ok=True)
    for fname in ("icon.ico", "icon.png"):
        shutil.copy2(os.path.join(PROJECT_DIR, "assets", fname), os.path.join(out_assets, fname))

    for doc_name in ("README.md", "LICENSE", "THIRD_PARTY_LICENSES.txt"):
        shutil.copy2(os.path.join(PROJECT_DIR, doc_name), os.path.join(app_dir, doc_name))

    # Verify PE Subsystem == WINDOWS_GUI (2) -> Zero black console window!
    pe = pefile.PE(exe_path, fast_load=True)
    subsystem = pe.OPTIONAL_HEADER.Subsystem
    pe.close()
    assert subsystem == 2, f"Expected WINDOWS_GUI subsystem (2), got {subsystem}"

    print("[4/6] Clean-environment test: copying packaged app outside source repo and running live self-check...")
    isolated_parent = tempfile.mkdtemp(prefix="crusty_v2_clean_env_")
    isolated_app_dir = os.path.join(isolated_parent, APP_FOLDER_NAME)
    try:
        shutil.copytree(app_dir, isolated_app_dir)
        iso_exe = os.path.join(isolated_app_dir, EXE_NAME)
        report_json = os.path.join(isolated_parent, "clean_env_report.json")

        subprocess.run([iso_exe, "--self-check", report_json], cwd=isolated_parent, check=True)
        assert os.path.isfile(report_json), "Clean-env self-check report missing!"
        with open(report_json, "r", encoding="utf-8") as fp:
            rep = json.load(fp)
        print("Clean-env self-check report:\n" + json.dumps(rep, ensure_ascii=False, indent=2))

        assert rep.get("ok") is True, "Clean-env packaged .exe self-check failed!"
        assert rep.get("frozen") is True
        assert rep["ffmpeg"]["source"] == "local", f"Expected local bundled ffmpeg, got {rep['ffmpeg']}"
        assert os.path.isdir(os.path.join(isolated_app_dir, "user_data")), "user_data/ must be created next to .exe"

        # Verify temp/<pid> was automatically cleaned up upon exit!
        iso_temp_root = os.path.join(isolated_app_dir, "temp")
        remaining_pid_dirs = os.listdir(iso_temp_root) if os.path.isdir(iso_temp_root) else []
        assert len(remaining_pid_dirs) == 0, f"temp/<pid> was not auto-cleaned on exit: {remaining_pid_dirs}"
        print("[PASS] Isolated clean-environment .exe verification: local ffmpeg green, user_data/ portable, temp/<pid> auto-cleaned!")
    finally:
        shutil.rmtree(isolated_parent, ignore_errors=True)

    # Remove any test user_data/temp inside dist/app_dir before zipping so release zip starts 100% virgin!
    shutil.rmtree(os.path.join(app_dir, "user_data"), ignore_errors=True)
    shutil.rmtree(os.path.join(app_dir, "temp"), ignore_errors=True)

    zip_path = os.path.join(DIST_ROOT, ZIP_NAME)
    print(f"[5/6] Compressing virgin portable release zip: {zip_path} ...")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, _dirs, files in os.walk(app_dir):
            for file in files:
                abs_f = os.path.join(root, file)
                rel_f = os.path.relpath(abs_f, DIST_ROOT)
                zf.write(abs_f, rel_f)

    zip_mb = os.path.getsize(zip_path) / (1024 * 1024)
    print(f"[6/6] BUILD & CLEAN-ENV VERIFICATION COMPLETE!")
    print(f"  EXE: {exe_path}")
    print(f"  ZIP: {zip_path} ({zip_mb:.1f} MB)")


if __name__ == "__main__":
    main()

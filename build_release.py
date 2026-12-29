# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.3
Portable --onedir --noupx PyInstaller Packaging, Inno Setup Compilation & Clean-Environment Verification
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from typing import Optional

import pefile

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_ROOT = os.path.join(PROJECT_DIR, "dist")
BUILD_ROOT = os.path.join(PROJECT_DIR, "build")
APP_FOLDER_NAME = "CRUSTY LAB"
EXE_NAME = f"{APP_FOLDER_NAME}.exe"
ZIP_NAME = "CRUSTY_LAB_v2.3_Win64_Portable.zip"
SETUP_EXE_NAME = "CRUSTY_LAB_v2.3_Setup.exe"
ISS_SCRIPT = os.path.join(PROJECT_DIR, "crusty_setup.iss")
REQUIRED_ONNX_MODELS = (
    "DeepFilterNet3.onnx",
    "Kim_Vocal_2.onnx",
)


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


def find_inno_setup_compiler() -> Optional[str]:
    which_iscc = shutil.which("ISCC") or shutil.which("ISCC.exe")
    if which_iscc and os.path.isfile(which_iscc):
        return os.path.abspath(which_iscc)
    candidates = [
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return os.path.abspath(c)
    return None


def main() -> None:
    os.chdir(PROJECT_DIR)
    sys_ffmpeg, sys_ffprobe = find_system_ffmpeg_pair()
    print(f"[1/7] Located binaries:\n  ffmpeg : {sys_ffmpeg}\n  ffprobe: {sys_ffprobe}")

    # Close any running previous instance holding DLL locks inside dist/
    for old_im in (EXE_NAME, "包浆音效厂_CrustyLab_v2.exe"):
        subprocess.run(
            ["taskkill", "/F", "/IM", old_im],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        )
    time.sleep(0.5)

    if os.path.exists(DIST_ROOT):
        shutil.rmtree(DIST_ROOT)
    if os.path.exists(BUILD_ROOT):
        shutil.rmtree(BUILD_ROOT)

    icon_ico = os.path.join(PROJECT_DIR, "assets", "icon.ico")
    assert os.path.isfile(icon_ico), f"Missing multi-size icon: {icon_ico}"
    assert not os.path.exists(os.path.join(PROJECT_DIR, "assets", "avatar.png")), "Redline violation: avatar.png in assets!"
    assert not os.path.exists(os.path.join(PROJECT_DIR, "ui", "avatar.png")), "Redline violation: avatar.png in ui!"

    for model_fname in REQUIRED_ONNX_MODELS:
        model_src = os.path.join(PROJECT_DIR, "models", model_fname)
        assert os.path.isfile(model_src), f"Missing required offline ONNX weight: {model_src}"

    print(f"[2/7] Running PyInstaller (--onedir --noupx --noconsole --name '{APP_FOLDER_NAME}')...")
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
        "--add-data",
        "models/DeepFilterNet3.onnx;models",
        "--add-data",
        "models/Kim_Vocal_2.onnx;models",
        "--collect-all",
        "webview",
        "--collect-all",
        "pythonnet",
        "--collect-all",
        "clr_loader",
        "--collect-binaries",
        "onnxruntime",
        "--collect-data",
        "onnxruntime",
        "--hidden-import",
        "onnxruntime",
        "--hidden-import",
        "onnxruntime.capi._pybind_state",
        "--hidden-import",
        "scipy.signal",
        "--hidden-import",
        "scipy.io.wavfile",
        "--exclude-module",
        "torch",
        "--exclude-module",
        "torchaudio",
        "--exclude-module",
        "test_vocal_sep",
        "main.py",
    ]
    subprocess.run(pyi_cmd, check=True)

    app_dir = os.path.join(DIST_ROOT, APP_FOLDER_NAME)
    exe_path = os.path.join(app_dir, EXE_NAME)
    assert os.path.isfile(exe_path), f"Packaged exe not found: {exe_path}"

    # Ensure dev/test artifacts (test_vocal_sep.py, test_out_*.mp4) never enter the packaged build
    for root, _dirs, files in os.walk(app_dir):
        for fn in files:
            low = fn.lower()
            if low == "test_vocal_sep.py" or (low.startswith("test_out_") and low.endswith(".mp4")):
                os.remove(os.path.join(root, fn))

    internal_dir = os.path.join(app_dir, "_internal")
    for model_fname in REQUIRED_ONNX_MODELS:
        bundled_model = os.path.join(internal_dir, "models", model_fname)
        assert os.path.isfile(bundled_model), f"Bundled ONNX model missing in _internal/models: {bundled_model}"

    print("[3/7] Bundling ffmpeg.exe, ffprobe.exe, icon assets, and open-source notices...")
    shutil.copy2(sys_ffmpeg, os.path.join(app_dir, "ffmpeg.exe"))
    shutil.copy2(sys_ffprobe, os.path.join(app_dir, "ffprobe.exe"))

    out_assets = os.path.join(app_dir, "assets")
    os.makedirs(out_assets, exist_ok=True)
    for fname in ("icon.ico", "icon.png"):
        shutil.copy2(os.path.join(PROJECT_DIR, "assets", fname), os.path.join(out_assets, fname))

    for doc_name in ("README.md", "LICENSE", "THIRD_PARTY_LICENSES.txt"):
        shutil.copy2(os.path.join(PROJECT_DIR, doc_name), os.path.join(app_dir, doc_name))

    pe = pefile.PE(exe_path, fast_load=True)
    subsystem = pe.OPTIONAL_HEADER.Subsystem
    pe.close()
    assert subsystem == 2, f"Expected WINDOWS_GUI subsystem (2), got {subsystem}"

    print("[4/7] Clean-environment test: copying packaged 'CRUSTY LAB' outside source repo and running live self-check...")
    isolated_parent = tempfile.mkdtemp(prefix="crusty_v21_clean_env_")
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

        iso_temp_root = os.path.join(isolated_app_dir, "temp")
        remaining_pid_dirs = os.listdir(iso_temp_root) if os.path.isdir(iso_temp_root) else []
        assert len(remaining_pid_dirs) == 0, f"temp/<pid> was not auto-cleaned on exit: {remaining_pid_dirs}"
        print("[PASS] Isolated clean-environment .exe verification: local ffmpeg green, user_data/ portable, temp/<pid> auto-cleaned!")
    finally:
        shutil.rmtree(isolated_parent, ignore_errors=True)

    # Ensure dist/CRUSTY LAB starts 100% virgin (zero user_data or temp folders!)
    shutil.rmtree(os.path.join(app_dir, "user_data"), ignore_errors=True)
    shutil.rmtree(os.path.join(app_dir, "temp"), ignore_errors=True)

    zip_path = os.path.join(DIST_ROOT, ZIP_NAME)
    print(f"[5/7] Compressing virgin portable release zip: {zip_path} ...")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for root, _dirs, files in os.walk(app_dir):
            for file in files:
                abs_f = os.path.join(root, file)
                rel_f = os.path.relpath(abs_f, DIST_ROOT)
                zf.write(abs_f, rel_f)

    setup_exe_path: Optional[str] = None
    iscc = find_inno_setup_compiler()
    if iscc and os.path.isfile(ISS_SCRIPT):
        print(f"[6/7] Compiling Inno Setup installer via {iscc} ...")
        subprocess.run([iscc, ISS_SCRIPT], cwd=PROJECT_DIR, check=True)
        cand_setup = os.path.join(DIST_ROOT, SETUP_EXE_NAME)
        if os.path.isfile(cand_setup):
            setup_exe_path = cand_setup
    else:
        print("[6/7] ISCC.exe not found on PATH; skipping optional installer compilation (crusty_setup.iss is ready).")

    # Remove transient PyInstaller .spec file generated in project root so repo stays clean
    gen_spec = os.path.join(PROJECT_DIR, f"{APP_FOLDER_NAME}.spec")
    if os.path.isfile(gen_spec):
        try:
            os.remove(gen_spec)
        except OSError:
            pass

    zip_mb = os.path.getsize(zip_path) / (1024 * 1024)
    print("[7/7] BUILD & CLEAN-ENV VERIFICATION COMPLETE!")
    print(f"  EXE  : {exe_path}")
    print(f"  ZIP  : {zip_path} ({zip_mb:.1f} MB)")
    if setup_exe_path:
        setup_mb = os.path.getsize(setup_exe_path) / (1024 * 1024)
        print(f"  SETUP: {setup_exe_path} ({setup_mb:.1f} MB)")


if __name__ == "__main__":
    main()

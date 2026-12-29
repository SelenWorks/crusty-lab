# -*- coding: utf-8 -*-
"""
CRUSTY LAB v2.2 — Alchemy Disaster Model, CRUSTY3 Codec (CRC-6), Micro-QR,
Legacy Theme Fallback & CRUSTY2 Backward-Compatibility Verification Suite
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from user_store import SUPPORTED_LANGS, SUPPORTED_THEMES, UserStore, decode_share_code, encode_share_code, get_resource_path


def collect_flat_keys(obj: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for k, v in obj.items():
        full = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            keys |= collect_flat_keys(v, full)
        else:
            keys.add(full)
    return keys


def verify_python_migration_and_locales() -> None:
    # 1. Verify 2-theme pruning & silent fallback of legacy amber/green/purple -> obsidian
    assert SUPPORTED_THEMES == ("obsidian", "silver"), f"Expected 2 themes, got {SUPPORTED_THEMES}"
    tmp_dir = tempfile.mkdtemp(prefix="crusty_v22_store_")
    try:
        for old_theme in ("amber", "green", "purple", "unknown_neon"):
            with open(os.path.join(tmp_dir, "settings.json"), "w", encoding="utf-8") as fp:
                json.dump({"language": "en", "theme": old_theme}, fp)
            st = UserStore(base_dir=tmp_dir)
            cfg = st.load_settings()
            assert cfg["theme"] == "obsidian", f"Legacy theme {old_theme} failed to fall back to obsidian: {cfg}"

        st = UserStore(base_dir=tmp_dir)
        assert st.save_settings({"theme": "silver"})["theme"] == "silver"
        assert st.save_settings({"theme": "purple"})["theme"] == "obsidian"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    # 2. Verify CRUSTY2-A / CRUSTY2-V & v2.0 deep_fry shim backward compatibility
    legacy_v20_blob = json.dumps({"n": "OldDeepFry", "p": {"deep_fry": 82, "bitrate": 64, "stretch": 48}}).encode("utf-8")
    legacy_v20_code = "CRUSTY2-V:" + base64.urlsafe_b64encode(zlib.compress(legacy_v20_blob, 9)).decode("ascii").rstrip("=")
    dec_v = decode_share_code(legacy_v20_code)
    assert dec_v["kind"] == "video"
    assert dec_v["params"]["saturation"] == 82 and dec_v["params"]["contrast_burn"] == 82
    assert dec_v["params"]["bitrate_starve"] == 64 and dec_v["params"]["wide_stretch"] == 48

    c2_a = encode_share_code("audio", "ClassicBoom", {"gain": 24, "bass": 16, "lowpass": 1800})
    dec_a = decode_share_code(c2_a)
    assert dec_a["kind"] == "audio" and dec_a["params"]["gain"] == 24 and dec_a["params"]["lowpass"] == 1800

    # 3. Verify 7 locale dictionaries 100% key symmetry, v2.2 version, and zero Chinese leak in non-Kanji files
    locales_dir = get_resource_path("locales")
    en_keys: set[str] | None = None
    for lc in SUPPORTED_LANGS:
        with open(os.path.join(locales_dir, f"{lc}.json"), "r", encoding="utf-8") as fp:
            data = json.load(fp)
        assert data["app"]["title"] == "CRUSTY LAB"
        assert data["app"]["version"] == "v2.2", f"{lc} version not updated to v2.2"
        kset = collect_flat_keys(data)
        if en_keys is None:
            en_keys = kset
        else:
            diff = en_keys.symmetric_difference(kset)
            assert not diff, f"Locale key asymmetry in {lc}: {diff}"

        if lc in ("en", "ko", "es", "ru", "pt_BR"):
            dumped = json.dumps(data, ensure_ascii=False)
            cjk = re.findall(r"[\u4e00-\u9fff]", dumped)
            assert not cjk, f"Chinese characters leaked into {lc}.json: {cjk}"

    print("[PASS] 1. Legacy theme fallback, CRUSTY2 v2.0 shim, and 7-locale v2.2 100% key symmetry verified!")


def verify_js_alchemy_and_crusty3() -> None:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js binary is required to run direct pure-JS alchemy assertions"

    alchemy_js_path = os.path.join(PROJECT_ROOT, "ui", "alchemy.js").replace("\\", "/")

    js_test_script = f"""
const assert = require('assert');
const A = require('{alchemy_js_path}');

// 1. Idle / LV.0 Innocent
const res0 = A.evaluateAlchemy({{}});
assert.strictEqual(res0.level, 0);
assert.strictEqual(res0.isCharred, false);

// 2. Mindless All-Max -> MUST trigger CHARRED (Integrity < 0.35) & populate conflictParams
const allMaxState = {{
  audioSource: 'lab',
  reverseAudio: true,
  audioLab: {{
    gain: 60, bass: 40, pitch: 2.0, speed: 2.0,
    treble: 35, lowpass: 250, crush: 100, echo: 1000,
    tremolo: 40, pan: 15, phase_flip: true
  }},
  videoParams: {{
    saturation: 100, contrast_burn: 100, pixelate: 100, fps_drop: 100,
    bitrate_starve: 100, blur: 100, wide_stretch: 100, alien_hue: 100,
    rgb_glitch: 100, cursed_invert: true
  }}
}};
const resCharred = A.evaluateAlchemy(allMaxState);
assert.strictEqual(resCharred.isCharred, true, 'All-max must be CHARRED');
assert(resCharred.integrity < 0.35, 'Integrity must drop below 0.35 on all-max');
assert(resCharred.level <= 3, 'CHARRED must never unlock LV.4+');
assert(resCharred.conflictParams.includes('blur') && resCharred.conflictParams.includes('gain'));

// Also verify Video-only all-max and Audio-only all-max both trigger CHARRED
const vidOnlyMax = A.evaluateAlchemy({{
  videoParams: {{
    saturation: 100, contrast_burn: 100, pixelate: 100, fps_drop: 100,
    bitrate_starve: 100, blur: 100, wide_stretch: 100, alien_hue: 100,
    rgb_glitch: 100, cursed_invert: true
  }}
}});
assert.strictEqual(vidOnlyMax.isCharred, true, 'Video-only all-max must be CHARRED');

const audOnlyMax = A.evaluateAlchemy({{
  audioSource: 'lab',
  audioLab: {{
    gain: 60, bass: 40, pitch: 2.0, speed: 2.0,
    treble: 35, lowpass: 250, crush: 100, echo: 1000,
    tremolo: 40, pan: 15, phase_flip: true
  }}
}});
assert.strictEqual(audOnlyMax.isCharred, true, 'Audio-only all-max must be CHARRED');

// 3. Single-Domain Brute Force -> Hard Capped at LV.3 + Wall Jitter!
const bruteAudio = A.evaluateAlchemy({{
  audioSource: 'lab',
  audioLab: {{ gain: 50, bass: 34, crush: 74, pitch: 1.6, pan: 8, lowpass: 20000 }}
}});
assert.strictEqual(bruteAudio.reactions.length, 0);
assert.strictEqual(bruteAudio.hasDualDomain, false);
assert.strictEqual(bruteAudio.bruteForceCapped, true);
assert.strictEqual(bruteAudio.level, 3, 'Single-domain brute force must cap strictly at LV.3');
assert.strictEqual(bruteAudio.wallJitter, true, 'High single-domain chaos must trigger wallJitter');

const bruteVideo = A.evaluateAlchemy({{
  videoParams: {{ saturation: 78, contrast_burn: 76, blur: 55, rgb_glitch: 68 }}
}});
assert.strictEqual(bruteVideo.bruteForceCapped, true);
assert.strictEqual(bruteVideo.level, 3, 'Single-domain video brute force must cap strictly at LV.3');

// 4. Verify all 6 Hidden Chemical Reactions individually
const r1 = A.evaluateAlchemy({{ videoParams: {{ wide_stretch: 72 }} }});
assert(r1.reactions.includes('ASPECT_CONTRAST'), 'Missing ASPECT_CONTRAST');
assert(r1.synergyParams.includes('wide_stretch'));

const r2 = A.evaluateAlchemy({{ videoParams: {{ fps_drop: 56, bitrate_starve: 58, pixelate: 44 }} }});
assert(r2.reactions.includes('RELIC_2006'), 'Missing RELIC_2006');

const r3 = A.evaluateAlchemy({{
  audioSource: 'lab',
  audioLab: {{ gain: 40, treble: 22, echo: 320, lowpass: 9000 }}
}});
assert(r3.reactions.includes('CYBERCAFE_MIC'), 'Missing CYBERCAFE_MIC');

const r4 = A.evaluateAlchemy({{
  audioSource: 'lab',
  audioLab: {{ pitch: 0.72, tremolo: 16, lowpass: 20000 }},
  videoParams: {{ alien_hue: 56, fps_drop: 58 }}
}});
assert(r4.reactions.includes('HAUNTED_CCTV'), 'Missing HAUNTED_CCTV');

const r5 = A.evaluateAlchemy({{
  reverseAudio: true,
  audioSource: 'lab',
  audioLab: {{ speed: 1.25, lowpass: 20000 }},
  videoParams: {{ rgb_glitch: 48 }}
}});
assert(r5.reactions.includes('TEMPORAL_FRACTURE'), 'Missing TEMPORAL_FRACTURE');

const r6 = A.evaluateAlchemy({{
  comboCount: 2,
  videoParams: {{ saturation: 48, contrast_burn: 42 }}
}});
assert(r6.reactions.includes('MULTI_GEN_BUFF'), 'Missing MULTI_GEN_BUFF');

// 5. Verify LV.7 OMEGA · UN BANNED Reachability (Controlled Fire + Dual Domain + >=2 Reactions)
const omegaState = {{
  comboCount: 2,
  reverseAudio: true,
  audioSource: 'lab',
  audioLab: {{ gain: 42, treble: 22, echo: 320, speed: 1.25, lowpass: 8500 }},
  videoParams: {{ fps_drop: 58, bitrate_starve: 62, pixelate: 46, rgb_glitch: 44, contrast_burn: 48 }}
}};
const resOmega = A.evaluateAlchemy(omegaState);
assert.strictEqual(resOmega.isCharred, false);
assert(resOmega.integrity >= 0.65);
assert(resOmega.reactions.length >= 2);
assert.strictEqual(resOmega.level, 7, 'Crafted multi-reaction dual recipe must reach LV.7 OMEGA');
assert.strictEqual(resOmega.levelCode, 'OMEGA · UN BANNED');

// 6. CRUSTY3 Short-Code Length (7-11 payload chars for typical 2-4 param recipes), Crockford Base32, Round-Trip & CRC-6
const sampleAudio = {{
  audioSource: 'lab',
  reverseAudio: true,
  audioLab: {{ gain: 36, bass: 20, crush: 48, lowpass: 1800, phase_flip: true }}
}};
const encA = A.encodeCrusty3(sampleAudio);
assert.strictEqual(encA.type, 'A');
assert(!/[ILOU]/.test(encA.rawPayload), 'Crockford Base32 must exclude I/L/O/U: ' + encA.rawPayload);
assert(encA.payloadLength >= 6 && encA.payloadLength <= 11, 'Expected 6..11 payload chars, got ' + encA.payloadLength + ' (' + encA.shortCode + ')');

const decA = A.decodeCrusty3(encA.shortCode);
assert.strictEqual(decA.type, 'A');
assert.strictEqual(decA.reverseAudio, true);
assert.strictEqual(decA.audioLab.phase_flip, true);
assert(Math.abs(decA.audioLab.gain - 36) <= 2);
assert(Math.abs(decA.audioLab.bass - 20) <= 2);
assert(Math.abs(decA.audioLab.crush - 48) <= 2);
assert(Math.abs(decA.audioLab.lowpass - 1800) <= 320);

// Dual X round-trip
const encX = A.encodeCrusty3(omegaState);
assert.strictEqual(encX.type, 'X');
const decX = A.decodeCrusty3(encX.shortCode);
assert.strictEqual(decX.type, 'X');
assert.strictEqual(decX.reverseAudio, true);
assert(Math.abs(decX.videoParams.fps_drop - 58) <= 2);
assert(Math.abs(decX.videoParams.bitrate_starve - 62) <= 2);

// Extract from noisy social-media comment text (Meme & Blind Box formats)
const memeComment = 'Bro do NOT wear headphones for this 💀 ' + A.formatShareCopyText(encX, 'meme', {{ reactionTitle: '2006 NOKIA RELIC' }}) + ' thank me later!!';
const extracted = A.extractCrustyCode(memeComment);
assert(extracted && extracted.kind === 'crusty3' && extracted.shortCode === encX.shortCode);

const blindComment = A.formatShareCopyText(encA, 'blind', {{}});
const extractedBlind = A.extractCrustyCode(blindComment);
assert(extractedBlind && extractedBlind.shortCode === encA.shortCode);

// CRC-6 corruption detection: mutate every character position -> MUST reject!
let rejectedMutations = 0;
const rawChars = encA.rawPayload.split('');
for (let i = 0; i < rawChars.length; i++) {{
  const orig = rawChars[i];
  const mutatedChar = orig === '7' ? '8' : '7';
  const copy = [...rawChars];
  copy[i] = mutatedChar;
  const badCode = 'CL-A-' + copy.join('');
  let failed = false;
  try {{
    A.decodeCrusty3(badCode);
  }} catch (_) {{
    failed = true;
  }}
  assert.strictEqual(failed, true, 'CRC-6 failed to catch single-char corruption at pos ' + i + ': ' + badCode);
  rejectedMutations++;
}}
assert.strictEqual(rejectedMutations, rawChars.length);

// Appended trailing '0' character -> MUST reject!
let trailingRejected = false;
try {{
  A.decodeCrusty3(encA.shortCode + '0');
}} catch (_) {{
  trailingRejected = true;
}}
assert.strictEqual(trailingRejected, true, 'Appended trailing 0 character must be rejected');

// 7. Micro-QR Matrix Generator (V1 21x21 & V2 25x25)
const qr1 = A.generateMicroQR('CL-A-7K9M-2X');
assert.strictEqual(qr1.size, 21);
// Top-left 7x7 finder outer corners & center (3,3) must be dark (1)
assert.strictEqual(qr1.modules[0][0], 1);
assert.strictEqual(qr1.modules[0][6], 1);
assert.strictEqual(qr1.modules[6][0], 1);
assert.strictEqual(qr1.modules[3][3], 1);
assert.strictEqual(qr1.modules[1][1], 0);

const qr2 = A.generateMicroQR('CL-X-7K9M-2X8P-4Q2W-9R1T');
assert.strictEqual(qr2.size, 25);
assert.strictEqual(qr2.modules[0][24], 1);

console.log('[PASS] 2. Pure-JS 3-Axis Alchemy, 6 Reactions, CHARRED/LV.3 gates, LV.7 OMEGA, CRUSTY3 CRC-6 & Micro-QR verified!');
"""
    proc = subprocess.run(
        [node_bin, "-e", js_test_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"Node alchemy test failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}")
    print(proc.stdout.strip())


def main() -> None:
    verify_python_migration_and_locales()
    verify_js_alchemy_and_crusty3()
    print("\n=== ALL CRUSTY LAB v2.2 ALCHEMY & CRUSTY3 CODEC TESTS PASSED 100% ===")


if __name__ == "__main__":
    main()

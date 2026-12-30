/* ==========================================================================
   CRUSTY LAB v2.2 — Pure-Frontend 60fps Alchemy Disaster Engine,
   CRUSTY3 Crockford-Base32 Codec (CRC-6), ISO Micro-QR Matrix Generator,
   and 1080x1440 HD Specimen Card Canvas Renderer (Zero External Dependencies)
   ========================================================================== */

(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.CrustyAlchemy = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const CROCKFORD_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
  const CROCKFORD_LOOKUP = (function () {
    const map = {};
    for (let i = 0; i < CROCKFORD_ALPHABET.length; i++) {
      map[CROCKFORD_ALPHABET[i]] = i;
    }
    // Tolerant Crockford aliases on paste
    map.O = 0;
    map.I = 1;
    map.L = 1;
    return map;
  })();

  // Exact 12-bit Audio parameter schema (10 sliders + 2 booleans: phase_flip, reverse)
  const AUDIO_SCHEMA = [
    { key: "gain", min: -20, max: 60, step: 1, def: 0, type: "num", unit: "dB", signed: true },
    { key: "bass", min: -20, max: 40, step: 1, def: 0, type: "num", unit: "dB", signed: true },
    { key: "pitch", min: 0.5, max: 2.0, step: 0.05, def: 1.0, type: "num", unit: "x", decimals: 2 },
    { key: "speed", min: 0.5, max: 2.0, step: 0.05, def: 1.0, type: "num", unit: "x", decimals: 2 },
    { key: "treble", min: -30, max: 35, step: 1, def: 0, type: "num", unit: "dB", signed: true },
    { key: "lowpass", min: 250, max: 20000, step: 50, def: 20000, type: "num", unit: "Hz" },
    { key: "crush", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "echo", min: 0, max: 1000, step: 20, def: 0, type: "num", unit: "ms" },
    { key: "tremolo", min: 0, max: 40, step: 1, def: 0, type: "num", unit: "Hz" },
    { key: "pan", min: 0, max: 15, step: 0.5, def: 0, type: "num", unit: "Hz", decimals: 1 },
    { key: "phase_flip", def: false, type: "bool" },
    { key: "reverse", def: false, type: "bool" }
  ];

  // Exact 10-parameter Video schema (padded to 12-bit mask in V-only mode, 10 bits in X-dual mode)
  const VIDEO_SCHEMA = [
    { key: "saturation", min: -100, max: 100, step: 2, def: 0, type: "num", unit: "%", signed: true },
    { key: "contrast_burn", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "pixelate", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "fps_drop", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "bitrate_starve", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "blur", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "wide_stretch", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "alien_hue", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "rgb_glitch", min: 0, max: 100, step: 2, def: 0, type: "num", unit: "%" },
    { key: "cursed_invert", def: false, type: "bool" }
  ];

  // Equivalent Audio Lab mappings for Normal Mode's 24 built-in presets (drives LV.1-LV.4 naturally)
  const AUDIO_PRESET_EQUIV = {
    earrape: { gain: 38, bass: 18, crush: 24 },
    deep_fried: { gain: 42, bass: 24, crush: 44, lowpass: 3200 },
    megaphone: { gain: 30, treble: 24, echo: 140, lowpass: 3800 },
    sub_quake: { gain: 26, bass: 36, lowpass: 1800 },
    emp_rip: { gain: 36, crush: 68, tremolo: 18 },
    thermonuclear: { gain: 48, bass: 30, treble: 18, crush: 56 },
    minion_1x: { pitch: 1.55, gain: 8 },
    demon_1x: { pitch: 0.65, bass: 12, echo: 180 },
    hell_choir: { pitch: 0.72, echo: 420, tremolo: 9 },
    chipmunk_15x: { pitch: 1.45, speed: 1.45 },
    slowed_doom: { pitch: 0.75, speed: 0.78, echo: 260 },
    cyborg_voice: { crush: 42, echo: 80, tremolo: 24 },
    nokia_3g: { gain: 18, crush: 38, lowpass: 3400 },
    bad_bt: { crush: 58, tremolo: 14, lowpass: 4200 },
    bathroom: { echo: 280, lowpass: 3600 },
    cathedral: { echo: 680, bass: 8 },
    underwater: { lowpass: 550, bass: 12 },
    box_fan: { tremolo: 22, gain: 10 },
    panic_3d: { pan: 8.5, echo: 160 },
    alien_tape: { pitch: 1.28, tremolo: 12, pan: 3.5 },
    broken_dac: { crush: 76, gain: 22, phase_flip: true },
    brain_itch: { phase_flip: true, pan: 5.0, treble: 14 },
    tinnitus: { treble: 28, gain: 20, crush: 22 },
    sickness: { pan: 11.0, tremolo: 15, pitch: 0.88, phase_flip: true }
  };

  const VIDEO_PRESET_EQUIV = {
    light: { saturation: 28, contrast_burn: 24, pixelate: 16, fps_drop: 0, bitrate_starve: 22, blur: 14, wide_stretch: 0, alien_hue: 0, rgb_glitch: 0, cursed_invert: false },
    patina: { saturation: 64, contrast_burn: 58, pixelate: 34, fps_drop: 24, bitrate_starve: 52, blur: 26, wide_stretch: 0, alien_hue: 14, rgb_glitch: 18, cursed_invert: false },
    mosaic: { saturation: 38, contrast_burn: 36, pixelate: 84, fps_drop: 18, bitrate_starve: 42, blur: 8, wide_stretch: 0, alien_hue: 0, rgb_glitch: 0, cursed_invert: false },
    disaster: { saturation: 80, contrast_burn: 78, pixelate: 62, fps_drop: 64, bitrate_starve: 62, blur: 52, wide_stretch: 24, alien_hue: 0, rgb_glitch: 36, cursed_invert: false },
    nokia_2008: { saturation: -26, contrast_burn: 28, pixelate: 38, fps_drop: 84, bitrate_starve: 84, blur: 18, wide_stretch: 0, alien_hue: 0, rgb_glitch: 0, cursed_invert: false },
    cctv_ghost: { saturation: -68, contrast_burn: 76, pixelate: 20, fps_drop: 74, bitrate_starve: 58, blur: 46, wide_stretch: 0, alien_hue: 26, rgb_glitch: 24, cursed_invert: false }
  };

  const LEVEL_CODES = {
    0: "INNOCENT",
    1: "DUSTED",
    2: "REPOSTED",
    3: "CYBERCAFE",
    4: "LEAKAGE",
    5: "BIOHAZARD",
    6: "ARTIFACT",
    7: "OMEGA · UN BANNED"
  };

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function defaultAudioMap() {
    const out = {};
    for (let i = 0; i < AUDIO_SCHEMA.length; i++) {
      out[AUDIO_SCHEMA[i].key] = AUDIO_SCHEMA[i].def;
    }
    return out;
  }

  function defaultVideoMap() {
    const out = {};
    for (let i = 0; i < VIDEO_SCHEMA.length; i++) {
      out[VIDEO_SCHEMA[i].key] = VIDEO_SCHEMA[i].def;
    }
    return out;
  }

  function isParamDirty(spec, val) {
    if (spec.type === "bool") return Boolean(val) !== Boolean(spec.def);
    const n = Number(val === undefined || val === null ? spec.def : val);
    if (Number.isNaN(n)) return false;
    if (spec.key === "lowpass") return n < 19950;
    if (spec.key === "pitch" || spec.key === "speed") return Math.abs(n - spec.def) > 0.008;
    return Math.abs(n - spec.def) > Math.max(0.04, (spec.step || 1) * 0.25);
  }

  function normalizeVocalMode(rawMode, uiMode) {
    if (uiMode === "normal") return "full";
    const m = String(rawMode || "full").trim().toLowerCase();
    if (m === "vocals" || m === "speech" || m === "music") return "vocals";
    if (m === "bg") return "bg";
    return "full";
  }

  function normalizeBgMix(rawMix) {
    if (rawMix === undefined || rawMix === null) return 1.0;
    const n = Number(rawMix);
    if (Number.isNaN(n) || !Number.isFinite(n)) return 1.0;
    return clamp(n, 0.0, 1.0);
  }

  function normalizeFuseSec(rawFuse, uiMode) {
    if (uiMode === "normal") return 0;
    if (rawFuse === undefined || rawFuse === null || typeof rawFuse === "boolean") return 0;
    const n = Number(rawFuse);
    if (Number.isNaN(n) || !Number.isFinite(n) || n <= 0) return 0;
    return Math.round(clamp(n, 0, 60) * 10) / 10;
  }

  function resolveEffectiveState(st) {
    const s = st || {};
    const isPureAudio = Boolean(s.currentFile && s.currentFile.kind === "audio");
    const buffCount = Math.max(1, Number(s.comboCount || s.buff_count || 1));
    const reverseFlag = Boolean(s.reverseAudio !== undefined ? s.reverseAudio : (s.audioLab && s.audioLab.reverse));
    const vocalMode = normalizeVocalMode(
      s.vocalMode !== undefined ? s.vocalMode : s.vocal_mode,
      s.uiMode
    );
    const bgMix = vocalMode === "full"
      ? 1.0
      : normalizeBgMix(s.bgMix !== undefined ? s.bgMix : s.bg_mix);
    const fuseSec = normalizeFuseSec(
      s.fuseSec !== undefined ? s.fuseSec : s.fuse_sec,
      s.uiMode
    );

    const effAudio = defaultAudioMap();
    if (s.audioSource === "preset" && s.selectedPresetId && AUDIO_PRESET_EQUIV[s.selectedPresetId]) {
      Object.assign(effAudio, AUDIO_PRESET_EQUIV[s.selectedPresetId]);
    } else if (s.audioSource === "custom" && s.selectedCustomAudioId && s.recipes && Array.isArray(s.recipes.audio)) {
      const rec = s.recipes.audio.find((r) => r.id === s.selectedCustomAudioId);
      if (rec && rec.params) Object.assign(effAudio, rec.params);
      else if (s.audioLab) Object.assign(effAudio, s.audioLab);
    } else if (s.audioSource === "none" && s.audioLab && !s.selectedPresetId) {
      // If caller passed raw audioLab directly in unit tests without setting audioSource='lab'
      if (s.audioSource === undefined || isAnySchemaDirty(AUDIO_SCHEMA, s.audioLab)) {
        if (s.audioSource !== "none") Object.assign(effAudio, s.audioLab);
      }
    } else if (s.audioLab) {
      Object.assign(effAudio, s.audioLab);
    }
    if (s.audioSource === undefined && s.audioLab) {
      Object.assign(effAudio, s.audioLab);
    }
    effAudio.reverse = reverseFlag;

    const effVideo = defaultVideoMap();
    if (!isPureAudio) {
      if (s.videoParams) {
        Object.assign(effVideo, s.videoParams);
      } else if (s.activeVideoPreset && VIDEO_PRESET_EQUIV[s.activeVideoPreset]) {
        Object.assign(effVideo, VIDEO_PRESET_EQUIV[s.activeVideoPreset]);
      }
    }

    // Clamp all numeric fields into valid ranges
    for (let i = 0; i < AUDIO_SCHEMA.length; i++) {
      const sp = AUDIO_SCHEMA[i];
      if (sp.type === "bool") {
        effAudio[sp.key] = Boolean(effAudio[sp.key]);
      } else {
        const num = Number(effAudio[sp.key]);
        effAudio[sp.key] = Number.isNaN(num) ? sp.def : clamp(num, sp.min, sp.max);
      }
    }
    for (let i = 0; i < VIDEO_SCHEMA.length; i++) {
      const sp = VIDEO_SCHEMA[i];
      if (sp.type === "bool") {
        effVideo[sp.key] = Boolean(effVideo[sp.key]);
      } else {
        const num = Number(effVideo[sp.key]);
        effVideo[sp.key] = Number.isNaN(num) ? sp.def : clamp(num, sp.min, sp.max);
      }
    }

    return {
      audio: effAudio,
      video: effVideo,
      isPureAudio,
      buffCount,
      vocalMode,
      bgMix,
      fuseSec,
      isBuiltInAudioPresetOnly: Boolean(s.audioSource === "preset" && s.selectedPresetId)
    };
  }

  function isAnySchemaDirty(schema, obj) {
    if (!obj) return false;
    for (let i = 0; i < schema.length; i++) {
      if (isParamDirty(schema[i], obj[schema[i].key])) return true;
    }
    return false;
  }

  // ==========================================================================
  // 1. THREE-AXIS ALCHEMY DISASTER EVALUATION ENGINE (60fps Zero-IPC)
  // ==========================================================================

  function evaluateAlchemy(inputState) {
    const {
      audio: a,
      video: v,
      isPureAudio,
      buffCount,
      vocalMode,
      bgMix,
      fuseSec,
      isBuiltInAudioPresetOnly
    } = resolveEffectiveState(inputState);

    // Normalize Audio intensities to 0..100% scale for uniform physical slider travel
    const gainPosPct = a.gain > 0 ? (a.gain / 60) * 100 : 0;
    const gainAnyPct = a.gain >= 0 ? (a.gain / 60) * 100 : (Math.abs(a.gain) / 20) * 60;
    const bassAnyPct = a.bass >= 0 ? (a.bass / 40) * 100 : (Math.abs(a.bass) / 20) * 60;
    const pitchSignedPct = a.pitch >= 1.0 ? ((a.pitch - 1.0) / 1.0) * 100 : ((a.pitch - 1.0) / 0.5) * 100;
    const pitchAnyPct = Math.abs(pitchSignedPct);
    const speedAnyPct = a.speed >= 1.0 ? ((a.speed - 1.0) / 1.0) * 100 : ((1.0 - a.speed) / 0.5) * 100;
    const treblePosPct = a.treble > 0 ? (a.treble / 35) * 100 : 0;
    const trebleAnyPct = a.treble >= 0 ? (a.treble / 35) * 100 : (Math.abs(a.treble) / 30) * 75;
    const lowpassPct = a.lowpass < 19950 ? ((20000 - a.lowpass) / (20000 - 250)) * 100 : 0;
    const crushPct = a.crush;
    const echoPct = (a.echo / 1000) * 100;
    const tremoloPct = (a.tremolo / 40) * 100;
    const panPct = (a.pan / 15) * 100;

    // Normalize Video intensities to 0..100%
    const satAnyPct = Math.abs(v.saturation);
    const satPosPct = Math.max(0, v.saturation);
    const conPct = v.contrast_burn;
    const pixPct = v.pixelate;
    const fpsPct = v.fps_drop;
    const bitPct = v.bitrate_starve;
    const blurPct = v.blur;
    const widePct = v.wide_stretch;
    const huePct = v.alien_hue;
    const rgbPct = v.rgb_glitch;

    // Axis 1: Chaos (Diminishing-return exponential saturation curve c = 1 - exp(-2.2 * rawSum))
    const vocalBgAtten = (vocalMode !== "full" && bgMix < 0.99) ? (0.12 * (1.0 - bgMix)) : 0;
    const rawAudio =
      0.34 * (gainAnyPct / 100) +
      0.22 * (bassAnyPct / 100) +
      0.16 * (crushPct / 100) +
      0.15 * (lowpassPct / 100) +
      0.15 * (pitchAnyPct / 100) +
      0.13 * (speedAnyPct / 100) +
      0.13 * (trebleAnyPct / 100) +
      0.11 * (echoPct / 100) +
      0.11 * (tremoloPct / 100) +
      0.09 * (panPct / 100) +
      (a.phase_flip ? 0.11 : 0) +
      (a.reverse ? 0.15 : 0) +
      vocalBgAtten;

    const rawVideo = isPureAudio
      ? 0
      : (
          0.24 * (satAnyPct / 100) +
          0.24 * (conPct / 100) +
          0.22 * (pixPct / 100) +
          0.20 * (fpsPct / 100) +
          0.22 * (bitPct / 100) +
          0.16 * (blurPct / 100) +
          0.28 * (widePct / 100) +
          0.16 * (huePct / 100) +
          0.21 * (rgbPct / 100) +
          (v.cursed_invert ? 0.16 : 0)
        );

    const audioChaos = 1 - Math.exp(-2.2 * rawAudio);
    const videoChaos = 1 - Math.exp(-2.2 * rawVideo);
    const rawSum = rawAudio + rawVideo;
    const chaos = 100 * (1 - Math.exp(-2.2 * rawSum));

    const hasAudioActive = rawAudio > 0.005;
    const hasVideoActive = !isPureAudio && rawVideo > 0.005;
    const hasDualDomain = audioChaos >= 0.14 && videoChaos >= 0.14;

    if (!hasAudioActive && !hasVideoActive) {
      return {
        level: 0,
        code: LEVEL_CODES[0],
        isCharred: false,
        wallJitter: false,
        bruteForceCapped: false,
        chaos: 0,
        audioChaos: 0,
        videoChaos: 0,
        integrity: 1.0,
        score: 0,
        hasDualDomain: false,
        reactions: [],
        synergyParams: [],
        conflictParams: [],
        buffCount,
        vocalMode,
        bgMix,
        fuseSec
      };
    }

    // Axis 2: Integrity (Fire Control / Intelligibility 0.0 .. 1.0)
    let integrity = 1.0;
    const conflictSet = new Set();

    // 2a. Visual Mud Conflict: blur > 65 && pixelate > 65 && bitrate_starve > 65 -> -0.45
    if (!isPureAudio && blurPct > 65 && pixPct > 65 && bitPct > 65) {
      integrity -= 0.45;
      conflictSet.add("blur");
      conflictSet.add("pixelate");
      conflictSet.add("bitrate_starve");
    }

    // 2b. Visual Overburn Conflict: saturation > 85 && contrast > 85 && cursed_invert -> -0.30
    if (!isPureAudio && satPosPct > 85 && conPct > 85 && v.cursed_invert) {
      integrity -= 0.30;
      conflictSet.add("saturation");
      conflictSet.add("contrast_burn");
      conflictSet.add("cursed_invert");
    }

    // 2c. Audio Mud Conflict: gain > 75% && echo > 65% && tremolo > 65% && lowpass < 600 -> -0.45
    if (gainPosPct > 75 && echoPct > 65 && tremoloPct > 65 && a.lowpass < 600) {
      integrity -= 0.45;
      conflictSet.add("gain");
      conflictSet.add("echo");
      conflictSet.add("tremolo");
      conflictSet.add("lowpass");
    }

    // 2d. Mindless All-Max Penalty (> 7 parameters simultaneously > 85%) -> -0.40
    const highEntries = [
      ["gain", gainAnyPct],
      ["bass", bassAnyPct],
      ["pitch", pitchAnyPct],
      ["speed", speedAnyPct],
      ["treble", trebleAnyPct],
      ["lowpass", lowpassPct],
      ["crush", crushPct],
      ["echo", echoPct],
      ["tremolo", tremoloPct],
      ["pan", panPct]
    ];
    if (!isPureAudio) {
      highEntries.push(
        ["saturation", satAnyPct],
        ["contrast_burn", conPct],
        ["pixelate", pixPct],
        ["fps_drop", fpsPct],
        ["bitrate_starve", bitPct],
        ["blur", blurPct],
        ["wide_stretch", widePct],
        ["alien_hue", huePct],
        ["rgb_glitch", rgbPct]
      );
    }
    const maxedKeys = [];
    for (let i = 0; i < highEntries.length; i++) {
      if (highEntries[i][1] > 85) maxedKeys.push(highEntries[i][0]);
    }
    if (maxedKeys.length > 7) {
      integrity -= 0.40;
      for (let i = 0; i < maxedKeys.length; i++) conflictSet.add(maxedKeys[i]);
    }

    integrity = clamp(Number(integrity.toFixed(3)), 0.05, 1.0);
    const isCharred = integrity < 0.35;

    // Axis 3: 6 Hidden Chemical Reactions (20%-30% sweet-spot tolerance, internal multipliers only)
    const reactions = [];
    const synergySet = new Set();

    // 1. ASPECT_CONTRAST: wide_stretch >= 55 && (audio inactive || audio_chaos < 0.25)
    if (!isPureAudio && widePct >= 55 && (!hasAudioActive || audioChaos < 0.25)) {
      reactions.push({ id: "ASPECT_CONTRAST", mult: 1.40 });
      synergySet.add("wide_stretch");
    }

    // 2. RELIC_2006: fps_drop in 35..80 && bitrate_starve >= 40 && (pixelate >= 30 || lowpass <= 2800)
    if (
      !isPureAudio &&
      fpsPct >= 35 &&
      fpsPct <= 80 &&
      bitPct >= 40 &&
      (pixPct >= 30 || a.lowpass <= 2800)
    ) {
      reactions.push({ id: "RELIC_2006", mult: 1.30 });
      synergySet.add("fps_drop");
      synergySet.add("bitrate_starve");
      if (pixPct >= 30) synergySet.add("pixelate");
      if (a.lowpass <= 2800) synergySet.add("lowpass");
    }

    // 3. CYBERCAFE_MIC: gain >= 55% && treble >= 45% && echo in 15%..55% && lowpass >= 3000
    // (Skip auto-firing on untouched Normal single-click preset so Normal single preset stays LV.1-LV.3)
    if (
      !isBuiltInAudioPresetOnly &&
      gainPosPct >= 55 &&
      treblePosPct >= 45 &&
      echoPct >= 15 &&
      echoPct <= 55 &&
      a.lowpass >= 3000
    ) {
      reactions.push({ id: "CYBERCAFE_MIC", mult: 1.30 });
      synergySet.add("gain");
      synergySet.add("treble");
      synergySet.add("echo");
    }

    // 4. HAUNTED_CCTV: (alien_hue >= 40 || cursed_invert) && fps_drop >= 40 && (pitch < -15% || tremolo >= 30%)
    if (
      !isPureAudio &&
      (huePct >= 40 || v.cursed_invert) &&
      fpsPct >= 40 &&
      (pitchSignedPct < -15 || tremoloPct >= 30)
    ) {
      reactions.push({ id: "HAUNTED_CCTV", mult: 1.35 });
      if (huePct >= 40) synergySet.add("alien_hue");
      if (v.cursed_invert) synergySet.add("cursed_invert");
      synergySet.add("fps_drop");
      if (pitchSignedPct < -15) synergySet.add("pitch");
      if (tremoloPct >= 30) synergySet.add("tremolo");
    }

    // 5. TEMPORAL_FRACTURE: reverse === true && (|speed - 1.0| >= 0.15 || rgb_glitch >= 35)
    if (a.reverse && (Math.abs(a.speed - 1.0) >= 0.15 || (!isPureAudio && rgbPct >= 35))) {
      reactions.push({ id: "TEMPORAL_FRACTURE", mult: 1.30 });
      if (Math.abs(a.speed - 1.0) >= 0.15) synergySet.add("speed");
      if (!isPureAudio && rgbPct >= 35) synergySet.add("rgb_glitch");
    }

    // 6. MULTI_GEN_BUFF: buff_count >= 2 && Integrity >= 0.55
    if (buffCount >= 2 && integrity >= 0.55) {
      reactions.push({ id: "MULTI_GEN_BUFF", mult: buffCount >= 3 ? 1.40 : 1.25 });
    }

    // 7. WALMART_MIC (v2.4): Isolated VOCALS + clean BG (>=50%) + clean/minimal video + heavy vocal gain/crush
    if (
      vocalMode === "vocals" &&
      bgMix >= 0.5 &&
      videoChaos < 0.22 &&
      (gainPosPct >= 35 || crushPct >= 40 || (gainPosPct >= 22 && crushPct >= 20))
    ) {
      reactions.push({ id: "WALMART_MIC", mult: 1.45 });
      if (gainPosPct >= 22) synergySet.add("gain");
      if (crushPct >= 20) synergySet.add("crush");
    }

    // 8. CURSED_BGM (v2.4): Inverted BG crust + clean VOCALS (>=50%) + heavy distortion / bass / pitch warp on BG
    const bassPosPct = a.bass > 0 ? (a.bass / 40) * 100 : 0;
    if (
      vocalMode === "bg" &&
      bgMix >= 0.5 &&
      (
        gainPosPct >= 35 ||
        crushPct >= 38 ||
        bassPosPct >= 40 ||
        pitchAnyPct >= 24 ||
        (gainPosPct >= 22 && (crushPct >= 20 || bassPosPct >= 25))
      )
    ) {
      reactions.push({ id: "CURSED_BGM", mult: 1.45 });
      if (gainPosPct >= 22) synergySet.add("gain");
      if (crushPct >= 20) synergySet.add("crush");
      if (bassPosPct >= 25) synergySet.add("bass");
      if (pitchAnyPct >= 24) synergySet.add("pitch");
    }

    // 9. TIME_BOMB (v2.4): Delayed FUSE detonation (>= 1.5s) + meaningful audio/video blast intensity
    if (fuseSec >= 1.5 && (chaos >= 18 || audioChaos >= 0.18 || videoChaos >= 0.18)) {
      reactions.push({ id: "TIME_BOMB", mult: 1.35 });
    }

    let synergyMult = 1.0;
    for (let i = 0; i < reactions.length; i++) {
      synergyMult *= reactions[i].mult;
    }
    synergyMult = Math.min(2.6, synergyMult);

    const score = chaos * integrity * synergyMult;

    // Brute-force Hard Gate: without ANY chemical reaction AND without A/V dual synergy -> hard cap LV.3!
    const bruteForceCapped = reactions.length === 0 && !hasDualDomain;

    let level = 1;
    if (score >= 25) level = 2;
    if (score >= 48) level = 3;

    if (!isCharred && !bruteForceCapped) {
      if (integrity >= 0.50 && score >= 64) {
        level = 4;
      }
      if (reactions.length >= 1 && integrity >= 0.55 && score >= 84) {
        level = 5;
      }
      if (
        hasDualDomain &&
        (reactions.length >= 2 || (buffCount >= 2 && reactions.length >= 1)) &&
        integrity >= 0.55 &&
        score >= 104
      ) {
        level = 6;
      }
      if (
        reactions.length >= 2 &&
        (hasDualDomain || buffCount >= 2) &&
        integrity >= 0.65 &&
        score >= 122
      ) {
        level = 7;
      }
    }

    const wallJitter = Boolean(!isCharred && bruteForceCapped && chaos >= 55);

    return {
      level,
      code: isCharred ? "CHARRED" : LEVEL_CODES[level],
      levelCode: LEVEL_CODES[level],
      isCharred,
      wallJitter,
      bruteForceCapped,
      chaos: Number(chaos.toFixed(2)),
      audioChaos: Number(audioChaos.toFixed(3)),
      videoChaos: Number(videoChaos.toFixed(3)),
      integrity,
      score: Number(score.toFixed(2)),
      hasDualDomain,
      reactions: reactions.map((r) => r.id),
      synergyParams: isCharred ? [] : Array.from(synergySet),
      conflictParams: Array.from(conflictSet),
      buffCount,
      vocalMode,
      bgMix,
      fuseSec
    };
  }

  // ==========================================================================
  // 2. CRUSTY3 OFFLINE COMPACT SHORT-CODE CODEC (Crockford Base32 + CRC-6)
  // ==========================================================================

  function computeCrc6(bits) {
    // Polynomial x^6 + x + 1 (0x03), non-zero seed mixed with bit-length parity
    let crc = (0x2d ^ (bits.length & 0x3f)) & 0x3f;
    for (let i = 0; i < bits.length; i++) {
      const fb = ((crc >> 5) & 1) ^ (bits[i] & 1);
      crc = ((crc << 1) & 0x3f) ^ (fb ? 0x03 : 0x00);
    }
    return crc & 0x3f;
  }

  function pushBits(arr, val, width) {
    for (let i = width - 1; i >= 0; i--) {
      arr.push((val >> i) & 1);
    }
  }

  function readBits(bits, cursorObj, width) {
    if (cursorObj.pos + width > bits.length) {
      throw new Error("Unexpected end of CRUSTY3 bitstream");
    }
    let val = 0;
    for (let i = 0; i < width; i++) {
      val = (val << 1) | (bits[cursorObj.pos++] & 1);
    }
    return val;
  }

  function quantize6(val, min, max) {
    const u = clamp((Number(val) - min) / (max - min), 0, 1);
    return clamp(Math.round(u * 63), 0, 63);
  }

  function dequantize6(q, spec) {
    const raw = spec.min + (clamp(q, 0, 63) / 63) * (spec.max - spec.min);
    if (spec.decimals) {
      const f = Math.pow(10, spec.decimals);
      return Math.round(raw * f) / f;
    }
    return Math.round(raw);
  }

  function groupHyphens4(str) {
    const parts = [];
    for (let i = 0; i < str.length; i += 4) {
      parts.push(str.slice(i, i + 4));
    }
    return parts.join("-");
  }

  function encodeCrusty3(inputState) {
    const { audio: a, video: v, isPureAudio, vocalMode, bgMix, fuseSec } = resolveEffectiveState(inputState);
    const hasVocalIso = vocalMode === "vocals" || vocalMode === "bg";
    const fuseSteps = fuseSec > 0 ? Math.max(1, Math.min(120, Math.round(clamp(fuseSec, 0, 60) * 2))) : 0;
    const hasFuse = fuseSteps > 0;
    const audioDirty = isAnySchemaDirty(AUDIO_SCHEMA, a) || hasVocalIso;
    const videoDirty = !isPureAudio && isAnySchemaDirty(VIDEO_SCHEMA, v);

    let typeBits = 1; // 01 = Audio 'A'
    let typeChar = "A";
    if (audioDirty && videoDirty) {
      typeBits = 3; // 11 = Dual 'X'
      typeChar = "X";
    } else if (videoDirty && !audioDirty) {
      typeBits = 2; // 10 = Video 'V'
      typeChar = "V";
    }

    const useV2 = hasVocalIso || hasFuse;
    const bits = [];
    // Version 00 = standard v2.2 FULL MIX & fuseSec=0 (bit-identical); 10 (ver=2) = v2.4 sparse vocal/bg + fuse trailer
    pushBits(bits, useV2 ? 2 : 0, 2);
    pushBits(bits, typeBits, 2);

    const activeItems = [];
    if (typeChar === "A") {
      for (let i = 0; i < 12; i++) {
        const sp = AUDIO_SCHEMA[i];
        const dirty = isParamDirty(sp, a[sp.key]);
        bits.push(dirty ? 1 : 0);
        if (dirty) activeItems.push({ sp, val: a[sp.key] });
      }
    } else if (typeChar === "V") {
      for (let i = 0; i < 10; i++) {
        const sp = VIDEO_SCHEMA[i];
        const dirty = isParamDirty(sp, v[sp.key]);
        bits.push(dirty ? 1 : 0);
        if (dirty) activeItems.push({ sp, val: v[sp.key] });
      }
      // Pad 10-bit video mask to 12 bits per spec (`12 bits` Audio/Video sparse bitmask)
      bits.push(0, 0);
    } else {
      // Dual 'X': 22-bit sparse bitmask (12 Audio + 10 Video)
      for (let i = 0; i < 12; i++) {
        const sp = AUDIO_SCHEMA[i];
        const dirty = isParamDirty(sp, a[sp.key]);
        bits.push(dirty ? 1 : 0);
        if (dirty) activeItems.push({ sp, val: a[sp.key] });
      }
      for (let i = 0; i < 10; i++) {
        const sp = VIDEO_SCHEMA[i];
        const dirty = isParamDirty(sp, v[sp.key]);
        bits.push(dirty ? 1 : 0);
        if (dirty) activeItems.push({ sp, val: v[sp.key] });
      }
    }

    for (let i = 0; i < activeItems.length; i++) {
      const { sp, val } = activeItems[i];
      if (sp.type === "bool") {
        bits.push(val ? 1 : 0);
      } else {
        pushBits(bits, quantize6(val, sp.min, sp.max), 6);
      }
    }

    // Sparse v2.4 trailer (ver = 2): supports A / V / X
    if (useV2) {
      const emitVocal = (typeChar === "A" || typeChar === "X") && hasVocalIso;
      bits.push(emitVocal ? 1 : 0);
      if (emitVocal) {
        bits.push(vocalMode === "bg" ? 1 : 0);
        const hasCustomMix = Math.abs(bgMix - 1.0) >= 0.01;
        bits.push(hasCustomMix ? 1 : 0);
        if (hasCustomMix) {
          pushBits(bits, quantize6(bgMix, 0.0, 1.0), 6);
        }
      }
      bits.push(hasFuse ? 1 : 0);
      if (hasFuse) {
        pushBits(bits, fuseSteps, 7);
      }
    }

    const crc = computeCrc6(bits);
    pushBits(bits, crc, 6);

    const payloadBitsLen = bits.length;
    while (bits.length % 5 !== 0) {
      bits.push(0);
    }

    let b32 = "";
    for (let i = 0; i < bits.length; i += 5) {
      const chunk =
        (bits[i] << 4) |
        (bits[i + 1] << 3) |
        (bits[i + 2] << 2) |
        (bits[i + 3] << 1) |
        bits[i + 4];
      b32 += CROCKFORD_ALPHABET[chunk];
    }

    const grouped = groupHyphens4(b32);
    const shortCode = `CL-${typeChar}-${grouped}`;
    const bracketTag = `CRUSTY//${typeChar}-${grouped}`;
    const evalRes = evaluateAlchemy(inputState);

    return {
      type: typeChar,
      rawPayload: b32,
      groupedPayload: grouped,
      payloadLength: b32.length,
      bitLength: payloadBitsLen,
      shortCode,
      bracketTag,
      alchemy: evalRes
    };
  }

  const CRUSTY3_REGEX = /\[?(?:CRUSTY\/\/|CL-)([AVX])-([0-9A-Za-z-]+)\]?/i;
  const CRUSTY2_REGEX = /(CRUSTY2-[AV]:[A-Za-z0-9_-]+)/;

  function decodeCrusty3(rawText) {
    const text = String(rawText || "").trim();
    const m = text.match(CRUSTY3_REGEX);
    if (!m) {
      throw new Error("No CRUSTY3 short code found in text");
    }

    const typeChar = m[1].toUpperCase();
    const cleanB32 = m[2].replace(/-/g, "").toUpperCase();
    if (cleanB32.length < 4 || cleanB32.length > 40) {
      throw new Error("Invalid CRUSTY3 code length");
    }

    // Strictly reject disallowed ambiguous character 'U' while accepting Crockford base32
    const bits = [];
    for (let i = 0; i < cleanB32.length; i++) {
      const ch = cleanB32[i];
      if (ch === "U" || !Object.prototype.hasOwnProperty.call(CROCKFORD_LOOKUP, ch)) {
        throw new Error(`Invalid Crockford Base32 character: ${ch}`);
      }
      pushBits(bits, CROCKFORD_LOOKUP[ch], 5);
    }

    const cur = { pos: 0 };
    const ver = readBits(bits, cur, 2);
    if (ver !== 0 && ver !== 1 && ver !== 2) {
      throw new Error(`Unsupported CRUSTY version bits: ${ver}`);
    }

    const typeBits = readBits(bits, cur, 2);
    const expectedTypeBits = typeChar === "A" ? 1 : (typeChar === "V" ? 2 : 3);
    if (typeBits !== expectedTypeBits) {
      throw new Error("CRUSTY3 type header mismatch (corrupted prefix/header)");
    }

    const audioOut = defaultAudioMap();
    const videoOut = defaultVideoMap();
    const activeSpecs = [];

    if (typeChar === "A") {
      for (let i = 0; i < 12; i++) {
        if (readBits(bits, cur, 1) === 1) {
          activeSpecs.push({ target: audioOut, sp: AUDIO_SCHEMA[i] });
        }
      }
    } else if (typeChar === "V") {
      for (let i = 0; i < 10; i++) {
        if (readBits(bits, cur, 1) === 1) {
          activeSpecs.push({ target: videoOut, sp: VIDEO_SCHEMA[i] });
        }
      }
      const reserved = readBits(bits, cur, 2);
      if (reserved !== 0) {
        throw new Error("Corrupted CRUSTY3 video mask padding bits");
      }
    } else {
      for (let i = 0; i < 12; i++) {
        if (readBits(bits, cur, 1) === 1) {
          activeSpecs.push({ target: audioOut, sp: AUDIO_SCHEMA[i] });
        }
      }
      for (let i = 0; i < 10; i++) {
        if (readBits(bits, cur, 1) === 1) {
          activeSpecs.push({ target: videoOut, sp: VIDEO_SCHEMA[i] });
        }
      }
    }

    for (let i = 0; i < activeSpecs.length; i++) {
      const { target, sp } = activeSpecs[i];
      if (sp.type === "bool") {
        target[sp.key] = readBits(bits, cur, 1) === 1;
      } else {
        const q = readBits(bits, cur, 6);
        target[sp.key] = dequantize6(q, sp);
      }
    }

    let vocalMode = "full";
    let bgMix = 1.0;
    let fuseSec = 0;
    if (ver === 1) {
      if (typeChar === "V") {
        throw new Error("Invalid CRUSTY3 vocal trailer on V-only token");
      }
      // Legacy v2.3 compatibility: map both old speech (0) and music (1) safely to "vocals"
      readBits(bits, cur, 1);
      vocalMode = "vocals";
      const hasCustomBg = readBits(bits, cur, 1) === 1;
      if (hasCustomBg) {
        const qBg = readBits(bits, cur, 6);
        bgMix = Math.round((clamp(qBg, 0, 63) / 63) * 100) / 100;
      }
    } else if (ver === 2) {
      const hasVocal = readBits(bits, cur, 1) === 1;
      if (hasVocal) {
        if (typeChar === "V") {
          throw new Error("Invalid CRUSTY3 vocal trailer on V-only token");
        }
        const isBg = readBits(bits, cur, 1) === 1;
        vocalMode = isBg ? "bg" : "vocals";
        const hasCustomMix = readBits(bits, cur, 1) === 1;
        if (hasCustomMix) {
          const qBg = readBits(bits, cur, 6);
          bgMix = Math.round((clamp(qBg, 0, 63) / 63) * 100) / 100;
        }
      }
      const hasFuse = readBits(bits, cur, 1) === 1;
      if (hasFuse) {
        const qFuse = readBits(bits, cur, 7);
        if (qFuse > 120) {
          throw new Error("Out-of-range CRUSTY3 fuse value");
        }
        fuseSec = Number((qFuse / 2).toFixed(1));
      }
    }

    const dataEndPos = cur.pos;
    const gotCrc = readBits(bits, cur, 6);
    const totalExactBits = cur.pos;
    const expectedChars = Math.ceil(totalExactBits / 5);
    if (cleanB32.length !== expectedChars) {
      throw new Error("CRUSTY3 trailing/truncated character length mismatch");
    }

    // Verify trailing pad bits are strictly 0
    for (let p = totalExactBits; p < bits.length; p++) {
      if (bits[p] !== 0) {
        throw new Error("Non-zero padding bits in CRUSTY3 token");
      }
    }

    const expectedCrc = computeCrc6(bits.slice(0, dataEndPos));
    if (gotCrc !== expectedCrc) {
      throw new Error("CRUSTY3 CRC-6 checksum failed");
    }

    const canonicalPayload = cleanB32
      .replace(/O/g, "0")
      .replace(/[IL]/g, "1");
    const canonicalCode = `CL-${typeChar}-${groupHyphens4(canonicalPayload)}`;

    const reverseAudio = Boolean(audioOut.reverse);
    const audioLab = { ...audioOut };
    delete audioLab.reverse;

    return {
      ok: true,
      version: 3,
      type: typeChar,
      hasAudio: typeChar === "A" || typeChar === "X",
      hasVideo: typeChar === "V" || typeChar === "X",
      shortCode: canonicalCode,
      audioLab,
      reverseAudio,
      videoParams: videoOut,
      vocalMode,
      vocal_mode: vocalMode,
      bgMix,
      bg_mix: bgMix,
      fuseSec,
      fuse_sec: fuseSec
    };
  }

  function extractCrustyCode(rawText) {
    const text = String(rawText || "").trim();
    if (!text) return null;
    if (CRUSTY3_REGEX.test(text)) {
      try {
        const dec = decodeCrusty3(text);
        return { kind: "crusty3", shortCode: dec.shortCode, decoded: dec };
      } catch (_) {
        return null;
      }
    }
    const m2 = text.match(CRUSTY2_REGEX);
    if (m2) {
      return { kind: "crusty2", shortCode: m2[1], raw: m2[1] };
    }
    return null;
  }

  function formatShareCopyText(encoded, mode, meta) {
    const m = meta || {};
    if (mode === "raw") {
      return encoded.shortCode;
    }
    if (mode === "blind") {
      const blindFmt = m.blindFmt || "[{code}] ⚠️ Unknown Specimen (Volume <20%)";
      return blindFmt.replace("{code}", encoded.bracketTag);
    }
    // Default: 'meme'
    const title = m.reactionTitle || m.levelTitle || encoded.alchemy.levelCode;
    return `[${encoded.bracketTag}] ${title} · LV.${encoded.alchemy.level}`;
  }

  function summarizeActiveParams(inputState, maxItems) {
    const { audio: a, video: v, isPureAudio, vocalMode, bgMix, fuseSec } = resolveEffectiveState(inputState);
    const limit = maxItems || 4;
    const tags = [];

    if (fuseSec > 0) {
      tags.push(`FUSE ${fuseSec.toFixed(1)}s`);
    }

    if (vocalMode === "vocals" || vocalMode === "bg") {
      const mixKey = vocalMode === "bg" ? "VOCAL" : "BG";
      const bgTag = bgMix < 0.99 ? ` (${mixKey} ${Math.round(bgMix * 100)}%)` : "";
      tags.push(`TARGET:${vocalMode.toUpperCase()}${bgTag}`);
    }

    if (Math.abs(a.gain) >= 1) tags.push(`GAIN ${a.gain > 0 ? "+" : ""}${Math.round(a.gain)}dB`);
    if (Math.abs(a.bass) >= 1) tags.push(`BASS ${a.bass > 0 ? "+" : ""}${Math.round(a.bass)}dB`);
    if (a.crush >= 2) tags.push(`CRUSH ${Math.round(a.crush)}%`);
    if (a.lowpass < 19500) {
      const khz = a.lowpass >= 1000 ? `${(a.lowpass / 1000).toFixed(1)}kHz` : `${Math.round(a.lowpass)}Hz`;
      tags.push(`LOWPASS ${khz}`);
    }
    if (Math.abs(a.pitch - 1.0) >= 0.03) tags.push(`PITCH ${a.pitch.toFixed(2)}x`);
    if (Math.abs(a.speed - 1.0) >= 0.03) tags.push(`SPEED ${a.speed.toFixed(2)}x`);
    if (a.echo >= 20) tags.push(`ECHO ${Math.round(a.echo)}ms`);
    if (a.reverse) tags.push("REVERSE");

    if (!isPureAudio) {
      if (v.wide_stretch >= 2) tags.push(`STRETCH ${Math.round(v.wide_stretch)}%`);
      if (Math.abs(v.saturation) >= 2) tags.push(`SAT ${v.saturation > 0 ? "+" : ""}${Math.round(v.saturation)}%`);
      if (v.contrast_burn >= 2) tags.push(`BURN ${Math.round(v.contrast_burn)}%`);
      if (v.pixelate >= 2) tags.push(`PIXEL ${Math.round(v.pixelate)}%`);
      if (v.fps_drop >= 2) tags.push(`FPS-DROP ${Math.round(v.fps_drop)}%`);
      if (v.bitrate_starve >= 2) tags.push(`STARVE ${Math.round(v.bitrate_starve)}%`);
      if (v.rgb_glitch >= 2) tags.push(`GLITCH ${Math.round(v.rgb_glitch)}%`);
      if (v.cursed_invert) tags.push("INVERT");
    }

    if (!tags.length) return "RAW SIGNAL // UNTOUCHED";
    return tags.slice(0, limit).join(" / ");
  }

  // ==========================================================================
  // 3. LIGHTWEIGHT PURE-JS QR CODE GENERATOR (ISO 18004 V1-V4, Byte Mode, ECC-M)
  // ==========================================================================

  // Version 1..4 ECC-M specs: [size, dataCodewords, ecCodewords, alignmentCenterOrZero]
  const QR_V_SPECS = [
    null,
    { ver: 1, size: 21, dataBytes: 16, ecBytes: 10, align: [] },
    { ver: 2, size: 25, dataBytes: 28, ecBytes: 16, align: [6, 18] },
    { ver: 3, size: 29, dataBytes: 44, ecBytes: 26, align: [6, 22] },
    { ver: 4, size: 33, dataBytes: 64, ecBytes: 36, align: [6, 26] } // 2 blocks of (32,18)
  ];

  const GF_EXP = new Uint8Array(512);
  const GF_LOG = new Uint8Array(256);
  (function initGF() {
    let x = 1;
    for (let i = 0; i < 255; i++) {
      GF_EXP[i] = x;
      GF_LOG[x] = i;
      x <<= 1;
      if (x & 0x100) x ^= 0x11d;
    }
    for (let i = 255; i < 512; i++) {
      GF_EXP[i] = GF_EXP[i - 255];
    }
  })();

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return GF_EXP[GF_LOG[a] + GF_LOG[b]];
  }

  function rsGeneratorPoly(degree) {
    let poly = [1];
    for (let i = 0; i < degree; i++) {
      const next = new Array(poly.length + 1).fill(0);
      const root = GF_EXP[i];
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], root);
      }
      poly = next;
    }
    return poly;
  }

  function rsComputeRemainder(data, ecLen) {
    const gen = rsGeneratorPoly(ecLen);
    const rem = new Array(ecLen).fill(0);
    for (let i = 0; i < data.length; i++) {
      const factor = data[i] ^ rem[0];
      rem.shift();
      rem.push(0);
      if (factor !== 0) {
        for (let j = 0; j < ecLen; j++) {
          rem[j] ^= gfMul(gen[j + 1], factor);
        }
      }
    }
    return rem;
  }

  function utf8Bytes(str) {
    const out = [];
    for (let i = 0; i < str.length; i++) {
      let c = str.charCodeAt(i);
      if (c < 0x80) {
        out.push(c);
      } else if (c < 0x800) {
        out.push(0xc0 | (c >> 6), 0x80 | (c & 0x3f));
      } else {
        out.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f));
      }
    }
    return out;
  }

  function generateMicroQR(text) {
    const rawBytes = utf8Bytes(String(text || "CRUSTY-V22").slice(0, 60));
    let spec = QR_V_SPECS[1];
    for (let v = 1; v <= 4; v++) {
      // Byte mode overhead: 4-bit mode + 8-bit len = 12 bits (+4 terminator <= 2 bytes)
      if (rawBytes.length + 2 <= QR_V_SPECS[v].dataBytes) {
        spec = QR_V_SPECS[v];
        break;
      }
      spec = QR_V_SPECS[4];
    }

    const payload = rawBytes.slice(0, spec.dataBytes - 2);
    const bitStream = [];
    pushBits(bitStream, 0x4, 4); // Byte mode 0100
    pushBits(bitStream, payload.length, 8);
    for (let i = 0; i < payload.length; i++) {
      pushBits(bitStream, payload[i], 8);
    }

    const maxBits = spec.dataBytes * 8;
    const term = Math.min(4, maxBits - bitStream.length);
    for (let i = 0; i < term; i++) bitStream.push(0);
    while (bitStream.length % 8 !== 0) bitStream.push(0);

    const dataCw = [];
    for (let i = 0; i < bitStream.length; i += 8) {
      let b = 0;
      for (let j = 0; j < 8; j++) b = (b << 1) | bitStream[i + j];
      dataCw.push(b);
    }
    const padBytes = [0xec, 0x11];
    let padIdx = 0;
    while (dataCw.length < spec.dataBytes) {
      dataCw.push(padBytes[padIdx % 2]);
      padIdx++;
    }

    let finalCodewords = [];
    if (spec.ver < 4) {
      const ecCw = rsComputeRemainder(dataCw, spec.ecBytes);
      finalCodewords = dataCw.concat(ecCw);
    } else {
      // Version 4-M uses 2 interleaved blocks of (32 data, 18 ec)
      const b1 = dataCw.slice(0, 32);
      const b2 = dataCw.slice(32, 64);
      const e1 = rsComputeRemainder(b1, 18);
      const e2 = rsComputeRemainder(b2, 18);
      for (let i = 0; i < 32; i++) finalCodewords.push(b1[i], b2[i]);
      for (let i = 0; i < 18; i++) finalCodewords.push(e1[i], e2[i]);
    }

    const N = spec.size;
    const grid = Array.from({ length: N }, () => new Array(N).fill(0));
    const reserved = Array.from({ length: N }, () => new Array(N).fill(false));

    function setMod(r, c, dark) {
      if (r >= 0 && r < N && c >= 0 && c < N) {
        grid[r][c] = dark ? 1 : 0;
        reserved[r][c] = true;
      }
    }

    function placeFinder(top, left) {
      for (let r = -1; r <= 7; r++) {
        for (let c = -1; c <= 7; c++) {
          const inOuter = r >= 0 && r <= 6 && c >= 0 && c <= 6;
          const onBorder = r === 0 || r === 6 || c === 0 || c === 6;
          const inCore = r >= 2 && r <= 4 && c >= 2 && c <= 4;
          setMod(top + r, left + c, inOuter && (onBorder || inCore));
        }
      }
    }

    placeFinder(0, 0);
    placeFinder(0, N - 7);
    placeFinder(N - 7, 0);

    if (spec.align.length) {
      for (let i = 0; i < spec.align.length; i++) {
        for (let j = 0; j < spec.align.length; j++) {
          const ar = spec.align[i];
          const ac = spec.align[j];
          if (reserved[ar][ac]) continue;
          for (let dr = -2; dr <= 2; dr++) {
            for (let dc = -2; dc <= 2; dc++) {
              const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
              setMod(ar + dr, ac + dc, dark);
            }
          }
        }
      }
    }

    // Timing lines
    for (let i = 8; i < N - 8; i++) {
      if (!reserved[6][i]) setMod(6, i, i % 2 === 0);
      if (!reserved[i][6]) setMod(i, 6, i % 2 === 0);
    }

    // Dark module & reserve format info strips
    setMod(N - 8, 8, true);
    for (let i = 0; i < 9; i++) {
      if (!reserved[8][i]) reserved[8][i] = true;
      if (!reserved[i][8]) reserved[i][8] = true;
    }
    for (let i = 0; i < 8; i++) {
      reserved[8][N - 1 - i] = true;
      reserved[N - 1 - i][8] = true;
    }

    // Zig-zag upward/downward data bit placement with Mask 0 ((r + c) % 2 === 0)
    const allBits = [];
    for (let i = 0; i < finalCodewords.length; i++) {
      pushBits(allBits, finalCodewords[i], 8);
    }

    let bitIdx = 0;
    let upward = true;
    for (let right = N - 1; right >= 1; right -= 2) {
      if (right === 6) right = 5;
      for (let vert = 0; vert < N; vert++) {
        const r = upward ? N - 1 - vert : vert;
        for (let j = 0; j < 2; j++) {
          const c = right - j;
          if (reserved[r][c]) continue;
          let dark = bitIdx < allBits.length ? allBits[bitIdx++] === 1 : false;
          if ((r + c) % 2 === 0) dark = !dark; // Mask 0
          grid[r][c] = dark ? 1 : 0;
        }
      }
      upward = !upward;
    }

    // Format info for ECC-M (00) + Mask 0 (000) -> precomputed BCH masked with 101010000010010 = 0x5412
    const formatBits = 0x5412;
    for (let i = 0; i <= 5; i++) grid[8][i] = (formatBits >> (14 - i)) & 1;
    grid[8][7] = (formatBits >> 8) & 1;
    grid[8][8] = (formatBits >> 7) & 1;
    grid[7][8] = (formatBits >> 6) & 1;
    for (let i = 0; i <= 5; i++) grid[5 - i][8] = (formatBits >> (5 - i)) & 1;

    for (let i = 0; i < 7; i++) grid[N - 1 - i][8] = (formatBits >> (14 - i)) & 1;
    for (let i = 0; i < 8; i++) grid[8][N - 8 + i] = (formatBits >> (7 - i)) & 1;

    return {
      version: spec.ver,
      size: N,
      modules: grid
    };
  }

  function drawQrMatrix(ctx, qr, x, y, boxSize, fgColor, bgColor) {
    const N = qr.size;
    const cell = Math.floor(boxSize / N);
    const actualSize = cell * N;
    const ox = Math.round(x + (boxSize - actualSize) / 2);
    const oy = Math.round(y + (boxSize - actualSize) / 2);

    if (bgColor) {
      ctx.fillStyle = bgColor;
      ctx.fillRect(ox - cell, oy - cell, actualSize + cell * 2, actualSize + cell * 2);
    }
    ctx.fillStyle = fgColor;
    for (let r = 0; r < N; r++) {
      for (let c = 0; c < N; c++) {
        if (qr.modules[r][c]) {
          ctx.fillRect(ox + c * cell, oy + r * cell, cell, cell);
        }
      }
    }
  }

  // ==========================================================================
  // 4. 1080x1440 HD THREE-TIER SPECIMEN CARD CANVAS RENDERER
  //    - LV.1-LV.4 (+ CHARRED): Serrated Monochrome Thermal Receipt
  //    - LV.5-LV.6: Industrial Hazard Yellow Biohazard Tag + Specimen Thumb
  //    - LV.7 OMEGA: Four-Corner Riveted Matte Black-Gold Collector Plaque
  //    (Strictly ZERO multiplier numbers like 'x1.4' drawn anywhere!)
  // ==========================================================================

  function roundRectPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.lineTo(x + w - r, y);
    ctx.quadraticCurveTo(x + w, y, x + w, y + r);
    ctx.lineTo(x + w, y + h - r);
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    ctx.lineTo(x + r, y + h);
    ctx.quadraticCurveTo(x, y + h, x, y + h - r);
    ctx.lineTo(x, y + r);
    ctx.quadraticCurveTo(x, y, x + r, y);
    ctx.closePath();
  }

  function drawSlateBackdrop(ctx, W, H) {
    const grad = ctx.createRadialGradient(W * 0.5, H * 0.42, 120, W * 0.5, H * 0.5, W * 0.95);
    grad.addColorStop(0, "#23262D");
    grad.addColorStop(1, "#111317");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, W, H);
  }

  function drawPixelStandbySpecimen(ctx, x, y, size, fg, gridCol) {
    ctx.save();
    ctx.strokeStyle = gridCol;
    ctx.lineWidth = 1.5;
    const step = size / 10;
    for (let i = 1; i < 10; i++) {
      ctx.beginPath();
      ctx.moveTo(x + i * step, y);
      ctx.lineTo(x + i * step, y + size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(x, y + i * step);
      ctx.lineTo(x + size, y + i * step);
      ctx.stroke();
    }
    // Draw chunky retro 12x12 pixel waveform / hazard synth glyph
    ctx.fillStyle = fg;
    const bars = [2, 5, 8, 4, 9, 7, 3, 8, 6, 2];
    const bw = Math.floor(step * 0.65);
    for (let i = 0; i < bars.length; i++) {
      const bh = bars[i] * step * 0.78;
      const bx = x + i * step + (step - bw) * 0.5;
      const by = y + (size - bh) * 0.5;
      ctx.fillRect(bx, by, bw, bh);
    }
    ctx.restore();
  }

  function drawFittedTextSingleLine(ctx, text, x, y, maxWidth, startSize, minSize, weight, family) {
    let sz = startSize;
    while (sz > minSize) {
      ctx.font = `${weight} ${sz}px ${family}`;
      if (ctx.measureText(text).width <= maxWidth) break;
      sz -= 1;
    }
    ctx.font = `${weight} ${sz}px ${family}`;
    ctx.fillText(text, x, y);
    return sz;
  }

  /**
   * Measure specimen code width first: shrink font down to min 22px; if a dual-domain
   * long code still exceeds maxWidth at 22px, split cleanly on '-' into 2 balanced lines.
   */
  function drawFittedSpecimenCode(ctx, text, x, y, maxWidth, startSize, minSize, family) {
    const floorSize = minSize || 22;
    let sz = startSize;
    while (sz >= floorSize) {
      ctx.font = `800 ${sz}px ${family}`;
      if (ctx.measureText(text).width <= maxWidth) {
        ctx.fillText(text, x, y);
        return { lines: 1, bottomY: y, fontSize: sz };
      }
      sz -= 1;
    }

    // Still wider than maxWidth at 22px -> wrap gracefully on '-' into 2 balanced lines
    const tokens = String(text).split("-");
    let line1 = text;
    let line2 = "";
    if (tokens.length >= 2) {
      let bestIdx = Math.ceil(tokens.length / 2);
      let bestDiff = Infinity;
      for (let i = 1; i < tokens.length; i++) {
        const l1 = tokens.slice(0, i).join("-") + "-";
        const l2 = tokens.slice(i).join("-");
        const diff = Math.abs(l1.length - l2.length);
        if (diff < bestDiff) {
          bestDiff = diff;
          bestIdx = i;
        }
      }
      line1 = tokens.slice(0, bestIdx).join("-") + "-";
      line2 = tokens.slice(bestIdx).join("-");
    } else {
      const mid = Math.ceil(text.length / 2);
      line1 = text.slice(0, mid);
      line2 = text.slice(mid);
    }

    let wrapSz = floorSize;
    ctx.font = `800 ${wrapSz}px ${family}`;
    while (
      wrapSz > 16 &&
      (ctx.measureText(line1).width > maxWidth || ctx.measureText(line2).width > maxWidth)
    ) {
      wrapSz -= 1;
      ctx.font = `800 ${wrapSz}px ${family}`;
    }

    const lineGap = Math.round(wrapSz * 1.24);
    ctx.fillText(line1, x, y);
    ctx.fillText(line2, x, y + lineGap);
    return { lines: 2, bottomY: y + lineGap, fontSize: wrapSz };
  }

  function renderSpecimenCardCanvas(canvas, meta) {
    if (!canvas) return null;
    const W = 1080;
    const H = 1440;
    canvas.width = W;
    canvas.height = H;
    const ctx = canvas.getContext("2d");
    const m = meta || {};
    const alch = m.alchemy || { level: 1, code: "DUSTED", isCharred: false, reactions: [], buffCount: 1 };
    const lv = alch.level || 1;
    const shortCode = m.shortCode || "CL-A-0000-00";
    const qr = generateMicroQR(shortCode);
    const paramLine = m.paramSummary || "GAIN +18dB / CRUSH 40%";
    const patchType = m.patchType || "AUDIO / VIDEO SPECIMEN";
    const reactionNames = Array.isArray(m.reactionTitles) ? m.reactionTitles : [];
    const localizedTitle = m.localizedLevelTitle || "";
    const dateStr = new Date().toISOString().slice(0, 10);

    drawSlateBackdrop(ctx, W, H);

    if (lv >= 7 && !alch.isCharred) {
      // ==================== TIER 3: LV.7 OMEGA BLACK-GOLD RIVETED PLAQUE ====================
      const px = 110, py = 86, pw = W - 220, ph = H - 172;
      ctx.save();
      ctx.shadowColor = "rgba(0, 0, 0, 0.78)";
      ctx.shadowBlur = 48;
      ctx.shadowOffsetY = 22;
      roundRectPath(ctx, px, py, pw, ph, 34);
      const plateGrad = ctx.createLinearGradient(px, py, px + pw, py + ph);
      plateGrad.addColorStop(0, "#17181D");
      plateGrad.addColorStop(0.5, "#0F1014");
      plateGrad.addColorStop(1, "#191714");
      ctx.fillStyle = plateGrad;
      ctx.fill();
      ctx.restore();

      const goldGrad = ctx.createLinearGradient(px, py, px + pw, py + ph);
      goldGrad.addColorStop(0, "#E5C478");
      goldGrad.addColorStop(0.5, "#B68F43");
      goldGrad.addColorStop(1, "#DFBC70");

      roundRectPath(ctx, px, py, pw, ph, 34);
      ctx.lineWidth = 10;
      ctx.strokeStyle = goldGrad;
      ctx.stroke();

      // Inner chamfered technical blueprint frame
      const ix = px + 36, iy = py + 36, iw = pw - 72, ih = ph - 72;
      ctx.strokeStyle = "rgba(218, 180, 104, 0.55)";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(ix + 48, iy);
      ctx.lineTo(ix + iw - 48, iy);
      ctx.lineTo(ix + iw, iy + 48);
      ctx.lineTo(ix + iw, iy + ih - 48);
      ctx.lineTo(ix + iw - 48, iy + ih);
      ctx.lineTo(ix + 48, iy + ih);
      ctx.lineTo(ix, iy + ih - 48);
      ctx.lineTo(ix, iy + 48);
      ctx.closePath();
      ctx.stroke();

      // 4 Brass Corner Rivets
      const rivets = [
        [px + 42, py + 42],
        [px + pw - 42, py + 42],
        [px + 42, py + ph - 42],
        [px + pw - 42, py + ph - 42]
      ];
      for (let i = 0; i < rivets.length; i++) {
        const [rx, ry] = rivets[i];
        const rg = ctx.createRadialGradient(rx - 4, ry - 4, 2, rx, ry, 18);
        rg.addColorStop(0, "#FCE5A6");
        rg.addColorStop(0.65, "#B58D3D");
        rg.addColorStop(1, "#5A4319");
        ctx.fillStyle = rg;
        ctx.beginPath();
        ctx.arc(rx, ry, 17, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = "#2A1F0A";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(rx - 8, ry - 4);
        ctx.lineTo(rx + 8, ry + 4);
        ctx.stroke();
      }

      // Technical crosshairs
      ctx.strokeStyle = "rgba(218, 180, 104, 0.22)";
      ctx.lineWidth = 1.5;
      for (let gx = ix + 110; gx < ix + iw - 80; gx += 160) {
        ctx.beginPath(); ctx.moveTo(gx, iy + 12); ctx.lineTo(gx, iy + 78); ctx.stroke();
      }

      ctx.fillStyle = "#D5B166";
      ctx.textAlign = "center";
      ctx.font = "700 24px Consolas, 'Segoe UI', monospace";
      ctx.fillText("CRUSTY LAB v2.4  •  COLLECTIBLE EXPORT SYSTEM", W / 2, py + 154);

      ctx.strokeStyle = "rgba(218, 180, 104, 0.42)";
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(ix + 36, py + 184); ctx.lineTo(ix + iw - 36, py + 184); ctx.stroke();

      ctx.fillStyle = goldGrad;
      ctx.font = "900 86px 'Segoe UI', Arial, sans-serif";
      ctx.fillText("LV.7 OMEGA", W / 2, py + 286);

      ctx.fillStyle = "#DFBD73";
      ctx.font = "800 34px 'Segoe UI', 'Microsoft YaHei UI', sans-serif";
      ctx.fillText(localizedTitle || "UN BANNED · LEGENDARY SPECIMEN", W / 2, py + 344);

      // Outlined Gold Reaction Capsules (Strictly ZERO multiplier numbers!)
      const badges = reactionNames.length ? reactionNames.slice(0, 3) : ["OMEGA RESONANCE"];
      ctx.font = "700 23px Consolas, 'Microsoft YaHei UI', sans-serif";
      const pillGap = 18;
      const pillWidths = badges.map((b) => Math.min(340, ctx.measureText(b).width + 44));
      const totalW = pillWidths.reduce((a, b) => a + b, 0) + pillGap * (badges.length - 1);
      let curX = (W - totalW) / 2;
      const pillY = py + 392;
      for (let i = 0; i < badges.length; i++) {
        const bw = pillWidths[i];
        roundRectPath(ctx, curX, pillY, bw, 48, 9);
        ctx.strokeStyle = "#CFA95D";
        ctx.lineWidth = 2.2;
        ctx.stroke();
        ctx.fillStyle = "#E5C478";
        ctx.fillText(badges[i], curX + bw / 2, pillY + 32);
        curX += bw + pillGap;
      }

      // Engraved Short Code (auto-fitted + 2-line hyphen wrap if ultra-long Dual code)
      const safeOmegaW = iw - 72;
      ctx.fillStyle = "#F0D48F";
      ctx.textAlign = "center";
      const codeBox3 = drawFittedSpecimenCode(
        ctx,
        `SPECIMEN #${shortCode}`,
        W / 2,
        py + 512,
        safeOmegaW,
        42,
        22,
        "Consolas, monospace"
      );

      ctx.fillStyle = "rgba(218, 180, 104, 0.78)";
      drawFittedTextSingleLine(
        ctx,
        paramLine,
        W / 2,
        codeBox3.bottomY + 44,
        safeOmegaW,
        22,
        15,
        "600",
        "Consolas, monospace"
      );

      const ruleY3 = Math.max(py + 602, codeBox3.bottomY + 72);
      ctx.strokeStyle = "rgba(218, 180, 104, 0.42)";
      ctx.beginPath(); ctx.moveTo(ix + 36, ruleY3); ctx.lineTo(ix + iw - 36, ruleY3); ctx.stroke();

      // Gold Pixel QR Matrix
      drawQrMatrix(ctx, qr, (W - 432) / 2, ruleY3 + 38, 432, "#D9B468", null);

      ctx.fillStyle = "rgba(213, 177, 102, 0.65)";
      ctx.font = "700 20px Consolas, monospace";
      ctx.fillText(`${patchType}  //  GEN x${alch.buffCount || 1}  //  ${dateStr}`, W / 2, py + ph - 64);
      return canvas;
    }

    if (lv >= 5 && !alch.isCharred) {
      // ==================== TIER 2: LV.5-LV.6 HAZARD YELLOW BIOHAZARD TAG ====================
      const px = 115, py = 82, pw = W - 230, ph = H - 164;
      ctx.save();
      ctx.shadowColor = "rgba(0, 0, 0, 0.72)";
      ctx.shadowBlur = 44;
      ctx.shadowOffsetY = 20;
      roundRectPath(ctx, px, py, pw, ph, 40);
      ctx.fillStyle = "#F3B61F";
      ctx.fill();
      ctx.restore();

      // Top dark hazard stripe cap
      ctx.save();
      roundRectPath(ctx, px, py, pw, ph, 40);
      ctx.clip();
      ctx.fillStyle = "#1E2025";
      ctx.fillRect(px, py, pw, 126);
      ctx.fillStyle = "#F3B61F";
      for (let sx = px - 120; sx < px + pw + 120; sx += 76) {
        ctx.beginPath();
        ctx.moveTo(sx, py + 126);
        ctx.lineTo(sx + 40, py + 126);
        ctx.lineTo(sx + 104, py);
        ctx.lineTo(sx + 64, py);
        ctx.closePath();
        ctx.fill();
      }
      // Lanyard grommet hole
      ctx.fillStyle = "#1E2025";
      ctx.beginPath(); ctx.arc(W / 2, py + 82, 42, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#121417";
      ctx.beginPath(); ctx.arc(W / 2, py + 82, 26, 0, Math.PI * 2); ctx.fill();

      // Subheader above dark band
      ctx.fillStyle = "#1A1C20";
      ctx.textAlign = "left";
      ctx.font = "800 22px Consolas, 'Segoe UI', monospace";
      ctx.fillText("CRUSTY LAB v2.4 // COLLECTIBLE EXPORT // SPECIMEN TAG", px + 46, py + 188);

      // Bold Dark Charcoal Level Band
      ctx.fillStyle = "#1F2126";
      ctx.fillRect(px, py + 214, pw, 152);
      ctx.fillStyle = "#F5BA26";
      ctx.font = "900 76px 'Segoe UI', Arial, sans-serif";
      ctx.fillText(`LV.${lv} ${alch.levelCode || LEVEL_CODES[lv]}`, px + 46, py + 316);

      // Left column: Reaction badges (NO x1.4 multiplier!), short code, & metadata
      let curY = py + 412;
      const badges = reactionNames.length ? reactionNames.slice(0, 2) : [localizedTitle || LEVEL_CODES[lv]];
      ctx.font = "800 24px Consolas, 'Microsoft YaHei UI', sans-serif";
      for (let i = 0; i < badges.length; i++) {
        const label = badges[i];
        const bw = Math.min(480, ctx.measureText(label).width + 38);
        roundRectPath(ctx, px + 46, curY, bw, 46, 10);
        ctx.fillStyle = "rgba(255, 232, 156, 0.55)";
        ctx.fill();
        ctx.strokeStyle = "#1F2126";
        ctx.lineWidth = 2.5;
        ctx.stroke();
        ctx.fillStyle = "#1B1D22";
        ctx.fillText(label, px + 65, curY + 31);
        curY += 58;
      }

      // Safe width strictly left of the 220x220 thumbnail box (tx = px + pw - 266)
      const tx = px + pw - 266, ty = py + 418, ts = 220;
      const safeYellowLeftW = tx - (px + 46) - 22;

      ctx.fillStyle = "#181A1E";
      ctx.textAlign = "left";
      const codeBox2 = drawFittedSpecimenCode(
        ctx,
        `SPECIMEN #${shortCode}`,
        px + 46,
        py + 566,
        safeYellowLeftW,
        38,
        22,
        "Consolas, monospace"
      );

      drawFittedTextSingleLine(
        ctx,
        localizedTitle ? `CLASS: ${localizedTitle}` : `TYPE: ${patchType}`,
        px + 46,
        codeBox2.bottomY + 42,
        safeYellowLeftW,
        21,
        15,
        "700",
        "Consolas, 'Microsoft YaHei UI', monospace"
      );
      drawFittedTextSingleLine(
        ctx,
        paramLine,
        px + 46,
        codeBox2.bottomY + 74,
         pw - 92,
        20,
        15,
        "700",
        "Consolas, monospace"
      );

      // Right Specimen Thumbnail Box (220x220)
      roundRectPath(ctx, tx, ty, ts, ts, 14);
      ctx.fillStyle = "#FCE08B";
      ctx.fill();
      ctx.strokeStyle = "#1E2025";
      ctx.lineWidth = 4;
      ctx.stroke();
      if (m.thumbnailImg && m.thumbnailImg.complete && m.thumbnailImg.naturalWidth > 0) {
        ctx.save();
        roundRectPath(ctx, tx + 6, ty + 6, ts - 12, ts - 12, 10);
        ctx.clip();
        ctx.drawImage(m.thumbnailImg, tx + 6, ty + 6, ts - 12, ts - 12);
        ctx.restore();
      } else {
        drawPixelStandbySpecimen(ctx, tx + 10, ty + 10, ts - 20, "#1E2025", "rgba(30,32,37,0.22)");
      }

      // Left edge technical ruler ticks
      ctx.strokeStyle = "#1E2025";
      ctx.lineWidth = 3;
      for (let ry = py + 720; ry < py + ph - 80; ry += 24) {
        const len = ((ry - py) % 96 === 0) ? 34 : 18;
        ctx.beginPath();
        ctx.moveTo(px, ry);
        ctx.lineTo(px + len, ry);
        ctx.stroke();
      }
      ctx.restore();

      // Bottom high-contrast QR matrix
      drawQrMatrix(ctx, qr, (W - 430) / 2, py + 742, 430, "#1B1D22", null);
      return canvas;
    }

    // ==================== TIER 1: LV.1-LV.4 (+ CHARRED) SERRATED THERMAL RECEIPT ====================
    const px = 140, py = 86, pw = W - 280, ph = H - 172;
    const toothW = 20, toothH = 16;

    ctx.save();
    ctx.shadowColor = "rgba(0, 0, 0, 0.65)";
    ctx.shadowBlur = 38;
    ctx.shadowOffsetY = 18;
    ctx.beginPath();
    ctx.moveTo(px, py + toothH);
    for (let x = px; x < px + pw; x += toothW) {
      ctx.lineTo(x + toothW * 0.5, py);
      ctx.lineTo(Math.min(px + pw, x + toothW), py + toothH);
    }
    ctx.lineTo(px + pw, py + ph - toothH);
    for (let x = px + pw; x > px; x -= toothW) {
      ctx.lineTo(x - toothW * 0.5, py + ph);
      ctx.lineTo(Math.max(px, x - toothW), py + ph - toothH);
    }
    ctx.closePath();
    const paperGrad = ctx.createLinearGradient(px, py, px + pw, py + ph);
    paperGrad.addColorStop(0, "#F5F4F0");
    paperGrad.addColorStop(0.55, "#ECEBE6");
    paperGrad.addColorStop(1, "#E4E2DC");
    ctx.fillStyle = paperGrad;
    ctx.fill();
    ctx.restore();

    const lx = px + 62;
    ctx.fillStyle = "#222428";
    ctx.textAlign = "left";
    ctx.font = "900 62px Consolas, 'Courier New', monospace";
    ctx.fillText("CRUSTY LAB®", lx, py + 148);

    ctx.font = "700 22px Consolas, monospace";
    ctx.fillStyle = "#484B52";
    ctx.fillText(`COLLECTIBLE EXPORT SYSTEM // PATCH RECIPE LV.${lv}`, lx, py + 190);

    const drawDots = (yy) => {
      ctx.fillStyle = "#3A3D44";
      ctx.font = "700 24px Consolas, monospace";
      ctx.fillText("................................................", lx, yy);
    };

    drawDots(py + 242);

    ctx.fillStyle = alch.isCharred ? "#8B1E1E" : "#1C1E22";
    ctx.font = "900 72px Consolas, 'Segoe UI', monospace";
    const headline = alch.isCharred
      ? "CHARRED // MUD"
      : `LV.${lv} ${alch.levelCode || LEVEL_CODES[lv]}`;
    ctx.fillText(headline, lx, py + 336);

    if (localizedTitle) {
      ctx.fillStyle = "#3E4148";
      ctx.font = "700 28px 'Segoe UI', 'Microsoft YaHei UI', sans-serif";
      ctx.fillText(localizedTitle, lx, py + 382);
    }

    drawDots(py + 428);

    const safeReceiptW = pw - 124;
    ctx.fillStyle = "#1E2024";
    ctx.textAlign = "left";
    const codeBox1 = drawFittedSpecimenCode(
      ctx,
      `SPECIMEN #${shortCode}`,
      lx,
      py + 482,
      safeReceiptW,
      32,
      22,
      "Consolas, monospace"
    );

    ctx.fillStyle = "#2E3138";
    drawFittedTextSingleLine(
      ctx,
      paramLine,
      lx,
      codeBox1.bottomY + 44,
      safeReceiptW,
      24,
      15,
      "700",
      "Consolas, monospace"
    );

    let afterParamY = codeBox1.bottomY + 44;
    if (reactionNames.length) {
      ctx.fillStyle = "#1E2024";
      afterParamY += 40;
      drawFittedTextSingleLine(
        ctx,
        `SYNERGY: ${reactionNames.join(" · ")}`,
        lx,
        afterParamY,
        safeReceiptW,
        22,
        15,
        "800",
        "Consolas, 'Microsoft YaHei UI', sans-serif"
      );
    }

    const dots3Y = Math.max(py + 622, afterParamY + 36);
    drawDots(dots3Y);

    ctx.fillStyle = "#3A3D44";
    ctx.font = "700 22px Consolas, monospace";
    ctx.fillText(`PATCH TYPE: ${patchType}`, lx, dots3Y + 44);
    ctx.fillText(`DEVICE: CL-V2.4  //  COMBO: x${alch.buffCount || 1}  //  ${dateStr}`, lx, dots3Y + 78);

    // Thermal Monochrome Pixel QR Matrix
    drawQrMatrix(ctx, qr, (W - 420) / 2, dots3Y + 116, 420, "#222428", null);
    return canvas;
  }

  return {
    AUDIO_SCHEMA,
    VIDEO_SCHEMA,
    LEVEL_CODES,
    evaluateAlchemy,
    encodeCrusty3,
    decodeCrusty3,
    extractCrustyCode,
    formatShareCopyText,
    summarizeActiveParams,
    generateMicroQR,
    renderSpecimenCardCanvas
  };
});

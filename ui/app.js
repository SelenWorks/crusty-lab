/* ==========================================================================
   CRUSTY LAB v2.2 — Flagship Dual-Monitor Hardware Studio & Alchemy Controller
   - Global Shared `uiMode` ('normal' 460x700 | 'pro' 820x720) with locked top-left anchor
   - Top 48px Geiger Instrument Cockpit (LV.1-LV.7 + Ω + Clean Dot-Matrix + Clarity/Charred Gauge)
   - Pro Left Dual-Monitor (16:9 CRT + Real-Time Oscilloscope) + Right Domain Compartments
   - 60fps Zero-IPC Alchemy Scoring, CRUSTY3 + Legacy CRUSTY2 Codec, & Clipboard Sniffer
   - Thermal Specimen Slide-Out Card Preview (1080x1440 PNG Export)
   ========================================================================== */

const DEFAULT_VIDEO_PARAMS = {
  saturation: 0,
  contrast_burn: 0,
  pixelate: 0,
  fps_drop: 0,
  bitrate_starve: 0,
  blur: 0,
  wide_stretch: 0,
  alien_hue: 0,
  rgb_glitch: 0,
  cursed_invert: false
};

const FALLBACK_VIDEO_PRESETS = [
  { id: "light", danger: 20, params: { saturation: 28, contrast_burn: 24, pixelate: 16, fps_drop: 0, bitrate_starve: 22, blur: 14, wide_stretch: 0, alien_hue: 0, rgb_glitch: 0, cursed_invert: false } },
  { id: "patina", danger: 45, params: { saturation: 64, contrast_burn: 58, pixelate: 34, fps_drop: 24, bitrate_starve: 52, blur: 26, wide_stretch: 0, alien_hue: 14, rgb_glitch: 18, cursed_invert: false } },
  { id: "mosaic", danger: 48, params: { saturation: 38, contrast_burn: 36, pixelate: 84, fps_drop: 18, bitrate_starve: 42, blur: 8, wide_stretch: 0, alien_hue: 0, rgb_glitch: 0, cursed_invert: false } },
  { id: "disaster", danger: 82, params: { saturation: 86, contrast_burn: 84, pixelate: 76, fps_drop: 64, bitrate_starve: 88, blur: 64, wide_stretch: 24, alien_hue: 0, rgb_glitch: 36, cursed_invert: false } },
  { id: "nokia_2008", danger: 56, params: { saturation: -26, contrast_burn: 28, pixelate: 38, fps_drop: 84, bitrate_starve: 84, blur: 18, wide_stretch: 0, alien_hue: 0, rgb_glitch: 0, cursed_invert: false } },
  { id: "cctv_ghost", danger: 60, params: { saturation: -68, contrast_burn: 76, pixelate: 20, fps_drop: 74, bitrate_starve: 58, blur: 46, wide_stretch: 0, alien_hue: 26, rgb_glitch: 24, cursed_invert: false } }
];

const SUPPORTED_UI_THEMES = ["obsidian", "silver"];

function normalizeThemeId(th) {
  return SUPPORTED_UI_THEMES.includes(th) ? th : "obsidian";
}

function upgradeLegacyVideoParams(raw) {
  const p = { ...(raw || {}) };
  if ("deep_fry" in p && !("saturation" in p) && !("contrast_burn" in p)) {
    p.saturation = Number(p.deep_fry || 0);
    p.contrast_burn = Number(p.deep_fry || 0);
  }
  if ("bitrate" in p && !("bitrate_starve" in p)) p.bitrate_starve = Number(p.bitrate || 0);
  if ("stretch" in p && !("wide_stretch" in p)) p.wide_stretch = Number(p.stretch || 0);
  if ("glitch" in p && !("rgb_glitch" in p)) p.rgb_glitch = Number(p.glitch || 0);
  if ("invert" in p && !("cursed_invert" in p)) p.cursed_invert = Boolean(p.invert);
  if ("hue" in p && !("alien_hue" in p)) {
    const deg = ((Number(p.hue || 0) % 360) + 360) % 360;
    p.alien_hue = Math.round(Math.max(0, Math.min(100, deg / 3)));
  }
  if ("resolution" in p && !("pixelate" in p && p.pixelate)) {
    p.pixelate = Number(p.resolution || 0);
  }
  return {
    saturation: Math.max(-100, Math.min(100, Number(p.saturation || 0))),
    contrast_burn: Math.max(0, Math.min(100, Number(p.contrast_burn || 0))),
    pixelate: Math.max(0, Math.min(100, Number(p.pixelate || 0))),
    fps_drop: Math.max(0, Math.min(100, Number(p.fps_drop || 0))),
    bitrate_starve: Math.max(0, Math.min(100, Number(p.bitrate_starve || 0))),
    blur: Math.max(0, Math.min(100, Number(p.blur || 0))),
    wide_stretch: Math.max(0, Math.min(100, Number(p.wide_stretch || 0))),
    alien_hue: Math.max(0, Math.min(100, Number(p.alien_hue || 0))),
    rgb_glitch: Math.max(0, Math.min(100, Number(p.rgb_glitch || 0))),
    cursed_invert: typeof p.cursed_invert === "number" ? p.cursed_invert > 0.5 : Boolean(p.cursed_invert)
  };
}

const videoParamsStore = { ...DEFAULT_VIDEO_PARAMS };

const state = {
  settings: {
    language: "en",
    theme: "obsidian",
    nickname: "",
    scanline: "light",
    ui_sfx: true,
    reverse_sync_video: true,
    out_dir_mode: "same",
    custom_out_dir: "",
    clean_combo_intermediate: true,
    auto_open_folder: false,
    always_on_top: false
  },
  stats: { destroyed: 0, max_combo: 0 },
  locale: null,
  languages: [],
  presets: [],
  videoPresets: FALLBACK_VIDEO_PRESETS,
  recipes: { audio: [], video: [] },
  ffmpeg: { ready: true, source: "local", path: "" },
  defaults: {
    audio_lab: {
      gain: 0, bass: 0, pitch: 1.0, speed: 1.0,
      treble: 0, lowpass: 20000, crush: 0, echo: 0, tremolo: 0, pan: 0, phase_flip: false
    },
    video_params: { ...DEFAULT_VIDEO_PARAMS }
  },

  // Global Shared Mode ('normal' = 460x700 | 'pro' = 820x720) & Domain ('audio' | 'video')
  uiMode: "normal",
  activeDomain: "audio",
  activeAudioCat: "boom",
  activeVideoCat: "presets",

  // Single Source of Truth for Audio & Video Effects
  audioSource: "none",               // 'none' | 'preset' | 'custom' | 'lab'
  selectedPresetId: null,
  selectedCustomAudioId: null,

  activeVideoPreset: null,
  activeVideoPresetKind: null,       // 'builtin' | 'custom' | null
  selectedCustomVideoId: null,

  reverseAudio: false,
  reverseVideoSync: true,

  // v2.4 Pro-Lab Vocal/BG Target & FUSE Delayed Detonation State
  vocalMode: "full",                 // 'full' | 'vocals' | 'bg' (Pro Lab exclusive)
  bgMix: 1.0,                        // 0.0 .. 1.0 (BG MIX when vocals, VOCAL MIX when bg)
  fuseSec: 0,                        // 0 .. 60 (0.5s step, Pro Lab exclusive)
  vocalSepStatus: "idle",            // 'idle' | 'running' | 'ready' | 'error'
  vocalSepProgress: 0,
  vocalSepError: "",

  audioLab: {
    gain: 0, bass: 0, pitch: 1.0, speed: 1.0,
    treble: 0, lowpass: 20000, crush: 0, echo: 0, tremolo: 0, pan: 0, phase_flip: false
  },
  videoParams: videoParamsStore,
  shredder: videoParamsStore,

  // v2.2 Alchemy, Specimen Card & Clipboard Sniffer State
  lastAlchemy: null,
  lastExportEncoded: null,
  lastExportParamSummary: "",
  copyShareMode: "meme",             // 'meme' | 'blind' | 'raw'
  lastDismissedCode: "",
  currentLoadedCode: "",
  pendingSniffPatch: null,

  // Structured Mascot Quote State for 7-Language Live Hot-Swapping
  currentMascotState: { key: "idle", idx: 0, warningKey: "" },
  activeRenderStage: null,

  // Media & Combo Tracking
  isProbing: false,
  currentFile: null,
  originalSourcePath: null,
  previousIntermediatePath: null,
  comboCount: 1,
  lastOutputPath: null,
  lastTechLog: "",

  // Generation Token & Preview / Render Runtime
  previewGen: 0,
  isRendering: false,
  isAudioPreviewLoading: false,
  isAudioPreviewPlaying: false,
  audioPreviewOrigin: null,
  isShredPreviewLoading: false,
  isShredDynamicPlaying: false,
  isComboPreviewLoading: false,
  isNormalPopoverOpen: false,
  previewVolume: 0.40,
  scopePeaks: [],
  scopeIsEmptyBaseline: true,
  origFrameUrl: "",
  ruinFrameUrl: "",
  origFrameBitmap: null,
  ruinFrameBitmap: null,
  hasCrtFramePainted: false,
  crtFrameReqSeq: 0,
  _needsDeferredCrtRefresh: false,
  holdingOriginal: false,
  saveModalTargetKind: "audio"
};

// ---- Hardware Micro-Switch Click & Throttled Slider Tick SFX ----
let audioCtx = null;
let lastSliderTickTime = 0;

function playClickSfx(heavy = false) {
  if (!state.settings.ui_sfx) return;
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === "suspended") audioCtx.resume();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    const now = audioCtx.currentTime;
    osc.type = heavy ? "triangle" : "sine";
    osc.frequency.setValueAtTime(heavy ? 180 : 920, now);
    osc.frequency.exponentialRampToValueAtTime(heavy ? 58 : 260, now + (heavy ? 0.055 : 0.018));
    gain.gain.setValueAtTime(heavy ? 0.14 : 0.042, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + (heavy ? 0.06 : 0.02));
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(now);
    osc.stop(now + (heavy ? 0.065 : 0.025));
  } catch (_) {}
}

function playSliderTickSfx() {
  if (!state.settings.ui_sfx) return;
  const nowMs = performance.now();
  if (nowMs - lastSliderTickTime < 88) return;
  lastSliderTickTime = nowMs;
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === "suspended") audioCtx.resume();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    const t0 = audioCtx.currentTime;
    osc.type = "sine";
    osc.frequency.setValueAtTime(640, t0);
    osc.frequency.exponentialRampToValueAtTime(240, t0 + 0.011);
    gain.gain.setValueAtTime(0.018, t0);
    gain.gain.exponentialRampToValueAtTime(0.001, t0 + 0.012);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(t0);
    osc.stop(t0 + 0.014);
  } catch (_) {}
}

const $ = (id) => document.getElementById(id);

function t(path, fallback = "") {
  if (!state.locale) return fallback;
  const parts = path.split(".");
  let cur = state.locale;
  for (const p of parts) {
    if (cur && Object.prototype.hasOwnProperty.call(cur, p)) {
      cur = cur[p];
    } else {
      return fallback || path;
    }
  }
  return cur;
}

let toastTimer = null;
function showToast(msg) {
  if (!msg) return;
  const el = $("toastPill");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2000);
}

function setBubble(text) {
  if (!text) return;
  $("speechText").textContent = text;
}

function pickRandom(arr) {
  if (!Array.isArray(arr) || !arr.length) return "";
  return arr[Math.floor(Math.random() * arr.length)];
}

const MASCOT_QUOTE_PATHS = {
  idle: "quotes.idle",
  loaded_video: "quotes.loaded",
  loaded_audio: "quotes.loaded",
  stacked: "quotes.loaded",
  probing: "quotes.probing",
  panic: "quotes.panic",
  exported: "quotes.done"
};

function renderMascotQuote() {
  const ms = state.currentMascotState || { key: "idle", idx: 0, warningKey: "" };
  if (ms.key === "pure_audio_notice") {
    setBubble(t("app.audio_tab_pure_notice"));
    return;
  }
  if (ms.key === "i18n_key" && ms.warningKey) {
    setBubble(t(ms.warningKey));
    return;
  }
  const dictPath = MASCOT_QUOTE_PATHS[ms.key] || "quotes.idle";
  const pool = t(dictPath, []);
  if (Array.isArray(pool) && pool.length > 0) {
    const safeIdx = ((Number(ms.idx) || 0) % pool.length + pool.length) % pool.length;
    setBubble(pool[safeIdx]);
  } else {
    setBubble(t("app.drop_main"));
  }
}

function setMascotState(key, idx = null, warningKey = "") {
  const dictPath = MASCOT_QUOTE_PATHS[key];
  let chosenIdx = 0;
  if (dictPath) {
    const pool = t(dictPath, []);
    if (Array.isArray(pool) && pool.length > 0) {
      chosenIdx = (typeof idx === "number" && idx >= 0) ? (idx % pool.length) : Math.floor(Math.random() * pool.length);
    }
  }
  state.currentMascotState = { key, idx: chosenIdx, warningKey };
  renderMascotQuote();
}

function formatRenderStageText(st) {
  if (!st || !st.stage) return "";
  if (st.stage === "vocal_sep") {
    return t("app.render_stage_vocal_fmt", "Isolating vocal stem ({pct}%)...")
      .replace("{pct}", String(st.pct || 0));
  }
  if (st.stage === "slice") return t("app.render_stage_slice");
  if (st.stage === "chunk") {
    return t("app.render_stage_chunk_fmt")
      .replace("{cur}", String(st.current || 1))
      .replace("{total}", String(st.total || 1));
  }
  if (st.stage === "mux") return t("app.render_stage_mux");
  return "";
}

// ---- v2.4 Pro-Lab Background Vocal/BG Isolation & FUSE Controller ----
let vocalPollTimer = null;

function sanitizeClientFuseSec(raw) {
  if (raw === undefined || raw === null || typeof raw === "boolean") return 0;
  const n = Number(raw);
  if (Number.isNaN(n) || !Number.isFinite(n) || n <= 0) return 0;
  const clamped = Math.max(0, Math.min(60, n));
  return Math.round(clamped * 2) / 2;
}

function syncFuseUi(forceInputSync = true) {
  const f = sanitizeClientFuseSec(state.fuseSec);
  state.fuseSec = f;

  const mod = $("fuseDockModule");
  if (mod) {
    mod.classList.toggle("is-armed", f > 0);
  }
  document.querySelectorAll("#fusePillGroup .fuse-pill-btn").forEach((btn) => {
    const targetVal = Number(btn.dataset.fuse || 0);
    btn.classList.toggle("active", Math.abs(f - targetVal) < 0.01);
  });

  const inp = $("fuseSecInput");
  if (inp && (forceInputSync || document.activeElement !== inp)) {
    inp.value = f === 0 ? "0" : (Number.isInteger(f) ? String(f) : f.toFixed(1));
  }
}

function setFuseSec(nextVal, stopPreviewsFirst = true, forceInputSync = true) {
  const clean = sanitizeClientFuseSec(nextVal);
  const changed = Math.abs(clean - Number(state.fuseSec || 0)) > 0.001;
  state.fuseSec = clean;
  syncFuseUi(forceInputSync);
  if (changed && stopPreviewsFirst) {
    if (state.isAudioPreviewPlaying || state.isAudioPreviewLoading) {
      stopAudioPreviewLocal();
      if (window.pywebview && window.pywebview.api) window.pywebview.api.cancel_all_previews();
    }
    if (state.isShredDynamicPlaying || state.isShredPreviewLoading) {
      stopShredDynamicPreview(true);
    }
    if (state.isNormalPopoverOpen || state.isComboPreviewLoading) {
      closeNormalPreviewModal(true);
    }
  }
  refreshBuffsAndMeter();
}

function stopVocalStatusPoll() {
  if (vocalPollTimer !== null) {
    clearInterval(vocalPollTimer);
    vocalPollTimer = null;
  }
}

function syncVocalTargetUi() {
  const vm = (state.vocalMode === "vocals" || state.vocalMode === "bg") ? state.vocalMode : "full";
  if ($("btnVocalFull")) $("btnVocalFull").classList.toggle("active", vm === "full");
  if ($("btnVocalVocals")) $("btnVocalVocals").classList.toggle("active", vm === "vocals");
  if ($("btnVocalBg")) $("btnVocalBg").classList.toggle("active", vm === "bg");

  if ($("lblBgMix")) {
    $("lblBgMix").textContent = vm === "bg"
      ? t("app.vocal_mix_label", "VOCAL MIX")
      : t("app.vocal_bg_mix_label", "BG MIX");
  }

  const subRow = $("vocalTargetSubRow");
  if (subRow) {
    subRow.classList.toggle("collapsed", vm === "full");
  }

  const pctVal = Math.max(0, Math.min(100, Math.round((Number(state.bgMix) || 0) * 100)));
  if ($("bgMixSlider")) $("bgMixSlider").value = String(pctVal);
  if ($("bgMixPctText")) $("bgMixPctText").textContent = `${pctVal}%`;

  const statusBtn = $("btnVocalStemStatus");
  const statusTxt = $("vocalStemStatusText");
  if (!statusBtn || !statusTxt) return;

  statusBtn.classList.remove("is-idle", "is-running", "is-ready", "is-error");
  statusBtn.title = "";

  if (!state.currentFile || !state.currentFile.ok) {
    statusBtn.classList.add("is-idle");
    statusBtn.disabled = true;
    statusTxt.textContent = t("app.vocal_status_standby", "AWAITING CLIP");
    return;
  }

  if (!state.currentFile.has_audio) {
    statusBtn.classList.add("is-error");
    statusBtn.disabled = true;
    statusTxt.textContent = t("app.drop_no_audio_tag", "NO AUDIO");
    return;
  }

  if (state.vocalSepStatus === "running") {
    statusBtn.classList.add("is-running");
    statusBtn.disabled = true;
    statusTxt.textContent = t("app.vocal_status_isolating_fmt", "ISOLATING {pct}%")
      .replace("{pct}", String(Math.max(0, Math.min(100, Math.round(state.vocalSepProgress || 0)))));
  } else if (state.vocalSepStatus === "ready") {
    statusBtn.classList.add("is-ready");
    statusBtn.disabled = true;
    statusTxt.textContent = t("app.vocal_status_locked", "STEM LOCKED");
  } else if (state.vocalSepStatus === "error") {
    statusBtn.classList.add("is-error");
    statusBtn.disabled = false;
    statusBtn.title = state.vocalSepError || "";
    statusTxt.textContent = t("app.vocal_status_retry", "ERR · RETRY");
  } else {
    statusBtn.classList.add("is-idle");
    statusBtn.disabled = true;
    statusTxt.textContent = t("app.vocal_status_standby", "AWAITING CLIP");
  }
}

function startVocalStatusPolling() {
  stopVocalStatusPoll();
  vocalPollTimer = setInterval(async () => {
    if (!window.pywebview || !window.pywebview.api) return;
    if (state.uiMode !== "pro" || (state.vocalMode !== "vocals" && state.vocalMode !== "bg")) {
      stopVocalStatusPoll();
      return;
    }
    try {
      const st = await window.pywebview.api.get_vocal_separation_status();
      if (!st) return;
      state.vocalSepStatus = st.status || "idle";
      state.vocalSepProgress = Number(st.progress || 0);
      state.vocalSepError = st.error || "";
      syncVocalTargetUi();
      if (state.vocalSepStatus !== "running") {
        stopVocalStatusPoll();
      }
    } catch (_) {
      stopVocalStatusPoll();
    }
  }, 220);
}

async function triggerBackgroundVocalSeparation() {
  stopVocalStatusPoll();
  if (state.uiMode !== "pro" || (state.vocalMode !== "vocals" && state.vocalMode !== "bg")) {
    syncVocalTargetUi();
    return;
  }
  if (!state.currentFile || !state.currentFile.ok || !state.currentFile.has_audio) {
    state.vocalSepStatus = (state.currentFile && !state.currentFile.has_audio) ? "error" : "idle";
    state.vocalSepProgress = 0;
    syncVocalTargetUi();
    return;
  }
  if (!window.pywebview || !window.pywebview.api || typeof window.pywebview.api.start_vocal_separation !== "function") {
    return;
  }

  if (state.vocalSepStatus !== "ready") {
    state.vocalSepStatus = "running";
    state.vocalSepProgress = 0;
    state.vocalSepError = "";
    syncVocalTargetUi();
  }

  try {
    const snap = await window.pywebview.api.start_vocal_separation(state.currentFile.path, state.vocalMode);
    if (!snap) return;
    state.vocalSepStatus = snap.status || "idle";
    state.vocalSepProgress = Number(snap.progress || 0);
    state.vocalSepError = snap.error || "";
    syncVocalTargetUi();
    if (state.vocalSepStatus === "running") {
      startVocalStatusPolling();
    }
  } catch (err) {
    state.vocalSepStatus = "error";
    state.vocalSepError = String(err);
    syncVocalTargetUi();
  }
}

async function setVocalTargetMode(nextMode, stopPreviewsFirst = true) {
  const m = String(nextMode || "full").trim().toLowerCase();
  const norm = (m === "vocals" || m === "speech" || m === "music") ? "vocals" : (m === "bg" ? "bg" : "full");
  if (stopPreviewsFirst && (state.isAudioPreviewPlaying || state.isAudioPreviewLoading)) {
    stopAudioPreviewLocal();
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.cancel_all_previews();
    }
  }

  if (norm === "full") {
    stopVocalStatusPoll();
    state.vocalMode = "full";
    state.vocalSepStatus = "idle";
    state.vocalSepProgress = 0;
    state.vocalSepError = "";
    syncVocalTargetUi();
    refreshBuffsAndMeter();
    if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.cancel_vocal_separation === "function") {
      await window.pywebview.api.cancel_vocal_separation();
    }
    return;
  }

  state.vocalMode = norm;
  syncVocalTargetUi();
  refreshBuffsAndMeter();
  await triggerBackgroundVocalSeparation();
}

function syncReverseButtonsUi() {
  const on = Boolean(state.reverseAudio);
  if ($("toggleReverse")) $("toggleReverse").classList.toggle("on", on);
  if ($("toggleReversePro")) $("toggleReversePro").classList.toggle("on", on);
}

// ============================================================================
// Generation-Token Guarded Preview Lifecycle & Dual-Monitor CRT Standby Sync
// ============================================================================

function bumpClientPreviewGen() {
  state.previewGen += 1;
  return state.previewGen;
}

function unloadMediaElement(el) {
  if (!el) return;
  try {
    el.pause();
    el.removeAttribute("src");
    el.load();
  } catch (_) {}
}

function getBottomPreviewIdleLabel() {
  return state.uiMode === "pro" ? t("app.preview_combo_3s") : t("app.preview_btn_short");
}

function syncPreviewButtonsUi() {
  const labBusy = (state.isAudioPreviewLoading || state.isAudioPreviewPlaying) && state.audioPreviewOrigin === "lab";
  const btnLab = $("btnPreview3s");
  if (btnLab) {
    btnLab.textContent = labBusy ? t("app.stop_btn_short") : t("app.preview_btn_full");
    btnLab.classList.toggle("active-playing", labBusy);
  }

  const shredBusy = state.isShredPreviewLoading || state.isShredDynamicPlaying;
  const btnShred = $("btnShredPreview3s");
  if (btnShred) {
    btnShred.textContent = shredBusy ? t("app.stop_btn_short") : t("app.preview_btn_short");
    btnShred.classList.toggle("active-playing", shredBusy);
  }

  const dockBusy =
    ((state.isAudioPreviewLoading || state.isAudioPreviewPlaying) && state.audioPreviewOrigin === "dock") ||
    state.isComboPreviewLoading ||
    state.isNormalPopoverOpen;
  const btnDock = $("btnNormalPreview3s");
  if (btnDock) {
    btnDock.textContent = dockBusy ? t("app.stop_btn_short") : getBottomPreviewIdleLabel();
    btnDock.classList.toggle("active-playing", dockBusy);
  }
}

function releaseBitmapSafely(oldBmp) {
  if (
    oldBmp &&
    oldBmp !== state.origFrameBitmap &&
    oldBmp !== state.ruinFrameBitmap &&
    typeof oldBmp.close === "function"
  ) {
    try { oldBmp.close(); } catch (_) {}
  }
}

let lastThumbBlobUrl = "";

function setRamThumbOnHiddenImg(blob) {
  const img = $("videoPreviewImg");
  if (!img || !blob) return;
  try {
    const nextObjUrl = URL.createObjectURL(blob);
    if (lastThumbBlobUrl) URL.revokeObjectURL(lastThumbBlobUrl);
    lastThumbBlobUrl = nextObjUrl;
    img.src = nextObjUrl;
  } catch (_) {}
}

function clearCrtRamBitmaps() {
  const b1 = state.origFrameBitmap;
  const b2 = state.ruinFrameBitmap;
  state.origFrameBitmap = null;
  state.ruinFrameBitmap = null;
  state.hasCrtFramePainted = false;
  state._needsDeferredCrtRefresh = false;
  if (b1 && typeof b1.close === "function") { try { b1.close(); } catch (_) {} }
  if (b2 && b2 !== b1 && typeof b2.close === "function") { try { b2.close(); } catch (_) {} }
  if (lastThumbBlobUrl) {
    try { URL.revokeObjectURL(lastThumbBlobUrl); } catch (_) {}
    lastThumbBlobUrl = "";
  }
  const cv = $("crtStaticCanvas");
  if (cv) {
    const ctx = cv.getContext("2d");
    ctx.clearRect(0, 0, cv.width, cv.height);
    cv.classList.add("hidden");
  }
}

async function decodeUrlToRamBitmap(url, updateThumbImg = false) {
  if (!url) return null;
  try {
    const bust = url.includes("?") ? `${url}&r=${Date.now()}` : `${url}?r=${Date.now()}`;
    const resp = await fetch(bust, { cache: "no-store" });
    if (!resp.ok) return null;
    const blob = await resp.blob();
    if (!blob || blob.size < 32) return null;
    if (updateThumbImg) setRamThumbOnHiddenImg(blob);
    if (typeof createImageBitmap === "function") {
      return await createImageBitmap(blob);
    }
    return await new Promise((resolve) => {
      const objUrl = URL.createObjectURL(blob);
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => { URL.revokeObjectURL(objUrl); resolve(null); };
      im.src = objUrl;
    });
  } catch (_) {
    return null;
  }
}

/**
 * Paint resident CRT static `<canvas>` from in-memory RAM bitmap (immune to `/temp/` cleanup!).
 * Strictly guards `canvas.width` / `canvas.height` assignment so canvas is never silently wiped.
 */
function paintCrtStaticCanvas() {
  const cv = $("crtStaticCanvas");
  if (!cv) return false;
  const hasVideoClip = Boolean(state.currentFile && state.currentFile.has_video);
  const bmp = state.holdingOriginal
    ? (state.origFrameBitmap || state.ruinFrameBitmap)
    : (state.ruinFrameBitmap || state.origFrameBitmap);

  if (!hasVideoClip || !bmp) {
    state.hasCrtFramePainted = false;
    return false;
  }

  // Ensure canvas is visible BEFORE measuring rect so targetW/targetH are never 0
  cv.classList.remove("hidden");

  const screen = $("crtPreviewScreen");
  const rect = (screen && screen.getBoundingClientRect()) || cv.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const targetW = Math.max(64, Math.round((rect.width || 318) * dpr));
  const targetH = Math.max(36, Math.round((rect.height || 150) * dpr));

  // Requirement 2: ONLY mutate `.width` / `.height` when pixel dimensions actually change!
  if (cv.width !== targetW || cv.height !== targetH) {
    cv.width = targetW;
    cv.height = targetH;
  }

  const ctx = cv.getContext("2d");
  ctx.save();
  ctx.fillStyle = "#07080A";
  ctx.fillRect(0, 0, cv.width, cv.height);

  const sw = bmp.width || bmp.naturalWidth || 320;
  const sh = bmp.height || bmp.naturalHeight || 180;
  const scale = Math.min(cv.width / sw, cv.height / sh);
  let dw = sw * scale;
  const dh = sh * scale;

  if (!state.holdingOriginal && (state._awaitingFrameRender || !state.ruinFrameBitmap)) {
    const v = state.videoParams;
    if (isAnyVideoDirty(v)) {
      const sat = v.saturation >= 0 ? (1 + 1.85 * (v.saturation / 100)) : Math.max(0, 1 + v.saturation / 100);
      const con = 1 + 1.25 * (v.contrast_burn / 100);
      const blurPx = (v.blur / 100) * 3.8;
      const hueDeg = (v.alien_hue / 100) * 300;
      const inv = v.cursed_invert ? 1 : 0;
      ctx.filter = `saturate(${sat.toFixed(2)}) contrast(${con.toFixed(2)}) blur(${blurPx.toFixed(1)}px) hue-rotate(${hueDeg.toFixed(0)}deg) invert(${inv})`;
      dw = Math.min(cv.width, dw * (1 + (v.wide_stretch / 100) * 0.45));
    } else {
      ctx.filter = "none";
    }
  } else {
    ctx.filter = "none";
  }

  const dx = (cv.width - dw) * 0.5;
  const dy = (cv.height - dh) * 0.5;
  ctx.drawImage(bmp, dx, dy, dw, dh);
  ctx.restore();

  state.hasCrtFramePainted = true;
  return true;
}

function syncCrtMonitorStandbyState() {
  const standby = $("crtStandbyScreen");
  const standbyTxt = $("crtStandbyText");
  const cv = $("crtStaticCanvas");
  if (!standby || !standbyTxt || !cv) return;

  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
  const hasVideoClip = Boolean(state.currentFile && state.currentFile.has_video);
  const hasRamFrame = Boolean(state.origFrameBitmap || state.ruinFrameBitmap);

  if (isPureAudio) {
    standbyTxt.textContent = t("app.no_video_signal", "NO VIDEO SIGNAL // AUDIO ONLY");
    standby.classList.remove("hidden");
    cv.classList.add("hidden");
  } else if (!hasVideoClip) {
    standbyTxt.textContent = t("alchemy.standby_status", "STANDBY // AWAITING SIGNAL");
    standby.classList.remove("hidden");
    cv.classList.add("hidden");
  } else if (hasRamFrame) {
    // Resident static canvas is ALWAYS visible whenever a video clip has a RAM frame!
    standby.classList.add("hidden");
    cv.classList.remove("hidden");
    paintCrtStaticCanvas();
  } else if (state.isShredDynamicPlaying) {
    standby.classList.add("hidden");
  } else {
    standbyTxt.textContent = t("app.probing_fmt", "SIGNAL LOCKED...").replace("{name}", state.currentFile.filename || "VIDEO");
    standby.classList.remove("hidden");
  }
}

function stopAudioPreviewLocal() {
  unloadMediaElement($("previewAudioEl"));
  state.isAudioPreviewLoading = false;
  state.isAudioPreviewPlaying = false;
  state.audioPreviewOrigin = null;
  syncPreviewButtonsUi();
  drawOscilloscope(0);
}

let shredWatchdogTimer = null;

function hideCrtDynamicVideoOnly() {
  clearTimeout(shredWatchdogTimer);
  const v1 = $("shredPreviewVideo");
  const v2 = $("shredOrigVideo");
  if (v1) {
    v1.classList.remove("vid-active");
    v1.classList.add("hidden");
    unloadMediaElement(v1);
  }
  if (v2) {
    v2.classList.remove("vid-active");
    v2.classList.add("hidden");
    unloadMediaElement(v2);
  }
  state.isShredPreviewLoading = false;
  state.isShredDynamicPlaying = false;
}

function ensureCrtStaticVisible(fetchIfEmpty = false) {
  hideCrtDynamicVideoOnly();
  if (state.currentFile && state.currentFile.has_video) {
    const painted = paintCrtStaticCanvas();
    if (!painted && fetchIfEmpty && state.uiMode === "pro") {
      refreshVideoReferenceAndPreview();
    } else if (state._needsDeferredCrtRefresh && state.uiMode === "pro") {
      state._needsDeferredCrtRefresh = false;
      scheduleVideoFramePreview(true);
    }
  }
  syncCrtMonitorStandbyState();
  syncPreviewButtonsUi();
}

function restoreStaticCrtPreview(ensureFrameIfMissing = false) {
  ensureCrtStaticVisible(ensureFrameIfMissing);
}

function stopShredDynamicLocal() {
  hideCrtDynamicVideoOnly();
  syncCrtMonitorStandbyState();
  syncPreviewButtonsUi();
}

function closeNormalPreviewLocal() {
  state.isComboPreviewLoading = false;
  state.isNormalPopoverOpen = false;
  const pv = $("normalPreviewVideo");
  unloadMediaElement(pv);
  pv.classList.add("hidden");
  $("normalPreviewModal").classList.add("hidden");
  syncPreviewButtonsUi();
}

async function stopShredDynamicPreview(cleanBackend = true) {
  bumpClientPreviewGen();
  ensureCrtStaticVisible(true);
  if (cleanBackend && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.cancel_all_previews();
  }
}

async function closeNormalPreviewModal(cleanBackend = true) {
  const wasOpen = state.isNormalPopoverOpen || state.isComboPreviewLoading || !$("normalPreviewModal").classList.contains("hidden");
  if (!wasOpen) return;
  bumpClientPreviewGen();
  closeNormalPreviewLocal();
  if (cleanBackend && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.cancel_all_previews();
  }
  // Explicitly guarantee CRT `<video>` is display:none and resident static Canvas is painted!
  ensureCrtStaticVisible(true);
}

async function stopAllPreviews(cleanBackend = true) {
  bumpClientPreviewGen();
  clearTimeout(videoDebounceTimer);
  stopAudioPreviewLocal();
  hideCrtDynamicVideoOnly();
  closeNormalPreviewLocal();
  if (cleanBackend && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.cancel_all_previews();
  }
  ensureCrtStaticVisible(false);
}

// ============================================================================
// Appearance & Global Normal (460x700) / Pro Dual-Monitor (820x720) Sync
// ============================================================================

function applyAppearance() {
  state.settings.theme = normalizeThemeId(state.settings.theme);
  document.documentElement.dataset.theme = state.settings.theme;
  document.documentElement.dataset.scanline = state.settings.scanline || "light";
  document.documentElement.lang = state.settings.language || "en";

  if ($("btnTopThemeObsidian")) {
    $("btnTopThemeObsidian").classList.toggle("active", state.settings.theme === "obsidian");
  }
  if ($("btnTopThemeSilver")) {
    $("btnTopThemeSilver").classList.toggle("active", state.settings.theme === "silver");
  }
  if ($("cfgThemeSelect")) {
    $("cfgThemeSelect").value = state.settings.theme;
  }

  $("sfxIconUse").setAttribute("href", state.settings.ui_sfx ? "#ico-vol-on" : "#ico-vol-off");

  const customNick = (state.settings.nickname || "").trim();
  const chip = $("operatorChip");
  if (customNick) {
    chip.textContent = `// ${customNick}`;
    chip.classList.remove("hidden");
  } else {
    chip.textContent = "";
    chip.classList.add("hidden");
  }
}

async function syncLayoutMode(resizeWindow = true) {
  const isPro = state.uiMode === "pro";
  $("appFrame").classList.toggle("expert-expanded", isPro);

  $("btnGlobalNormal").classList.toggle("active", !isPro);
  $("btnGlobalPro").classList.toggle("active", isPro);

  // Unified brand `CRUSTY LAB v2.4` across all 7 languages
  document.title = "CRUSTY LAB v2.4";
  $("brandTitleText").textContent = "CRUSTY LAB v2.4";
  if (isPro && state.activeDomain === "audio") {
    $("brandVerText").textContent = t("app.pro_sub_audio", "· AUDIO LAB");
  } else if (isPro && state.activeDomain === "video") {
    $("brandVerText").textContent = t("app.pro_sub_video", "· VIDEO LAB");
  } else {
    $("brandVerText").textContent = "";
  }

  $("tabDomainAudio").classList.toggle("active", state.activeDomain === "audio");
  $("tabDomainVideo").classList.toggle("active", state.activeDomain === "video");

  if (isPro) {
    // Pro Mode: Left Dual-Monitor permanently visible; Right Column switches AUDIO / VIDEO compartments
    $("paneAudio").classList.add("hidden");
    $("paneVideo").classList.add("hidden");
    $("proStudioShell").classList.remove("hidden");
    $("viewAudioLab").classList.toggle("hidden", state.activeDomain !== "audio");
    $("viewVideoShredder").classList.toggle("hidden", state.activeDomain !== "video");
  } else {
    $("proStudioShell").classList.add("hidden");
    $("paneAudio").classList.toggle("hidden", state.activeDomain !== "audio");
    $("paneVideo").classList.toggle("hidden", state.activeDomain !== "video");
    $("viewAudioPresets").classList.remove("hidden");
    $("viewVideoQuick").classList.remove("hidden");
  }

  $("audioSubmodeChip").textContent = t("app.mode_presets");
  $("videoSubmodeChip").textContent = t("app.mode_quick_ruin");
  if ($("proVideoRackTitle")) $("proVideoRackTitle").textContent = t("app.mode_shredder");

  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
  $("pureAudioVeil").classList.toggle("hidden", !isPureAudio);
  if ($("proPureAudioVeil")) $("proPureAudioVeil").classList.toggle("hidden", !isPureAudio);
  syncCrtMonitorStandbyState();

  if (state.activeDomain === "video" && isPureAudio) {
    setMascotState("pure_audio_notice");
  } else if (state.currentMascotState && state.currentMascotState.key === "pure_audio_notice") {
    setMascotState(state.currentFile ? (state.currentFile.kind === "audio" ? "loaded_audio" : "loaded_video") : "idle");
  }

  syncReverseButtonsUi();
  syncVocalTargetUi();
  syncFuseUi();
  refreshBuffsAndMeter();
  syncPreviewButtonsUi();

  if (resizeWindow && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.set_window_expanded(isPro);
  }

  // Standard Mode (460x700) is strictly FULL MIX; Pro Mode resumes background stem check if VOCALS/BG is armed
  if (!isPro) {
    if (state.vocalSepStatus === "running") {
      stopVocalStatusPoll();
      state.vocalSepStatus = "idle";
      state.vocalSepProgress = 0;
      if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.cancel_vocal_separation === "function") {
        window.pywebview.api.cancel_vocal_separation();
      }
    }
  } else if (state.vocalMode === "vocals" || state.vocalMode === "bg") {
    if (state.currentFile && state.currentFile.ok && state.currentFile.has_audio && state.vocalSepStatus === "idle") {
      triggerBackgroundVocalSeparation();
    }
  }

  // Always keep both monitors live & up to date in Pro Dual-Monitor view!
  drawOscilloscope();
  if (isPro && state.currentFile && state.currentFile.has_video) {
    refreshVideoReferenceAndPreview();
  }
}

// ============================================================================
// Reusable Hardware Slider Builder + Serendipity Brackets `[ · ]` & Red Rails
// ============================================================================

const sliderRegistry = [];

function buildSliderGroup(containerId, specs, targetObj, onChange) {
  const host = $(containerId);
  if (!host) return;
  host.innerHTML = "";

  specs.forEach((sp) => {
    if (sp.type === "bool") {
      const row = document.createElement("div");
      row.className = "hw-bool-row";
      row.dataset.paramRow = sp.key;
      const lbl = document.createElement("span");
      lbl.className = "hw-slider-label";
      lbl.textContent = t(sp.labelKey);

      const tog = document.createElement("button");
      tog.type = "button";
      tog.className = "hw-toggle" + (targetObj[sp.key] ? " on" : "");
      tog.innerHTML = '<span class="hw-knob"></span>';
      tog.addEventListener("click", () => {
        playClickSfx();
        targetObj[sp.key] = !targetObj[sp.key];
        tog.classList.toggle("on", Boolean(targetObj[sp.key]));
        onChange(sp.key, targetObj[sp.key]);
      });

      row.appendChild(lbl);
      row.appendChild(tog);
      host.appendChild(row);
      sliderRegistry.push({
        key: sp.key,
        el: row,
        sync: () => {
          lbl.textContent = t(sp.labelKey);
          tog.classList.toggle("on", Boolean(targetObj[sp.key]));
        }
      });
      return;
    }

    const wrap = document.createElement("div");
    wrap.className = "hw-slider-item";
    wrap.dataset.paramRow = sp.key;

    const top = document.createElement("div");
    top.className = "hw-slider-top";
    const lbl = document.createElement("span");
    lbl.className = "hw-slider-label";
    lbl.textContent = t(sp.labelKey);
    lbl.title = "Double-click to reset";
    top.appendChild(lbl);

    const ctrls = document.createElement("div");
    ctrls.className = "hw-slider-controls";

    const stage = document.createElement("div");
    stage.className = "hw-range-stage";

    const range = document.createElement("input");
    range.type = "range";
    range.className = "hw-range";
    range.dataset.paramKey = sp.key;
    range.min = String(sp.min);
    range.max = String(sp.max);
    range.step = String(sp.step);
    range.value = String(targetObj[sp.key]);

    // Serendipity subtle amber bracket `[ · ]` — hidden (opacity:0) until a hidden reaction triggers!
    const bracket = document.createElement("span");
    bracket.className = "synergy-bracket";
    bracket.setAttribute("aria-hidden", "true");
    bracket.innerHTML = "<span>[</span><span>·]</span>";

    stage.appendChild(range);
    stage.appendChild(bracket);

    const box = document.createElement("input");
    box.type = "text";
    box.className = "hw-val-input";

    let lastSoundRatio = (Number(targetObj[sp.key]) - sp.min) / Math.max(1e-6, sp.max - sp.min);

    const formatVal = (v) => {
      const num = Number(v);
      const s = sp.decimals > 0 ? num.toFixed(sp.decimals) : String(Math.round(num));
      const sign = sp.signed && num > 0 ? "+" : "";
      return `${sign}${s}${sp.unit}`;
    };

    const updateThumbPctVar = (n) => {
      const ratio = Math.max(0, Math.min(1, (n - sp.min) / Math.max(1e-6, sp.max - sp.min)));
      const pct = (4 + ratio * 92).toFixed(1);
      stage.style.setProperty("--thumb-pct", `${pct}%`);
    };

    const commitVal = (rawNum, trigger = true, fromDrag = false) => {
      let n = Number(rawNum);
      if (Number.isNaN(n)) n = sp.def;
      n = Math.max(sp.min, Math.min(sp.max, n));
      const factor = Math.pow(10, sp.decimals);
      n = Math.round(n * factor) / factor;
      targetObj[sp.key] = n;
      range.value = String(n);
      box.value = formatVal(n);
      updateThumbPctVar(n);

      if (fromDrag) {
        const curRatio = (n - sp.min) / Math.max(1e-6, sp.max - sp.min);
        if (Math.abs(curRatio - lastSoundRatio) >= 0.05) {
          lastSoundRatio = curRatio;
          playSliderTickSfx();
        }
      }

      if (trigger) onChange(sp.key, n);
    };

    box.value = formatVal(targetObj[sp.key]);
    updateThumbPctVar(Number(targetObj[sp.key]));
    range.addEventListener("input", () => commitVal(range.value, true, true));

    box.addEventListener("focus", () => box.select());
    box.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        box.blur();
      }
    });
    box.addEventListener("blur", () => {
      const cleaned = box.value.replace(/[^\d.+\-]/g, "");
      commitVal(parseFloat(cleaned), true, false);
    });

    wrap.addEventListener("wheel", (e) => {
      e.preventDefault();
      const dir = e.deltaY < 0 ? 1 : -1;
      commitVal(Number(targetObj[sp.key]) + dir * sp.step, true, true);
    }, { passive: false });

    const resetOne = () => {
      playClickSfx();
      commitVal(sp.def, true, false);
    };
    lbl.addEventListener("dblclick", resetOne);
    range.addEventListener("dblclick", resetOne);

    ctrls.appendChild(stage);
    ctrls.appendChild(box);
    wrap.appendChild(top);
    wrap.appendChild(ctrls);
    host.appendChild(wrap);

    sliderRegistry.push({
      key: sp.key,
      el: wrap,
      sync: () => {
        lbl.textContent = t(sp.labelKey);
        commitVal(targetObj[sp.key], false, false);
      }
    });
  });
}

function clearAllSliderHighlights(scopeEl = null) {
  if (scopeEl) {
    scopeEl.querySelectorAll(".synergy-hit, .charred-conflict").forEach((el) => {
      el.classList.remove("synergy-hit", "charred-conflict");
    });
    return;
  }
  sliderRegistry.forEach((item) => {
    item.el.classList.remove("synergy-hit", "charred-conflict");
  });
  document.querySelectorAll(".synergy-hit, .charred-conflict").forEach((el) => {
    el.classList.remove("synergy-hit", "charred-conflict");
  });
}

function syncAllSliders() {
  sliderRegistry.forEach((item) => item.sync());
}

function initAllSliders() {
  sliderRegistry.length = 0;

  buildSliderGroup(
    "audioPrimarySliders",
    [
      { key: "gain", labelKey: "audio_params.gain", min: -20, max: 60, step: 1, def: 0, decimals: 0, unit: " dB", signed: true },
      { key: "bass", labelKey: "audio_params.bass", min: -20, max: 40, step: 1, def: 0, decimals: 0, unit: " dB", signed: true },
      { key: "pitch", labelKey: "audio_params.pitch", min: 0.50, max: 2.00, step: 0.05, def: 1.00, decimals: 2, unit: "x", signed: false },
      { key: "speed", labelKey: "audio_params.speed", min: 0.50, max: 2.00, step: 0.05, def: 1.00, decimals: 2, unit: "x", signed: false }
    ],
    state.audioLab,
    onAudioLabUserEdit
  );

  buildSliderGroup(
    "audioAdvSliders",
    [
      { key: "treble", labelKey: "audio_params.treble", min: -30, max: 35, step: 1, def: 0, decimals: 0, unit: " dB", signed: true },
      { key: "lowpass", labelKey: "audio_params.lowpass", min: 250, max: 20000, step: 50, def: 20000, decimals: 0, unit: " Hz", signed: false },
      { key: "crush", labelKey: "audio_params.crush", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "echo", labelKey: "audio_params.echo", min: 0, max: 1000, step: 20, def: 0, decimals: 0, unit: " ms", signed: false },
      { key: "tremolo", labelKey: "audio_params.tremolo", min: 0, max: 40, step: 1, def: 0, decimals: 0, unit: " Hz", signed: false },
      { key: "pan", labelKey: "audio_params.pan", min: 0, max: 15, step: 0.5, def: 0, decimals: 1, unit: " Hz", signed: false },
      { key: "phase_flip", labelKey: "audio_params.phase_flip", type: "bool" }
    ],
    state.audioLab,
    onAudioLabUserEdit
  );

  buildSliderGroup(
    "videoPrimarySliders",
    [
      { key: "saturation", labelKey: "video_params.saturation", min: -100, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: true },
      { key: "contrast_burn", labelKey: "video_params.contrast_burn", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "pixelate", labelKey: "video_params.pixelate", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "fps_drop", labelKey: "video_params.fps_drop", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false }
    ],
    state.videoParams,
    onVideoSliderUserEdit
  );

  buildSliderGroup(
    "videoAdvSliders",
    [
      { key: "bitrate_starve", labelKey: "video_params.bitrate_starve", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "blur", labelKey: "video_params.blur", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "wide_stretch", labelKey: "video_params.wide_stretch", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "alien_hue", labelKey: "video_params.alien_hue", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "rgb_glitch", labelKey: "video_params.rgb_glitch", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "cursed_invert", labelKey: "video_params.cursed_invert", type: "bool" }
    ],
    state.videoParams,
    onVideoSliderUserEdit
  );
}

// ============================================================================
// State Predicates, Preset <-> Slider Bidirectional Sync, & Badges
// ============================================================================

function isAudioLabDirty(a = state.audioLab) {
  const lp = Number(a.lowpass === undefined || a.lowpass === null ? 20000 : a.lowpass);
  return (
    Math.abs(a.gain) > 0.01 ||
    Math.abs(a.bass) > 0.01 ||
    Math.abs(a.pitch - 1.0) > 0.005 ||
    Math.abs(a.speed - 1.0) > 0.005 ||
    Math.abs(a.treble) > 0.01 ||
    lp < 19950 ||
    a.crush > 0.1 ||
    a.echo > 0.5 ||
    a.tremolo > 0.05 ||
    a.pan > 0.04 ||
    Boolean(a.phase_flip)
  );
}

function countActiveAudioAll(a = state.audioLab) {
  let n = 0;
  if (Math.abs(a.gain) > 0.01) n++;
  if (Math.abs(a.bass) > 0.01) n++;
  if (Math.abs(a.pitch - 1.0) > 0.005) n++;
  if (Math.abs(a.speed - 1.0) > 0.005) n++;
  n += countActiveAudioAdvanced(a);
  return n;
}

function countActiveAudioAdvanced(a = state.audioLab) {
  let n = 0;
  const lp = Number(a.lowpass === undefined || a.lowpass === null ? 20000 : a.lowpass);
  if (Math.abs(a.treble) > 0.01) n++;
  if (lp < 19950) n++;
  if (a.crush > 0.1) n++;
  if (a.echo > 0.5) n++;
  if (a.tremolo > 0.05) n++;
  if (a.pan > 0.04) n++;
  if (a.phase_flip) n++;
  return n;
}

function countActiveVideoAll(v = state.videoParams) {
  let n = 0;
  if (Math.abs(v.saturation) > 0.5) n++;
  if (v.contrast_burn > 0.5) n++;
  if (v.pixelate > 0.5) n++;
  if (v.fps_drop > 0.5) n++;
  n += countActiveVideoAdvanced(v);
  return n;
}

function isAnyVideoDirty(v = state.videoParams) {
  return (
    Math.abs(v.saturation) > 0.5 ||
    v.contrast_burn > 0.5 ||
    v.pixelate > 0.5 ||
    v.fps_drop > 0.5 ||
    v.bitrate_starve > 0.5 ||
    v.blur > 0.5 ||
    v.wide_stretch > 0.5 ||
    v.alien_hue > 0.5 ||
    v.rgb_glitch > 0.5 ||
    Boolean(v.cursed_invert)
  );
}

function countActiveVideoAdvanced(v = state.videoParams) {
  let n = 0;
  if (v.bitrate_starve > 0.5) n++;
  if (v.blur > 0.5) n++;
  if (v.wide_stretch > 0.5) n++;
  if (v.alien_hue > 0.5) n++;
  if (v.rgb_glitch > 0.5) n++;
  if (v.cursed_invert) n++;
  return n;
}

function updateAdvancedDrawerBadges() {
  const baseLabel = t("app.advanced_params");
  const aCount = countActiveAudioAdvanced();
  const vCount = countActiveVideoAdvanced();

  $("lblAdvancedAudio").textContent = aCount > 0
    ? t("app.advanced_active_fmt").replace("{label}", baseLabel).replace("{n}", String(aCount))
    : baseLabel;
  $("btnToggleAudioAdv").classList.toggle("has-active", aCount > 0);

  $("lblAdvancedVideo").textContent = vCount > 0
    ? t("app.advanced_active_fmt").replace("{label}", baseLabel).replace("{n}", String(vCount))
    : baseLabel;
  $("btnToggleVideoAdv").classList.toggle("has-active", vCount > 0);
}

function resetVideoParamsToZero() {
  Object.assign(state.videoParams, DEFAULT_VIDEO_PARAMS);
  state.activeVideoPreset = null;
  state.activeVideoPresetKind = null;
  state.selectedCustomVideoId = null;
}

function applyBuiltinVideoPreset(presetId) {
  const vp = state.videoPresets.find((x) => x.id === presetId);
  if (!vp) return;
  if (state.isShredDynamicPlaying || state.isShredPreviewLoading) {
    stopShredDynamicPreview(true);
  }
  Object.assign(state.videoParams, DEFAULT_VIDEO_PARAMS, upgradeLegacyVideoParams(vp.params));
  state.activeVideoPreset = vp.id;
  state.activeVideoPresetKind = "builtin";
  state.selectedCustomVideoId = null;
  syncAllSliders();
  renderVideoPresetsAndVault();
  refreshBuffsAndMeter();
  if (state.uiMode === "pro") {
    scheduleVideoFramePreview(true);
  }
}

function onAudioLabUserEdit() {
  if (state.isAudioPreviewPlaying || state.isAudioPreviewLoading) {
    stopAudioPreviewLocal();
    if (window.pywebview && window.pywebview.api) window.pywebview.api.cancel_all_previews();
  }
  state.selectedPresetId = null;
  state.selectedCustomAudioId = null;
  state.audioSource = isAudioLabDirty() ? "lab" : "none";
  renderAudioPresetsAndVault();
  drawOscilloscope();
  refreshBuffsAndMeter();
}

function onVideoSliderUserEdit() {
  if (state.isShredDynamicPlaying || state.isShredPreviewLoading) {
    stopShredDynamicPreview(true);
  }
  state.activeVideoPreset = null;
  state.activeVideoPresetKind = null;
  state.selectedCustomVideoId = null;
  renderVideoPresetsAndVault();
  refreshBuffsAndMeter();
  scheduleVideoFramePreview(false);
}

// ============================================================================
// Symmetric Audio & Video Preset Grids + Custom Recipe Vaults
// ============================================================================

function renderAudioPresetsAndVault() {
  document.querySelectorAll("#audioCatTabs .subcat-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.cat === state.activeAudioCat);
  });

  const isVault = state.activeAudioCat === "mylab";
  $("audioPresetGrid").classList.toggle("hidden", isVault);
  $("audioVaultPanel").classList.toggle("hidden", !isVault);

  if (!isVault) {
    const grid = $("audioPresetGrid");
    grid.innerHTML = "";
    const items = state.presets.filter((p) => p.category === state.activeAudioCat);
    items.forEach((p) => {
      const isArmed = state.audioSource === "preset" && state.selectedPresetId === p.id;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset-keycap" + (isArmed ? " selected" : "");
      btn.textContent = t(`presets.${p.id}`, p.id);
      btn.addEventListener("click", () => {
        playClickSfx();
        if (isArmed) {
          state.selectedPresetId = null;
          state.audioSource = "none";
        } else {
          state.selectedPresetId = p.id;
          state.selectedCustomAudioId = null;
          Object.assign(state.audioLab, state.defaults.audio_lab);
          state.audioSource = "preset";
          syncAllSliders();
        }
        renderAudioPresetsAndVault();
        refreshBuffsAndMeter();
      });
      grid.appendChild(btn);
    });
  } else {
    renderVaultList("audio");
  }
}

function renderVideoPresetsAndVault() {
  document.querySelectorAll("#videoCatTabs .subcat-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.vcat === state.activeVideoCat);
  });

  const isVault = state.activeVideoCat === "myruin";
  $("videoPresetGrid").classList.toggle("hidden", isVault);
  $("videoVaultPanel").classList.toggle("hidden", !isVault);

  if (!isVault) {
    const grid = $("videoPresetGrid");
    grid.innerHTML = "";
    state.videoPresets.forEach((vp) => {
      const isArmed = state.activeVideoPresetKind === "builtin" && state.activeVideoPreset === vp.id;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.vpreset = vp.id;
      btn.className = "preset-keycap" + (isArmed ? " selected" : "");
      btn.textContent = t(`quick_presets.${vp.id}`, vp.id);
      btn.addEventListener("click", () => {
        playClickSfx();
        if (isArmed) {
          resetVideoParamsToZero();
          syncAllSliders();
          renderVideoPresetsAndVault();
          refreshBuffsAndMeter();
          if (state.uiMode === "pro") {
            scheduleVideoFramePreview(true);
          }
        } else {
          applyBuiltinVideoPreset(vp.id);
        }
      });
      grid.appendChild(btn);
    });
  } else {
    renderVaultList("video");
  }
}

function renderVaultList(kind) {
  const host = kind === "audio" ? $("audioVaultList") : $("videoVaultList");
  if (!host) return;
  host.innerHTML = "";
  const list = (state.recipes && state.recipes[kind]) || [];

  if (!list.length) {
    const empty = document.createElement("div");
    empty.className = "vault-empty-card";
    empty.textContent = kind === "audio" ? t("app.empty_mylab") : t("app.empty_myruin");
    empty.addEventListener("click", () => {
      playClickSfx();
      state.activeDomain = kind;
      state.uiMode = "pro";
      syncLayoutMode();
    });
    host.appendChild(empty);
    return;
  }

  list.forEach((rec) => {
    const item = document.createElement("div");
    const isSel = kind === "audio"
      ? (state.audioSource === "custom" && state.selectedCustomAudioId === rec.id)
      : (state.activeVideoPresetKind === "custom" && state.selectedCustomVideoId === rec.id);
    item.className = "vault-item" + (isSel ? " selected" : "");

    const nameEl = document.createElement("span");
    nameEl.className = "vault-item-name";
    nameEl.textContent = rec.name;
    nameEl.addEventListener("click", () => {
      playClickSfx();
      if (kind === "audio") {
        if (isSel) {
          state.selectedCustomAudioId = null;
          state.audioSource = "none";
          Object.assign(state.audioLab, state.defaults.audio_lab);
        } else {
          state.selectedCustomAudioId = rec.id;
          state.selectedPresetId = null;
          Object.assign(state.audioLab, state.defaults.audio_lab, rec.params);
          state.audioSource = "custom";
        }
        syncAllSliders();
        renderAudioPresetsAndVault();
      } else {
        if (isSel) {
          resetVideoParamsToZero();
        } else {
          state.selectedCustomVideoId = rec.id;
          state.activeVideoPreset = rec.name;
          state.activeVideoPresetKind = "custom";
          Object.assign(state.videoParams, DEFAULT_VIDEO_PARAMS, upgradeLegacyVideoParams(rec.params));
        }
        syncAllSliders();
        renderVideoPresetsAndVault();
        if (state.uiMode === "pro") {
          scheduleVideoFramePreview(true);
        }
      }
      refreshBuffsAndMeter();
    });

    const acts = document.createElement("div");
    acts.className = "vault-item-actions";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "mini-hw-btn";
    copyBtn.textContent = t("app.copy_code");
    copyBtn.addEventListener("click", async (e) => {
      e.stopPropagation();
      playClickSfx();
      if (window.CrustyAlchemy) {
        const tempSt = kind === "audio"
          ? { audioSource: "lab", audioLab: rec.params, videoParams: DEFAULT_VIDEO_PARAMS }
          : { audioSource: "none", audioLab: state.defaults.audio_lab, videoParams: upgradeLegacyVideoParams(rec.params) };
        const enc = window.CrustyAlchemy.encodeCrusty3(tempSt);
        const shareStr = window.CrustyAlchemy.formatShareCopyText(enc, "meme", { levelTitle: rec.name });
        state.currentLoadedCode = enc.shortCode;
        await window.pywebview.api.copy_text_to_clipboard(shareStr);
      } else {
        await window.pywebview.api.copy_recipe_share_code(kind, rec.name, rec.params);
      }
      showToast(t("warnings.code_copied"));
    });

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "mini-hw-btn danger-text";
    delBtn.textContent = "✕";
    delBtn.addEventListener("click", async (e) => {
      e.stopPropagation();
      playClickSfx();
      const res = await window.pywebview.api.delete_custom_recipe(kind, rec.id);
      if (res && res.ok) {
        state.recipes = res.recipes;
        if (state.selectedCustomAudioId === rec.id) {
          state.selectedCustomAudioId = null;
          if (state.audioSource === "custom") state.audioSource = "none";
        }
        if (state.selectedCustomVideoId === rec.id) {
          resetVideoParamsToZero();
          syncAllSliders();
        }
        renderAudioPresetsAndVault();
        renderVideoPresetsAndVault();
        refreshBuffsAndMeter();
      }
    });

    acts.appendChild(copyBtn);
    acts.appendChild(delBtn);
    item.appendChild(nameEl);
    item.appendChild(acts);
    host.appendChild(item);
  });
}

// ============================================================================
// Active Buff Capsules & 60fps Geiger Instrument Cockpit (Step 4)
// ============================================================================

function collectActiveBuffs() {
  const buffs = [];
  let hasAudioBuff = false;
  let hasVideoBuff = false;

  // 1. Audio Buff
  if (state.audioSource === "lab" && isAudioLabDirty()) {
    hasAudioBuff = true;
    const aCount = Math.max(1, countActiveAudioAll(state.audioLab));
    if (Math.abs(state.audioLab.speed - 1.0) > 0.005) hasVideoBuff = true;
    const aSummary = t("app.buff_audio_lab_fmt", `${t("app.mode_audio_lab")} ({n})`).replace("{n}", String(aCount));
    buffs.push({
      label: `🔊 ${aSummary}`,
      remove: () => {
        Object.assign(state.audioLab, state.defaults.audio_lab);
        state.audioSource = "none";
        syncAllSliders();
        drawOscilloscope();
      }
    });
  } else if (state.audioSource === "custom" && state.selectedCustomAudioId) {
    const rec = (state.recipes.audio || []).find((r) => r.id === state.selectedCustomAudioId);
    if (rec) {
      hasAudioBuff = true;
      buffs.push({
        label: `🧪 ${rec.name}`,
        remove: () => {
          state.selectedCustomAudioId = null;
          state.audioSource = "none";
          Object.assign(state.audioLab, state.defaults.audio_lab);
          syncAllSliders();
          renderAudioPresetsAndVault();
        }
      });
    }
  } else if (state.audioSource === "preset" && state.selectedPresetId) {
    const p = state.presets.find((x) => x.id === state.selectedPresetId);
    if (p) {
      hasAudioBuff = true;
      if (p.has_sync_vf) hasVideoBuff = true;
      buffs.push({
        label: `🔊 ${t(`presets.${state.selectedPresetId}`)}`,
        remove: () => {
          state.selectedPresetId = null;
          state.audioSource = "none";
          renderAudioPresetsAndVault();
        }
      });
    }
  }

  if (state.uiMode === "pro" && (state.vocalMode === "vocals" || state.vocalMode === "bg")) {
    hasAudioBuff = true;
    const isBgTarget = state.vocalMode === "bg";
    const modeTag = isBgTarget
      ? t("app.vocal_target_bg", "BG")
      : t("app.vocal_target_vocals", "VOCALS");
    const bgPct = Math.round((Number(state.bgMix) || 0) * 100);
    const isoIcon = isBgTarget ? "🎵" : "🎙️";
    const fmtKey = isBgTarget ? "app.buff_bg_iso_fmt" : "app.buff_vocal_iso_fmt";
    const fmtDef = isBgTarget ? "{mode} · VOCAL {pct}%" : "{mode} · BG {pct}%";
    const isoLbl = t(fmtKey, fmtDef)
      .replace("{mode}", modeTag)
      .replace("{pct}", String(bgPct));
    buffs.push({
      label: `${isoIcon} ${isoLbl}`,
      remove: () => {
        state.bgMix = 1.0;
        setVocalTargetMode("full", false);
      }
    });
  }

  if (state.reverseAudio) {
    hasAudioBuff = true;
    if (state.reverseVideoSync) hasVideoBuff = true;
    const revLbl = state.reverseVideoSync ? t("app.buff_reverse_av") : t("app.buff_reverse_audio");
    buffs.push({
      label: `🔄 ${revLbl}`,
      remove: () => {
        state.reverseAudio = false;
        syncReverseButtonsUi();
      }
    });
  }

  // 2. Video Buffs
  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
  if (!isPureAudio && isAnyVideoDirty()) {
    const v = state.videoParams;
    hasVideoBuff = true;

    if (state.activeVideoPreset && state.activeVideoPresetKind === "builtin") {
      const pName = t(`quick_presets.${state.activeVideoPreset}`, state.activeVideoPreset);
      buffs.push({
        label: `📺 ${t("app.buff_video_preset_fmt").replace("{name}", pName)}`,
        remove: () => {
          if (state.isShredDynamicPlaying || state.isShredPreviewLoading) stopShredDynamicPreview(true);
          resetVideoParamsToZero();
          syncAllSliders();
          renderVideoPresetsAndVault();
          scheduleVideoFramePreview(true);
        }
      });
    } else if (state.activeVideoPreset && state.activeVideoPresetKind === "custom") {
      buffs.push({
        label: `🧪 ${t("app.buff_custom_recipe_fmt").replace("{name}", state.activeVideoPreset)}`,
        remove: () => {
          if (state.isShredDynamicPlaying || state.isShredPreviewLoading) stopShredDynamicPreview(true);
          resetVideoParamsToZero();
          syncAllSliders();
          renderVideoPresetsAndVault();
          scheduleVideoFramePreview(true);
        }
      });
    } else {
      const vActiveCount = Math.max(1, countActiveVideoAll(v));
      const vSummary = t("app.buff_video_lab_fmt", "VIDEO LAB ({n})").replace("{n}", String(vActiveCount));
      buffs.push({
        label: `📺 ${vSummary}`,
        remove: () => {
          if (state.isShredDynamicPlaying || state.isShredPreviewLoading) stopShredDynamicPreview(true);
          resetVideoParamsToZero();
          syncAllSliders();
          renderVideoPresetsAndVault();
          scheduleVideoFramePreview(true);
        }
      });
    }
  }

  // 3. Pro-Lab Exclusive FUSE Delayed Detonation Capsule (`FUSE 3.0s ×`)
  // Does NOT set `hasAudioBuff` or `hasVideoBuff` so FUSE alone still triggers `no_effect_selected`!
  if (state.uiMode === "pro" && Number(state.fuseSec || 0) > 0) {
    const fTxt = Number(state.fuseSec).toFixed(1);
    const fuseLbl = t("app.buff_fuse_fmt", "FUSE {sec}s").replace("{sec}", fTxt);
    buffs.push({
      label: fuseLbl,
      remove: () => {
        setFuseSec(0, true);
      }
    });
  }

  return { buffs, hasAudioBuff, hasVideoBuff };
}

function updateGeigerCockpitAndLaunchUi(alch) {
  const cockpit = $("geigerCockpit");
  if (!cockpit) return;

  const lv = alch.level || 0;
  const isOmega = lv === 7 && !alch.isCharred;
  const hasSynergy = alch.reactions.length > 0 && !alch.isCharred;

  cockpit.classList.toggle("is-charred", Boolean(alch.isCharred));
  cockpit.classList.toggle("is-omega", isOmega);
  cockpit.classList.toggle("wall-jitter", Boolean(alch.wallJitter));
  cockpit.classList.toggle("has-synergy", hasSynergy);

  $("geigerLvNum").textContent = alch.isCharred ? "ERR" : `LV.${lv}`;
  $("geigerLvSub").textContent = alch.isCharred
    ? t("app.cockpit_charred", "CHARRED")
    : (alch.levelCode || "INNOCENT").split("·")[0].trim();

  // 7-Cell Hardware LED Ladder (1 2 3 | 4 5 6 | Ω)
  document.querySelectorAll("#geigerLedRack .geiger-led-cell").forEach((cell) => {
    const idx = Number(cell.dataset.lv);
    const lit = idx <= lv;
    cell.classList.toggle("lit", lit);
    cell.classList.toggle("high-tier", lit && idx >= 4 && idx <= 6);
  });

  // Clean Single-Line Dot-Matrix Signal Status Screen (Strictly ZERO empty slots & ZERO 'x1.4' numbers!)
  let dotLine = "";
  if (alch.isCharred) {
    dotLine = t("alchemy.charred_hint", "CHARRED // PULL BACK RED SLIDERS");
  } else if (alch.reactions.length > 0) {
    const names = alch.reactions.map((id) => t(`alchemy.reactions.${id}`, id));
    dotLine = `★ ${names.join("  ·  ")}`;
  } else if (alch.wallJitter) {
    dotLine = t("alchemy.wall_hint", "LV.3 CEILING // MIX A+V OR FIND SYNERGY");
  } else if (lv === 0) {
    dotLine = t("alchemy.standby_status", "STANDBY // AWAITING SIGNAL");
  } else {
    dotLine = t(`levels.lv${lv}`, `LV.${lv} ${alch.levelCode || ""}`);
  }
  $("geigerDotText").textContent = dotLine;

  // Analog CLARITY / CHARRED Needle Gauge
  const burnRatio = Math.max(0, Math.min(1, 1.0 - alch.integrity));
  const needlePct = lv === 0 ? 8 : Math.round(10 + burnRatio * 84);
  if ($("clarityNeedle")) {
    $("clarityNeedle").style.left = `${needlePct}%`;
  }

  // Serendipity Amber Thumb Brackets `[ · ]` & CHARRED Red Conflict Slider Rails
  if (lv === 0) {
    clearAllSliderHighlights();
  } else {
    sliderRegistry.forEach((item) => {
      const syn = !alch.isCharred && alch.synergyParams.includes(item.key);
      const conf = alch.isCharred && alch.conflictParams.includes(item.key);
      item.el.classList.toggle("synergy-hit", syn);
      item.el.classList.toggle("charred-conflict", conf);
    });
  }

  // Bottom Launch Button Evolution (`SEAL SPECIMEN` at LV.7!)
  if (!state.isRendering) {
    $("btnDetonate").classList.toggle("omega-seal-mode", isOmega);
    $("lblLaunchBtn").textContent = isOmega ? t("app.seal_specimen_btn", "SEAL SPECIMEN") : t("app.launch_btn", "DETONATE");
  }
}

function refreshBuffsAndMeter() {
  updateAdvancedDrawerBadges();

  const { buffs } = collectActiveBuffs();
  const host = $("buffCapsules");
  host.innerHTML = "";

  if (!buffs.length) {
    const empty = document.createElement("span");
    empty.className = "buff-empty-hint";
    empty.textContent = t("app.no_buffs");
    host.appendChild(empty);
  } else {
    buffs.forEach((b) => {
      const pill = document.createElement("span");
      pill.className = "buff-pill";
      pill.title = b.label;

      const txt = document.createElement("span");
      txt.className = "buff-pill-text";
      txt.textContent = b.label;

      const x = document.createElement("button");
      x.type = "button";
      x.className = "buff-pill-x";
      x.textContent = "×";
      x.addEventListener("click", () => {
        playClickSfx();
        b.remove();
        refreshBuffsAndMeter();
      });

      pill.appendChild(txt);
      pill.appendChild(x);
      host.appendChild(pill);
    });
  }

  const alch = window.CrustyAlchemy
    ? window.CrustyAlchemy.evaluateAlchemy(state)
    : { level: buffs.length ? 2 : 0, levelCode: "REPOSTED", isCharred: false, wallJitter: false, integrity: 1.0, reactions: [], synergyParams: [], conflictParams: [] };
  state.lastAlchemy = alch;
  updateGeigerCockpitAndLaunchUi(alch);
}

// ============================================================================
// Audio Oscilloscope & All 3 Abortable Previews (`previewGen` Guarded)
// ============================================================================

function drawOscilloscope(animPhase = 0) {
  const canvas = $("scopeCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const W = canvas.width;
  const H = canvas.height;

  ctx.clearRect(0, 0, W, H);

  ctx.strokeStyle = "rgba(255, 255, 255, 0.06)";
  ctx.lineWidth = 1;
  for (let x = 0; x < W; x += 24) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
  }
  for (let y = 0; y < H; y += 22) {
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
  }

  const clipY = 38;
  const midY = H * 0.54;
  const maxAmp = midY - clipY;
  ctx.strokeStyle = "#EF4444";
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(0, clipY);
  ctx.lineTo(W, clipY);
  ctx.stroke();

  const a = state.audioLab;
  const isEmptyIdle = !state.currentFile && !state.isAudioPreviewPlaying && !isAudioLabDirty(a) && (!state.scopePeaks || state.scopePeaks.length === 0);
  state.scopeIsEmptyBaseline = isEmptyIdle;

  if (isEmptyIdle) {
    ctx.strokeStyle = "rgba(244, 245, 247, 0.45)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(0, midY);
    ctx.lineTo(W, midY);
    ctx.stroke();
    return;
  }

  const gainDrive = Math.pow(10, (a.gain + Math.max(0, a.bass) * 0.45) / 36);
  const crushSteps = a.crush > 2 ? Math.max(3, Math.round(18 - a.crush * 0.15)) : 0;

  ctx.strokeStyle = "#F5B841";
  ctx.lineWidth = 1.65;
  ctx.beginPath();

  const pts = 150;
  for (let i = 0; i <= pts; i++) {
    const u = i / pts;
    const x = u * W;
    let raw;
    if (state.scopePeaks && state.scopePeaks.length > 10 && state.isAudioPreviewPlaying) {
      const idx = Math.min(state.scopePeaks.length - 1, Math.floor(u * state.scopePeaks.length));
      const env = state.scopePeaks[idx];
      raw = env * Math.sin(u * 38 * a.pitch + animPhase);
    } else {
      const burst = 0.55 + 0.45 * Math.sin(u * 9.5 - 0.6);
      raw =
        burst * (
          0.42 * Math.sin(u * 34 * a.pitch + animPhase) +
          0.26 * Math.sin(u * 71 + 0.8 + animPhase * 1.3) +
          0.18 * Math.cos(u * 19 * (1 + a.tremolo * 0.06))
        );
      raw *= gainDrive * 0.64;
    }
    if (crushSteps > 0) {
      raw = Math.round(raw * crushSteps) / crushSteps;
    }
    const clamped = Math.max(-0.92, Math.min(1.0, raw));
    const y = midY - clamped * maxAmp;
    if (i === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
}

let scopeRaf = null;
function startScopeLoop() {
  let ph = 0;
  const step = () => {
    if (!state.isAudioPreviewPlaying) return;
    ph += 0.22;
    drawOscilloscope(ph);
    scopeRaf = requestAnimationFrame(step);
  };
  cancelAnimationFrame(scopeRaf);
  scopeRaf = requestAnimationFrame(step);
}

async function toggleAudioOnlyPreview3s(fromDockBtn = false) {
  const targetOrigin = fromDockBtn ? "dock" : "lab";
  if ((state.isAudioPreviewLoading || state.isAudioPreviewPlaying) && state.audioPreviewOrigin === targetOrigin) {
    playClickSfx();
    bumpClientPreviewGen();
    stopAudioPreviewLocal();
    if (window.pywebview && window.pywebview.api) {
      await window.pywebview.api.cancel_all_previews();
    }
    ensureCrtStaticVisible(true);
    return;
  }

  playClickSfx();
  // Decoupled from CRT static canvas: stop only audio / combo modal / CRT dynamic <video> if active
  if (state._awaitingFrameRender) state._needsDeferredCrtRefresh = true;
  stopAudioPreviewLocal();
  closeNormalPreviewLocal();
  if (state.isShredDynamicPlaying || state.isShredPreviewLoading) {
    hideCrtDynamicVideoOnly();
  }
  // Guarantee resident CRT static canvas remains visible & painted
  paintCrtStaticCanvas();

  const myGen = bumpClientPreviewGen();
  state.isAudioPreviewLoading = true;
  state.audioPreviewOrigin = targetOrigin;
  syncPreviewButtonsUi();

  try {
    const res = await window.pywebview.api.preview_audio_3s(buildJobPayload());
    if (myGen !== state.previewGen || !res || res.stale || res.cancelled) {
      return;
    }
    state.isAudioPreviewLoading = false;
    if (res.timed_out) {
      stopAudioPreviewLocal();
      ensureCrtStaticVisible(true);
      showToast(t("warnings.preview_timeout"));
      return;
    }
    if (!res.ok) {
      stopAudioPreviewLocal();
      ensureCrtStaticVisible(true);
      if (res.error) showToast(res.error);
      return;
    }

    state.scopePeaks = res.peaks || [];
    const audioEl = $("previewAudioEl");
    audioEl.src = res.url;
    audioEl.volume = state.previewVolume;
    state.isAudioPreviewPlaying = true;
    state.audioPreviewOrigin = targetOrigin;
    syncPreviewButtonsUi();
    startScopeLoop();
    await audioEl.play().catch(() => {});

    // Audio WAV render is already done on backend; if a video slider frame render was deferred, complete it now!
    if (state._needsDeferredCrtRefresh && state.uiMode === "pro") {
      state._needsDeferredCrtRefresh = false;
      scheduleVideoFramePreview(true);
    }
  } catch (_) {
    if (myGen === state.previewGen) {
      stopAudioPreviewLocal();
      ensureCrtStaticVisible(true);
    }
  }
}

$("previewAudioEl").addEventListener("ended", () => {
  stopAudioPreviewLocal();
  ensureCrtStaticVisible(false);
});

$("normalPreviewVideo").addEventListener("ended", () => {
  closeNormalPreviewModal(true);
});

async function handleNormalPreview3sClick() {
  const dockActive =
    ((state.isAudioPreviewLoading || state.isAudioPreviewPlaying) && state.audioPreviewOrigin === "dock") ||
    state.isComboPreviewLoading ||
    state.isNormalPopoverOpen;
  if (dockActive) {
    playClickSfx();
    await closeNormalPreviewModal(true);
    stopAudioPreviewLocal();
    ensureCrtStaticVisible(true);
    return;
  }

  const { hasAudioBuff, hasVideoBuff } = collectActiveBuffs();
  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");

  if (!hasAudioBuff && !hasVideoBuff && !state.currentFile) {
    playClickSfx();
    setMascotState("i18n_key", 0, "warnings.no_effect_selected");
    showToast(t("warnings.no_effect_selected"));
    return;
  }

  if (isPureAudio || (state.uiMode === "normal" && !hasVideoBuff)) {
    await toggleAudioOnlyPreview3s(true);
    return;
  }

  playClickSfx();
  if (state._awaitingFrameRender) state._needsDeferredCrtRefresh = true;
  stopAudioPreviewLocal();
  hideCrtDynamicVideoOnly();
  paintCrtStaticCanvas();
  const myGen = bumpClientPreviewGen();

  const dispW = state.currentFile ? Number(state.currentFile.display_width || state.currentFile.width || 640) : 640;
  const dispH = state.currentFile ? Number(state.currentFile.display_height || state.currentFile.height || 360) : 360;
  const isPortrait = Boolean(state.currentFile && state.currentFile.has_video && dispH > dispW);
  $("previewPopoverCard").classList.toggle("is-portrait", isPortrait);

  state.isComboPreviewLoading = true;
  state.isNormalPopoverOpen = true;
  $("normalPreviewLoading").classList.remove("hidden");
  $("normalPreviewVideo").classList.add("hidden");
  $("normalPreviewModal").classList.remove("hidden");
  syncPreviewButtonsUi();

  try {
    const res = await window.pywebview.api.preview_dynamic_3s(buildJobPayload(), true);
    if (myGen !== state.previewGen || !state.isNormalPopoverOpen || !res || res.stale || res.cancelled) {
      return;
    }
    state.isComboPreviewLoading = false;
    if (res.timed_out) {
      closeNormalPreviewLocal();
      showToast(t("warnings.preview_timeout"));
      return;
    }
    if (!res.ok) {
      closeNormalPreviewLocal();
      if (res.error) showToast(res.error);
      return;
    }

    const pv = $("normalPreviewVideo");
    pv.loop = false;
    pv.src = res.url;
    pv.currentTime = 0;
    pv.volume = state.previewVolume;
    $("normalPreviewLoading").classList.add("hidden");
    pv.classList.remove("hidden");
    syncPreviewButtonsUi();
    await pv.play().catch(() => {});
  } catch (_) {
    if (myGen === state.previewGen) closeNormalPreviewLocal();
  }
}

async function toggleShredDynamicPreview3s() {
  if (state.isShredPreviewLoading || state.isShredDynamicPlaying) {
    playClickSfx();
    await stopShredDynamicPreview(true);
    restoreStaticCrtPreview(true);
    return;
  }
  if (!state.currentFile) {
    playClickSfx();
    setMascotState("i18n_key", 0, "app.drop_main");
    showToast(t("app.drop_main"));
    return;
  }
  if (state.currentFile.kind === "audio" || !state.currentFile.has_video) {
    playClickSfx();
    showToast(t("app.no_video_signal"));
    return;
  }

  playClickSfx();
  // Stop any other active preview WITHOUT hiding the underlying static CRT preview image!
  bumpClientPreviewGen();
  clearTimeout(videoDebounceTimer);
  stopAudioPreviewLocal();
  closeNormalPreviewLocal();
  restoreStaticCrtPreview(false);

  const myGen = bumpClientPreviewGen();
  state.isShredPreviewLoading = true;
  syncPreviewButtonsUi();

  try {
    // Use the exact same proven `include_audio = true` MP4 pipeline as Bottom Dock 3s Preview
    const res = await window.pywebview.api.preview_dynamic_3s(buildJobPayload(), true);
    if (myGen !== state.previewGen || !res || res.stale || res.cancelled) {
      return;
    }
    if (res.timed_out) {
      restoreStaticCrtPreview(true);
      showToast(t("warnings.preview_timeout"));
      return;
    }
    if (!res.ok || !res.url) {
      restoreStaticCrtPreview(true);
      if (res.error) showToast(res.error);
      return;
    }

    const vShred = $("shredPreviewVideo");
    const mediaUrl = res.url.includes("?") ? `${res.url}&cb=${Date.now()}` : `${res.url}?cb=${Date.now()}`;

    // Requirement 3: Keep <video> strictly `display: none` (.hidden) until real frames are decoded & playing!
    // Resident `#crtStaticCanvas` underneath stays 100% visible the entire time.
    vShred.classList.remove("vid-active");
    vShred.classList.add("hidden");
    vShred.muted = false;
    vShred.volume = state.previewVolume;
    vShred.src = mediaUrl;
    vShred.load();

    await new Promise((resolve, reject) => {
      if (vShred.readyState >= 2) {
        resolve();
        return;
      }
      const timer = setTimeout(() => { cleanup(); reject(new Error("CRT video preload timeout")); }, 2500);
      const onLoaded = () => { cleanup(); resolve(); };
      const onErr = () => { cleanup(); reject(new Error("CRT video load error")); };
      const cleanup = () => {
        clearTimeout(timer);
        vShred.removeEventListener("loadeddata", onLoaded);
        vShred.removeEventListener("canplay", onLoaded);
        vShred.removeEventListener("error", onErr);
      };
      vShred.addEventListener("loadeddata", onLoaded, { once: true });
      vShred.addEventListener("canplay", onLoaded, { once: true });
      vShred.addEventListener("error", onErr, { once: true });
    });

    if (myGen !== state.previewGen) {
      hideCrtDynamicVideoOnly();
      return;
    }

    // Unhide <video> strictly when readyState >= 2 & starting playback
    if (!state.holdingOriginal) {
      vShred.classList.remove("hidden");
      vShred.classList.add("vid-active");
    }

    try {
      await vShred.play();
    } catch (_) {
      if (myGen !== state.previewGen) {
        hideCrtDynamicVideoOnly();
        return;
      }
      vShred.muted = true;
      await vShred.play();
    }

    if (myGen !== state.previewGen || vShred.readyState < 2 || vShred.videoWidth <= 0) {
      ensureCrtStaticVisible(true);
      return;
    }

    state.isShredPreviewLoading = false;
    state.isShredDynamicPlaying = true;
    $("crtStandbyScreen").classList.add("hidden");
    if (state.holdingOriginal) {
      vShred.classList.remove("vid-active");
      vShred.classList.add("hidden");
    } else {
      vShred.classList.remove("hidden");
      vShred.classList.add("vid-active");
    }
    syncPreviewButtonsUi();

    clearTimeout(shredWatchdogTimer);
    shredWatchdogTimer = setTimeout(() => {
      if (myGen === state.previewGen && (state.isShredDynamicPlaying || state.isShredPreviewLoading)) {
        ensureCrtStaticVisible(true);
      }
    }, 4500);
  } catch (_) {
    if (myGen === state.previewGen) {
      ensureCrtStaticVisible(true);
    }
  }
}

$("shredPreviewVideo").addEventListener("ended", () => {
  restoreStaticCrtPreview(true);
});

$("shredPreviewVideo").addEventListener("error", () => {
  const v = $("shredPreviewVideo");
  if ((state.isShredPreviewLoading || state.isShredDynamicPlaying) && v && v.hasAttribute("src")) {
    restoreStaticCrtPreview(true);
  }
});

// ============================================================================
// Video CRT 0.26s Debounced Single-Frame Static Preview
// ============================================================================

let videoDebounceTimer = null;

function applyInstantVideoCssFilter() {
  const vShred = $("shredPreviewVideo");
  if (state.isShredDynamicPlaying && vShred && !vShred.paused && !vShred.ended && vShred.readyState >= 2 && vShred.videoWidth > 0) {
    if (state.holdingOriginal) {
      vShred.classList.remove("vid-active");
      vShred.classList.add("hidden");
      paintCrtStaticCanvas();
    } else {
      paintCrtStaticCanvas();
      vShred.classList.remove("hidden");
      vShred.classList.add("vid-active");
    }
    return;
  }

  // Strictly guarantee <video> is display:none whenever not actively playing CRT video preview!
  if (vShred && !state.isShredPreviewLoading) {
    vShred.classList.remove("vid-active");
    vShred.classList.add("hidden");
  }
  paintCrtStaticCanvas();
}

function scheduleVideoFramePreview(immediate = false) {
  if (state.uiMode !== "pro") return;
  if (!state.currentFile || !state.currentFile.has_video) {
    syncCrtMonitorStandbyState();
    return;
  }
  clearTimeout(videoDebounceTimer);

  const runPreview = async () => {
    if (!window.pywebview || !window.pywebview.api) return;
    if (state.isShredDynamicPlaying || state.isShredPreviewLoading) return;
    // If audio or combo preview is currently generating on backend, defer FFmpeg frame render while keeping RAM canvas live!
    if (state.isAudioPreviewLoading || state.isComboPreviewLoading) {
      state._needsDeferredCrtRefresh = true;
      paintCrtStaticCanvas();
      return;
    }

    state.crtFrameReqSeq += 1;
    const reqId = state.crtFrameReqSeq;
    const res = await window.pywebview.api.preview_video_shredder(
      "shredder",
      null,
      state.videoParams
    );
    if (reqId !== state.crtFrameReqSeq) return;
    if (!res || res.stale || res.cancelled) {
      state._needsDeferredCrtRefresh = true;
      paintCrtStaticCanvas();
      return;
    }
    if (res.ok) {
      state.origFrameUrl = res.orig_url || state.origFrameUrl;
      state.ruinFrameUrl = res.ruin_url || state.ruinFrameUrl;

      const [origBmp, ruinBmp] = await Promise.all([
        (!state.origFrameBitmap && res.orig_url) ? decodeUrlToRamBitmap(res.orig_url, false) : Promise.resolve(null),
        res.ruin_url ? decodeUrlToRamBitmap(res.ruin_url, true) : Promise.resolve(null)
      ]);
      if (reqId !== state.crtFrameReqSeq) {
        if (origBmp && typeof origBmp.close === "function") origBmp.close();
        if (ruinBmp && typeof ruinBmp.close === "function") ruinBmp.close();
        return;
      }
      if (origBmp) {
        const prevOrig = state.origFrameBitmap;
        state.origFrameBitmap = origBmp;
        releaseBitmapSafely(prevOrig);
      }
      if (ruinBmp) {
        const prevRuin = state.ruinFrameBitmap;
        state.ruinFrameBitmap = ruinBmp;
        releaseBitmapSafely(prevRuin);
      }
      state._awaitingFrameRender = false;
      state._needsDeferredCrtRefresh = false;
      syncCrtMonitorStandbyState();
      applyInstantVideoCssFilter();
    }
  };

  if (immediate) {
    state._awaitingFrameRender = false;
    runPreview();
  } else {
    state._awaitingFrameRender = true;
    applyInstantVideoCssFilter();
    videoDebounceTimer = setTimeout(runPreview, 260);
  }
}

async function refreshVideoReferenceAndPreview() {
  if (!window.pywebview || !window.pywebview.api) return;
  if (!state.currentFile || !state.currentFile.has_video) {
    syncCrtMonitorStandbyState();
    return;
  }
  if (!state.origFrameBitmap) {
    const curPath = state.currentFile.path;
    const ref = await window.pywebview.api.get_video_reference_frame();
    if (!state.currentFile || state.currentFile.path !== curPath) return;
    if (ref && ref.ok && ref.orig_url) {
      state.origFrameUrl = ref.orig_url;
      const bmp = await decodeUrlToRamBitmap(ref.orig_url, true);
      if (bmp && state.currentFile && state.currentFile.path === curPath) {
        const prevO = state.origFrameBitmap;
        state.origFrameBitmap = bmp;
        if (!isAnyVideoDirty() || !state.ruinFrameBitmap) {
          const prevR = state.ruinFrameBitmap;
          state.ruinFrameBitmap = bmp;
          releaseBitmapSafely(prevR);
        }
        releaseBitmapSafely(prevO);
        syncCrtMonitorStandbyState();
      }
    }
  } else if (!isAnyVideoDirty()) {
    const prevR = state.ruinFrameBitmap;
    state.ruinFrameBitmap = state.origFrameBitmap;
    releaseBitmapSafely(prevR);
    state._awaitingFrameRender = false;
    syncCrtMonitorStandbyState();
    return;
  }
  scheduleVideoFramePreview(true);
}

// ============================================================================
// CRUSTY3 + CRUSTY2 Unified Recipe Import & Focus-Throttled Clipboard Sniffer
// ============================================================================

async function applyDecodedCrusty3ToWorkbench(dec, alsoSaveVault = false) {
  if (!dec || !dec.ok) return false;
  await stopAllPreviews(true);

  const rawVm = String(dec.vocalMode || dec.vocal_mode || "full").trim().toLowerCase();
  const importedVocalMode = (rawVm === "vocals" || rawVm === "speech" || rawVm === "music")
    ? "vocals"
    : (rawVm === "bg" ? "bg" : "full");
  const importedBgMix = typeof dec.bgMix === "number" ? Math.max(0, Math.min(1, dec.bgMix)) : 1.0;
  const importedFuseSec = sanitizeClientFuseSec(dec.fuseSec !== undefined ? dec.fuseSec : dec.fuse_sec);

  if (dec.hasAudio) {
    Object.assign(state.audioLab, state.defaults.audio_lab, dec.audioLab);
    state.reverseAudio = Boolean(dec.reverseAudio);
    state.selectedPresetId = null;
    state.selectedCustomAudioId = null;
    state.audioSource = isAudioLabDirty() ? "lab" : "none";
    if (alsoSaveVault && isAudioLabDirty() && window.pywebview && window.pywebview.api) {
      const sv = await window.pywebview.api.save_custom_recipe("audio", dec.shortCode, { ...state.audioLab });
      if (sv && sv.ok) state.recipes = sv.recipes;
    }
  }

  state.vocalMode = importedVocalMode;
  state.bgMix = importedVocalMode === "full" ? 1.0 : importedBgMix;
  state.fuseSec = importedFuseSec;
  if (importedVocalMode === "full") {
    stopVocalStatusPoll();
    state.vocalSepStatus = "idle";
    state.vocalSepProgress = 0;
    if (window.pywebview && window.pywebview.api && typeof window.pywebview.api.cancel_vocal_separation === "function") {
      window.pywebview.api.cancel_vocal_separation();
    }
  }
  if ((importedVocalMode !== "full" || importedFuseSec > 0) && state.uiMode !== "pro") {
    state.uiMode = "pro";
    state.activeDomain = dec.hasVideo && !dec.hasAudio ? "video" : "audio";
    await syncLayoutMode(true);
  }

  if (dec.hasVideo) {
    Object.assign(state.videoParams, DEFAULT_VIDEO_PARAMS, upgradeLegacyVideoParams(dec.videoParams));
    state.activeVideoPreset = null;
    state.activeVideoPresetKind = null;
    state.selectedCustomVideoId = null;
    if (alsoSaveVault && isAnyVideoDirty() && window.pywebview && window.pywebview.api) {
      const sv = await window.pywebview.api.save_custom_recipe("video", dec.shortCode, { ...state.videoParams });
      if (sv && sv.ok) state.recipes = sv.recipes;
    }
  }

  state.currentLoadedCode = dec.shortCode;
  syncReverseButtonsUi();
  syncVocalTargetUi();
  syncFuseUi();
  syncAllSliders();
  clearAllSliderHighlights();
  renderAudioPresetsAndVault();
  renderVideoPresetsAndVault();
  refreshBuffsAndMeter();
  drawOscilloscope();
  if (state.uiMode === "pro" && importedVocalMode !== "full") {
    triggerBackgroundVocalSeparation();
  }
  if (state.uiMode === "pro" && state.currentFile && state.currentFile.has_video) {
    scheduleVideoFramePreview(true);
  }
  return true;
}

async function importAnyShareText(rawText, saveToVault = true) {
  let text = String(rawText || "").trim();
  if (!text && window.pywebview && window.pywebview.api) {
    const clip = await window.pywebview.api.read_clipboard_text();
    text = (clip && clip.text) || "";
  }
  if (!text) return false;

  if (window.CrustyAlchemy) {
    const extracted = window.CrustyAlchemy.extractCrustyCode(text);
    if (extracted && extracted.kind === "crusty3") {
      await applyDecodedCrusty3ToWorkbench(extracted.decoded, saveToVault);
      $("patchSniffBanner").classList.add("hidden");
      showToast(t("warnings.code_imported"));
      return true;
    }
    if (extracted && extracted.kind === "crusty2") {
      const res = await window.pywebview.api.import_share_code(extracted.raw);
      if (res && res.ok) {
        state.recipes = res.recipes;
        state.currentLoadedCode = extracted.shortCode;
        if (res.entry) {
          if (res.entry.kind === "audio") {
            state.selectedCustomAudioId = res.entry.id;
            state.selectedPresetId = null;
            Object.assign(state.audioLab, state.defaults.audio_lab, res.entry.params);
            state.audioSource = "custom";
            state.bgMix = 1.0;
            state.fuseSec = 0;
            syncFuseUi();
            await setVocalTargetMode("full", false);
          } else {
            state.selectedCustomVideoId = res.entry.id;
            state.activeVideoPreset = res.entry.name;
            state.activeVideoPresetKind = "custom";
            Object.assign(state.videoParams, DEFAULT_VIDEO_PARAMS, upgradeLegacyVideoParams(res.entry.params));
          }
        }
        syncAllSliders();
        renderAudioPresetsAndVault();
        renderVideoPresetsAndVault();
        refreshBuffsAndMeter();
        $("patchSniffBanner").classList.add("hidden");
        showToast(t("warnings.code_imported"));
        return true;
      }
    }
  }

  const fallbackRes = await window.pywebview.api.import_share_code(text);
  if (fallbackRes && fallbackRes.ok) {
    state.recipes = fallbackRes.recipes;
    renderAudioPresetsAndVault();
    renderVideoPresetsAndVault();
    showToast(t("warnings.code_imported"));
    return true;
  }
  showToast(t("warnings.code_invalid"));
  return false;
}

let lastSniffMs = 0;
async function checkClipboardForPatchSniffer(force = false) {
  if (!window.pywebview || !window.pywebview.api || !window.CrustyAlchemy) return null;
  const now = performance.now();
  if (!force && now - lastSniffMs < 850) return null;
  lastSniffMs = now;

  try {
    const clip = await window.pywebview.api.read_clipboard_text();
    const txt = (clip && clip.text) || "";
    const found = window.CrustyAlchemy.extractCrustyCode(txt);
    if (!found) return null;

    const hasBuffs = collectActiveBuffs().buffs.length > 0;
    const liveShort = hasBuffs ? window.CrustyAlchemy.encodeCrusty3(state).shortCode : "";
    if (
      found.shortCode === state.lastDismissedCode ||
      found.shortCode === state.currentLoadedCode ||
      found.shortCode === liveShort
    ) {
      return null;
    }

    state.pendingSniffPatch = found;
    $("sniffCodeText").textContent = t("app.patch_detected_fmt", "PATCH DETECTED: {code}")
      .replace("{code}", found.shortCode);
    $("btnSniffLoad").textContent = t("app.patch_load_btn", "LOAD");
    $("patchSniffBanner").classList.remove("hidden");
    return found.shortCode;
  } catch (_) {
    return null;
  }
}

// ============================================================================
// 0ms File Probe Callbacks, Security Rejections, & Closed-Loop Post-Export State
// ============================================================================

window.__onMediaRejected = function (payload) {
  const reason = (payload && payload.reason) || "bad_format";
  let warnKey = "warnings.bad_format_notice";
  if (reason === "is_directory") warnKey = "warnings.folder_not_supported";
  else if (reason === "zero_byte" || reason === "corrupted") warnKey = "warnings.corrupted_or_empty";
  const msg = t(warnKey);

  showToast(msg);
  if (!state.currentFile) {
    setMascotState("i18n_key", 0, warnKey);
  }
};

window.__onMediaProbeStart = function (payload) {
  bumpClientPreviewGen();
  stopAudioPreviewLocal();
  stopShredDynamicLocal();
  closeNormalPreviewLocal();

  state.isProbing = true;
  $("topStatusLed").classList.add("probing");
  $("dzEmptyView").classList.add("hidden");
  $("dzLoadedView").classList.add("hidden");
  $("dzProbingView").classList.remove("hidden");

  const fname = (payload && payload.filename) || "media";
  $("probeFilenameText").textContent = t("app.probing_fmt").replace("{name}", fname);
  setMascotState("probing");
};

window.__onMediaProbeReady = function (info) {
  state.isProbing = false;
  $("topStatusLed").classList.remove("probing");
  $("dzProbingView").classList.add("hidden");
  applyLoadedMedia(info, info ? info.reset_combo !== false : true);
};

function applyLoadedMedia(info, resetComboChain = true) {
  if (!info) return;
  if (!info.ok) {
    if (state.currentFile) {
      $("dzLoadedView").classList.remove("hidden");
      $("dzEmptyView").classList.add("hidden");
    } else {
      $("dzEmptyView").classList.remove("hidden");
      $("dzLoadedView").classList.add("hidden");
    }
    window.__onMediaRejected(info);
    return;
  }

  const prevPath = state.currentFile ? state.currentFile.path : null;
  if (info.path !== prevPath || !info.has_video) {
    clearCrtRamBitmaps();
  }
  state.currentFile = info;
  if (resetComboChain) {
    state.originalSourcePath = info.path;
    state.previousIntermediatePath = null;
    state.comboCount = 1;
  }

  $("dzEmptyView").classList.add("hidden");
  $("dzProbingView").classList.add("hidden");
  $("dzLoadedView").classList.remove("hidden");
  $("mediaExtTag").textContent = info.ext_badge;
  $("mediaFilename").textContent = info.filename;
  $("mediaFilename").title = info.path;

  if (info.kind === "audio") {
    $("mediaMetaInfo").textContent = `${info.duration_mmss} · ${info.size_text}`;
    $("mediaTrackTag").textContent = t("app.drop_audio_only_tag");
    $("mediaTrackTag").classList.remove("hidden");
  } else {
    const dw = info.display_width || info.width;
    const dh = info.display_height || info.height;
    $("mediaMetaInfo").textContent = `${info.duration_mmss} · ${dw}×${dh}`;
    if (!info.has_audio) {
      $("mediaTrackTag").textContent = t("app.drop_no_audio_tag");
      $("mediaTrackTag").classList.remove("hidden");
    } else {
      $("mediaTrackTag").classList.add("hidden");
    }
  }

  setMascotState(
    !resetComboChain ? "stacked" : (info.kind === "audio" ? "loaded_audio" : "loaded_video")
  );

  if (info.multi_dropped) {
    showToast(t("warnings.single_file_only"));
  } else if (info.is_large_media) {
    showToast(t("warnings.large_file_notice"));
  }

  if (info.path !== prevPath) {
    stopVocalStatusPoll();
    state.vocalSepStatus = "idle";
    state.vocalSepProgress = 0;
    state.vocalSepError = "";
  }

  if (info.has_video) {
    // Pre-cache reference frame bitmap into RAM even if loaded in Normal Mode so Pro CRT is 0ms instant!
    setTimeout(() => {
      if (state.currentFile && state.currentFile.path === info.path && !state.origFrameBitmap) {
        refreshVideoReferenceAndPreview();
      }
    }, 100);
  }

  syncLayoutMode(false);
  if (state.uiMode === "pro" && (state.vocalMode === "vocals" || state.vocalMode === "bg")) {
    triggerBackgroundVocalSeparation();
  }
}

function clearAllActiveEffects(cleanBackend = true) {
  stopAllPreviews(cleanBackend);
  stopVocalStatusPoll();
  state.vocalMode = "full";
  state.bgMix = 1.0;
  state.fuseSec = 0;
  state.vocalSepStatus = "idle";
  state.vocalSepProgress = 0;
  state.vocalSepError = "";
  if (cleanBackend && window.pywebview && window.pywebview.api && typeof window.pywebview.api.cancel_vocal_separation === "function") {
    window.pywebview.api.cancel_vocal_separation();
  }
  syncVocalTargetUi();
  syncFuseUi();
  state.audioSource = "none";
  state.selectedPresetId = null;
  state.selectedCustomAudioId = null;
  state.reverseAudio = false;
  syncReverseButtonsUi();
  Object.assign(state.audioLab, state.defaults.audio_lab);
  resetVideoParamsToZero();

  syncAllSliders();
  clearAllSliderHighlights();
  renderAudioPresetsAndVault();
  renderVideoPresetsAndVault();
  refreshBuffsAndMeter();
  drawOscilloscope();
  if (state.uiMode === "pro" && state.currentFile && state.currentFile.has_video) {
    scheduleVideoFramePreview(true);
  }
}

async function executeDoneNewFileReset() {
  bumpClientPreviewGen();
  clearTimeout(videoDebounceTimer);
  stopAudioPreviewLocal();
  stopShredDynamicLocal();
  closeNormalPreviewLocal();

  if (window.pywebview && window.pywebview.api) {
    await window.pywebview.api.reset_for_new_file();
  }

  state.currentFile = null;
  state.originalSourcePath = null;
  state.previousIntermediatePath = null;
  state.comboCount = 1;
  state.lastOutputPath = null;
  state.origFrameUrl = "";
  state.ruinFrameUrl = "";
  state.scopePeaks = [];
  clearCrtRamBitmaps();
  if ($("videoPreviewImg")) $("videoPreviewImg").removeAttribute("src");

  clearAllActiveEffects(false);
  drawOscilloscope(0);
  syncCrtMonitorStandbyState();

  $("dzLoadedView").classList.add("hidden");
  $("dzProbingView").classList.add("hidden");
  $("dzEmptyView").classList.remove("hidden");
  $("pureAudioVeil").classList.add("hidden");
  if ($("proPureAudioVeil")) $("proPureAudioVeil").classList.add("hidden");
  $("doneOverlay").classList.add("hidden");

  setMascotState("idle");
  await syncLayoutMode(false);
}

async function executeStackMoreBuffs() {
  if (!state.lastOutputPath) {
    await executeDoneNewFileReset();
    return;
  }
  const prevOut = state.lastOutputPath;

  bumpClientPreviewGen();
  clearTimeout(videoDebounceTimer);
  stopAudioPreviewLocal();
  stopShredDynamicLocal();
  closeNormalPreviewLocal();

  const info = await window.pywebview.api.stack_buff_load(prevOut);
  if (!info || info.missing || !info.ok) {
    showToast(t("warnings.output_missing"));
    await executeDoneNewFileReset();
    return;
  }

  clearAllActiveEffects(false);
  state.previousIntermediatePath = prevOut;
  state.comboCount += 1;
  $("doneOverlay").classList.add("hidden");
  applyLoadedMedia(info, false);
}

function buildJobPayload() {
  const customAudioRec = (state.audioSource === "custom" && state.selectedCustomAudioId)
    ? (state.recipes.audio || []).find((r) => r.id === state.selectedCustomAudioId)
    : null;

  const wantVideoReverse =
    Boolean(state.reverseAudio) &&
    Boolean(state.reverseVideoSync) &&
    Boolean(state.currentFile && state.currentFile.kind === "video");

  const effectiveVocalMode = (state.uiMode === "pro" && (state.vocalMode === "vocals" || state.vocalMode === "bg"))
    ? state.vocalMode
    : "full";
  const effectiveFuseSec = (state.uiMode === "pro") ? Number(state.fuseSec || 0) : 0;

  return {
    input_path: state.currentFile ? state.currentFile.path : null,
    original_source_path: state.originalSourcePath,
    previous_intermediate_path: state.previousIntermediatePath,
    combo_count: state.comboCount,
    audio_source: state.audioSource,
    preset_id: state.audioSource === "preset" ? state.selectedPresetId : null,
    custom_audio_params: customAudioRec ? customAudioRec.params : null,
    custom_audio_name: customAudioRec ? customAudioRec.name : null,
    audio_lab: { ...state.audioLab },
    vocal_mode: effectiveVocalMode,
    bg_mix: effectiveVocalMode === "full" ? 1.0 : Number(state.bgMix),
    fuse_sec: effectiveFuseSec,
    reverse_audio: state.reverseAudio,
    reverse_video: wantVideoReverse,
    active_video_preset: state.activeVideoPresetKind === "builtin" ? state.activeVideoPreset : null,
    video_params: { ...state.videoParams },
    shredder: { ...state.videoParams }
  };
}

let nonsenseTimer = null;

async function abortActiveDetonation() {
  playClickSfx();
  bumpClientPreviewGen();
  if (window.pywebview && window.pywebview.api) {
    await window.pywebview.api.abort_detonation();
  }
}

async function triggerDetonation() {
  if (state.isRendering) {
    await abortActiveDetonation();
    return;
  }
  if (state.isProbing) return;
  await stopAllPreviews(true);

  if (!state.currentFile) {
    playClickSfx();
    setMascotState("i18n_key", 0, "app.drop_main");
    showToast(t("app.drop_main"));
    return;
  }

  const { hasAudioBuff, hasVideoBuff } = collectActiveBuffs();
  if (!hasAudioBuff && !hasVideoBuff) {
    playClickSfx();
    setMascotState("i18n_key", 0, "warnings.no_effect_selected");
    showToast(t("warnings.no_effect_selected"));
    return;
  }

  const payload = buildJobPayload();
  if (!state.currentFile.has_audio && !hasVideoBuff) {
    playClickSfx();
    setMascotState("i18n_key", 0, "warnings.silent_audio_only");
    showToast(t("warnings.silent_audio_only"));
    return;
  }

  // Snapshot recipe & alchemy BEFORE launching render for specimen card rendering
  if (window.CrustyAlchemy) {
    state.lastExportEncoded = window.CrustyAlchemy.encodeCrusty3(state);
    state.lastExportParamSummary = window.CrustyAlchemy.summarizeActiveParams(state, 4);
  }

  playClickSfx(true);
  window.pywebview.api.trigger_window_recoil();
  $("topStatusLed").classList.add("strobe");
  setMascotState("panic");

  state.isRendering = true;
  state.activeRenderStage = null;
  $("btnDetonate").classList.remove("omega-seal-mode");
  $("lblLaunchBtn").textContent = t("app.cancel_btn");
  $("btnAbortRender").textContent = t("app.cancel_btn");
  $("renderProgressFill").style.width = "1%";
  $("renderProgressPct").textContent = "1%";
  const lines = t("quotes.render_nonsense", []);
  $("renderNonsenseText").textContent = pickRandom(lines);
  $("renderOverlay").classList.remove("hidden");

  clearInterval(nonsenseTimer);
  nonsenseTimer = setInterval(() => {
    if (!state.activeRenderStage) {
      $("renderNonsenseText").textContent = pickRandom(t("quotes.render_nonsense", []));
    }
  }, 1350);

  try {
    const res = await window.pywebview.api.start_detonation(payload);
    if (res && res.aborted) {
      showToast(t("warnings.export_cancelled"));
    } else if (res && res.ok) {
      state.lastOutputPath = res.output_path;
      if (res.stats) {
        state.stats = res.stats;
        updateStatsDisplay();
      }
      if (res.readonly_fallback) {
        showToast(t("warnings.readonly_fallback_fmt").replace("{name}", res.output_name));
      }
      setMascotState("exported");
      showDoneView(res);
    } else if (res && res.reason === "disk_full") {
      showToast(t("warnings.disk_full"));
      setMascotState("i18n_key", 0, "warnings.disk_full");
    } else if (res && res.reason === "silent_audio_only") {
      showToast(t("warnings.silent_audio_only"));
      setMascotState("i18n_key", 0, "warnings.silent_audio_only");
    } else if (res && res.reason === "no_effect_selected") {
      showToast(t("warnings.no_effect_selected"));
      setMascotState("i18n_key", 0, "warnings.no_effect_selected");
    } else {
      showErrorView(res);
    }
  } catch (err) {
    showErrorView({ error: String(err), tech_log: String(err) });
  } finally {
    clearInterval(nonsenseTimer);
    state.isRendering = false;
    state.activeRenderStage = null;
    $("topStatusLed").classList.remove("strobe");
    $("renderOverlay").classList.add("hidden");
    refreshBuffsAndMeter();
  }
}

window.__onRenderStage = function (stageInfo) {
  state.activeRenderStage = stageInfo || null;
  const txt = formatRenderStageText(stageInfo);
  if (txt) $("renderNonsenseText").textContent = txt;
};

window.__onRenderProgress = function (pct, stageInfo) {
  $("renderProgressFill").style.width = `${pct}%`;
  $("renderProgressPct").textContent = `${pct}%`;
  if (stageInfo && stageInfo.stage) {
    state.activeRenderStage = stageInfo;
    const txt = formatRenderStageText(stageInfo);
    if (txt) $("renderNonsenseText").textContent = txt;
  }
};

function renderCurrentDoneSpecimenCard() {
  if (!window.CrustyAlchemy) return;
  const cv = $("doneSpecimenCanvas");
  if (!cv) return;
  const enc = state.lastExportEncoded || window.CrustyAlchemy.encodeCrusty3(state);
  const alch = enc.alchemy;
  const reactionTitles = (alch.reactions || []).map((id) => t(`alchemy.reactions.${id}`, id));
  const localizedLevelTitle = alch.isCharred
    ? t("alchemy.charred_name", "CHARRED")
    : t(`alchemy.lv${alch.level}_name`, alch.levelCode);
  const patchType = enc.type === "X"
    ? "A+V DUAL SPECIMEN"
    : (enc.type === "V" ? "VIDEO SPECIMEN" : "AUDIO SPECIMEN");
  const vidImg = $("videoPreviewImg");
  const hasThumb = Boolean(
    state.currentFile &&
    state.currentFile.has_video &&
    vidImg &&
    vidImg.complete &&
    vidImg.naturalWidth > 0
  );

  window.CrustyAlchemy.renderSpecimenCardCanvas(cv, {
    shortCode: enc.shortCode,
    alchemy: alch,
    paramSummary: state.lastExportParamSummary || window.CrustyAlchemy.summarizeActiveParams(state, 4),
    reactionTitles,
    localizedLevelTitle,
    patchType,
    thumbnailImg: hasThumb ? vidImg : null
  });
}

function syncCopyModeButtonLabel() {
  const btn = $("btnCycleCopyMode");
  if (!btn) return;
  if (state.copyShareMode === "blind") btn.textContent = t("done.copy_mode_blind", "Blind");
  else if (state.copyShareMode === "raw") btn.textContent = t("done.copy_mode_raw", "Raw");
  else btn.textContent = t("done.copy_mode_meme", "Meme");
}

function showDoneView(res) {
  $("doneFilenameText").textContent = res.output_name;
  $("outputFileCapsule").title = res.output_path;
  $("doneMetaText").textContent = t("done.meta_fmt")
    .replace("{size}", res.output_size)
    .replace("{sec}", String(res.elapsed_sec))
    .replace("{combo}", String(res.combo_count || state.comboCount));

  // Ensure video reference frame bitmap is in RAM if available for LV.5-6 card thumbnail
  const renderCard = () => renderCurrentDoneSpecimenCard();
  if (
    state.currentFile &&
    state.currentFile.has_video &&
    window.pywebview &&
    window.pywebview.api &&
    !state.origFrameBitmap &&
    !state.ruinFrameBitmap
  ) {
    window.pywebview.api.get_video_reference_frame().then(async (ref) => {
      if (ref && ref.ok && ref.orig_url) {
        const bmp = await decodeUrlToRamBitmap(ref.orig_url, true);
        if (bmp) {
          state.origFrameBitmap = bmp;
          if (!state.ruinFrameBitmap) state.ruinFrameBitmap = bmp;
          paintCrtStaticCanvas();
        }
      }
      renderCard();
    }).catch(renderCard);
  } else {
    renderCard();
  }

  syncCopyModeButtonLabel();
  $("doneOverlay").classList.remove("hidden");
}

function showErrorView(res) {
  state.lastTechLog = (res && (res.tech_log || res.error)) || "Unknown error";
  $("techLogBox").textContent = state.lastTechLog;
  $("techLogBox").classList.add("hidden");
  $("errorOverlay").classList.remove("hidden");
}

// ============================================================================
// Custom Operator Avatar Cropper
// ============================================================================

const cropState = {
  img: null,
  zoom: 1.0,
  panX: 0,
  panY: 0,
  dragging: false,
  lastX: 0,
  lastY: 0,
  scanline: "light"
};

function renderCropCanvas() {
  const cv = $("avatarCropCanvas");
  const ctx = cv.getContext("2d");
  const S = cv.width;
  ctx.clearRect(0, 0, S, S);

  if (cropState.img) {
    const iw = cropState.img.width;
    const ih = cropState.img.height;
    const baseScale = Math.max(S / iw, S / ih) * cropState.zoom;
    const dw = iw * baseScale;
    const dh = ih * baseScale;
    const dx = (S - dw) / 2 + cropState.panX;
    const dy = (S - dh) / 2 + cropState.panY;
    ctx.save();
    ctx.drawImage(cropState.img, dx, dy, dw, dh);
    ctx.restore();
  } else {
    ctx.fillStyle = "#8C93A4";
    ctx.font = "bold 14px Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(t("app.add_avatar"), S / 2, S / 2 + 5);
  }

  if (cropState.scanline !== "off") {
    ctx.fillStyle = cropState.scanline === "heavy" ? "rgba(0,0,0,0.28)" : "rgba(0,0,0,0.12)";
    for (let y = 0; y < S; y += 3) {
      ctx.fillRect(0, y + 2, S, 1);
    }
  }
}

function exportCroppedAvatarDataUrl() {
  const out = document.createElement("canvas");
  const S = 256;
  out.width = S;
  out.height = S;
  const ctx = out.getContext("2d");
  ctx.clearRect(0, 0, S, S);

  if (cropState.img) {
    const ratio = S / $("avatarCropCanvas").width;
    const iw = cropState.img.width;
    const ih = cropState.img.height;
    const baseScale = Math.max(S / iw, S / ih) * cropState.zoom;
    const dw = iw * baseScale;
    const dh = ih * baseScale;
    const dx = (S - dw) / 2 + cropState.panX * ratio;
    const dy = (S - dh) / 2 + cropState.panY * ratio;
    ctx.drawImage(cropState.img, dx, dy, dw, dh);
  }
  return out.toDataURL("image/png");
}

// ============================================================================
// Localization Hot-Refresh (7 Languages)
// ============================================================================

function updateStatsDisplay() {
  const txt = t("settings.stats_fmt")
    .replace("{destroyed}", String(state.stats.destroyed || 0))
    .replace("{combo}", String(state.stats.max_combo || 0));
  $("telemetryMini").textContent = txt;
  $("cfgStatsReadout").textContent = txt;
}

function applyAllTranslations() {
  applyAppearance();

  $("btnGlobalNormal").textContent = t("app.ui_mode_normal");
  $("btnGlobalPro").textContent = t("app.ui_mode_pro");
  if ($("btnTopThemeObsidian")) {
    $("btnTopThemeObsidian").title = t("app.skin_obsidian_tip", "Skin: Stealth Obsidian");
  }
  if ($("btnTopThemeSilver")) {
    $("btnTopThemeSilver").title = t("app.skin_silver_tip", "Skin: Retro Silver");
  }

  $("lblCockpitSignal").textContent = t("app.cockpit_signal_label", "SIGNAL STATUS");
  $("lblCockpitMeter").textContent = t("app.cockpit_meter_label", "CLARITY / CHARRED");
  $("lblCockpitClarity").textContent = t("app.cockpit_clarity", "CLARITY");
  $("lblCockpitCharred").textContent = t("app.cockpit_charred", "CHARRED");

  $("addIdLabel").textContent = t("app.add_avatar");
  $("dzPromptText").textContent = t("app.drop_main");
  $("btnLoadDemo").textContent = t("app.drop_demo");
  $("lblTabAudio").textContent = t("app.tab_audio");
  $("lblTabVideo").textContent = t("app.tab_video");
  $("lblReverse").textContent = t("app.reverse");
  if ($("lblReversePro")) $("lblReversePro").textContent = t("app.reverse");
  if ($("lblVocalTarget")) $("lblVocalTarget").textContent = t("app.vocal_target_label", "TARGET:");
  if ($("btnVocalFull")) $("btnVocalFull").textContent = t("app.vocal_target_full", "FULL MIX");
  if ($("btnVocalVocals")) $("btnVocalVocals").textContent = t("app.vocal_target_vocals", "VOCALS");
  if ($("btnVocalBg")) $("btnVocalBg").textContent = t("app.vocal_target_bg", "BG");
  if ($("lblFuseDock")) $("lblFuseDock").textContent = t("app.fuse_label", "FUSE");
  if ($("btnFuseOff")) $("btnFuseOff").textContent = t("app.fuse_off", "OFF");
  syncVocalTargetUi();
  syncFuseUi();

  $("catBtnBoom").textContent = t("app.cat_boom");
  $("catBtnVoice").textContent = t("app.cat_voice");
  $("catBtnRuin").textContent = t("app.cat_ruin");
  $("catBtnCursed").textContent = t("app.cat_cursed");
  $("catBtnMylab").textContent = t("app.cat_mylab");

  $("vcatBtnPresets").textContent = t("app.cat_video_presets");
  $("vcatBtnMyruin").textContent = t("app.my_ruin_title");

  $("btnPasteAudioCode").textContent = t("app.paste_code");
  $("btnPasteVideoCode").textContent = t("app.paste_code");
  $("btnQuickVideoRandom").textContent = `🎲 ${t("app.random_btn")}`;

  $("lblCrtMonitor").textContent = t("app.crt_monitor_label", "VIDEO MONITOR // CRT 16:9");
  $("lblOscMonitor").textContent = t("app.osc_monitor_label", "OSCILLOSCOPE // SIGNAL");
  $("lblPeakLimit").textContent = t("app.peak_limit");
  syncPreviewButtonsUi();

  $("btnAudioRandom").textContent = t("app.random_btn");
  $("btnAudioReset").textContent = t("app.reset_btn");
  $("btnAudioSave").textContent = t("app.save_btn");

  $("btnHoldOriginal").textContent = t("app.hold_original");
  $("btnVideoRandom").textContent = t("app.random_btn");
  $("btnVideoReset").textContent = t("app.reset_btn");
  $("btnVideoSave").textContent = t("app.save_btn");
  $("lblVideoBypass").textContent = t("app.video_disabled_overlay");
  if ($("lblProVideoBypass")) $("lblProVideoBypass").textContent = t("app.video_disabled_overlay");

  $("btnBlindBox").title = t("app.blind_box_tip");
  $("btnClearBuffs").title = t("app.clear_all_tip");
  $("btnToggleSfx").title = t("app.sfx_toggle_tip");

  $("lblPreviewModalTitle").textContent = t("app.preview_modal_title");
  $("lblPreviewDismissHint").textContent = t("app.preview_dismiss_hint");
  $("lblRenderingTitle").textContent = t("app.rendering_title");
  $("btnAbortRender").textContent = t("app.cancel_btn");

  $("lblDoneBadge").textContent = t("done.badge");
  $("lblDoneTitle").textContent = t("done.title");
  $("lblDragHint").textContent = t("done.drag_hint");
  $("btnOpenOutFolder").title = t("done.open_folder");
  $("btnDoneCopyCode").textContent = t("done.copy_patch", t("app.copy_code"));
  $("btnCycleCopyMode").title = t("done.switch_copy_mode_tip", "Switch Copy Format");
  $("btnSaveSpecimenCard").textContent = t("done.save_card", "Save Card");
  $("btnStackBuff").textContent = t("done.stack_buff");
  $("btnDoneBack").textContent = t("done.back");
  syncCopyModeButtonLabel();

  if (state.pendingSniffPatch && !$("patchSniffBanner").classList.contains("hidden")) {
    $("sniffCodeText").textContent = t("app.patch_detected_fmt", "PATCH DETECTED: {code}")
      .replace("{code}", state.pendingSniffPatch.shortCode);
    $("btnSniffLoad").textContent = t("app.patch_load_btn", "LOAD");
  }

  $("lblErrTitle").textContent = t("error.title");
  $("lblErrDeadpan").textContent = t("error.deadpan");
  $("btnToggleTechLog").textContent = t("error.show_tech");
  $("btnCopyTechLog").textContent = t("error.copy_log");
  $("btnCloseError").textContent = t("error.close");

  $("lblSaveRecipePrompt").textContent = t("app.save_recipe_prompt");
  $("recipeNameInput").placeholder = t("app.save_recipe_placeholder");
  $("btnCancelSaveRecipe").textContent = t("app.cancel_btn");
  $("btnConfirmSaveRecipe").textContent = t("app.save_btn");

  $("lblAvatarModalTitle").textContent = t("avatar_modal.title");
  $("btnPickAvatarFile").textContent = t("avatar_modal.upload_btn");
  $("lblCropZoom").textContent = t("avatar_modal.zoom");
  $("lblCropScan").textContent = t("avatar_modal.scanline");
  $("btnScanOff").textContent = t("avatar_modal.scan_off");
  $("btnScanLight").textContent = t("avatar_modal.scan_light");
  $("btnScanHeavy").textContent = t("avatar_modal.scan_heavy");
  $("btnResetAvatarDefault").textContent = t("avatar_modal.reset_default");
  $("btnSaveAvatarCrop").textContent = t("avatar_modal.save");

  $("lblSettingsTitle").textContent = t("settings.title");
  $("lblSecOutput").textContent = t("settings.sec_output");
  $("lblOutDirMode").textContent = t("settings.out_dir_mode");
  $("optOutSame").textContent = t("settings.out_same");
  $("optOutCustom").textContent = t("settings.out_custom");
  $("btnPickOutFolder").textContent = t("settings.pick_folder");
  $("lblCleanCombo").textContent = t("settings.clean_combo");
  $("lblAutoOpenDir").textContent = t("settings.auto_open_dir");

  $("lblSecAppear").textContent = t("settings.sec_appear");
  $("lblCfgLang").textContent = t("settings.language");
  $("lblCfgTheme").textContent = t("settings.theme");
  $("optThemeObsidian").textContent = t("settings.theme_obsidian");
  $("optThemeSilver").textContent = t("settings.theme_silver");
  $("lblCfgNickname").textContent = t("settings.nickname");
  $("lblCfgAvatar").textContent = t("settings.avatar_manage");
  $("btnSettingsEditAvatar").textContent = t("settings.edit_avatar_btn");
  $("lblCfgScanline").textContent = t("settings.scanline_strength");
  $("optScanOff").textContent = t("avatar_modal.scan_off");
  $("optScanLight").textContent = t("avatar_modal.scan_light");
  $("optScanHeavy").textContent = t("avatar_modal.scan_heavy");
  $("lblCfgSfx").textContent = t("settings.ui_sfx");
  $("lblRevSyncVideo").textContent = t("app.reverse_sync_video");

  $("lblSecRecipes").textContent = t("settings.sec_recipes");
  $("btnExportRecipes").textContent = t("settings.export_json");
  $("btnImportRecipes").textContent = t("settings.import_json");
  $("btnClearRecipes").textContent = t("settings.clear_recipes");
  $("btnFactoryReset").textContent = t("settings.reset_all");

  $("lblSecAbout").textContent = t("settings.sec_about");
  $("lblFfmpegStatus").textContent = t("settings.ffmpeg_status");
  $("lblAlwaysOnTop").textContent = t("settings.always_on_top");
  $("btnOpenGithub").textContent = `CRUSTY LAB v2.4 · ${t("settings.github_link")}`;
  $("lblDisclaimer").textContent = t("settings.disclaimer");
  $("btnCloseSettingsBottom").textContent = t("app.close_settings_btn");

  if (state.ffmpeg.ready) {
    $("topStatusLed").classList.remove("missing");
    $("cfgFfmpegBadge").classList.remove("bad");
    $("cfgFfmpegBadge").textContent =
      "● " + (state.ffmpeg.source === "path" ? t("settings.ffmpeg_path") : t("settings.ffmpeg_bundled"));
  } else {
    $("topStatusLed").classList.add("missing");
    $("cfgFfmpegBadge").classList.add("bad");
    $("cfgFfmpegBadge").textContent = "● " + t("settings.ffmpeg_missing");
  }

  renderMascotQuote();
  if (state.isRendering && state.activeRenderStage) {
    const stTxt = formatRenderStageText(state.activeRenderStage);
    if (stTxt) $("renderNonsenseText").textContent = stTxt;
  }
  syncAllSliders();
  renderAudioPresetsAndVault();
  renderVideoPresetsAndVault();
  updateStatsDisplay();
  syncLayoutMode(false);
  if (!$("doneOverlay").classList.contains("hidden")) {
    renderCurrentDoneSpecimenCard();
  }
}

// ============================================================================
// Random Rollers, DOM Event Wiring, & Global Shortcuts
// ============================================================================

function rollRandomAudioLab() {
  state.audioLab.gain = Math.round(8 + Math.random() * 28);
  state.audioLab.bass = Math.round(6 + Math.random() * 22);
  state.audioLab.pitch = Number((0.72 + Math.random() * 0.85).toFixed(2));
  state.audioLab.speed = Number((0.80 + Math.random() * 0.55).toFixed(2));
  state.audioLab.treble = Math.random() > 0.5 ? Math.round(-12 + Math.random() * 28) : 0;
  state.audioLab.lowpass = Math.random() > 0.55 ? Math.round((700 + Math.random() * 5500) / 50) * 50 : 20000;
  state.audioLab.crush = Math.random() > 0.35 ? Math.round(15 + Math.random() * 60) : 0;
  state.audioLab.echo = Math.random() > 0.5 ? Math.round(60 + Math.random() * 380) : 0;
  state.audioLab.tremolo = Math.random() > 0.6 ? Math.round(4 + Math.random() * 14) : 0;
  state.audioLab.pan = Math.random() > 0.6 ? Number((0.5 + Math.random() * 5).toFixed(1)) : 0;
  state.audioLab.phase_flip = Math.random() > 0.82;
}

function rollRandomProVideoParams() {
  resetVideoParamsToZero();
  const generators = [
    () => { state.videoParams.saturation = (Math.random() > 0.25 ? 1 : -1) * Math.round(32 + Math.random() * 50); },
    () => { state.videoParams.contrast_burn = Math.round(28 + Math.random() * 52); },
    () => { state.videoParams.pixelate = Math.round(26 + Math.random() * 52); },
    () => { state.videoParams.fps_drop = Math.round(35 + Math.random() * 44); },
    () => { state.videoParams.bitrate_starve = Math.round(40 + Math.random() * 42); },
    () => { state.videoParams.blur = Math.round(18 + Math.random() * 40); },
    () => { state.videoParams.wide_stretch = Math.round(30 + Math.random() * 50); },
    () => { state.videoParams.alien_hue = Math.round(20 + Math.random() * 60); },
    () => { state.videoParams.rgb_glitch = Math.round(25 + Math.random() * 55); },
    () => { state.videoParams.cursed_invert = true; }
  ];
  const shuffled = generators.sort(() => Math.random() - 0.5);
  const count = 3 + Math.floor(Math.random() * 3);
  for (let i = 0; i < count; i++) {
    shuffled[i]();
  }
}

function rollDifferentNormalVideoPreset() {
  const pool = state.videoPresets.filter((p) => p.id !== state.activeVideoPreset);
  const picked = pickRandom(pool.length ? pool : state.videoPresets);
  if (picked) {
    state.activeVideoCat = "presets";
    applyBuiltinVideoPreset(picked.id);
  }
}

function bindAllEvents() {
  $("topbarDragArea").addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    if (e.target.closest("button, select, input, .lang-pill-wrap")) return;
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.start_window_drag();
    }
  });
  $("btnMinimize").addEventListener("click", () => window.pywebview.api.minimize_window());
  $("btnClose").addEventListener("click", async () => {
    await stopAllPreviews(true);
    window.pywebview.api.close_window();
  });

  // Topbar Dual-Skin Capsule Switcher
  document.querySelectorAll("#topThemeCapsule .theme-dot-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const nextTheme = normalizeThemeId(btn.dataset.themePick);
      if (state.settings.theme === nextTheme) return;
      playClickSfx();
      state.settings.theme = nextTheme;
      applyAppearance();
      if (window.pywebview && window.pywebview.api) {
        await window.pywebview.api.update_settings({ theme: nextTheme });
      }
    });
  });

  // Clipboard Sniffer Banner Actions & Focus Listener
  window.addEventListener("focus", () => checkClipboardForPatchSniffer(false));
  $("btnSniffLoad").addEventListener("click", async () => {
    playClickSfx();
    const pending = state.pendingSniffPatch;
    state.pendingSniffPatch = null;
    $("patchSniffBanner").classList.add("hidden");
    if (!pending) return;
    if (pending.kind === "crusty3") {
      await applyDecodedCrusty3ToWorkbench(pending.decoded, false);
      showToast(t("warnings.code_imported"));
    } else {
      await importAnyShareText(pending.raw, true);
    }
  });
  $("btnSniffDismiss").addEventListener("click", () => {
    playClickSfx();
    if (state.pendingSniffPatch) {
      state.lastDismissedCode = state.pendingSniffPatch.shortCode;
      state.pendingSniffPatch = null;
    }
    $("patchSniffBanner").classList.add("hidden");
  });

  const setGlobalUiMode = async (mode) => {
    if (state.uiMode === mode) return;
    playClickSfx();
    state.uiMode = mode;
    await stopAllPreviews(true);
    await syncLayoutMode(true);
  };
  $("btnGlobalNormal").addEventListener("click", () => setGlobalUiMode("normal"));
  $("btnGlobalPro").addEventListener("click", () => setGlobalUiMode("pro"));

  $("tabDomainAudio").addEventListener("click", async () => {
    if (state.activeDomain === "audio") return;
    playClickSfx();
    state.activeDomain = "audio";
    await syncLayoutMode(false);
  });
  $("tabDomainVideo").addEventListener("click", async () => {
    if (state.activeDomain === "video") return;
    playClickSfx();
    state.activeDomain = "video";
    await syncLayoutMode(false);
  });

  $("buffCapsules").addEventListener("wheel", (e) => {
    if (e.deltaY !== 0) {
      e.preventDefault();
      $("buffCapsules").scrollLeft += e.deltaY;
    }
  }, { passive: false });

  $("speechBox").addEventListener("click", () => {
    playClickSfx();
    const curKey = (state.currentMascotState && MASCOT_QUOTE_PATHS[state.currentMascotState.key])
      ? state.currentMascotState.key
      : "idle";
    const pool = t(MASCOT_QUOTE_PATHS[curKey] || "quotes.idle", []);
    const nextIdx = Array.isArray(pool) && pool.length > 1
      ? ((Number(state.currentMascotState.idx || 0) + 1) % pool.length)
      : 0;
    setMascotState(curKey, nextIdx);
  });

  const handleLangSwitch = async (code) => {
    playClickSfx();
    const res = await window.pywebview.api.set_language(code);
    if (res && res.ok) {
      state.settings = res.settings;
      state.locale = res.locale;
      $("topLangSelect").value = code;
      $("cfgLangSelect").value = code;
      applyAllTranslations();
    }
  };
  $("topLangSelect").addEventListener("change", (e) => handleLangSwitch(e.target.value));
  $("cfgLangSelect").addEventListener("change", (e) => handleLangSwitch(e.target.value));

  $("btnLoadDemo").addEventListener("click", async (e) => {
    e.stopPropagation();
    playClickSfx();
    const info = await window.pywebview.api.load_builtin_demo();
    window.__onMediaProbeReady(info);
  });

  $("dropzone").addEventListener("click", () => {
    playClickSfx();
    window.pywebview.api.pick_media_file();
  });

  let dragDepth = 0;
  window.addEventListener("dragenter", (e) => {
    e.preventDefault();
    dragDepth++;
    $("dropzone").classList.add("drag-hover");
    $("dzPromptText").textContent = t("app.drop_hover");
  });
  window.addEventListener("dragover", (e) => e.preventDefault());
  window.addEventListener("dragleave", (e) => {
    e.preventDefault();
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) {
      $("dropzone").classList.remove("drag-hover");
      $("dzPromptText").textContent = t("app.drop_main");
    }
  });
  window.addEventListener("drop", () => {
    dragDepth = 0;
    $("dropzone").classList.remove("drag-hover");
    $("dzPromptText").textContent = t("app.drop_main");
  });

  const toggleRevHandler = () => {
    playClickSfx();
    state.reverseAudio = !state.reverseAudio;
    syncReverseButtonsUi();
    refreshBuffsAndMeter();
  };
  $("toggleReverse").addEventListener("click", toggleRevHandler);
  if ($("toggleReversePro")) $("toggleReversePro").addEventListener("click", toggleRevHandler);

  // v2.3 Pro-Lab Vocal Isolation Target Strip Events
  document.querySelectorAll("#vocalModeSeg .vocal-seg-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const picked = btn.dataset.vmode || "full";
      if (state.vocalMode === picked) return;
      playClickSfx();
      await setVocalTargetMode(picked, true);
    });
  });

  if ($("bgMixSlider")) {
    $("bgMixSlider").addEventListener("input", (e) => {
      const pct = Math.max(0, Math.min(100, Number(e.target.value) || 0));
      state.bgMix = Math.round(pct) / 100;
      if ($("bgMixPctText")) $("bgMixPctText").textContent = `${Math.round(pct)}%`;
      playSliderTickSfx();
      if (state.isAudioPreviewPlaying || state.isAudioPreviewLoading) {
        stopAudioPreviewLocal();
        if (window.pywebview && window.pywebview.api) window.pywebview.api.cancel_all_previews();
      }
      refreshBuffsAndMeter();
    });
    const resetBgMix = () => {
      playClickSfx();
      state.bgMix = 1.0;
      syncVocalTargetUi();
      refreshBuffsAndMeter();
    };
    $("bgMixSlider").addEventListener("dblclick", resetBgMix);
    if ($("lblBgMix")) $("lblBgMix").addEventListener("dblclick", resetBgMix);
  }

  if ($("btnVocalStemStatus")) {
    $("btnVocalStemStatus").addEventListener("click", async () => {
      if (state.vocalSepStatus !== "error") return;
      playClickSfx();
      await triggerBackgroundVocalSeparation();
    });
  }

  // v2.4 Pro-Lab FUSE Delayed Detonation Events
  document.querySelectorAll("#fusePillGroup .fuse-pill-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      playClickSfx();
      const targetSec = Number(btn.dataset.fuse || 0);
      setFuseSec(targetSec, true, true);
    });
  });

  if ($("fuseSecInput")) {
    const inp = $("fuseSecInput");
    inp.addEventListener("focus", () => inp.select());
    inp.addEventListener("input", () => {
      const raw = inp.value.trim();
      if (raw === "" || raw === ".") return;
      const parsed = parseFloat(raw);
      if (!Number.isNaN(parsed)) {
        setFuseSec(parsed, true, false);
      }
    });
    inp.addEventListener("blur", () => {
      const parsed = parseFloat(inp.value);
      setFuseSec(Number.isNaN(parsed) ? 0 : parsed, true, true);
    });
    inp.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        inp.blur();
      }
    });
    inp.addEventListener("wheel", (e) => {
      e.preventDefault();
      const dir = e.deltaY < 0 ? 1 : -1;
      setFuseSec(Number(state.fuseSec || 0) + dir * 0.5, true, true);
      playSliderTickSfx();
    }, { passive: false });
  }

  document.querySelectorAll("#audioCatTabs .subcat-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      playClickSfx();
      state.activeAudioCat = btn.dataset.cat;
      renderAudioPresetsAndVault();
    });
  });

  document.querySelectorAll("#videoCatTabs .subcat-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      playClickSfx();
      state.activeVideoCat = btn.dataset.vcat;
      renderVideoPresetsAndVault();
    });
  });

  $("btnToggleAudioAdv").addEventListener("click", () => {
    playClickSfx();
    const closed = $("audioAdvDrawer").classList.toggle("hidden");
    $("audioAdvArrow").textContent = closed ? "▸" : "▾";
  });
  $("btnToggleVideoAdv").addEventListener("click", () => {
    playClickSfx();
    const closed = $("videoAdvDrawer").classList.toggle("hidden");
    $("videoAdvArrow").textContent = closed ? "▸" : "▾";
  });

  // Previews
  $("btnNormalPreview3s").addEventListener("click", handleNormalPreview3sClick);
  $("btnCloseNormalPreview").addEventListener("click", () => closeNormalPreviewModal(true));
  $("normalPreviewModal").addEventListener("click", (e) => {
    if (e.target === $("normalPreviewModal")) closeNormalPreviewModal(true);
  });

  $("btnPreview3s").addEventListener("click", () => toggleAudioOnlyPreview3s(false));
  $("previewVolSlider").addEventListener("input", (e) => {
    const pct = Number(e.target.value);
    state.previewVolume = pct / 100;
    $("previewVolText").textContent = `${pct}%`;
    $("previewAudioEl").volume = state.previewVolume;
    $("normalPreviewVideo").volume = state.previewVolume;
    $("shredPreviewVideo").volume = state.previewVolume;
  });

  $("btnShredPreview3s").addEventListener("click", toggleShredDynamicPreview3s);

  // Audio Lab Random / Reset / Save
  $("btnAudioRandom").addEventListener("click", async () => {
    playClickSfx();
    await stopAllPreviews(true);
    rollRandomAudioLab();
    syncAllSliders();
    onAudioLabUserEdit();
    showToast(t("warnings.params_randomized"));
  });
  $("btnAudioReset").addEventListener("click", async () => {
    playClickSfx();
    await stopAllPreviews(true);
    const hadAny =
      isAudioLabDirty() ||
      state.audioSource !== "none" ||
      Boolean(state.selectedPresetId) ||
      Boolean(state.selectedCustomAudioId) ||
      state.vocalMode !== "full" ||
      Math.abs(state.bgMix - 1.0) > 0.005 ||
      Number(state.fuseSec || 0) > 0;
    Object.assign(state.audioLab, state.defaults.audio_lab);
    state.selectedPresetId = null;
    state.selectedCustomAudioId = null;
    state.audioSource = "none";
    state.bgMix = 1.0;
    state.fuseSec = 0;
    syncFuseUi();
    await setVocalTargetMode("full", false);
    syncAllSliders();
    clearAllSliderHighlights($("viewAudioLab"));
    renderAudioPresetsAndVault();
    drawOscilloscope();
    refreshBuffsAndMeter();
    showToast(t(hadAny ? "warnings.params_reset" : "warnings.already_default"));
  });
  $("btnAudioSave").addEventListener("click", () => {
    playClickSfx();
    if (!isAudioLabDirty()) {
      showToast(t("warnings.adjust_param_first"));
      return;
    }
    state.saveModalTargetKind = "audio";
    $("recipeNameInput").value = "";
    $("saveRecipeOverlay").classList.remove("hidden");
    $("recipeNameInput").focus();
  });

  // Video Normal Random & Pro Shredder Random / Reset / Save
  $("btnQuickVideoRandom").addEventListener("click", () => {
    playClickSfx();
    rollDifferentNormalVideoPreset();
    showToast(t("warnings.params_randomized"));
  });

  $("btnVideoRandom").addEventListener("click", async () => {
    playClickSfx();
    if (state.isShredDynamicPlaying || state.isShredPreviewLoading) {
      await stopShredDynamicPreview(true);
    }
    rollRandomProVideoParams();
    syncAllSliders();
    renderVideoPresetsAndVault();
    refreshBuffsAndMeter();
    scheduleVideoFramePreview(true);
    showToast(t("warnings.params_randomized"));
  });

  $("btnVideoReset").addEventListener("click", async () => {
    playClickSfx();
    const hadAny =
      isAnyVideoDirty() ||
      Boolean(state.activeVideoPreset) ||
      Boolean(state.selectedCustomVideoId) ||
      Number(state.fuseSec || 0) > 0;
    await stopShredDynamicPreview(true);
    resetVideoParamsToZero();
    state.fuseSec = 0;
    syncFuseUi();
    syncAllSliders();
    clearAllSliderHighlights($("viewVideoShredder"));
    renderVideoPresetsAndVault();
    refreshBuffsAndMeter();
    scheduleVideoFramePreview(true);
    showToast(t(hadAny ? "warnings.params_reset" : "warnings.already_default"));
  });

  $("btnVideoSave").addEventListener("click", () => {
    playClickSfx();
    if (!isAnyVideoDirty()) {
      showToast(t("warnings.adjust_param_first"));
      return;
    }
    state.saveModalTargetKind = "video";
    $("recipeNameInput").value = "";
    $("saveRecipeOverlay").classList.remove("hidden");
    $("recipeNameInput").focus();
  });

  // ResizeObserver on `#crtPreviewScreen`: guarded `.width`/`.height` update + synchronous immediate redraw
  if (typeof ResizeObserver === "function" && $("crtPreviewScreen")) {
    const crtRo = new ResizeObserver(() => {
      if (state.currentFile && state.currentFile.has_video && (state.origFrameBitmap || state.ruinFrameBitmap)) {
        paintCrtStaticCanvas();
      }
    });
    crtRo.observe($("crtPreviewScreen"));
  }

  // Hold for Original (RAM-backed Canvas redraw + strict `display:none` on <video> whenever not playing CRT video)
  const setHoldOrig = (flag) => {
    state.holdingOriginal = flag;
    $("btnHoldOriginal").classList.toggle("active-playing", flag);
    if (!state.isShredDynamicPlaying) {
      hideCrtDynamicVideoOnly();
      if (state.currentFile && state.currentFile.has_video) {
        const painted = paintCrtStaticCanvas();
        if (!painted && !flag && state.uiMode === "pro") {
          refreshVideoReferenceAndPreview();
        }
      }
      syncCrtMonitorStandbyState();
    }
    applyInstantVideoCssFilter();
  };
  $("btnHoldOriginal").addEventListener("mousedown", () => {
    playClickSfx();
    if (!isAnyVideoDirty() && !state.isShredDynamicPlaying) {
      showToast(t("warnings.already_original"));
    }
    setHoldOrig(true);
  });
  window.addEventListener("mouseup", () => { if (state.holdingOriginal) setHoldOrig(false); });
  window.addEventListener("blur", () => { if (state.holdingOriginal) setHoldOrig(false); });

  // Mode-Aware `🎲 Blind Box`
  $("btnBlindBox").addEventListener("click", async () => {
    playClickSfx(true);
    await stopAllPreviews(true);
    const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
    state.reverseAudio = Math.random() < 0.28;
    syncReverseButtonsUi();

    if (state.uiMode === "normal") {
      const rp = pickRandom(state.presets);
      state.selectedPresetId = rp ? rp.id : "earrape";
      state.selectedCustomAudioId = null;
      state.activeAudioCat = rp ? rp.category : "boom";
      Object.assign(state.audioLab, state.defaults.audio_lab);
      state.audioSource = "preset";

      if (!isPureAudio) {
        rollDifferentNormalVideoPreset();
      } else {
        resetVideoParamsToZero();
      }
      syncAllSliders();
      renderAudioPresetsAndVault();
      renderVideoPresetsAndVault();
      refreshBuffsAndMeter();
    } else {
      state.selectedPresetId = null;
      state.selectedCustomAudioId = null;
      rollRandomAudioLab();
      state.audioSource = "lab";

      if (!isPureAudio) {
        rollRandomProVideoParams();
      } else {
        resetVideoParamsToZero();
      }
      syncAllSliders();
      renderAudioPresetsAndVault();
      renderVideoPresetsAndVault();
      refreshBuffsAndMeter();
      drawOscilloscope();
      if (state.currentFile && state.currentFile.has_video) {
        scheduleVideoFramePreview(true);
      }
    }
    showToast(t("warnings.params_randomized"));
  });

  $("btnClearBuffs").addEventListener("click", () => {
    playClickSfx();
    clearAllActiveEffects(true);
  });

  // Save Recipe & Share Code
  $("recipeNameInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      $("btnConfirmSaveRecipe").click();
    }
  });
  $("btnCancelSaveRecipe").addEventListener("click", () => $("saveRecipeOverlay").classList.add("hidden"));
  $("btnConfirmSaveRecipe").addEventListener("click", async () => {
    playClickSfx();
    const name = $("recipeNameInput").value.trim() || $("recipeNameInput").placeholder;
    const params = state.saveModalTargetKind === "audio"
      ? { ...state.audioLab }
      : { ...state.videoParams };
    const res = await window.pywebview.api.save_custom_recipe(state.saveModalTargetKind, name, params);
    if (res && res.ok) {
      state.recipes = res.recipes;
      if (res.entry && res.entry.id) {
        if (state.saveModalTargetKind === "audio") {
          state.selectedCustomAudioId = res.entry.id;
          state.selectedPresetId = null;
          state.audioSource = "custom";
        } else {
          state.selectedCustomVideoId = res.entry.id;
          state.activeVideoPreset = res.entry.name;
          state.activeVideoPresetKind = "custom";
        }
      }
      $("saveRecipeOverlay").classList.add("hidden");
      renderAudioPresetsAndVault();
      renderVideoPresetsAndVault();
      refreshBuffsAndMeter();
      showToast(t("app.save_btn") + " ✓");
    }
  });

  const handlePasteCodeClick = async () => {
    playClickSfx();
    await importAnyShareText("", true);
  };
  $("btnPasteAudioCode").addEventListener("click", handlePasteCodeClick);
  $("btnPasteVideoCode").addEventListener("click", handlePasteCodeClick);

  // Bottom Dock & Export Cancel
  $("btnToggleSfx").addEventListener("click", async () => {
    state.settings.ui_sfx = !state.settings.ui_sfx;
    $("cfgUiSfx").checked = state.settings.ui_sfx;
    applyAppearance();
    if (state.settings.ui_sfx) playClickSfx();
    await window.pywebview.api.update_settings({ ui_sfx: state.settings.ui_sfx });
  });
  $("btnDetonate").addEventListener("click", triggerDetonation);
  $("btnAbortRender").addEventListener("click", abortActiveDetonation);

  // Step 5: Specimen Completion View 4 Clean Actions (`Copy Code`, `Save Card`, `Stack More Buffs`, `Done / New File`)
  $("btnCycleCopyMode").addEventListener("click", () => {
    playClickSfx();
    const order = ["meme", "blind", "raw"];
    const nextIdx = (order.indexOf(state.copyShareMode) + 1) % order.length;
    state.copyShareMode = order[nextIdx];
    syncCopyModeButtonLabel();
  });

  $("btnDoneCopyCode").addEventListener("click", async () => {
    playClickSfx();
    if (!window.CrustyAlchemy) return;
    const enc = state.lastExportEncoded || window.CrustyAlchemy.encodeCrusty3(state);
    const alch = enc.alchemy;
    const firstReaction = alch.reactions && alch.reactions.length
      ? t(`alchemy.reactions.${alch.reactions[0]}`, alch.reactions[0])
      : "";
    const levelTitle = t(`alchemy.lv${alch.level}_name`, alch.levelCode);
    const shareText = window.CrustyAlchemy.formatShareCopyText(enc, state.copyShareMode, {
      reactionTitle: firstReaction,
      levelTitle,
      blindFmt: t("done.blind_copy_fmt")
    });
    state.currentLoadedCode = enc.shortCode;
    await window.pywebview.api.copy_text_to_clipboard(shareText);
    showToast(t("warnings.code_copied"));
  });

  $("btnSaveSpecimenCard").addEventListener("click", async () => {
    playClickSfx();
    renderCurrentDoneSpecimenCard();
    const cv = $("doneSpecimenCanvas");
    const enc = state.lastExportEncoded || (window.CrustyAlchemy && window.CrustyAlchemy.encodeCrusty3(state));
    const codeTag = enc ? enc.shortCode : "SPECIMEN";
    const dataUrl = cv.toDataURL("image/png");
    const res = await window.pywebview.api.save_specimen_card(dataUrl, `CRUSTY_${codeTag}.png`);
    if (res && res.ok) {
      showToast(t("done.card_saved_toast", "Specimen card saved!"));
    }
  });

  $("btnOpenOutFolder").addEventListener("click", (e) => {
    e.stopPropagation();
    playClickSfx();
    if (state.lastOutputPath) window.pywebview.api.open_output_location(state.lastOutputPath);
  });
  $("btnStackBuff").addEventListener("click", () => {
    playClickSfx();
    executeStackMoreBuffs();
  });
  $("btnDoneBack").addEventListener("click", () => {
    playClickSfx();
    executeDoneNewFileReset();
  });
  $("btnCopyOutputFile").addEventListener("click", async (e) => {
    e.stopPropagation();
    playClickSfx();
    if (!state.lastOutputPath) return;
    const res = await window.pywebview.api.copy_output_file_to_clipboard(state.lastOutputPath);
    if (res && res.ok) showToast(t("done.copied_toast"));
  });

  let capDown = false, capStartX = 0, capStartY = 0;
  $("outputFileCapsule").addEventListener("mousedown", (e) => {
    if (e.button !== 0 || e.target.closest("#btnCopyOutputFile, #btnOpenOutFolder")) return;
    capDown = true; capStartX = e.clientX; capStartY = e.clientY;
  });
  window.addEventListener("mousemove", (e) => {
    if (!capDown || !state.lastOutputPath) return;
    if (Math.hypot(e.clientX - capStartX, e.clientY - capStartY) > 5) {
      capDown = false;
      window.pywebview.api.start_native_file_drag(state.lastOutputPath);
    }
  });
  window.addEventListener("mouseup", () => { capDown = false; });

  // Error Overlay
  $("btnToggleTechLog").addEventListener("click", () => $("techLogBox").classList.toggle("hidden"));
  $("btnCopyTechLog").addEventListener("click", async () => {
    await window.pywebview.api.copy_text_to_clipboard(state.lastTechLog);
    showToast(t("error.copied"));
  });
  $("btnCloseError").addEventListener("click", () => $("errorOverlay").classList.add("hidden"));

  // Avatar Cropper Modal
  const openAvatarCropper = () => {
    playClickSfx();
    cropState.scanline = state.settings.scanline || "light";
    document.querySelectorAll("#cropScanSeg .mini-seg").forEach((b) => {
      b.classList.toggle("active", b.dataset.scan === cropState.scanline);
    });
    renderCropCanvas();
    $("avatarModal").classList.remove("hidden");
  };
  $("avatarBox").addEventListener("click", openAvatarCropper);
  $("btnSettingsEditAvatar").addEventListener("click", openAvatarCropper);
  $("btnCloseAvatarModal").addEventListener("click", () => $("avatarModal").classList.add("hidden"));

  $("btnPickAvatarFile").addEventListener("click", async () => {
    const res = await window.pywebview.api.pick_avatar_image();
    if (res && res.ok && res.data_url) {
      const im = new Image();
      im.onload = () => {
        cropState.img = im;
        cropState.zoom = 1.0;
        cropState.panX = 0;
        cropState.panY = 0;
        $("avatarZoomSlider").value = "100";
        renderCropCanvas();
      };
      im.src = res.data_url;
    }
  });
  $("avatarZoomSlider").addEventListener("input", (e) => {
    cropState.zoom = Number(e.target.value) / 100;
    renderCropCanvas();
  });

  const cv = $("avatarCropCanvas");
  cv.addEventListener("mousedown", (e) => {
    cropState.dragging = true; cropState.lastX = e.clientX; cropState.lastY = e.clientY;
  });
  window.addEventListener("mousemove", (e) => {
    if (!cropState.dragging) return;
    cropState.panX += e.clientX - cropState.lastX;
    cropState.panY += e.clientY - cropState.lastY;
    cropState.lastX = e.clientX; cropState.lastY = e.clientY;
    renderCropCanvas();
  });
  window.addEventListener("mouseup", () => { cropState.dragging = false; });

  document.querySelectorAll("#cropScanSeg .mini-seg").forEach((b) => {
    b.addEventListener("click", () => {
      cropState.scanline = b.dataset.scan;
      document.querySelectorAll("#cropScanSeg .mini-seg").forEach((x) => {
        x.classList.toggle("active", x.dataset.scan === cropState.scanline);
      });
      renderCropCanvas();
    });
  });

  $("btnSaveAvatarCrop").addEventListener("click", async () => {
    playClickSfx();
    if (!cropState.img && $("avatarImg").classList.contains("hidden")) {
      state.settings.scanline = cropState.scanline;
      $("cfgScanlineSelect").value = cropState.scanline;
      await window.pywebview.api.update_settings({ scanline: cropState.scanline });
      applyAppearance();
      $("avatarModal").classList.add("hidden");
      return;
    }
    const dataUrl = exportCroppedAvatarDataUrl();
    const res = await window.pywebview.api.save_cropped_avatar(dataUrl, cropState.scanline);
    if (res && res.ok) {
      state.settings = res.settings;
      $("cfgScanlineSelect").value = state.settings.scanline;
      $("avatarImg").src = res.avatar_url;
      $("avatarImg").classList.remove("hidden");
      $("avatarPlaceholder").classList.add("hidden");
      applyAppearance();
      $("avatarModal").classList.add("hidden");
    }
  });
  $("btnResetAvatarDefault").addEventListener("click", async () => {
    playClickSfx();
    await window.pywebview.api.clear_custom_avatar();
    cropState.img = null;
    $("avatarImg").classList.add("hidden");
    $("avatarImg").removeAttribute("src");
    $("avatarPlaceholder").classList.remove("hidden");
    renderCropCanvas();
    $("avatarModal").classList.add("hidden");
  });

  // Settings Drawer
  const closeSettings = () => $("settingsBackdrop").classList.add("hidden");
  $("btnOpenSettings").addEventListener("click", () => {
    playClickSfx();
    $("settingsBackdrop").classList.remove("hidden");
  });
  $("btnCloseSettings").addEventListener("click", closeSettings);
  $("btnCloseSettingsBottom").addEventListener("click", () => { playClickSfx(); closeSettings(); });
  $("settingsBackdrop").addEventListener("click", (e) => {
    if (e.target === $("settingsBackdrop")) closeSettings();
  });

  $("cfgThemeSelect").addEventListener("change", async (e) => {
    playClickSfx();
    state.settings.theme = normalizeThemeId(e.target.value);
    $("cfgThemeSelect").value = state.settings.theme;
    applyAppearance();
    await window.pywebview.api.update_settings({ theme: state.settings.theme });
  });
  $("cfgScanlineSelect").addEventListener("change", async (e) => {
    state.settings.scanline = e.target.value;
    applyAppearance();
    await window.pywebview.api.update_settings({ scanline: state.settings.scanline });
  });
  $("cfgNicknameInput").addEventListener("change", async (e) => {
    state.settings.nickname = e.target.value.trim();
    applyAppearance();
    await window.pywebview.api.update_settings({ nickname: state.settings.nickname });
  });
  $("cfgUiSfx").addEventListener("change", async (e) => {
    state.settings.ui_sfx = e.target.checked;
    applyAppearance();
    await window.pywebview.api.update_settings({ ui_sfx: state.settings.ui_sfx });
  });
  $("cfgRevSyncVideo").addEventListener("change", async (e) => {
    state.reverseVideoSync = e.target.checked;
    state.settings.reverse_sync_video = state.reverseVideoSync;
    refreshBuffsAndMeter();
    await window.pywebview.api.update_settings({ reverse_sync_video: state.reverseVideoSync });
  });
  $("cfgOutDirMode").addEventListener("change", async (e) => {
    state.settings.out_dir_mode = e.target.value;
    $("cfgCustomDirRow").classList.toggle("hidden", state.settings.out_dir_mode !== "custom");
    await window.pywebview.api.update_settings({ out_dir_mode: state.settings.out_dir_mode });
  });
  $("btnPickOutFolder").addEventListener("click", async () => {
    const folder = await window.pywebview.api.pick_output_folder();
    if (folder) {
      state.settings.custom_out_dir = folder;
      $("cfgCustomDirText").textContent = folder;
    }
  });
  $("cfgCleanCombo").addEventListener("change", (e) =>
    window.pywebview.api.update_settings({ clean_combo_intermediate: e.target.checked })
  );
  $("cfgAutoOpenDir").addEventListener("change", (e) =>
    window.pywebview.api.update_settings({ auto_open_folder: e.target.checked })
  );
  $("cfgAlwaysOnTop").addEventListener("change", (e) =>
    window.pywebview.api.update_settings({ always_on_top: e.target.checked })
  );

  $("btnExportRecipes").addEventListener("click", async () => {
    const res = await window.pywebview.api.export_recipes_json();
    if (res && res.ok) showToast("Exported ✓");
  });
  $("btnImportRecipes").addEventListener("click", async () => {
    const res = await window.pywebview.api.import_recipes_json();
    if (res && res.ok) {
      state.recipes = res.recipes;
      renderAudioPresetsAndVault();
      renderVideoPresetsAndVault();
      showToast(`Imported +${res.added}`);
    }
  });
  $("btnClearRecipes").addEventListener("click", async () => {
    const res = await window.pywebview.api.clear_custom_recipes();
    if (res && res.ok) {
      state.recipes = res.recipes;
      state.selectedCustomAudioId = null;
      if (state.audioSource === "custom") state.audioSource = "none";
      if (state.activeVideoPresetKind === "custom") resetVideoParamsToZero();
      syncAllSliders();
      renderAudioPresetsAndVault();
      renderVideoPresetsAndVault();
      refreshBuffsAndMeter();
    }
  });
  $("btnFactoryReset").addEventListener("click", async () => {
    const res = await window.pywebview.api.reset_all_settings();
    if (res && res.ok) {
      state.settings = res.settings;
      state.locale = res.locale;
      state.reverseVideoSync = state.settings.reverse_sync_video !== false;
      $("avatarImg").classList.add("hidden");
      $("avatarPlaceholder").classList.remove("hidden");
      syncSettingsControls();
      applyAllTranslations();
    }
  });
  $("btnOpenGithub").addEventListener("click", () =>
    window.pywebview.api.open_external_url("https://github.com/crusty-lab/crusty-lab")
  );

  // Global Keyboard Shortcuts: Esc, Ctrl+V, Space, Enter
  window.addEventListener("keydown", async (e) => {
    const inInput = e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA");

    if (e.key === "Escape") {
      await closeNormalPreviewModal(true);
      $("settingsBackdrop").classList.add("hidden");
      $("avatarModal").classList.add("hidden");
      $("saveRecipeOverlay").classList.add("hidden");
      return;
    }

    if (inInput) return;

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") {
      e.preventDefault();
      const res = await window.pywebview.api.paste_from_clipboard();
      if (res && res.mode === "crusty3" && res.text) {
        await importAnyShareText(res.text, true);
      } else if (res && res.mode === "recipe" && res.ok) {
        state.recipes = res.recipes;
        renderAudioPresetsAndVault();
        renderVideoPresetsAndVault();
        showToast(t("warnings.code_imported"));
      }
      return;
    }

    if (e.code === "Space" && state.uiMode === "pro") {
      e.preventDefault();
      if (state.activeDomain === "audio") toggleAudioOnlyPreview3s(false);
      else toggleShredDynamicPreview3s();
      return;
    }

    if (e.key === "Enter" && !state.isRendering && $("doneOverlay").classList.contains("hidden")) {
      e.preventDefault();
      triggerDetonation();
    }
  });
}

function syncSettingsControls() {
  const s = state.settings;
  s.theme = normalizeThemeId(s.theme);
  $("topLangSelect").value = s.language;
  $("cfgLangSelect").value = s.language;
  $("cfgThemeSelect").value = s.theme;
  $("cfgScanlineSelect").value = s.scanline;
  $("cfgNicknameInput").value = s.nickname || "";
  $("cfgUiSfx").checked = Boolean(s.ui_sfx);
  $("cfgRevSyncVideo").checked = s.reverse_sync_video !== false;
  state.reverseVideoSync = s.reverse_sync_video !== false;
  $("cfgOutDirMode").value = s.out_dir_mode || "same";
  $("cfgCustomDirRow").classList.toggle("hidden", s.out_dir_mode !== "custom");
  $("cfgCustomDirText").textContent = s.custom_out_dir || "";
  $("cfgCleanCombo").checked = Boolean(s.clean_combo_intermediate);
  $("cfgAutoOpenDir").checked = Boolean(s.auto_open_folder);
  $("cfgAlwaysOnTop").checked = Boolean(s.always_on_top);
}

// ============================================================================
// Bootstrap & QA Diagnostic Hooks
// ============================================================================

async function bootCrustyV2() {
  if (!window.pywebview || !window.pywebview.api || window.__crustyBooted) return;
  const boot = await window.pywebview.api.get_bootstrap_data();

  state.settings = boot.settings;
  state.settings.theme = normalizeThemeId(state.settings.theme);
  state.stats = boot.stats;
  state.recipes = boot.recipes;
  state.locale = boot.locale;
  state.languages = boot.languages;
  state.presets = boot.presets;
  if (Array.isArray(boot.video_presets) && boot.video_presets.length) {
    state.videoPresets = boot.video_presets;
  }
  state.defaults = boot.defaults || state.defaults;
  state.ffmpeg = boot.ffmpeg;

  [$("topLangSelect"), $("cfgLangSelect")].forEach((sel) => {
    sel.innerHTML = "";
    state.languages.forEach((l) => {
      const opt = document.createElement("option");
      opt.value = l.code;
      opt.textContent = sel === $("topLangSelect") ? l.label : `${l.native_name} (${l.label})`;
      sel.appendChild(opt);
    });
  });

  if (boot.has_avatar && boot.avatar_url) {
    const im = new Image();
    im.onload = () => { cropState.img = im; };
    im.src = boot.avatar_url;
    $("avatarImg").src = boot.avatar_url;
    $("avatarImg").classList.remove("hidden");
    $("avatarPlaceholder").classList.add("hidden");
  } else {
    $("avatarImg").classList.add("hidden");
    $("avatarPlaceholder").classList.add("hidden");
  }

  initAllSliders();
  syncSettingsControls();
  bindAllEvents();
  applyAllTranslations();

  window.__crustyBooted = true;
}

window.__testHooks = {
  getState: () => state,
  loadDemo: () => $("btnLoadDemo").click(),
  switchDomain: (d) => {
    state.activeDomain = d;
    return syncLayoutMode(false);
  },
  switchGlobalMode: (m) => {
    state.uiMode = m;
    return syncLayoutMode(true);
  },
  setTheme: (th) => {
    $("cfgThemeSelect").value = normalizeThemeId(th);
    $("cfgThemeSelect").dispatchEvent(new Event("change"));
  },
  setLang: (lc) => {
    $("topLangSelect").value = lc;
    $("topLangSelect").dispatchEvent(new Event("change"));
  },
  triggerClipboardSniff: () => checkClipboardForPatchSniffer(true),
  importShareText: (txt) => importAnyShareText(txt, true),
  getDiagnosticSnapshot: () => ({
    defaultLang: state.settings.language,
    defaultTheme: state.settings.theme,
    themeOptionsCount: document.querySelectorAll("#cfgThemeSelect option").length,
    hasNoBuiltinAvatarPhoto: $("avatarImg").classList.contains("hidden"),
    presetsCount: state.presets.length,
    videoPresetsCount: state.videoPresets.length,
    has8BitRemnant: state.presets.some((p) => p.id.includes("bit8") || p.id.includes("8bit")),
    doneMainButtonsCount: document.querySelectorAll("#doneActionGrid > *").length,
    normalVideoHasSliders: document.querySelectorAll("#viewVideoQuick input[type='range']").length > 0,
    toastPointerEvents: getComputedStyle($("toastPill")).pointerEvents,
    scrollOverflowY: document.documentElement.scrollHeight - window.innerHeight
  })
};

if (
  window.pywebview &&
  window.pywebview.api &&
  typeof window.pywebview.api.get_bootstrap_data === "function"
) {
  bootCrustyV2();
} else {
  window.addEventListener("pywebviewready", bootCrustyV2);
}

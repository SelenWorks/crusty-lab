/* ==========================================================================
   CRUSTY LAB // 包浆音效厂 v2.0 (Ultimate Polish Edition) — Studio Controller
   - Global Shared `uiMode` ('normal' 460x700 | 'pro' 760x700) with top-left anchor
   - Single Source of Truth (`audioSource` & `videoSource`) preventing preset/lab clash
   - 0ms Instant Drop Feedback + Async ffprobe + Silent Background Warmup
   - Normal Mode 3s Preview (in-place 40% safe audio OR lightweight 3s A+V popover)
   - Shredder Pro 3s Muted Dynamic Video Loop + Hold-Original Motion Comparison
   - Throttled Slider Micro-Switch SFX & 7-Language Anti-Clip Buff Capsules
   ========================================================================== */

const QUICK_TIERS = {
  light:    { deep_fry: 28, blur: 16, pixelate: 15 },
  patina:   { deep_fry: 62, blur: 32, pixelate: 38 },
  mosaic:   { deep_fry: 44, blur: 8,  pixelate: 78 },
  disaster: { deep_fry: 88, blur: 70, pixelate: 85 }
};

const state = {
  settings: {
    language: "en",
    theme: "obsidian",
    nickname: "",
    scanline: "light",
    ui_sfx: true,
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
  recipes: { audio: [], video: [] },
  ffmpeg: { ready: true, source: "local", path: "" },

  // Global Shared Mode ('normal' = 460x700 | 'pro' = 760x700) & Domain ('audio' | 'video')
  uiMode: "normal",
  activeDomain: "audio",
  activeAudioCat: "boom",

  // Single Source of Truth for Equipped Effects (cross-mode mix-and-match safe!)
  audioSource: "none",          // 'none' | 'preset' | 'custom' | 'lab'
  videoSource: "none",          // 'none' | 'quick' | 'shredder'
  selectedPresetId: null,
  selectedCustomAudioId: null,
  selectedCustomVideoId: null,
  reverseAudio: false,
  reverseVideoSync: false,
  reverseForceApprovedForPath: null,

  audioLab: {
    gain: 0, bass: 0, pitch: 1.0, speed: 1.0,
    treble: 0, crush: 0, echo: 0, tremolo: 0, pan: 0, phase_flip: false
  },
  quickRuin: { deep_fry: 0, blur: 0, pixelate: 0 },
  shredder: {
    deep_fry: 0, blur: 0, pixelate: 0, resolution: 0, fps_drop: 0,
    bitrate: 0, stretch: 0, hue: 0, glitch: 0, invert: false, flip: false
  },

  // Media & Combo Tracking
  isProbing: false,
  currentFile: null,
  originalSourcePath: null,
  previousIntermediatePath: null,
  comboCount: 1,
  lastOutputPath: null,
  lastTechLog: "",

  // Preview & Render runtime
  isRendering: false,
  isAudioPreviewPlaying: false,
  audioPreviewOrigin: null,
  isShredDynamicPlaying: false,
  isNormalPopoverOpen: false,
  previewVolume: 0.40,
  scopePeaks: [],
  origFrameUrl: "",
  ruinFrameUrl: "",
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
  const el = $("toastPill");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2300);
}

function setBubble(text) {
  if (!text) return;
  $("speechText").textContent = text;
}

function pickRandom(arr) {
  if (!Array.isArray(arr) || !arr.length) return "";
  return arr[Math.floor(Math.random() * arr.length)];
}

// ============================================================================
// Preview Stop & Temp Cleanup Lifecycle
// ============================================================================

function getBottomPreviewIdleLabel() {
  return state.uiMode === "pro" ? t("app.preview_combo_3s") : t("app.preview_btn_short");
}

function syncBottomPreviewBtn() {
  const btn = $("btnNormalPreview3s");
  if (!btn) return;
  const active = (state.isAudioPreviewPlaying && state.audioPreviewOrigin === "dock") || state.isNormalPopoverOpen;
  btn.textContent = active ? t("app.stop_btn_short") : getBottomPreviewIdleLabel();
  btn.classList.toggle("active-playing", active);
}

function stopAudioPreview() {
  const audioEl = $("previewAudioEl");
  if (!audioEl.paused || state.isAudioPreviewPlaying) {
    audioEl.pause();
    audioEl.currentTime = 0;
  }
  state.isAudioPreviewPlaying = false;
  state.audioPreviewOrigin = null;
  $("btnPreview3s").textContent = t("app.preview_btn_full");
  $("btnPreview3s").classList.remove("active-playing");
  syncBottomPreviewBtn();
  drawOscilloscope(0);
}

async function stopShredDynamicPreview(cleanBackend = true) {
  const v1 = $("shredPreviewVideo");
  const v2 = $("shredOrigVideo");
  v1.pause(); v1.removeAttribute("src"); v1.classList.add("hidden");
  v2.pause(); v2.removeAttribute("src"); v2.classList.add("hidden");
  $("videoPreviewImg").classList.remove("hidden");
  state.isShredDynamicPlaying = false;
  $("btnShredPreview3s").textContent = t("app.preview_btn_full");
  $("btnShredPreview3s").classList.remove("active-playing");
  if (cleanBackend && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.stop_dynamic_preview();
  }
}

async function closeNormalPreviewModal() {
  if (!state.isNormalPopoverOpen && $("normalPreviewModal").classList.contains("hidden")) return;
  state.isNormalPopoverOpen = false;
  const pv = $("normalPreviewVideo");
  pv.pause();
  pv.removeAttribute("src");
  pv.classList.add("hidden");
  $("normalPreviewModal").classList.add("hidden");
  syncBottomPreviewBtn();
  if (window.pywebview && window.pywebview.api) {
    await window.pywebview.api.stop_dynamic_preview();
  }
}

async function stopAllPreviews() {
  stopAudioPreview();
  await stopShredDynamicPreview(false);
  await closeNormalPreviewModal();
  if (window.pywebview && window.pywebview.api) {
    await window.pywebview.api.stop_dynamic_preview();
  }
}

// ============================================================================
// Theme, Scanline, & Global Normal (460x700) / Pro (760x700) Layout Sync
// ============================================================================

function applyAppearance() {
  document.documentElement.dataset.theme = state.settings.theme || "obsidian";
  document.documentElement.dataset.scanline = state.settings.scanline || "light";
  document.documentElement.lang = state.settings.language || "en";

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

  // Header title
  if (isPro && state.activeDomain === "audio") {
    $("brandTitleText").textContent = t("app.title_audio_pro");
    $("brandVerText").textContent = "";
  } else if (isPro && state.activeDomain === "video") {
    $("brandTitleText").textContent = t("app.title_video_pro");
    $("brandVerText").textContent = "";
  } else {
    $("brandTitleText").textContent = t("app.title");
    $("brandVerText").textContent = t("app.version");
  }

  // Domain panes
  $("paneAudio").classList.toggle("hidden", state.activeDomain !== "audio");
  $("paneVideo").classList.toggle("hidden", state.activeDomain !== "video");
  $("tabDomainAudio").classList.toggle("active", state.activeDomain === "audio");
  $("tabDomainVideo").classList.toggle("active", state.activeDomain === "video");

  // Sub-views driven strictly by global `uiMode`!
  $("viewAudioPresets").classList.toggle("hidden", isPro);
  $("viewAudioLab").classList.toggle("hidden", !isPro);
  $("audioSubmodeChip").textContent = isPro ? t("app.mode_audio_lab") : t("app.mode_presets");

  $("viewVideoQuick").classList.toggle("hidden", isPro);
  $("viewVideoShredder").classList.toggle("hidden", !isPro);
  $("videoSubmodeChip").textContent = isPro ? t("app.mode_shredder") : t("app.mode_quick_ruin");
  $("btnQuickVideoRandom").classList.toggle("hidden", isPro);

  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
  $("pureAudioVeil").classList.toggle("hidden", !isPureAudio);
  if (state.activeDomain === "video" && isPureAudio) {
    setBubble(t("app.audio_tab_pure_notice"));
  }

  refreshBuffsAndMeter();
  syncBottomPreviewBtn();

  if (resizeWindow && window.pywebview && window.pywebview.api) {
    await window.pywebview.api.set_window_expanded(isPro);
  }

  if (isPro && state.activeDomain === "audio") {
    drawOscilloscope();
  } else if (isPro && state.activeDomain === "video") {
    refreshVideoReferenceAndPreview();
  }
}

// ============================================================================
// Reusable Hardware Slider Builder (Drag + Input Clamp + Wheel + DblClick + Throttled SFX)
// ============================================================================

const sliderRegistry = [];

function buildSliderGroup(containerId, specs, targetObj, onChange) {
  const host = $(containerId);
  host.innerHTML = "";

  specs.forEach((sp) => {
    if (sp.type === "bool") {
      const row = document.createElement("div");
      row.className = "hw-bool-row";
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
        sync: () => {
          lbl.textContent = t(sp.labelKey);
          tog.classList.toggle("on", Boolean(targetObj[sp.key]));
        }
      });
      return;
    }

    const wrap = document.createElement("div");
    wrap.className = "hw-slider-item";

    const top = document.createElement("div");
    top.className = "hw-slider-top";
    const lbl = document.createElement("span");
    lbl.className = "hw-slider-label";
    lbl.textContent = t(sp.labelKey);
    lbl.title = "Double-click to reset";
    top.appendChild(lbl);

    const ctrls = document.createElement("div");
    ctrls.className = "hw-slider-controls";

    const range = document.createElement("input");
    range.type = "range";
    range.className = "hw-range";
    range.min = String(sp.min);
    range.max = String(sp.max);
    range.step = String(sp.step);
    range.value = String(targetObj[sp.key]);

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

    const commitVal = (rawNum, trigger = true, fromDrag = false) => {
      let n = Number(rawNum);
      if (Number.isNaN(n)) n = sp.def;
      n = Math.max(sp.min, Math.min(sp.max, n));
      const factor = Math.pow(10, sp.decimals);
      n = Math.round(n * factor) / factor;
      targetObj[sp.key] = n;
      range.value = String(n);
      box.value = formatVal(n);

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

    ctrls.appendChild(range);
    ctrls.appendChild(box);
    wrap.appendChild(top);
    wrap.appendChild(ctrls);
    host.appendChild(wrap);

    sliderRegistry.push({
      sync: () => {
        lbl.textContent = t(sp.labelKey);
        commitVal(targetObj[sp.key], false, false);
      }
    });
  });
}

function syncAllSliders() {
  sliderRegistry.forEach((item) => item.sync());
}

function initAllSliders() {
  sliderRegistry.length = 0;

  // Audio Lab Primary (4 Core Sliders — Zero Scroll on First Screen!)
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

  // Audio Lab Advanced (Default Collapsed)
  buildSliderGroup(
    "audioAdvSliders",
    [
      { key: "treble", labelKey: "audio_params.treble", min: -30, max: 35, step: 1, def: 0, decimals: 0, unit: " dB", signed: true },
      { key: "crush", labelKey: "audio_params.crush", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "echo", labelKey: "audio_params.echo", min: 0, max: 1000, step: 20, def: 0, decimals: 0, unit: " ms", signed: false },
      { key: "tremolo", labelKey: "audio_params.tremolo", min: 0, max: 40, step: 1, def: 0, decimals: 0, unit: " Hz", signed: false },
      { key: "pan", labelKey: "audio_params.pan", min: 0, max: 15, step: 0.5, def: 0, decimals: 1, unit: " Hz", signed: false },
      { key: "phase_flip", labelKey: "audio_params.phase_flip", type: "bool" }
    ],
    state.audioLab,
    onAudioLabUserEdit
  );

  // Video Normal Quick Ruin (3 Sliders)
  buildSliderGroup(
    "videoQuickSliders",
    [
      { key: "deep_fry", labelKey: "video_params.deep_fry", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "blur", labelKey: "video_params.blur", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "pixelate", labelKey: "video_params.pixelate", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false }
    ],
    state.quickRuin,
    onQuickRuinUserEdit
  );

  // Video Pro Shredder Primary (4 Core Sliders synced 1:1 with Quick Ruin + FPS Drop — Zero Scroll on First Screen!)
  buildSliderGroup(
    "videoPrimarySliders",
    [
      { key: "deep_fry", labelKey: "video_params.deep_fry", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "blur", labelKey: "video_params.blur", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "pixelate", labelKey: "video_params.pixelate", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "fps_drop", labelKey: "video_params.fps_drop", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false }
    ],
    state.shredder,
    onShredderUserEdit
  );

  // Video Pro Shredder Advanced (Default Collapsed)
  buildSliderGroup(
    "videoAdvSliders",
    [
      { key: "bitrate", labelKey: "video_params.bitrate", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "stretch", labelKey: "video_params.stretch", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "hue", labelKey: "video_params.hue", min: 0, max: 360, step: 5, def: 0, decimals: 0, unit: "°", signed: false },
      { key: "glitch", labelKey: "video_params.glitch", min: 0, max: 100, step: 2, def: 0, decimals: 0, unit: "%", signed: false },
      { key: "invert", labelKey: "video_params.invert", type: "bool" },
      { key: "flip", labelKey: "video_params.flip", type: "bool" }
    ],
    state.shredder,
    onShredderUserEdit
  );
}

// ============================================================================
// Single Source of Truth State Transitions & Localized Buff Capsules
// ============================================================================

function isAudioLabDirty(a = state.audioLab) {
  return (
    Math.abs(a.gain) > 0.01 ||
    Math.abs(a.bass) > 0.01 ||
    Math.abs(a.pitch - 1.0) > 0.005 ||
    Math.abs(a.speed - 1.0) > 0.005 ||
    Math.abs(a.treble) > 0.01 ||
    a.crush > 0.1 ||
    a.echo > 0.5 ||
    a.tremolo > 0.05 ||
    a.pan > 0.04 ||
    Boolean(a.phase_flip)
  );
}

function isQuickRuinDirty(q = state.quickRuin) {
  return q.deep_fry > 0.5 || q.blur > 0.5 || q.pixelate > 0.5;
}

function hasProOnlyVideoParams(s = state.shredder) {
  return (
    s.fps_drop > 0.5 ||
    s.bitrate > 0.5 ||
    s.stretch > 0.5 ||
    s.hue >= 1 ||
    s.glitch > 0.5 ||
    Boolean(s.invert) ||
    Boolean(s.flip)
  );
}

function isShredderDirty(s = state.shredder) {
  return (
    s.deep_fry > 0.5 ||
    s.blur > 0.5 ||
    s.pixelate > 0.5 ||
    s.resolution > 0.5 ||
    hasProOnlyVideoParams(s)
  );
}

function isAnyVideoDirty() {
  return isQuickRuinDirty() || isShredderDirty();
}

function syncVideoSharedFromQuick() {
  state.shredder.deep_fry = state.quickRuin.deep_fry;
  state.shredder.blur = state.quickRuin.blur;
  state.shredder.pixelate = state.quickRuin.pixelate;
  state.shredder.resolution = state.quickRuin.pixelate;
}

function syncVideoSharedFromShredder() {
  state.shredder.resolution = state.shredder.pixelate;
  state.quickRuin.deep_fry = state.shredder.deep_fry;
  state.quickRuin.blur = state.shredder.blur;
  state.quickRuin.pixelate = state.shredder.pixelate;
}

function recomputeVideoSource(preferMode = null) {
  if (!isAnyVideoDirty()) {
    state.videoSource = "none";
  } else if (hasProOnlyVideoParams() || preferMode === "shredder") {
    state.videoSource = "shredder";
  } else {
    state.videoSource = "quick";
  }
}

// Editing any Audio Lab slider seamlessly claims audioSource = 'lab' (preventing stale Normal preset desync!)
function onAudioLabUserEdit() {
  if (state.isAudioPreviewPlaying) {
    stopAudioPreview();
  }
  state.selectedPresetId = null;
  state.selectedCustomAudioId = null;
  state.audioSource = isAudioLabDirty() ? "lab" : "none";
  renderAudioPresetsAndVault();
  drawOscilloscope();
  refreshBuffsAndMeter();
}

function onQuickRuinUserEdit() {
  if (state.isShredDynamicPlaying) {
    stopShredDynamicPreview(true);
  }
  state.selectedCustomVideoId = null;
  syncVideoSharedFromQuick();
  recomputeVideoSource("quick");
  syncAllSliders();
  renderVaultList("video");
  refreshBuffsAndMeter();
  if (state.uiMode === "pro" && state.activeDomain === "video") {
    scheduleVideoFramePreview(false);
  }
}

function onShredderUserEdit() {
  if (state.isShredDynamicPlaying) {
    stopShredDynamicPreview(true);
  }
  state.selectedCustomVideoId = null;
  syncVideoSharedFromShredder();
  recomputeVideoSource("shredder");
  syncAllSliders();
  renderVaultList("video");
  refreshBuffsAndMeter();
  scheduleVideoFramePreview(false);
}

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

function renderVaultList(kind) {
  const host = kind === "audio" ? $("audioVaultList") : $("videoVaultList");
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
      : state.selectedCustomVideoId === rec.id;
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
        renderVaultList("audio");
      } else {
        if (isSel) {
          state.selectedCustomVideoId = null;
          state.videoSource = "none";
          Object.assign(state.quickRuin, state.defaults.quick_ruin);
          Object.assign(state.shredder, state.defaults.shredder);
        } else {
          state.selectedCustomVideoId = rec.id;
          const p = rec.params || {};
          const mergedPix = p.pixelate !== undefined ? Number(p.pixelate) : Number(p.resolution || 0);
          Object.assign(state.shredder, state.defaults.shredder, p, {
            pixelate: mergedPix,
            resolution: mergedPix
          });
          syncVideoSharedFromShredder();
          recomputeVideoSource(p._vmode === "quick" ? "quick" : "shredder");
        }
        syncAllSliders();
        renderVaultList("video");
        if (state.uiMode === "pro" && state.activeDomain === "video") {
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
      await window.pywebview.api.copy_recipe_share_code(kind, rec.name, rec.params);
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
        if (state.selectedCustomVideoId === rec.id) state.selectedCustomVideoId = null;
        renderVaultList(kind);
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

function collectActiveBuffs() {
  const buffs = [];
  let score = 0;
  let hasAudioBuff = false;
  let hasVideoBuff = false;

  // 1. Single-Source Audio Buff
  if (state.audioSource === "lab" && isAudioLabDirty()) {
    hasAudioBuff = true;
    const g = Math.max(0, state.audioLab.gain);
    const b = Math.max(0, state.audioLab.bass);
    score += g * 1.1 + b * 0.8 + state.audioLab.crush * 0.45 + (state.audioLab.phase_flip ? 18 : 12);
    buffs.push({
      label: `🔊 ${t("app.mode_audio_lab")}`,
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
      score += 48;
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
      score += p.danger;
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

  if (state.reverseAudio) {
    hasAudioBuff = true;
    if (state.reverseVideoSync) hasVideoBuff = true;
    score += 14;
    const revLbl = state.reverseVideoSync ? t("app.buff_reverse_av") : t("app.buff_reverse_audio");
    buffs.push({
      label: `🔄 ${revLbl}`,
      remove: () => {
        state.reverseAudio = false;
        $("toggleReverse").classList.remove("on");
      }
    });
  }

  // 2. Unified Single-Source Video Buffs (100% synced between Normal Quick Ruin & Pro Shredder!)
  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
  if (!isPureAudio && state.videoSource !== "none" && isAnyVideoDirty()) {
    const s = state.shredder;
    const clearOneVideoParam = (k, isBool = false) => {
      if (state.isShredDynamicPlaying) {
        stopShredDynamicPreview(true);
      }
      if (isBool) {
        s[k] = false;
      } else {
        s[k] = 0;
        if (k === "pixelate") s.resolution = 0;
        if (k === "deep_fry" || k === "blur" || k === "pixelate") {
          state.quickRuin[k] = 0;
        }
      }
      state.selectedCustomVideoId = null;
      recomputeVideoSource();
      syncAllSliders();
      renderVaultList("video");
      scheduleVideoFramePreview(true);
    };

    ["deep_fry", "blur", "pixelate", "fps_drop", "bitrate", "stretch", "glitch"].forEach((k) => {
      const val = Number(s[k] || 0);
      if (val > 0.5) {
        hasVideoBuff = true;
        score += val * 0.32;
        const locName = t(`video_short.${k}`, k);
        buffs.push({
          label: `📺 ${locName} ${Math.round(val)}%`,
          remove: () => clearOneVideoParam(k, false)
        });
      }
    });

    if (s.hue >= 1) {
      hasVideoBuff = true;
      score += 12;
      buffs.push({
        label: `📺 ${t("video_short.hue")} ${Math.round(s.hue)}°`,
        remove: () => clearOneVideoParam("hue", false)
      });
    }

    ["invert", "flip"].forEach((bk) => {
      if (s[bk]) {
        hasVideoBuff = true;
        score += 12;
        buffs.push({
          label: `📺 ${t(`video_short.${bk}`)}`,
          remove: () => clearOneVideoParam(bk, true)
        });
      }
    });
  }

  return { buffs, score, hasAudioBuff, hasVideoBuff };
}

function refreshBuffsAndMeter() {
  const { buffs, score } = collectActiveBuffs();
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

  let lv = 0;
  if (score <= 0) lv = 0;
  else if (score < 26) lv = 1;
  else if (score < 48) lv = 2;
  else if (score < 72) lv = 3;
  else if (score < 95) lv = 4;
  else lv = 5;

  $("meterLabelText").textContent = t(`levels.lv${lv}`);
  const segs = document.querySelectorAll("#meterSegments span");
  segs.forEach((seg, idx) => {
    const lit = idx < lv;
    seg.classList.toggle("lit", lit);
    seg.classList.toggle("max-hot", lv === 5 && lit);
  });
}

// ============================================================================
// Audio Lab Oscilloscope & 3s Previews (Normal Mode + Audio Lab + Shredder Dynamic 3s)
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
  const gainDrive = Math.pow(10, (a.gain + Math.max(0, a.bass) * 0.45) / 36);
  const crushSteps = a.crush > 2 ? Math.max(3, Math.round(18 - a.crush * 0.15)) : 0;

  ctx.strokeStyle = "#F4F5F7";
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
  if (state.isAudioPreviewPlaying && state.audioPreviewOrigin === targetOrigin) {
    stopAudioPreview();
    return;
  }
  stopAudioPreview();

  playClickSfx();
  const btn = fromDockBtn ? $("btnNormalPreview3s") : $("btnPreview3s");
  btn.disabled = true;
  try {
    const res = await window.pywebview.api.preview_audio_3s(buildJobPayload());
    if (res && res.ok) {
      state.scopePeaks = res.peaks || [];
      const audioEl = $("previewAudioEl");
      audioEl.src = res.url;
      audioEl.volume = state.previewVolume; // Strictly 40% default local safe volume
      state.isAudioPreviewPlaying = true;
      state.audioPreviewOrigin = targetOrigin;
      if (fromDockBtn) {
        syncBottomPreviewBtn();
      } else {
        btn.textContent = t("app.stop_btn_short");
        btn.classList.add("active-playing");
        startScopeLoop();
      }
      await audioEl.play();
    }
  } catch (_) {
    stopAudioPreview();
  } finally {
    btn.disabled = false;
  }
}

$("previewAudioEl").addEventListener("ended", () => stopAudioPreview());

// Bottom Dock 3s Preview Button (Normal `▶ 3s` & Pro `▶ COMBO PREVIEW 3s` -> 40% Safe Loudness!)
async function handleNormalPreview3sClick() {
  if (state.isAudioPreviewPlaying && state.audioPreviewOrigin === "dock") {
    stopAudioPreview();
    return;
  }
  if (state.isNormalPopoverOpen) {
    await closeNormalPreviewModal();
    return;
  }

  // Stop any separate lab audio or shredder muted loop first
  stopAudioPreview();
  if (state.isShredDynamicPlaying) {
    await stopShredDynamicPreview(true);
  }

  const { buffs, hasVideoBuff } = collectActiveBuffs();
  const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");

  if (!buffs.length && !state.currentFile) {
    playClickSfx();
    setBubble(t("warnings.no_effect_selected"));
    showToast(t("warnings.no_effect_selected"));
    return;
  }

  // Pure audio always plays real audio; in Normal Mode audio-only buff plays in-place audio;
  // in Pro Mode (when not pure audio), ALWAYS open the 3s combined A+V popover so user sees + hears everything together!
  if (isPureAudio || (state.uiMode === "normal" && !hasVideoBuff)) {
    await toggleAudioOnlyPreview3s(true);
    return;
  }

  playClickSfx();
  const isPortrait = Boolean(
    state.currentFile &&
    state.currentFile.has_video &&
    Number(state.currentFile.height) > Number(state.currentFile.width)
  );
  $("previewPopoverCard").classList.toggle("is-portrait", isPortrait);

  state.isNormalPopoverOpen = true;
  $("normalPreviewLoading").classList.remove("hidden");
  $("normalPreviewVideo").classList.add("hidden");
  $("normalPreviewModal").classList.remove("hidden");
  syncBottomPreviewBtn();

  const res = await window.pywebview.api.preview_dynamic_3s(buildJobPayload(), true);
  if (!state.isNormalPopoverOpen) return;
  if (res && res.ok) {
    const pv = $("normalPreviewVideo");
    pv.src = res.url;
    pv.volume = state.previewVolume; // 40% safe loudness
    $("normalPreviewLoading").classList.add("hidden");
    pv.classList.remove("hidden");
    pv.play().catch(() => {});
  } else if (!res || !res.cancelled) {
    await closeNormalPreviewModal();
  }
}

// Shredder Pro `▶ PREVIEW 3s` Muted Dynamic Loop inside 16:9 CRT + Hold-Original Motion Sync!
async function toggleShredDynamicPreview3s() {
  if (state.isShredDynamicPlaying) {
    playClickSfx();
    await stopShredDynamicPreview(true);
    return;
  }

  playClickSfx();
  const btn = $("btnShredPreview3s");
  btn.disabled = true;
  btn.textContent = "⏳ ...";

  // Ensure video_source reflects shredder preview even if sliders are at 0
  const payload = buildJobPayload();
  payload.video_source = "shredder";

  try {
    const res = await window.pywebview.api.preview_dynamic_3s(payload, false);
    if (res && res.ok) {
      state.isShredDynamicPlaying = true;
      btn.textContent = t("app.stop_btn_short");
      btn.classList.add("active-playing");

      const vShred = $("shredPreviewVideo");
      const vOrig = $("shredOrigVideo");
      vShred.src = res.url;
      vOrig.src = res.orig_video_url;

      const revealOnceReady = () => {
        if (!state.isShredDynamicPlaying) return;
        $("videoPreviewImg").classList.add("hidden");
        vShred.classList.toggle("hidden", state.holdingOriginal);
        vOrig.classList.toggle("hidden", !state.holdingOriginal);
      };
      vShred.addEventListener("loadeddata", revealOnceReady, { once: true });

      await Promise.all([vShred.play().catch(() => {}), vOrig.play().catch(() => {})]);
      if (vShred.readyState >= 2) revealOnceReady();
    } else {
      btn.textContent = t("app.preview_btn_full");
    }
  } finally {
    btn.disabled = false;
  }
}

// ============================================================================
// Video Shredder 0.3s Debounced Single-Frame Static Preview
// ============================================================================

let videoDebounceTimer = null;

function applyInstantVideoCssFilter() {
  if (state.isShredDynamicPlaying) {
    const vShred = $("shredPreviewVideo");
    const vOrig = $("shredOrigVideo");
    if (state.holdingOriginal) {
      vOrig.currentTime = vShred.currentTime;
      vShred.classList.add("hidden");
      vOrig.classList.remove("hidden");
    } else {
      vOrig.classList.add("hidden");
      vShred.classList.remove("hidden");
    }
    return;
  }

  const img = $("videoPreviewImg");
  if (!img) return;
  if (state.holdingOriginal) {
    img.style.filter = "none";
    img.style.transform = "none";
    if (state.origFrameUrl) img.src = state.origFrameUrl;
    return;
  }

  if (state._awaitingFrameRender) {
    const s = state.shredder;
    const tFry = s.deep_fry / 100;
    const sat = 1 + 2.2 * tFry;
    const con = 1 + 1.1 * tFry;
    const blurPx = (s.blur / 100) * 3.8;
    const inv = s.invert ? 1 : 0;
    img.style.filter = `saturate(${sat.toFixed(2)}) contrast(${con.toFixed(2)}) blur(${blurPx.toFixed(1)}px) hue-rotate(${s.hue}deg) invert(${inv})`;
    const sx = 1 + (s.stretch / 100) * 0.45;
    const sy = s.flip ? -1 : 1;
    img.style.transform = `scale(${sx.toFixed(2)}, ${sy})`;
  } else {
    img.style.filter = "none";
    img.style.transform = "none";
  }
}

function scheduleVideoFramePreview(immediate = false) {
  if (state.uiMode !== "pro" || state.activeDomain !== "video") return;
  clearTimeout(videoDebounceTimer);

  const runPreview = async () => {
    if (!window.pywebview || !window.pywebview.api) return;
    const res = await window.pywebview.api.preview_video_shredder(
      "shredder",
      state.quickRuin,
      state.shredder
    );
    if (res && res.ok && !state.isShredDynamicPlaying) {
      state.origFrameUrl = res.orig_url;
      state.ruinFrameUrl = res.ruin_url;
      state._awaitingFrameRender = false;
      const img = $("videoPreviewImg");
      img.src = state.holdingOriginal ? state.origFrameUrl : state.ruinFrameUrl;
      applyInstantVideoCssFilter();
    }
  };

  if (immediate) {
    state._awaitingFrameRender = false;
    runPreview();
  } else {
    state._awaitingFrameRender = true;
    applyInstantVideoCssFilter();
    videoDebounceTimer = setTimeout(runPreview, 280);
  }
}

async function refreshVideoReferenceAndPreview() {
  if (!window.pywebview || !window.pywebview.api) return;
  const ref = await window.pywebview.api.get_video_reference_frame();
  if (ref && ref.ok && !state.isShredDynamicPlaying) {
    state.origFrameUrl = ref.orig_url;
    if (!isAnyVideoDirty()) {
      state.ruinFrameUrl = ref.orig_url;
      $("videoPreviewImg").src = ref.orig_url;
    }
  }
  scheduleVideoFramePreview(true);
}

// ============================================================================
// 0ms Instant File Probe Callbacks & Detonation Pipeline
// ============================================================================

window.__onMediaProbeStart = function (payload) {
  state.isProbing = true;
  stopAllPreviews();
  $("topStatusLed").classList.add("probing");
  $("dzEmptyView").classList.add("hidden");
  $("dzLoadedView").classList.add("hidden");
  $("dzProbingView").classList.remove("hidden");

  const fname = (payload && payload.filename) || "media";
  $("probeFilenameText").textContent = t("app.probing_fmt").replace("{name}", fname);
  setBubble(pickRandom(t("quotes.probing", [])) || "...");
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
    } else {
      $("dzEmptyView").classList.remove("hidden");
    }
    if (info.reason === "bad_format") {
      setBubble(t("warnings.bad_format_notice"));
    } else if (info.error) {
      showToast(info.error);
    }
    return;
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
    $("mediaMetaInfo").textContent = `${info.duration_mmss} · ${info.width}×${info.height}`;
    if (!info.has_audio) {
      $("mediaTrackTag").textContent = t("app.drop_no_audio_tag");
      $("mediaTrackTag").classList.remove("hidden");
    } else {
      $("mediaTrackTag").classList.add("hidden");
    }
  }

  if (info.multi_dropped) {
    setBubble(t("warnings.multi_file_notice"));
  } else {
    setBubble(pickRandom(t("quotes.loaded", [])) || t("app.drop_main"));
  }

  syncLayoutMode(false);
}

function buildJobPayload() {
  const customAudioRec = (state.audioSource === "custom" && state.selectedCustomAudioId)
    ? (state.recipes.audio || []).find((r) => r.id === state.selectedCustomAudioId)
    : null;

  const wantVideoReverse =
    Boolean(state.reverseAudio) &&
    Boolean(state.reverseVideoSync) &&
    Boolean(state.currentFile && state.currentFile.kind === "video");

  return {
    input_path: state.currentFile ? state.currentFile.path : null,
    original_source_path: state.originalSourcePath,
    previous_intermediate_path: state.previousIntermediatePath,
    combo_count: state.comboCount,
    audio_source: state.audioSource,
    video_source: state.videoSource,
    preset_id: state.audioSource === "preset" ? state.selectedPresetId : null,
    custom_audio_params: customAudioRec ? customAudioRec.params : null,
    custom_audio_name: customAudioRec ? customAudioRec.name : null,
    audio_lab: state.audioLab,
    reverse_audio: state.reverseAudio,
    reverse_video: wantVideoReverse,
    quick_ruin: state.quickRuin,
    shredder: state.shredder
  };
}

let nonsenseTimer = null;

async function triggerDetonation() {
  if (state.isRendering || state.isProbing) return;
  await stopAllPreviews();

  if (!state.currentFile) {
    playClickSfx();
    setBubble(t("app.drop_main"));
    if (state.uiMode === "pro") showToast(t("app.drop_main"));
    return;
  }

  const { buffs, hasVideoBuff } = collectActiveBuffs();
  if (!buffs.length) {
    playClickSfx();
    setBubble(t("warnings.no_effect_selected"));
    if (state.uiMode === "pro") showToast(t("warnings.no_effect_selected"));
    return;
  }

  const payload = buildJobPayload();
  if (!state.currentFile.has_audio && !hasVideoBuff) {
    playClickSfx();
    setBubble(t("warnings.silent_audio_only"));
    if (state.uiMode === "pro") showToast(t("warnings.silent_audio_only"));
    return;
  }

  if (
    payload.reverse_video &&
    state.currentFile.duration > 60.0 &&
    state.reverseForceApprovedForPath !== state.currentFile.path
  ) {
    $("reverseWarnOverlay").classList.remove("hidden");
    return;
  }

  playClickSfx(true);
  window.pywebview.api.trigger_window_recoil();
  $("topStatusLed").classList.add("strobe");
  setBubble(pickRandom(t("quotes.panic", [])));

  state.isRendering = true;
  $("renderProgressFill").style.width = "1%";
  $("renderProgressPct").textContent = "1%";
  const lines = t("quotes.render_nonsense", []);
  $("renderNonsenseText").textContent = pickRandom(lines);
  $("renderOverlay").classList.remove("hidden");

  clearInterval(nonsenseTimer);
  nonsenseTimer = setInterval(() => {
    $("renderNonsenseText").textContent = pickRandom(lines);
  }, 1350);

  try {
    const res = await window.pywebview.api.start_detonation(payload);
    if (res && res.aborted) {
      showToast(t("app.abort_btn"));
    } else if (res && res.ok) {
      state.lastOutputPath = res.output_path;
      if (res.stats) {
        state.stats = res.stats;
        updateStatsDisplay();
      }
      setBubble(pickRandom(t("quotes.done", [])));
      showDoneView(res);
    } else if (res && res.reason === "silent_audio_only") {
      setBubble(t("warnings.silent_audio_only"));
    } else {
      showErrorView(res);
    }
  } catch (err) {
    showErrorView({ error: String(err), tech_log: String(err) });
  } finally {
    clearInterval(nonsenseTimer);
    state.isRendering = false;
    $("topStatusLed").classList.remove("strobe");
    $("renderOverlay").classList.add("hidden");
  }
}

window.__onRenderProgress = function (pct) {
  $("renderProgressFill").style.width = `${pct}%`;
  $("renderProgressPct").textContent = `${pct}%`;
};

function showDoneView(res) {
  $("doneFilenameText").textContent = res.output_name;
  $("outputFileCapsule").title = res.output_path;
  $("doneMetaText").textContent = t("done.meta_fmt")
    .replace("{size}", res.output_size)
    .replace("{sec}", String(res.elapsed_sec))
    .replace("{combo}", String(res.combo_count || state.comboCount));
  $("doneOverlay").classList.remove("hidden");
}

function showErrorView(res) {
  state.lastTechLog = (res && (res.tech_log || res.error)) || "Unknown error";
  $("techLogBox").textContent = state.lastTechLog;
  $("techLogBox").classList.add("hidden");
  $("errorOverlay").classList.remove("hidden");
}

function clearAllActiveEffects() {
  stopAllPreviews();
  state.audioSource = "none";
  state.videoSource = "none";
  state.selectedPresetId = null;
  state.selectedCustomAudioId = null;
  state.selectedCustomVideoId = null;
  state.reverseAudio = false;
  $("toggleReverse").classList.remove("on");
  Object.assign(state.audioLab, state.defaults.audio_lab);
  Object.assign(state.quickRuin, state.defaults.quick_ruin);
  Object.assign(state.shredder, state.defaults.shredder);
  syncAllSliders();
  renderAudioPresetsAndVault();
  renderVaultList("video");
  refreshBuffsAndMeter();
  if (state.uiMode === "pro") {
    drawOscilloscope();
    scheduleVideoFramePreview(true);
  }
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
  ctx.fillStyle = "#0D0E11";
  ctx.fillRect(0, 0, S, S);

  if (cropState.img) {
    const iw = cropState.img.width;
    const ih = cropState.img.height;
    const baseScale = Math.max(S / iw, S / ih) * cropState.zoom;
    const dw = iw * baseScale;
    const dh = ih * baseScale;
    const dx = (S - dw) / 2 + cropState.panX;
    const dy = (S - dh) / 2 + cropState.panY;
    ctx.save();
    ctx.filter = "grayscale(100%) contrast(1.15)";
    ctx.drawImage(cropState.img, dx, dy, dw, dh);
    ctx.restore();
  } else {
    ctx.fillStyle = "#5E6472";
    ctx.font = "bold 14px Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(t("app.add_avatar"), S / 2, S / 2 + 5);
  }

  if (cropState.scanline !== "off") {
    ctx.fillStyle = cropState.scanline === "heavy" ? "rgba(0,0,0,0.34)" : "rgba(0,0,0,0.14)";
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
  ctx.fillStyle = "#0E0F12";
  ctx.fillRect(0, 0, S, S);

  if (cropState.img) {
    const ratio = S / $("avatarCropCanvas").width;
    const iw = cropState.img.width;
    const ih = cropState.img.height;
    const baseScale = Math.max(S / iw, S / ih) * cropState.zoom;
    const dw = iw * baseScale;
    const dh = ih * baseScale;
    const dx = (S - dw) / 2 + cropState.panX * ratio;
    const dy = (S - dh) / 2 + cropState.panY * ratio;
    ctx.filter = "grayscale(100%) contrast(1.15)";
    ctx.drawImage(cropState.img, dx, dy, dw, dh);
  }
  return out.toDataURL("image/png");
}

// ============================================================================
// Localization Hot-Refresh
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

  $("addIdLabel").textContent = t("app.add_avatar");
  $("dzPromptText").textContent = t("app.drop_main");
  $("btnLoadDemo").textContent = t("app.drop_demo");
  $("lblTabAudio").textContent = t("app.tab_audio");
  $("lblTabVideo").textContent = t("app.tab_video");
  $("lblReverse").textContent = t("app.reverse");

  $("catBtnBoom").textContent = t("app.cat_boom");
  $("catBtnVoice").textContent = t("app.cat_voice");
  $("catBtnRuin").textContent = t("app.cat_ruin");
  $("catBtnCursed").textContent = t("app.cat_cursed");
  $("catBtnMylab").textContent = t("app.cat_mylab");

  $("btnPasteAudioCode").textContent = t("app.paste_code");
  $("btnPasteVideoCode").textContent = t("app.paste_code");
  $("lblMyRuinTitle").textContent = t("app.my_ruin_title");
  $("btnQuickVideoRandom").textContent = `🎲 ${t("app.random_btn")}`;

  // 4 Quick Ruin Tier Buttons
  $("btnTierLight").textContent = t("quick_presets.light");
  $("btnTierPatina").textContent = t("quick_presets.patina");
  $("btnTierMosaic").textContent = t("quick_presets.mosaic");
  $("btnTierDisaster").textContent = t("quick_presets.disaster");

  $("lblPeakLimit").textContent = t("app.peak_limit");
  $("btnPreview3s").textContent =
    (state.isAudioPreviewPlaying && state.audioPreviewOrigin === "lab") ? t("app.stop_btn_short") : t("app.preview_btn_full");
  $("btnShredPreview3s").textContent = state.isShredDynamicPlaying ? t("app.stop_btn_short") : t("app.preview_btn_full");
  syncBottomPreviewBtn();

  $("btnAudioRandom").textContent = t("app.random_btn");
  $("btnAudioReset").textContent = t("app.reset_btn");
  $("btnAudioSave").textContent = t("app.save_btn");
  $("lblAdvancedAudio").textContent = t("app.advanced_params");

  $("btnHoldOriginal").textContent = t("app.hold_original");
  $("btnVideoRandom").textContent = t("app.random_btn");
  $("btnVideoReset").textContent = t("app.reset_btn");
  $("btnVideoSave").textContent = t("app.save_btn");
  $("lblAdvancedVideo").textContent = t("app.advanced_params");
  $("lblVideoBypass").textContent = t("app.video_disabled_overlay");

  $("btnBlindBox").title = t("app.blind_box_tip");
  $("btnClearBuffs").title = t("app.clear_all_tip");
  $("btnToggleSfx").title = t("app.sfx_toggle_tip");
  $("lblLaunchBtn").textContent = t("app.launch_btn");

  $("lblPreviewModalTitle").textContent = t("app.preview_modal_title");
  $("lblPreviewDismissHint").textContent = t("app.preview_dismiss_hint");
  $("lblRenderingTitle").textContent = t("app.rendering_title");
  $("btnAbortRender").textContent = t("app.abort_btn");

  $("lblDoneBadge").textContent = t("done.badge");
  $("lblDoneTitle").textContent = t("done.title");
  $("lblDragHint").textContent = t("done.drag_hint");
  $("btnOpenOutFolder").textContent = t("done.open_folder");
  $("btnStackBuff").textContent = t("done.stack_buff");
  $("btnDoneBack").textContent = t("done.back");

  $("lblErrTitle").textContent = t("error.title");
  $("lblErrDeadpan").textContent = t("error.deadpan");
  $("btnToggleTechLog").textContent = t("error.show_tech");
  $("btnCopyTechLog").textContent = t("error.copy_log");
  $("btnCloseError").textContent = t("error.close");

  $("lblRevWarnTitle").textContent = t("warnings.reverse_long_title");
  $("lblRevWarnMsg").textContent = t("warnings.reverse_long_msg");
  $("btnRevAudioOnly").textContent = t("warnings.reverse_audio_only");
  $("btnRevForceBoth").textContent = t("warnings.reverse_force_both");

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
  $("optThemeAmber").textContent = t("settings.theme_amber");
  $("optThemeGreen").textContent = t("settings.theme_green");
  $("optThemePurple").textContent = t("settings.theme_purple");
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
  $("btnOpenGithub").textContent = `CRUSTY LAB v2.0 · ${t("settings.github_link")}`;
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

  setBubble(pickRandom(t("quotes.idle", [])));
  syncAllSliders();
  renderAudioPresetsAndVault();
  renderVaultList("video");
  updateStatsDisplay();
  syncLayoutMode(false);
}

// ============================================================================
// Wire DOM Events & Keyboard Shortcuts
// ============================================================================

function rollRandomAudioLab() {
  state.audioLab.gain = Math.round(8 + Math.random() * 28);
  state.audioLab.bass = Math.round(6 + Math.random() * 22);
  state.audioLab.pitch = Number((0.72 + Math.random() * 0.85).toFixed(2));
  state.audioLab.speed = Number((0.80 + Math.random() * 0.55).toFixed(2));
  state.audioLab.treble = Math.random() > 0.5 ? Math.round(-12 + Math.random() * 28) : 0;
  state.audioLab.crush = Math.random() > 0.35 ? Math.round(15 + Math.random() * 65) : 0;
  state.audioLab.echo = Math.random() > 0.5 ? Math.round(60 + Math.random() * 380) : 0;
  state.audioLab.tremolo = Math.random() > 0.6 ? Math.round(4 + Math.random() * 16) : 0;
  state.audioLab.pan = Math.random() > 0.6 ? Number((0.5 + Math.random() * 5).toFixed(1)) : 0;
  state.audioLab.phase_flip = Math.random() > 0.82;
}

function rollRandomShredder() {
  state.shredder.deep_fry = Math.round(20 + Math.random() * 75);
  state.shredder.blur = Math.random() > 0.45 ? Math.round(12 + Math.random() * 48) : 0;
  const pix = Math.round(25 + Math.random() * 65);
  state.shredder.pixelate = pix;
  state.shredder.resolution = pix;
  state.shredder.fps_drop = Math.round(20 + Math.random() * 68);
  state.shredder.bitrate = Math.round(25 + Math.random() * 65);
  state.shredder.stretch = Math.random() > 0.55 ? Math.round(15 + Math.random() * 50) : 0;
  state.shredder.hue = Math.random() > 0.5 ? Math.round(20 + Math.random() * 320) : 0;
  state.shredder.glitch = Math.random() > 0.4 ? Math.round(20 + Math.random() * 65) : 0;
  state.shredder.invert = Math.random() > 0.84;
  state.shredder.flip = Math.random() > 0.88;
  syncVideoSharedFromShredder();
}

function bindAllEvents() {
  // Window drag & controls
  $("topbarDragArea").addEventListener("mousedown", (e) => {
    if (e.button !== 0) return;
    if (e.target.closest("button, select, input, .lang-pill-wrap")) return;
    if (window.pywebview && window.pywebview.api) {
      window.pywebview.api.start_window_drag();
    }
  });
  $("btnMinimize").addEventListener("click", () => window.pywebview.api.minimize_window());
  $("btnClose").addEventListener("click", async () => {
    await stopAllPreviews();
    window.pywebview.api.close_window();
  });

  // Global Shared Normal / Pro Mode Toggle (0ms instant switch + preserves all active buffs!)
  const setGlobalUiMode = async (mode) => {
    if (state.uiMode === mode) return;
    playClickSfx();
    state.uiMode = mode;
    stopAllPreviews();
    await syncLayoutMode(true);
  };
  $("btnGlobalNormal").addEventListener("click", () => setGlobalUiMode("normal"));
  $("btnGlobalPro").addEventListener("click", () => setGlobalUiMode("pro"));

  // Domain Tabs (AUDIO | VIDEO — zero window resize or coordinate jump!)
  $("tabDomainAudio").addEventListener("click", async () => {
    if (state.activeDomain === "audio") return;
    playClickSfx();
    await stopShredDynamicPreview(true);
    state.activeDomain = "audio";
    await syncLayoutMode(false);
  });
  $("tabDomainVideo").addEventListener("click", async () => {
    if (state.activeDomain === "video") return;
    playClickSfx();
    stopAudioPreview();
    state.activeDomain = "video";
    await syncLayoutMode(false);
  });

  // Mouse wheel horizontal scrolling on Buff Capsules Strip
  $("buffCapsules").addEventListener("wheel", (e) => {
    if (e.deltaY !== 0) {
      e.preventDefault();
      $("buffCapsules").scrollLeft += e.deltaY;
    }
  }, { passive: false });

  // Speech bubble click
  $("speechBox").addEventListener("click", () => {
    playClickSfx();
    const pool = t("quotes.idle", []);
    const cur = $("speechText").textContent;
    const next = pool.filter((q) => q !== cur);
    setBubble(pickRandom(next.length ? next : pool));
  });

  // Language switchers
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

  // Dropzone & Built-in Demo Clip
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

  // Reverse Switch
  $("toggleReverse").addEventListener("click", () => {
    playClickSfx();
    state.reverseAudio = !state.reverseAudio;
    $("toggleReverse").classList.toggle("on", state.reverseAudio);
    refreshBuffsAndMeter();
  });

  // Audio Subcategory Tabs
  document.querySelectorAll("#audioCatTabs .subcat-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      playClickSfx();
      state.activeAudioCat = btn.dataset.cat;
      renderAudioPresetsAndVault();
    });
  });

  // 4 Quick Ruin Tier Buttons (only pushes the 3 continuous sliders above!)
  document.querySelectorAll("#quickTierRow .quick-tier-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      playClickSfx();
      const preset = QUICK_TIERS[btn.dataset.tier];
      if (!preset) return;
      Object.assign(state.quickRuin, preset);
      onQuickRuinUserEdit();
    });
  });

  // Collapsible Advanced Drawers in Pro Mode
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

  // Previews: Normal 3s, Audio Lab 3s, Shredder 3s Dynamic
  $("btnNormalPreview3s").addEventListener("click", handleNormalPreview3sClick);
  $("btnCloseNormalPreview").addEventListener("click", closeNormalPreviewModal);
  $("normalPreviewModal").addEventListener("click", (e) => {
    if (e.target === $("normalPreviewModal")) closeNormalPreviewModal();
  });

  $("btnPreview3s").addEventListener("click", () => toggleAudioOnlyPreview3s(false));
  $("previewVolSlider").addEventListener("input", (e) => {
    const pct = Number(e.target.value);
    state.previewVolume = pct / 100;
    $("previewVolText").textContent = `${pct}%`;
    $("previewAudioEl").volume = state.previewVolume;
    $("normalPreviewVideo").volume = state.previewVolume;
  });

  $("btnShredPreview3s").addEventListener("click", toggleShredDynamicPreview3s);

  // Audio Lab Random / Reset / Save (with guaranteed feedback even when at default!)
  $("btnAudioRandom").addEventListener("click", () => {
    playClickSfx();
    stopAudioPreview();
    rollRandomAudioLab();
    syncAllSliders();
    onAudioLabUserEdit();
    showToast(t("warnings.params_randomized"));
  });
  $("btnAudioReset").addEventListener("click", () => {
    playClickSfx();
    stopAudioPreview();
    const hadAny = isAudioLabDirty() || state.audioSource !== "none" || Boolean(state.selectedPresetId) || Boolean(state.selectedCustomAudioId);
    Object.assign(state.audioLab, state.defaults.audio_lab);
    state.selectedPresetId = null;
    state.selectedCustomAudioId = null;
    state.audioSource = "none";
    syncAllSliders();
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

  // Video Quick & Shredder Random / Reset / Save (unified video state + guaranteed feedback!)
  $("btnQuickVideoRandom").addEventListener("click", () => {
    playClickSfx();
    Object.assign(state.shredder, state.defaults.shredder);
    state.quickRuin.deep_fry = Math.round(20 + Math.random() * 72);
    state.quickRuin.blur = Math.random() > 0.45 ? Math.round(12 + Math.random() * 52) : 0;
    state.quickRuin.pixelate = Math.round(22 + Math.random() * 68);
    onQuickRuinUserEdit();
  });

  $("btnVideoRandom").addEventListener("click", async () => {
    playClickSfx();
    if (state.isShredDynamicPlaying) {
      await stopShredDynamicPreview(true);
    }
    rollRandomShredder();
    state.selectedCustomVideoId = null;
    recomputeVideoSource("shredder");
    syncAllSliders();
    renderVaultList("video");
    refreshBuffsAndMeter();
    scheduleVideoFramePreview(true);
    showToast(t("warnings.params_randomized"));
  });
  $("btnVideoReset").addEventListener("click", async () => {
    playClickSfx();
    const hadAny = isAnyVideoDirty() || state.videoSource !== "none" || Boolean(state.selectedCustomVideoId);
    await stopShredDynamicPreview(true);
    Object.assign(state.quickRuin, state.defaults.quick_ruin);
    Object.assign(state.shredder, state.defaults.shredder);
    state.selectedCustomVideoId = null;
    state.videoSource = "none";
    syncAllSliders();
    renderVaultList("video");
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

  // Hold for Original (works in BOTH static frame preview AND 3s dynamic video loop!)
  const setHoldOrig = (flag) => {
    state.holdingOriginal = flag;
    $("btnHoldOriginal").classList.toggle("active-playing", flag);
    if (!state.isShredDynamicPlaying) {
      const img = $("videoPreviewImg");
      if (flag && state.origFrameUrl) img.src = state.origFrameUrl;
      else if (!flag && state.ruinFrameUrl) img.src = state.ruinFrameUrl;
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

  // Mode-Aware `🎲 Blind Box` (Normal -> Normal Preset + Quick Ruin; Pro -> Audio Lab + Shredder — 100% Unified!)
  $("btnBlindBox").addEventListener("click", async () => {
    playClickSfx(true);
    await stopAllPreviews();
    const isPureAudio = Boolean(state.currentFile && state.currentFile.kind === "audio");
    state.reverseAudio = Math.random() < 0.28;
    $("toggleReverse").classList.toggle("on", state.reverseAudio);

    if (state.uiMode === "normal") {
      // Normal Blind Box: 1 Audio Preset + Quick Ruin sliders (synced to Shredder too!)
      const rp = pickRandom(state.presets);
      state.selectedPresetId = rp ? rp.id : "earrape";
      state.selectedCustomAudioId = null;
      state.activeAudioCat = rp ? rp.category : "boom";
      Object.assign(state.audioLab, state.defaults.audio_lab);
      state.audioSource = "preset";

      if (!isPureAudio) {
        Object.assign(state.shredder, state.defaults.shredder);
        state.quickRuin.deep_fry = Math.round(22 + Math.random() * 58);
        state.quickRuin.blur = Math.random() < 0.45 ? Math.round(14 + Math.random() * 42) : 0;
        state.quickRuin.pixelate = Math.round(22 + Math.random() * 58);
        syncVideoSharedFromQuick();
        state.selectedCustomVideoId = null;
        state.videoSource = "quick";
      } else {
        Object.assign(state.quickRuin, state.defaults.quick_ruin);
        Object.assign(state.shredder, state.defaults.shredder);
        state.videoSource = "none";
      }
      syncAllSliders();
      renderAudioPresetsAndVault();
      renderVaultList("video");
      refreshBuffsAndMeter();
    } else {
      // Pro Blind Box: Audio Lab sliders + Shredder sliders (synced to Quick Ruin too!)
      state.selectedPresetId = null;
      state.selectedCustomAudioId = null;
      rollRandomAudioLab();
      state.audioSource = "lab";

      if (!isPureAudio) {
        rollRandomShredder();
        state.selectedCustomVideoId = null;
        state.videoSource = "shredder";
      } else {
        Object.assign(state.quickRuin, state.defaults.quick_ruin);
        Object.assign(state.shredder, state.defaults.shredder);
        state.videoSource = "none";
      }
      syncAllSliders();
      renderAudioPresetsAndVault();
      renderVaultList("video");
      refreshBuffsAndMeter();
      drawOscilloscope();
      if (state.activeDomain === "video") {
        scheduleVideoFramePreview(true);
      }
    }
  });

  $("btnClearBuffs").addEventListener("click", () => {
    playClickSfx();
    clearAllActiveEffects();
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
      : { ...state.shredder, _vmode: hasProOnlyVideoParams() ? "shredder" : "quick" };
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
        }
      }
      $("saveRecipeOverlay").classList.add("hidden");
      renderAudioPresetsAndVault();
      renderVaultList("video");
      refreshBuffsAndMeter();
      showToast(t("app.save_btn") + " ✓");
    }
  });

  const handlePasteCodeClick = async () => {
    playClickSfx();
    const res = await window.pywebview.api.import_share_code("");
    if (res && res.ok) {
      state.recipes = res.recipes;
      renderAudioPresetsAndVault();
      renderVaultList("video");
      showToast(t("warnings.code_imported"));
    } else {
      showToast(t("warnings.code_invalid"));
    }
  };
  $("btnPasteAudioCode").addEventListener("click", handlePasteCodeClick);
  $("btnPasteVideoCode").addEventListener("click", handlePasteCodeClick);

  // Bottom Dock
  $("btnToggleSfx").addEventListener("click", async () => {
    state.settings.ui_sfx = !state.settings.ui_sfx;
    $("cfgUiSfx").checked = state.settings.ui_sfx;
    applyAppearance();
    if (state.settings.ui_sfx) playClickSfx();
    await window.pywebview.api.update_settings({ ui_sfx: state.settings.ui_sfx });
  });
  $("btnDetonate").addEventListener("click", triggerDetonation);
  $("btnAbortRender").addEventListener("click", () => {
    playClickSfx();
    window.pywebview.api.abort_detonation();
  });

  $("btnRevAudioOnly").addEventListener("click", () => {
    $("reverseWarnOverlay").classList.add("hidden");
    state.reverseVideoSync = false;
    $("cfgRevSyncVideo").checked = false;
    refreshBuffsAndMeter();
    triggerDetonation();
  });
  $("btnRevForceBoth").addEventListener("click", () => {
    $("reverseWarnOverlay").classList.add("hidden");
    if (state.currentFile) state.reverseForceApprovedForPath = state.currentFile.path;
    triggerDetonation();
  });

  // Completion View (Strictly 3 Main Buttons + Capsule Drag-Out / Copy)
  $("btnOpenOutFolder").addEventListener("click", () => {
    playClickSfx();
    if (state.lastOutputPath) window.pywebview.api.open_output_location(state.lastOutputPath);
  });
  $("btnStackBuff").addEventListener("click", async () => {
    playClickSfx();
    if (!state.lastOutputPath) return;
    const prevOut = state.lastOutputPath;
    const info = await window.pywebview.api.load_file_by_path(prevOut, false, false);
    if (info && info.ok) {
      state.previousIntermediatePath = prevOut;
      state.comboCount += 1;
      applyLoadedMedia(info, false);
      clearAllActiveEffects();
      $("doneOverlay").classList.add("hidden");
    }
  });
  $("btnDoneBack").addEventListener("click", () => {
    playClickSfx();
    $("doneOverlay").classList.add("hidden");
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
    if (e.button !== 0 || e.target.closest("#btnCopyOutputFile")) return;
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
    state.settings.theme = e.target.value;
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
  $("cfgRevSyncVideo").addEventListener("change", (e) => {
    state.reverseVideoSync = e.target.checked;
    refreshBuffsAndMeter();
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
      renderVaultList("video");
      showToast(`Imported +${res.added}`);
    }
  });
  $("btnClearRecipes").addEventListener("click", async () => {
    const res = await window.pywebview.api.clear_custom_recipes();
    if (res && res.ok) {
      state.recipes = res.recipes;
      state.selectedCustomAudioId = null;
      state.selectedCustomVideoId = null;
      if (state.audioSource === "custom") state.audioSource = "none";
      renderAudioPresetsAndVault();
      renderVaultList("video");
      refreshBuffsAndMeter();
    }
  });
  $("btnFactoryReset").addEventListener("click", async () => {
    const res = await window.pywebview.api.reset_all_settings();
    if (res && res.ok) {
      state.settings = res.settings;
      state.locale = res.locale;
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
      await closeNormalPreviewModal();
      $("settingsBackdrop").classList.add("hidden");
      $("avatarModal").classList.add("hidden");
      $("saveRecipeOverlay").classList.add("hidden");
      $("reverseWarnOverlay").classList.add("hidden");
      return;
    }

    if (inInput) return;

    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") {
      e.preventDefault();
      const res = await window.pywebview.api.paste_from_clipboard();
      if (res && res.mode === "recipe" && res.ok) {
        state.recipes = res.recipes;
        renderAudioPresetsAndVault();
        renderVaultList("video");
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
  $("topLangSelect").value = s.language;
  $("cfgLangSelect").value = s.language;
  $("cfgThemeSelect").value = s.theme;
  $("cfgScanlineSelect").value = s.scanline;
  $("cfgNicknameInput").value = s.nickname || "";
  $("cfgUiSfx").checked = Boolean(s.ui_sfx);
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
  state.stats = boot.stats;
  state.recipes = boot.recipes;
  state.locale = boot.locale;
  state.languages = boot.languages;
  state.presets = boot.presets;
  state.defaults = boot.defaults;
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
    $("avatarPlaceholder").classList.remove("hidden");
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
    $("cfgThemeSelect").value = th;
    $("cfgThemeSelect").dispatchEvent(new Event("change"));
  },
  setLang: (lc) => {
    $("topLangSelect").value = lc;
    $("topLangSelect").dispatchEvent(new Event("change"));
  },
  getDiagnosticSnapshot: () => ({
    defaultLang: state.settings.language,
    defaultTheme: state.settings.theme,
    hasNoBuiltinAvatarPhoto: $("avatarImg").classList.contains("hidden"),
    presetsCount: state.presets.length,
    has8BitRemnant: state.presets.some((p) => p.id.includes("bit8") || p.id.includes("8bit")),
    doneMainButtonsCount: document.querySelectorAll(".done-three-btns > button").length,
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

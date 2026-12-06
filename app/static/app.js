const form = document.getElementById("render-form");
const gifInput = document.getElementById("gif-input");
const testPatternButton = document.getElementById("test-pattern-button");
const orientationInput = document.getElementById("orientation-input");
const backgroundInput = document.getElementById("background-input");
const dpiInput = document.getElementById("dpi-input");
const densityInput = document.getElementById("density-input");
const densityValue = document.getElementById("density-value");
const sizeInput = document.getElementById("size-input");
const sizeValue = document.getElementById("size-value");
const ringInput = document.getElementById("ring-input");
const ringValue = document.getElementById("ring-value");
const blendInput = document.getElementById("blend-input");
const downloadJpgButton = document.getElementById("download-jpg-button");
const downloadPngButton = document.getElementById("download-png-button");
const previewCanvas = document.getElementById("preview-canvas");
const previewEmpty = document.getElementById("preview-empty");
const previewSurface = document.querySelector(".preview__surface");
const metaFrames = document.getElementById("meta-frames");
const metaSize = document.getElementById("meta-size");
const metaOutput = document.getElementById("meta-output");
const metaStatus = document.getElementById("meta-status");
const stillNote = document.getElementById("still-note");
const orientationSegments = Array.from(document.querySelectorAll("[data-orientation]"));
const backgroundSegments = Array.from(document.querySelectorAll("[data-background]"));
const blendSegments = Array.from(document.querySelectorAll("[data-blend]"));
const outputSegments = Array.from(document.querySelectorAll("[data-output]"));
const discPanel = document.getElementById("disc-panel");
const discPresetSelect = document.getElementById("disc-preset");
const discPresetNote = document.getElementById("disc-preset-note");
const discCheckButton = document.getElementById("disc-check-button");
const discCheckStatus = document.getElementById("disc-check-status");
const thresholdInput = document.getElementById("threshold-input");
const thresholdValue = document.getElementById("threshold-value");
const ditherInput = document.getElementById("dither-input");
const invertInput = document.getElementById("invert-input");
const discTrackButton = document.getElementById("disc-track-button");
const discStatus = document.getElementById("disc-status");
const discResult = document.getElementById("disc-result");
const discPreviewImage = document.getElementById("disc-preview-image");
const discResultNote = document.getElementById("disc-result-note");
const discRevealButton = document.getElementById("disc-reveal-button");
const burnButton = document.getElementById("burn-button");
const burnPanel = document.getElementById("burn-panel");
const burnBarFill = document.getElementById("burn-bar-fill");
const burnStatus = document.getElementById("burn-status");
let burnPoll = null;
const UNWRITABLE_TINT = "rgba(67, 179, 174, 0.38)";
const CONTROL_EXTENT = 1.1;
const RING_OUTER_EXTENT = 1.55;
const TEMPLATE_BURN_OUTER_MM = 58; // outer burn ring on static/disc-image-template.png

const state = {
  assetId: null,
  filename: "cd-gif-circle.gif",
  frameCount: 0,
  still: false,
  sourceWidth: 0,
  sourceHeight: 0,
  previewFrameUrls: [],
  fullFrameUrls: [],
  previewImages: [],
  fullImages: null,
  downloadUrl: null,
  output: "template",
  discPresets: [],
  discJobId: null,
};

function setStatus(message) {
  metaStatus.textContent = message;
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function normalizedDensity(density) {
  return clamp(density, -CONTROL_EXTENT, CONTROL_EXTENT);
}

function resolvedGuideColor(background) {
  return background === "white" ? "#c8c8c8" : "#4a4a4a";
}

function imageSizeMultiplier(adjust) {
  return 1.0 + (clamp(adjust, -CONTROL_EXTENT, CONTROL_EXTENT) * 0.2);
}

function ringPositionFraction(position) {
  const clamped = clamp(position, -CONTROL_EXTENT, RING_OUTER_EXTENT);
  return (clamped + 1) / 2;
}

function canvasBlendMode(blendMode) {
  return {
    normal: "source-over",
    multiply: "multiply",
    screen: "screen",
  }[blendMode] || "source-over";
}

function autoFrameScale(frameCount, marginScale, density) {
  const densityFactor = normalizedDensity(density);
  const targetFill = 0.94 + (densityFactor * 0.22);
  const count = Math.max(frameCount, 1);
  const numerator = targetFill * Math.PI * (1 - (2 * marginScale));
  const denominator = count + (targetFill * Math.PI);
  const normalized = numerator / denominator;
  return clamp(normalized, 0.065, 0.30);
}

function rotationFor(angle, orientation) {
  if (orientation === "upright") {
    return 0;
  }
  if (orientation === "radial-in") {
    return angle - 90;
  }
  return angle + 90;
}

function selectedPreset() {
  return state.discPresets.find((preset) => preset.id === discPresetSelect.value) || null;
}

function currentSettings() {
  const preset = state.output === "disc" ? selectedPreset() : null;
  return {
    output: preset ? "disc" : "template",
    still: state.still,
    preset,
    threshold: Number(thresholdInput.value),
    dither: ditherInput.checked,
    invert: invertInput.checked,
    orientation: orientationInput.value,
    background: backgroundInput.value,
    density: Number(densityInput.value),
    imageSizeAdjust: Number(sizeInput.value),
    ringPosition: Number(ringInput.value),
    blendMode: blendInput.value,
    diameterMm: 120,
    innerHoleMm: 15,
    startAngle: -90,
    marginScale: 0.008,
  };
}

function computeLayout(frameCount, settings, canvasPx) {
  const guideColor = resolvedGuideColor(settings.background);
  let frameScale = autoFrameScale(frameCount, settings.marginScale, settings.density);
  frameScale *= imageSizeMultiplier(settings.imageSizeAdjust);
  frameScale = clamp(frameScale, 0.065, 0.30);

  const holePx = Math.round((settings.innerHoleMm / settings.diameterMm) * canvasPx);
  const pxPerMm = canvasPx / settings.diameterMm;
  const marginPx = Math.round(canvasPx * settings.marginScale);
  // Print template: frames span hole edge to disc edge. Burnable disc: only the written ring.
  const innerLimitPx = settings.preset ? settings.preset.innerRadiusMm * pxPerMm : holePx / 2;
  const outerLimitPx = settings.preset ? settings.preset.writtenOuterRadiusMm * pxPerMm : canvasPx / 2;
  let frameBoxPx = Math.max(1, Math.round(canvasPx * frameScale));
  if (settings.preset) {
    frameBoxPx = Math.max(1, Math.min(frameBoxPx, Math.floor(outerLimitPx - innerLimitPx - (2 * marginPx))));
  }
  const centerPx = canvasPx / 2;
  const outerRadiusPx = outerLimitPx - marginPx - (frameBoxPx / 2);
  let innerRadiusPx = innerLimitPx + marginPx + (frameBoxPx / 2);
  if (innerRadiusPx > outerRadiusPx) {
    innerRadiusPx = outerRadiusPx;
  }
  const radiusPx = innerRadiusPx + ((outerRadiusPx - innerRadiusPx) * ringPositionFraction(settings.ringPosition));

  return {
    guideColor,
    frameScale,
    canvasPx,
    holePx,
    frameBoxPx,
    centerPx,
    radiusPx,
    pxPerMm,
    innerLimitPx,
    outerLimitPx,
  };
}

function setStill(still) {
  state.still = still;
  form.classList.toggle("is-still", still);
  stillNote.classList.toggle("is-hidden", !still);
}

function applySegmentState(segments, matcher) {
  segments.forEach((segment) => {
    const active = matcher(segment);
    segment.classList.toggle("is-active", active);
    segment.setAttribute("aria-pressed", String(active));
  });
}

function applyOrientation(nextOrientation) {
  orientationInput.value = nextOrientation;
  applySegmentState(orientationSegments, (segment) => segment.dataset.orientation === nextOrientation);
  renderPreview();
}

function applyBackground(nextBackground) {
  backgroundInput.value = nextBackground;
  applySegmentState(backgroundSegments, (segment) => segment.dataset.background === nextBackground);
  previewSurface.dataset.background = nextBackground;
  renderPreview();
}

function applyBlendMode(nextBlend) {
  blendInput.value = nextBlend;
  applySegmentState(blendSegments, (segment) => segment.dataset.blend === nextBlend);
  renderPreview();
}

function updateDensityLabel() {
  const density = Number(densityInput.value);
  if (density <= -0.45) {
    densityValue.textContent = "Open";
  } else if (density >= 0.45) {
    densityValue.textContent = "Tight";
  } else {
    densityValue.textContent = "Balanced";
  }
  renderPreview();
}

function updateSizeLabel() {
  const value = Number(sizeInput.value);
  if (value <= -0.45) {
    sizeValue.textContent = "Small";
  } else if (value >= 0.45) {
    sizeValue.textContent = "Large";
  } else {
    sizeValue.textContent = "Medium";
  }
  renderPreview();
}

function updateRingLabel() {
  const value = Number(ringInput.value);
  if (value <= -0.45) {
    ringValue.textContent = "Inner edge";
  } else if (value >= 1.2) {
    ringValue.textContent = "Beyond edge";
  } else if (value >= 0.45) {
    ringValue.textContent = "Outer edge";
  } else {
    ringValue.textContent = "Center";
  }
  renderPreview();
}

function revokeDownloadUrl() {
  if (state.downloadUrl) {
    URL.revokeObjectURL(state.downloadUrl);
    state.downloadUrl = null;
  }
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error(`Could not load frame: ${url}`));
    image.src = `${url}?t=${Date.now()}`;
  });
}

async function loadImages(urls) {
  return Promise.all(urls.map((url) => loadImage(url)));
}

async function ensureFullImagesLoaded() {
  if (state.fullImages) {
    return state.fullImages;
  }
  state.fullImages = await loadImages(state.fullFrameUrls);
  return state.fullImages;
}

function drawFramesToCanvas(canvas, images, settings, options = {}) {
  const ctx = canvas.getContext("2d");
  const layout = computeLayout(images.length, settings, canvas.width);
  const outerGuideRadius = (canvas.width / 2) - 2;
  const guideLineWidth = Math.max(2, Math.round(canvas.width * 0.003));
  const disc = settings.output === "disc";

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = settings.background;
  ctx.fillRect(0, 0, canvas.width, canvas.height);

  if (!disc) {
    ctx.strokeStyle = layout.guideColor;
    ctx.lineWidth = guideLineWidth;
    ctx.beginPath();
    ctx.arc(layout.centerPx, layout.centerPx, layout.holePx / 2, 0, Math.PI * 2);
    ctx.stroke();
  }

  if (settings.still) {
    // One picture: fit inside the full 120 mm disc square, centred (a square image fills it exactly).
    // On a burnable disc, shrink it so the template's burn edge (r 58 mm) meets this disc's outer burn edge,
    // e.g. DVD+R DL layer 0 stops at r 46.3 mm.
    const [image] = images;
    const discFit = settings.preset
      ? Math.min(1, settings.preset.writtenOuterRadiusMm / TEMPLATE_BURN_OUTER_MM)
      : 1;
    const scale = Math.min(canvas.width / image.width, canvas.height / image.height) * discFit;
    const drawWidth = image.width * scale;
    const drawHeight = image.height * scale;
    ctx.drawImage(image, (canvas.width - drawWidth) / 2, (canvas.height - drawHeight) / 2, drawWidth, drawHeight);
  }

  (settings.still ? [] : images).forEach((image, index) => {
    const angle = settings.startAngle + ((360 * index) / images.length);
    const theta = (angle * Math.PI) / 180;
    const rotate = (rotationFor(angle, settings.orientation) * Math.PI) / 180;
    const scale = Math.min(layout.frameBoxPx / image.width, layout.frameBoxPx / image.height);
    const drawWidth = image.width * scale;
    const drawHeight = image.height * scale;
    const x = layout.centerPx + (layout.radiusPx * Math.cos(theta));
    const y = layout.centerPx + (layout.radiusPx * Math.sin(theta));

    ctx.save();
    ctx.globalCompositeOperation = canvasBlendMode(settings.blendMode);
    ctx.translate(x, y);
    ctx.rotate(rotate);
    ctx.drawImage(image, -drawWidth / 2, -drawHeight / 2, drawWidth, drawHeight);
    ctx.restore();
  });

  if (disc) {
    if (!options.skipTone) {
      applyTone(ctx, canvas.width, canvas.height, settings);
    }
    if (!options.forExport) {
      drawUnwritableOverlay(ctx, layout, canvas.width, guideLineWidth);
    }
    return layout;
  }

  ctx.strokeStyle = layout.guideColor;
  ctx.lineWidth = guideLineWidth;
  ctx.beginPath();
  ctx.arc(layout.centerPx, layout.centerPx, outerGuideRadius, 0, Math.PI * 2);
  ctx.stroke();
  return layout;
}

// Two-tone conversion matching the disc's black/white recording patterns.
// Dark pixels (below the threshold) become black; Invert swaps the two after quantizing.
function applyTone(ctx, width, height, settings) {
  const image = ctx.getImageData(0, 0, width, height);
  const data = image.data;
  const threshold = settings.threshold;
  const count = width * height;
  const lum = new Float32Array(count);
  for (let i = 0, j = 0; i < count; i += 1, j += 4) {
    lum[i] = (0.2126 * data[j]) + (0.7152 * data[j + 1]) + (0.0722 * data[j + 2]);
  }
  if (settings.dither) {
    // Floyd-Steinberg error diffusion.
    for (let y = 0; y < height; y += 1) {
      for (let x = 0; x < width; x += 1) {
        const i = (y * width) + x;
        const old = lum[i];
        const value = old < threshold ? 0 : 255;
        const error = old - value;
        lum[i] = value;
        if (x + 1 < width) lum[i + 1] += error * (7 / 16);
        if (y + 1 < height) {
          if (x > 0) lum[i + width - 1] += error * (3 / 16);
          lum[i + width] += error * (5 / 16);
          if (x + 1 < width) lum[i + width + 1] += error * (1 / 16);
        }
      }
    }
  }
  for (let i = 0, j = 0; i < count; i += 1, j += 4) {
    let value = lum[i] < threshold ? 0 : 255;
    if (settings.invert) value = 255 - value;
    data[j] = value;
    data[j + 1] = value;
    data[j + 2] = value;
    data[j + 3] = 255;
  }
  ctx.putImageData(image, 0, 0);
}

function drawUnwritableOverlay(ctx, layout, size, lineWidth) {
  const c = layout.centerPx;
  ctx.save();
  ctx.fillStyle = UNWRITABLE_TINT;
  ctx.beginPath();
  ctx.rect(0, 0, size, size);
  ctx.arc(c, c, layout.outerLimitPx, 0, Math.PI * 2);
  ctx.fill("evenodd");
  ctx.beginPath();
  ctx.arc(c, c, layout.innerLimitPx, 0, Math.PI * 2);
  ctx.fill();
  ctx.strokeStyle = "#2a7a76";
  ctx.lineWidth = Math.max(1, lineWidth / 2);
  ctx.setLineDash([lineWidth * 3, lineWidth * 2]);
  [layout.innerLimitPx, layout.outerLimitPx].forEach((radius) => {
    ctx.beginPath();
    ctx.arc(c, c, radius, 0, Math.PI * 2);
    ctx.stroke();
  });
  ctx.setLineDash([]);
  ctx.beginPath();
  ctx.arc(c, c, layout.holePx / 2, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
}

// Disc source image: drawn at full disc scale, cropped to +/- the written outer radius
// (DiscImageStudio maps the image's half-width to that radius), then made two-tone.
async function renderDiscSource(images, settings, dpi) {
  const fullPx = Math.round((settings.diameterMm / 25.4) * dpi);
  const full = document.createElement("canvas");
  full.width = fullPx;
  full.height = fullPx;
  drawFramesToCanvas(full, images, settings, { forExport: true, skipTone: true });
  const side = Math.round((2 * settings.preset.imageRadiusMm / settings.diameterMm) * fullPx);
  const offset = Math.round((fullPx - side) / 2);
  const cropped = document.createElement("canvas");
  cropped.width = side;
  cropped.height = side;
  const ctx = cropped.getContext("2d");
  ctx.drawImage(full, offset, offset, side, side, 0, 0, side, side);
  applyTone(ctx, side, side, settings);
  return cropped;
}

function canvasToBlob(canvas, mimeType, quality) {
  return new Promise((resolve, reject) => {
    canvas.toBlob((result) => {
      if (result) {
        resolve(result);
      } else {
        reject(new Error("Could not create the image."));
      }
    }, mimeType, quality);
  });
}

function renderPreview() {
  if (!state.previewImages.length || !state.frameCount) {
    previewCanvas.classList.add("is-hidden");
    previewEmpty.classList.remove("is-hidden");
    return;
  }

  const cssWidth = Math.max(420, Math.floor(previewSurface.clientWidth - 64));
  const ratio = window.devicePixelRatio || 1;
  previewCanvas.width = Math.floor(cssWidth * ratio);
  previewCanvas.height = Math.floor(cssWidth * ratio);

  drawFramesToCanvas(previewCanvas, state.previewImages, currentSettings());
  previewCanvas.classList.remove("is-hidden");
  previewEmpty.classList.add("is-hidden");
}

function suggestedFilename() {
  const stem = state.filename.replace(/\.[^.]+$/, "") || "cd-gif-circle";
  return stem;
}

function setDownloadButtonsDisabled(disabled) {
  downloadJpgButton.disabled = disabled;
  downloadPngButton.disabled = disabled;
}

async function inspectGif(file) {
  const data = new FormData();
  data.append("gif", file);
  data.append("orientation", orientationInput.value);
  data.append("background", backgroundInput.value);
  data.append("density", densityInput.value);
  data.append("image_size_adjust", sizeInput.value);
  data.append("ring_position", ringInput.value);
  data.append("blend_mode", blendInput.value);

  const response = await fetch("/api/inspect", {
    method: "POST",
    body: data,
  });
  const payload = await response.json();
  if (!response.ok || !payload.ok) {
    throw new Error(payload.error || "Could not read the image.");
  }

  revokeDownloadUrl();
  state.assetId = payload.asset_id;
  state.filename = payload.filename;
  state.frameCount = payload.frame_count;
  setStill(Boolean(payload.still));
  state.sourceWidth = payload.width;
  state.sourceHeight = payload.height;
  state.previewFrameUrls = payload.preview_frame_urls;
  state.fullFrameUrls = payload.full_frame_urls;
  state.previewImages = await loadImages(payload.preview_frame_urls);
  state.fullImages = null;

  metaFrames.textContent = state.still ? "Still image" : `${payload.frame_count}`;
  metaSize.textContent = `${payload.width} x ${payload.height}px`;
  metaOutput.textContent = "Live preview ready";
  setStatus("Preview ready");
  renderPreview();
}

orientationSegments.forEach((segment) => {
  segment.addEventListener("click", () => applyOrientation(segment.dataset.orientation));
});

backgroundSegments.forEach((segment) => {
  segment.addEventListener("click", () => applyBackground(segment.dataset.background));
});

blendSegments.forEach((segment) => {
  segment.addEventListener("click", () => applyBlendMode(segment.dataset.blend));
});

densityInput.addEventListener("input", updateDensityLabel);
sizeInput.addEventListener("input", updateSizeLabel);
ringInput.addEventListener("input", updateRingLabel);
window.addEventListener("resize", renderPreview);

gifInput.addEventListener("change", async () => {
  const [file] = gifInput.files;
  if (!file) {
    revokeDownloadUrl();
    state.assetId = null;
    state.frameCount = 0;
    setStill(false);
    state.previewImages = [];
    state.fullImages = null;
    metaFrames.textContent = "-";
    metaSize.textContent = "-";
    metaOutput.textContent = "-";
    setStatus("Waiting for an image");
    renderPreview();
    return;
  }

  setStatus("Preparing live preview...");
  try {
    await inspectGif(file);
  } catch (error) {
    setStatus(error.message);
  }
});

testPatternButton.addEventListener("click", async () => {
  testPatternButton.disabled = true;
  try {
    const response = await fetch("/static/test-pattern.png");
    if (!response.ok) throw new Error("Could not load the test pattern.");
    const selection = new DataTransfer();
    selection.items.add(new File([await response.blob()], "test-pattern.png", { type: "image/png" }));
    gifInput.files = selection.files;
    gifInput.dispatchEvent(new Event("change"));
  } catch (error) {
    setStatus(error.message);
  } finally {
    testPatternButton.disabled = false;
  }
});

async function downloadExport(format) {
  if (!state.assetId) {
    setStatus("Choose an image first.");
    return;
  }

  setDownloadButtonsDisabled(true);
  setStatus(`Rendering and downloading ${format.toUpperCase()}...`);

  try {
    const images = await ensureFullImagesLoaded();
    const settings = currentSettings();
    let exportCanvas;
    if (settings.output === "disc") {
      exportCanvas = await renderDiscSource(images, settings, Number(dpiInput.value || 600));
    } else {
      exportCanvas = document.createElement("canvas");
      exportCanvas.width = Math.round((settings.diameterMm / 25.4) * Number(dpiInput.value || 600));
      exportCanvas.height = exportCanvas.width;
      drawFramesToCanvas(exportCanvas, images, settings);
    }

    const mimeType = format === "png" ? "image/png" : "image/jpeg";
    const quality = format === "png" ? undefined : 0.96;
    const blob = await new Promise((resolve, reject) => {
      exportCanvas.toBlob(
        (result) => {
          if (result) {
            resolve(result);
          } else {
            reject(new Error(`Could not create ${format.toUpperCase()}.`));
          }
        },
        mimeType,
        quality,
      );
    });

    revokeDownloadUrl();
    state.downloadUrl = URL.createObjectURL(blob);
    const downloadLink = document.createElement("a");
    downloadLink.href = state.downloadUrl;
    downloadLink.download = `${suggestedFilename()}.${format}`;
    downloadLink.click();

    metaOutput.textContent = `${exportCanvas.width} x ${exportCanvas.height}px at ${dpiInput.value || 600} DPI`;
    setStatus(`${format.toUpperCase()} downloaded`);
  } catch (error) {
    setStatus(error.message);
  } finally {
    setDownloadButtonsDisabled(false);
  }
}

downloadJpgButton.addEventListener("click", () => {
  downloadExport("jpg");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  await downloadExport("png");
});

function applyOutput(nextOutput) {
  state.output = nextOutput;
  applySegmentState(outputSegments, (segment) => segment.dataset.output === nextOutput);
  discPanel.classList.toggle("is-hidden", nextOutput !== "disc");
  if (nextOutput === "disc" && !state.discPresets.length) {
    loadDiscPresets();
  }
  renderPreview();
}

function describePreset() {
  const preset = selectedPreset();
  if (!preset) {
    discPresetNote.textContent = "No disc presets found.";
    return;
  }
  const band = `Writes ${preset.innerRadiusMm.toFixed(2)}–${preset.writtenOuterRadiusMm.toFixed(2)} mm.`;
  const flag = preset.warning
    || (preset.calibrated ? "Measured on a specific drive and disc pack." : "Trial preset. Check the result with the test pattern.");
  discPresetNote.textContent = `${band} ${flag} ${preset.status || ""}`.trim();
  discPresetNote.classList.toggle("is-warning", !preset.calibrated || Boolean(preset.warning));
}

async function loadDiscPresets() {
  try {
    const response = await fetch("/api/disc-presets");
    const payload = await response.json();
    if (!payload.ok) {
      throw new Error(payload.error || "Could not load disc presets.");
    }
    state.discPresets = payload.presets;
    discPresetSelect.innerHTML = "";
    const groups = { cd: "CD-R", dvd: "DVD", "dvd-dl": "DVD dual layer" };
    Object.entries(groups).forEach(([kind, label]) => {
      const items = payload.presets.filter((preset) => preset.kind === kind);
      if (!items.length) return;
      const group = document.createElement("optgroup");
      group.label = label;
      items.forEach((preset) => {
        const option = document.createElement("option");
        option.value = preset.id;
        option.textContent = preset.label;
        group.append(option);
      });
      discPresetSelect.append(group);
    });
    if (payload.burn && ["running", "waiting"].includes(payload.burn.state)) {
      state.discJobId = payload.burn.job_id;
      discResult.classList.remove("is-hidden");
      startBurnPolling();
    }
    describePreset();
    if (!payload.output_ok) {
      discStatus.textContent = "The output folder is unavailable. Run Setup Disc Animation Maker.command.";
      discStatus.classList.add("is-warning");
    } else if (!payload.cli_found) {
      discStatus.textContent = "Run Setup Disc Animation Maker.command to install the disc encoder, then reload this page.";
      discStatus.classList.add("is-warning");
    }
    renderPreview();
  } catch (error) {
    discPresetNote.textContent = error.message;
    discPresetNote.classList.add("is-warning");
  }
}

async function makeDiscTrack() {
  const settings = currentSettings();
  if (!state.assetId) {
    discStatus.textContent = "Choose an image first.";
    return;
  }
  if (!settings.preset) {
    discStatus.textContent = "Choose a disc calibration first.";
    return;
  }
  discTrackButton.disabled = true;
  discStatus.classList.remove("is-warning");
  discStatus.textContent = "Rendering the black-and-white disc image...";
  try {
    const images = await ensureFullImagesLoaded();
    const source = await renderDiscSource(images, settings, Number(dpiInput.value || 600));
    const blob = await canvasToBlob(source, "image/png");
    const data = new FormData();
    data.append("image", blob, "disc-source.png");
    data.append("preset_id", settings.preset.id);
    data.append("source_name", state.filename);
    discStatus.textContent = settings.preset.kind === "cd"
      ? "Building the CD track and its decoded preview (about a minute)..."
      : "Building the DVD image (1-3 minutes)...";
    const response = await fetch("/api/disc-track", { method: "POST", body: data });
    const payload = await response.json();
    if (!response.ok || !payload.ok) {
      throw new Error(payload.error || "Could not build the disc track.");
    }
    state.discJobId = payload.job_id;
    discPreviewImage.src = `${payload.preview_url}?t=${Date.now()}`;
    discResultNote.textContent = payload.preset.kind === "cd"
      ? `Decoded back from the generated track (${payload.preset.label}). Ready to burn.`
      : `The two-tone picture encoded into the DVD image (${payload.preset.label}). Ready to burn.`;
    burnPanel.classList.add("is-hidden");
    burnButton.disabled = false;
    discResult.classList.remove("is-hidden");
    discStatus.textContent = "Disc image ready.";
  } catch (error) {
    discStatus.textContent = error.message;
    discStatus.classList.add("is-warning");
  } finally {
    discTrackButton.disabled = false;
  }
}

async function checkDisc(data) {
  const response = await fetch("/api/disc-check", { method: "POST", body: data });
  const checked = await response.json();
  if (!checked.ok || !checked.check.ok) {
    throw new Error(checked.error || checked.check?.message || "Could not check the disc.");
  }
  return checked.check;
}

async function checkInsertedDisc() {
  const preset = selectedPreset();
  if (!preset) return;
  discCheckButton.disabled = true;
  discCheckStatus.classList.remove("is-warning");
  discCheckStatus.textContent = "Checking the disc. Nothing will be written.";
  try {
    const data = new FormData();
    data.append("preset_id", preset.id);
    const disc = await checkDisc(data);
    if (selectedPreset()?.id !== preset.id) return;
    const media = [disc.mediaType, disc.manufacturer, disc.mediaCode].filter(Boolean).join(" · ");
    const note = disc.willErase
      ? "Burning will erase this disc first."
      : "The blank matches the preset's media checks. Use a test burn to check calibration.";
    discCheckStatus.textContent = media + ". " + note;
  } catch (error) {
    if (selectedPreset()?.id !== preset.id) return;
    discCheckStatus.classList.add("is-warning");
    discCheckStatus.textContent = error.message;
  } finally {
    discCheckButton.disabled = false;
  }
}

function showBurn(st) {
  state.burnState = st.state;
  burnPanel.classList.remove("is-hidden");
  burnBarFill.style.width = `${st.percent || 0}%`;
  burnStatus.textContent = st.message || st.state;
  burnStatus.classList.toggle("is-warning", st.state === "failed" || st.state === "waiting");
}

function startBurnPolling() {
  burnButton.disabled = true;
  discTrackButton.disabled = true;
  clearInterval(burnPoll);
  burnPoll = setInterval(async () => {
    try {
      const st = await (await fetch("/api/burn-status")).json();
      showBurn(st);
      if (!["running", "waiting"].includes(st.state)) {
        clearInterval(burnPoll);
        burnButton.disabled = false;
        discTrackButton.disabled = false;
      }
    } catch (error) {
      burnStatus.textContent = "Lost contact with the app; the burn continues. Reload the page to check.";
    }
  }, 2000);
}

async function burnDisc() {
  if (!state.discJobId) return;
  burnButton.disabled = true;
  showBurn({ state: "running", message: "Checking the disc in the burner...", percent: 0 });
  try {
    const data = new FormData();
    data.append("job_id", state.discJobId);
    const c = await checkDisc(data);
    const erase = c.willErase ? "\n\nThis ERASES everything on the disc first." : "";
    const question = `Burn onto the ${c.mediaType} (${c.manufacturer}) in the drive?\n`
      + `About ${c.minutes} minutes; leave the drive alone until it ejects.${erase}`;
    if (!window.confirm(question)) {
      showBurn({ state: "idle", message: "Cancelled. Nothing was written.", percent: 0 });
      burnButton.disabled = false;
      return;
    }
    data.append("confirm", "yes");
    if (c.willErase) data.append("erase", "yes");
    const started = await (await fetch("/api/burn", { method: "POST", body: data })).json();
    if (!started.ok) throw new Error(started.error || "Could not start the burn.");
    showBurn(started);
    startBurnPolling();
  } catch (error) {
    showBurn({ state: "failed", message: error.message, percent: 0 });
    burnButton.disabled = false;
  }
}

async function revealDiscTrack() {
  if (!state.discJobId) return;
  const data = new FormData();
  data.append("job_id", state.discJobId);
  await fetch("/api/reveal", { method: "POST", body: data });
}

outputSegments.forEach((segment) => {
  segment.addEventListener("click", () => applyOutput(segment.dataset.output));
});
discPresetSelect.addEventListener("change", () => {
  describePreset();
  discCheckStatus.textContent = "";
  if (!["running", "waiting"].includes(state.burnState)) {
    discResult.classList.add("is-hidden");
    burnPanel.classList.add("is-hidden");
    state.discJobId = null;
    discStatus.classList.remove("is-warning");
    discStatus.textContent = "The clear ring shows where the picture will be written.";
  }
  renderPreview();
});
thresholdInput.addEventListener("input", () => {
  thresholdValue.textContent = thresholdInput.value;
  renderPreview();
});
ditherInput.addEventListener("change", renderPreview);
invertInput.addEventListener("change", renderPreview);
discCheckButton.addEventListener("click", checkInsertedDisc);
discTrackButton.addEventListener("click", makeDiscTrack);
discRevealButton.addEventListener("click", revealDiscTrack);
burnButton.addEventListener("click", burnDisc);

applyOrientation("radial-in");
applyBackground("white");
applyBlendMode("normal");
updateDensityLabel();
updateSizeLabel();
updateRingLabel();

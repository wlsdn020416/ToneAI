// 서버 없이 파일로 열었거나 주소에 ?mock 이 있으면 mock 결과 사용
const USE_MOCK = location.protocol === "file:" || new URLSearchParams(location.search).has("mock");
const API_BASE = "";

const seasons = {
  spring_warm: ["봄 웜", "#ed947a"],
  summer_cool: ["여름 쿨", "#ad9acb"],
  autumn_warm: ["가을 웜", "#bd8549"],
  winter_cool: ["겨울 쿨", "#567da7"]
};
const toneNames = {
  spring_light: "봄 웜 라이트",
  spring_bright: "봄 웜 브라이트",
  spring_true: "봄 웜 트루",
  summer_light: "여름 쿨 라이트",
  summer_true: "여름 쿨 트루",
  summer_mute: "여름 쿨 뮤트",
  autumn_mute: "가을 웜 뮤트",
  autumn_true: "가을 웜 트루",
  autumn_deep: "가을 웜 딥",
  winter_true: "겨울 쿨 트루",
  winter_bright: "겨울 쿨 브라이트",
  winter_deep: "겨울 쿨 딥"
};
const parts = { skin: "피부", hair: "머리", eyes: "눈", lips: "입술" };
const traits = { undertone: "언더톤", lightness: "명도", chroma: "채도", contrast: "대비" };
const labels = {
  warm: "웜", cool: "쿨", neutral: "뉴트럴",
  low: "낮음", medium: "중간", high: "높음"
};
const groups = { best: "베스트", worst: "워스트", lip: "립", hair: "헤어" };
const $ = selector => document.querySelector(selector);
const input = $("#drop input");
const whitePaper = $("#white-paper");
const drop = $("#drop");
const preview = $("#preview");
let selectedFile;
let photoUrl;

function show(id) {
  for (const section of document.querySelectorAll("section")) {
    section.hidden = section.id !== id;
  }
  window.scrollTo(0, 0);
}

function setExplanation(explanation) {
  const text = typeof explanation === "string" ? explanation.trim() : "";
  const paragraph = $("#explanation-text");
  paragraph.replaceChildren();
  let offset = 0;
  for (const match of text.matchAll(/\((#[0-9A-F]{6})\)/g)) {
    paragraph.append(text.slice(offset, match.index));
    const hex = match[1];
    const label = append(paragraph, "span", "", "color-label");
    const chip = append(label, "span", "", "color-chip");
    chip.style.backgroundColor = hex;
    chip.title = hex;
    chip.setAttribute("role", "img");
    chip.setAttribute("aria-label", hex);
    label.append(hex);
    offset = match.index + match[0].length;
  }
  paragraph.append(text.slice(offset));
  $("#explanation").hidden = text === "";
}

function clearPhoto() {
  resetCloth();
  selectedFile = null;
  setExplanation();
  input.value = "";
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = null;
  preview.removeAttribute("src");
  $("#photo").removeAttribute("src");
  preview.hidden = true;
  $("#start").hidden = true;
  $("#pick").textContent = "사진 선택하기";
  $("#error").textContent = "";
}

async function selectPhoto(file) {
  if (!file) return;
  clearPhoto();
  if (!["image/jpeg", "image/png"].includes(file.type) || file.size > 10 * 1024 * 1024) {
    $("#error").textContent = "10MB 이하의 JPG 또는 PNG 사진을 선택해 주세요.";
    return;
  }
  const url = URL.createObjectURL(file);
  photoUrl = url;
  preview.src = url;
  try {
    await preview.decode();
  } catch {
    if (url !== photoUrl) return;
    clearPhoto();
    $("#error").textContent = "사진을 읽을 수 없습니다. 다른 사진을 선택해 주세요.";
    return;
  }
  if (url !== photoUrl) return;
  selectedFile = file;
  preview.hidden = false;
  $("#start").hidden = false;
  $("#pick").textContent = "사진 변경하기";
}

input.onchange = () => selectPhoto(input.files[0]);
drop.ondragover = event => {
  event.preventDefault();
  drop.classList.add("active");
};
drop.ondragleave = () => drop.classList.remove("active");
drop.ondrop = event => {
  event.preventDefault();
  drop.classList.remove("active");
  selectPhoto(event.dataTransfer.files[0]);
};

async function analyze(file, hasWhitePaper) {
  if (USE_MOCK) {
    const response = await fetch("mock/result.json");
    await new Promise(resolve => setTimeout(resolve, 1500));
    return response.json();
  }
  const body = new FormData();
  body.append("image", file);
  if (hasWhitePaper) body.append("white_paper", "true");
  const response = await fetch(API_BASE + "/api/analyze", { method: "POST", body });
  return response.json();
}

function append(parent, tag, text = "", className = "") {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  parent.append(element);
  return element;
}

// sRGB와 D65 기준 CIE Lab 사이의 변환
function linear(channel) {
  const v = channel / 255;
  return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
}

function gamma(v) {
  return 255 * (v <= .0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - .055);
}

function labCurve(v) {
  return v > (6 / 29) ** 3 ? Math.cbrt(v) : v * 841 / 108 + 4 / 29;
}

function inverseCurve(v) {
  return v > 6 / 29 ? v ** 3 : (v - 4 / 29) * 108 / 841;
}

function luminance(r, g, b) {
  return labCurve(.2126729 * r + .7151522 * g + .072175 * b);
}

function targetLab(hex) {
  const [r, g, b] = hex.slice(1).match(/../g).map(pair => linear(parseInt(pair, 16)));
  const x = labCurve((.4124564 * r + .3575761 * g + .1804375 * b) / .95047);
  const y = luminance(r, g, b);
  const z = labCurve((.0193339 * r + .119192 * g + .9503041 * b) / 1.08883);
  return [116 * y - 16, 500 * (x - y), 200 * (y - z)];
}

// 같은 a*, b*에서 명도별 RGB를 미리 계산한다. Uint8ClampedArray가 색역을 자른다.
function shadeTable(a, b) {
  const table = new Uint8ClampedArray(1001 * 3);
  for (let i = 0; i <= 1000; i++) {
    const fy = (i / 10 + 16) / 116;
    const x = .95047 * inverseCurve(fy + a / 500);
    const y = inverseCurve(fy);
    const z = 1.08883 * inverseCurve(fy - b / 200);
    table[i * 3] = gamma(3.2404542 * x - 1.5371385 * y - .4985314 * z);
    table[i * 3 + 1] = gamma(-.969266 * x + 1.8760108 * y + .041556 * z);
    table[i * 3 + 2] = gamma(.0556434 * x - .2040259 * y + 1.0572252 * z);
  }
  return table;
}

async function clothMask(file, signal) {
  const mask = document.createElement("canvas");
  if (USE_MOCK) {
    const scale = Math.min(1, 1024 / Math.max(preview.naturalWidth, preview.naturalHeight));
    mask.width = Math.max(1, Math.round(preview.naturalWidth * scale));
    mask.height = Math.max(1, Math.round(preview.naturalHeight * scale));
    const ctx = mask.getContext("2d");
    ctx.fillStyle = "white";
    ctx.fillRect(0, Math.floor(mask.height * .6), mask.width, mask.height);
    return mask;
  }
  const body = new FormData();
  body.append("image", file);
  const response = await fetch(API_BASE + "/api/cloth-mask", { method: "POST", body, signal });
  if (!response.ok) return null;
  const data = await response.json();
  if (!data.ok || !data.mask?.startsWith("data:image/png;base64,")) return null;
  const image = new Image();
  image.src = data.mask;
  await image.decode();
  mask.width = image.naturalWidth;
  mask.height = image.naturalHeight;
  mask.getContext("2d").drawImage(image, 0, 0);
  return mask;
}

function createPainter(mask) {
  const canvas = $("#tinted");
  const { width, height } = mask;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  const hard = mask.getContext("2d").getImageData(0, 0, width, height).data;
  ctx.fillStyle = "black";
  ctx.fillRect(0, 0, width, height);
  ctx.filter = "blur(2px)";
  ctx.drawImage(mask, 0, 0);
  ctx.filter = "none";
  const pixels = ctx.getImageData(0, 0, width, height);
  const rgba = pixels.data;
  ctx.clearRect(0, 0, width, height);
  ctx.drawImage(preview, 0, 0, width, height);
  const src = ctx.getImageData(0, 0, width, height).data;
  const light = new Float32Array(width * height);
  let total = 0;
  let count = 0;
  for (let i = 0; i < rgba.length; i += 4) {
    // 원본 위에 옷 영역만 합성하고 경계 안쪽에서 투명도를 조절한다.
    rgba[i + 3] = hard[i] ? rgba[i] * src[i + 3] / 255 : 0;
    if (!rgba[i + 3]) continue;
    const y = luminance(linear(src[i]), linear(src[i + 1]), linear(src[i + 2]));
    light[i / 4] = 116 * y - 16;
    total += light[i / 4];
    count++;
  }
  if (!count) return null;
  const mean = total / count;
  return hex => {
    const [l, a, b] = targetLab(hex);
    const table = shadeTable(a, b);
    for (let i = 0; i < rgba.length; i += 4) {
      if (!rgba[i + 3]) continue;
      const level = Math.max(0, Math.min(100, l + light[i / 4] - mean));
      const j = Math.round(level * 10) * 3;
      rgba[i] = table[j];
      rgba[i + 1] = table[j + 1];
      rgba[i + 2] = table[j + 2];
    }
    ctx.putImageData(pixels, 0, 0);
  };
}

let maskRequest;
let paint;
function resetCloth() {
  maskRequest?.abort();
  paint = null;
  $("#cloth").classList.remove("ready");
  $("#tinted").hidden = true;
  $("#original").hidden = true;
  $("#original").setAttribute("aria-pressed", "false");
  $("#mask-status").hidden = true;
}

$("#original").onclick = () => {
  const canvas = $("#tinted");
  canvas.hidden = !canvas.hidden;
  $("#original").setAttribute("aria-pressed", String(canvas.hidden));
};

async function startCloth(file) {
  resetCloth();
  if (USE_MOCK && !new URLSearchParams(location.search).has("mock")) return;
  maskRequest = new AbortController();
  const { signal } = maskRequest;
  $("#mask-status").hidden = false;
  try {
    const mask = await clothMask(file, signal);
    if (signal.aborted || !mask) return;
    paint = createPainter(mask);
    if (!paint) return;
    paint($("output").textContent);
    $("#cloth").classList.add("ready");
    $("#tinted").hidden = false;
    $("#original").hidden = false;
  } catch {
    // 마스크 없이도 기존 색 띠를 계속 사용할 수 있다.
    if (!signal.aborted) resetCloth();
  } finally {
    if (!signal.aborted) $("#mask-status").hidden = true;
  }
}

function selectColor(button) {
  const previous = $("#palettes [aria-pressed=true]");
  if (previous) previous.setAttribute("aria-pressed", "false");
  button.setAttribute("aria-pressed", "true");
  $("#cloth").style.backgroundColor = button.title;
  $("output").textContent = button.title;
  paint?.(button.title);
}

function addScore(container, name, color, score) {
  const row = append(container, "div", name, "row");
  const track = append(row, "div", "", "track");
  const bar = append(track, "div");
  bar.style.width = score * 100 + "%";
  bar.style.backgroundColor = color;
  append(row, "span", Math.round(score * 1000) / 10 + "%");
  return row;
}

function render({ season, tone, tone_scores: toneScores, palette, scores, colors, features, white_balance: whiteBalance, explanation }) {
  $("#season").textContent = toneNames[tone] || seasons[season][0];
  $("#season-name").hidden = !tone;
  $("#season-name").textContent = tone ? seasons[season][0] : "";
  $("#tones").hidden = !tone;
  $("#cast-warning").hidden = whiteBalance?.cast_warning !== true;
  $("#description").textContent = palette.description;
  setExplanation(explanation);
  $("#photo").src = photoUrl;
  for (const id of ["scores", "tone-scores", "colors", "features", "palettes"]) {
    $("#" + id).replaceChildren();
  }

  for (const [key, score] of Object.entries(scores).sort((a, b) => b[1] - a[1])) {
    const [name, color] = seasons[key];
    addScore($("#scores"), name, color, score);
  }
  if (tone) {
    const prefix = season.split("_")[0] + "_";
    const entries = Object.entries(toneScores)
      .filter(([key]) => key.startsWith(prefix))
      .sort((a, b) => b[1] - a[1]);
    for (const [key, score] of entries) {
      const row = addScore($("#tone-scores"), toneNames[key], seasons[season][1], score);
      if (key === tone) row.classList.add("selected");
    }
  }
  for (const [key, name] of Object.entries(parts)) {
    const row = append($("#colors"), "div", "", "row");
    const hex = colors[key]?.hex;
    append(row, "i", "", "dot").style.backgroundColor = hex || "#eee";
    append(row, "span", name);
    append(row, "span", hex || "측정 불가");
  }
  for (const [key, name] of Object.entries(traits)) {
    const item = append($("#features"), "div", name);
    append(item, "b", labels[features[key]] || "-");
  }
  for (const [key, name] of Object.entries(groups)) {
    append($("#palettes"), "h3", name);
    const group = append($("#palettes"), "div", "", "swatches");
    for (const hex of palette[key]) {
      const button = append(group, "button");
      button.title = hex;
      button.style.backgroundColor = hex;
      button.setAttribute("aria-label", name + " " + hex);
      button.setAttribute("aria-pressed", "false");
      button.onclick = () => selectColor(button);
    }
  }
  selectColor($("#palettes button"));
}

$("#start").onclick = async () => {
  show("loading");
  try {
    const data = await analyze(selectedFile, whitePaper.checked);
    if (!data.ok) {
      $("#error").textContent = data.message || "분석에 실패했습니다. 다시 시도해 주세요.";
      show("upload");
      return;
    }
    render(data);
    show("result");
    startCloth(selectedFile);
  } catch {
    $("#error").textContent = "결과를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.";
    show("upload");
  }
};

$("#reset").onclick = () => {
  clearPhoto();
  whitePaper.checked = false;
  show("upload");
  input.focus();
};

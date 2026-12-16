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

function selectColor(button) {
  const previous = $("#palettes [aria-pressed=true]");
  if (previous) previous.setAttribute("aria-pressed", "false");
  button.setAttribute("aria-pressed", "true");
  $("#cloth").style.backgroundColor = button.title;
  $("output").textContent = button.title;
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

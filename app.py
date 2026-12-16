"""ToneAI Gradio 웹 앱."""

from __future__ import annotations

import html

import gradio as gr

from toneai.face import FaceNotFoundError
from toneai.palette import get_palette

PART_LABELS = {
    "skin": "피부",
    "hair": "머리카락",
    "eyes": "눈동자",
    "lips": "입술",
}

PART_ORDER = ["skin", "hair", "eyes", "lips"]

FEATURE_LABELS = [
    ("undertone", "언더톤"),
    ("lightness", "명도"),
    ("chroma", "채도"),
    ("contrast", "대비"),
]

FEATURE_VALUE_LABELS = {
    "undertone": {"warm": "웜", "cool": "쿨", "neutral": "뉴트럴"},
    "lightness": {"low": "낮음", "medium": "중간", "high": "높음"},
    "chroma": {"low": "낮음", "medium": "중간", "high": "높음"},
    "contrast": {"low": "낮음", "medium": "중간", "high": "높음"},
}

PALETTE_SECTIONS = [
    ("best", "베스트 컬러"),
    ("worst", "워스트 컬러"),
    ("lip", "추천 립"),
    ("hair", "추천 헤어"),
]


def _mock_analyze(image, white_paper: bool = False) -> dict:
    """임시 더미 분석 결과. 추후 toneai.pipeline.analyze로 교체."""
    scores = {
        "spring_warm": 0.58,
        "summer_cool": 0.10,
        "autumn_warm": 0.27,
        "winter_cool": 0.05,
    }
    season = "spring_warm"
    estimated_gain = [0.878, 0.962, 1.217]
    if white_paper:
        white_balance = {
            "method": "white_patch",
            "gain": list(estimated_gain),
            "applied": True,
            "strength": 1.0,
            "estimated_gain": list(estimated_gain),
            "cast_warning": False,
        }
    else:
        white_balance = {
            "method": "white_patch",
            "gain": [1.0, 1.0, 1.0],
            "applied": False,
            "strength": 0.0,
            "estimated_gain": list(estimated_gain),
            "cast_warning": True,
        }
    tone = "spring_light"
    tone_scores = {
        "spring_light": 0.31,
        "spring_true": 0.16,
        "autumn_mute": 0.12,
        "spring_bright": 0.11,
        "autumn_true": 0.09,
        "autumn_deep": 0.06,
        "summer_light": 0.05,
        "summer_true": 0.03,
        "summer_mute": 0.02,
        "winter_bright": 0.02,
        "winter_true": 0.02,
        "winter_deep": 0.01,
    }
    return {
        "ok": True,
        "season": season,
        "scores": scores,
        "tone": tone,
        "tone_scores": tone_scores,
        "colors": {
            "skin": {
                "hex": "#E3B9A0",
                "rgb": [227, 185, 160],
                "lab": [78.4, 10.2, 17.9],
                "lightness": 78.4,
                "chroma": 20.6,
                "hue": 60.3,
            },
            "hair": {
                "hex": "#3A2A22",
                "rgb": [58, 42, 34],
                "lab": [19.2, 5.1, 7.9],
                "lightness": 19.2,
                "chroma": 9.4,
                "hue": 57.2,
            },
            "eyes": {
                "hex": "#4B3426",
                "rgb": [75, 52, 38],
                "lab": [24.6, 7.3, 11.8],
                "lightness": 24.6,
                "chroma": 13.9,
                "hue": 58.3,
            },
            "lips": {
                "hex": "#C97B78",
                "rgb": [201, 123, 120],
                "lab": [59.1, 30.2, 13.6],
                "lightness": 59.1,
                "chroma": 33.1,
                "hue": 24.2,
            },
        },
        "features": {
            "undertone": "warm",
            "undertone_score": 0.42,
            "lightness": "high",
            "chroma": "high",
            "contrast": "medium",
        },
        "palette": get_palette(tone),
        "explanation": None,
        "white_balance": white_balance,
    }


try:
    from toneai.pipeline import analyze
except ImportError:
    analyze = _mock_analyze


def _swatch(hex_color: str) -> str:
    color = html.escape(str(hex_color))
    return (
        f'<div class="swatch">'
        f'<div class="chip" style="background:{color};"></div>'
        f'<div class="hex">{color}</div>'
        f"</div>"
    )


def _format_lab(lab) -> str:
    if not lab or len(lab) < 3:
        return ""
    try:
        return f"Lab({float(lab[0]):.1f}, {float(lab[1]):.1f}, {float(lab[2]):.1f})"
    except (TypeError, ValueError):
        return ""


def _render_colors(colors: dict) -> str:
    cards = []
    for part in PART_ORDER:
        info = colors.get(part)
        label = html.escape(PART_LABELS[part])
        if info is None:
            cards.append(
                f'<div class="part">'
                f'<div class="part-label">{label}</div>'
                f'<div class="unavailable">측정 불가</div>'
                f"</div>"
            )
            continue
        color = html.escape(str(info.get("hex", "")))
        lab_text = html.escape(_format_lab(info.get("lab")))
        cards.append(
            f'<div class="part">'
            f'<div class="part-label">{label}</div>'
            f'<div class="chip" style="background:{color};"></div>'
            f'<div class="hex">{color}</div>'
            f'<div class="lab">{lab_text}</div>'
            f"</div>"
        )
    return "".join(cards)


def _render_features(features: dict) -> str:
    items = []
    for key, title in FEATURE_LABELS:
        raw = features.get(key)
        value = FEATURE_VALUE_LABELS.get(key, {}).get(raw, raw if raw is not None else "-")
        items.append(
            f'<div class="feature">'
            f'<div class="feature-label">{html.escape(title)}</div>'
            f'<div class="feature-value">{html.escape(str(value))}</div>'
            f"</div>"
        )
    return "".join(items)


def _render_prob_rows(ordered, active_key: str) -> str:
    rows = []
    for key, value in ordered:
        try:
            name = get_palette(key)["name"]
        except (ValueError, KeyError):
            name = key
        pct = max(0.0, min(100.0, float(value or 0.0) * 100.0))
        active = " active" if key == active_key else ""
        rows.append(
            f'<div class="prob-row{active}">'
            f'<div class="prob-name">{html.escape(str(name))}</div>'
            f'<div class="prob-track"><div class="prob-fill" style="width:{pct:.1f}%;"></div></div>'
            f'<div class="prob-value">{pct:.0f}%</div>'
            f"</div>"
        )
    return "".join(rows)


def _render_scores(scores: dict, season: str) -> str:
    ordered = sorted(scores.items(), key=lambda item: float(item[1] or 0.0), reverse=True)
    return _render_prob_rows(ordered, season)


def _render_tone_scores(tone_scores: dict, season: str, tone: str) -> str:
    matching = []
    for key, value in tone_scores.items():
        try:
            palette = get_palette(key)
        except (ValueError, KeyError):
            continue
        if palette.get("season") == season:
            matching.append((key, value))
    if not matching:
        return ""
    ordered = sorted(matching, key=lambda item: float(item[1] or 0.0), reverse=True)
    return _render_prob_rows(ordered, tone)


def _white_balance_warning(white_balance) -> str:
    if isinstance(white_balance, dict) and white_balance.get("cast_warning") is True:
        return (
            '<p class="wb-warning">'
            "조명 색이 치우쳐 결과가 부정확할 수 있습니다. "
            "흰 종이를 얼굴 옆에 두고 다시 촬영해 보세요."
            "</p>"
        )
    return ""


def _render_explanation(explanation) -> str:
    if not isinstance(explanation, str) or not explanation.strip():
        return ""
    text = html.escape(explanation.strip())
    return (
        '<div class="block explanation-block">'
        "<h4>AI 해설</h4>"
        f'<p class="explanation-text">{text}</p>'
        "</div>"
    )


def _render_white_balance(white_balance) -> str:
    if not isinstance(white_balance, dict):
        return ""
    applied = "적용" if white_balance.get("applied") else "미적용"
    gain_text = "-"
    gain = white_balance.get("gain")
    if isinstance(gain, (list, tuple)) and len(gain) == 3:
        try:
            gain_text = ", ".join(f"{float(value):.3f}" for value in gain)
        except (TypeError, ValueError):
            gain_text = "-"
    return (
        '<div class="wb-info">'
        f"화이트밸런스 보정 여부: {applied} / RGB 배율: {gain_text}"
        "</div>"
    )


def _style() -> str:
    return """
  <style>
    .result { color: #1f2328; }
    .result h3 { margin: 0 0 4px; }
    .result h4 { margin: 0 0 8px; font-size: 14px; color: #57606a; }
    .result .season-label { margin: 0 0 8px; font-size: 13px; color: #57606a; }
    .result .desc { margin: 0 0 20px; color: #57606a; }
    .result .block { margin-bottom: 24px; }
    .result .parts { display: flex; flex-wrap: wrap; gap: 12px; }
    .result .part { min-width: 132px; }
    .result .part-label { font-size: 13px; color: #57606a; margin-bottom: 4px; }
    .result .swatch { width: 96px; }
    .result .chip { width: 96px; height: 56px; border-radius: 8px; border: 1px solid rgba(0,0,0,.1); }
    .result .hex { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; margin-top: 4px; }
    .result .lab { font-size: 11px; color: #57606a; margin-top: 2px; }
    .result .unavailable { font-size: 13px; color: #8c959f; padding: 18px 0; }
    .result .features { display: flex; flex-wrap: wrap; gap: 12px; }
    .result .feature { min-width: 110px; border: 1px solid #d0d7de; border-radius: 8px; padding: 10px 14px; }
    .result .feature-label { font-size: 12px; color: #57606a; margin-bottom: 4px; }
    .result .feature-value { font-size: 16px; font-weight: 600; }
    .result .prob-row { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
    .result .prob-row.active .prob-name { font-weight: 700; }
    .result .prob-name { width: 70px; font-size: 14px; }
    .result .prob-track { flex: 1; max-width: 420px; height: 14px; background: #eaeef2; border-radius: 7px; overflow: hidden; }
    .result .prob-fill { height: 100%; background: #6e7781; border-radius: 7px; }
    .result .prob-row.active .prob-fill { background: #cf222e; }
    .result .prob-value { width: 44px; text-align: right; font-size: 13px; color: #57606a; }
    .result .palette-section { margin-bottom: 16px; }
    .result .swatch-grid { display: flex; flex-wrap: wrap; gap: 10px; }
    .result .error-box { border: 1px solid #ff8182; background: #ffebe9; border-radius: 8px; padding: 16px; color: #82071e; }
    .result .error-box p { margin: 6px 0 0; }
    .result .wb-warning { margin: 8px 0 0; padding: 8px 12px; border: 1px solid #d4a72c; border-radius: 6px; background: #fff8c5; color: #7d4e00; font-size: 13px; }
    .result .wb-info { margin-top: 16px; padding-top: 10px; border-top: 1px solid #eaeef2; font-size: 12px; color: #8c959f; }
    .result .explanation-text { margin: 0; padding: 12px 14px; border: 1px solid #d0d7de; border-radius: 8px; background: #f6f8fa; color: #1f2328; font-size: 14px; line-height: 1.6; white-space: pre-wrap; overflow-wrap: anywhere; }
  </style>
"""


def render_result(result: dict) -> str:
    if result.get("ok") is False:
        message = html.escape(str(result.get("message") or "분석에 실패했습니다."))
        return (
            f'<div class="result">'
            f"{_style()}"
            f'<div class="error-box"><strong>분석 실패</strong><p>{message}</p></div>'
            f"</div>"
        )

    season = result.get("season", "")
    tone = result.get("tone")
    palette = result.get("palette")
    if not palette:
        palette = get_palette(tone if tone else season)
    title_name = html.escape(str(palette.get("name", tone or season)))
    if tone:
        try:
            season_name = html.escape(get_palette(season)["name"])
        except (ValueError, KeyError):
            season_name = html.escape(season)
        title_block = (
            f"<h3>진단 결과: {title_name}</h3>"
            f'<p class="season-label">{season_name}</p>'
        )
    else:
        title_block = f"<h3>진단 결과: {title_name}</h3>"
    description = html.escape(str(palette.get("description", "")))
    colors = result.get("colors") or {}
    features = result.get("features") or {}
    scores = result.get("scores") or {}
    tone_scores = result.get("tone_scores")
    explanation = result.get("explanation")
    white_balance = result.get("white_balance")

    tone_block = ""
    if tone and isinstance(tone_scores, dict):
        tone_rows = _render_tone_scores(tone_scores, season, tone)
        if tone_rows:
            tone_block = (
                '<div class="block">'
                "<h4>세부 톤 확률</h4>"
                f"{tone_rows}"
                "</div>"
            )

    palette_sections = []
    for key, title in PALETTE_SECTIONS:
        swatches = "".join(_swatch(color) for color in palette.get(key, []))
        palette_sections.append(
            f'<div class="palette-section">'
            f'<h4>{html.escape(title)}</h4>'
            f'<div class="swatch-grid">{swatches}</div>'
            f"</div>"
        )

    return f"""
<div class="result">
  {_style()}
  <div class="block">
    {title_block}
    {_white_balance_warning(white_balance)}
    <p class="desc">{description}</p>
  </div>
  <div class="block">
    <h4>특징 요약</h4>
    <div class="features">{_render_features(features)}</div>
  </div>
  <div class="block">
    <h4>부위별 추출색</h4>
    <div class="parts">{_render_colors(colors)}</div>
  </div>
  <div class="block">
    <h4>시즌 확률</h4>
    {_render_scores(scores, season)}
  </div>
  {tone_block}
  <div class="block">
    <h4>추천 팔레트</h4>
    {''.join(palette_sections)}
  </div>
  {_render_explanation(explanation)}
  {_render_white_balance(white_balance)}
</div>
"""


def diagnose(image, white_paper=False) -> str:
    if image is None:
        return "<p>사진을 업로드한 뒤 진단하기 버튼을 눌러 주세요.</p>"
    try:
        result = analyze(image, white_paper=bool(white_paper))
    except FaceNotFoundError as exc:
        result = {
            "ok": False,
            "error": "face_not_found",
            "message": str(exc) or "얼굴을 찾지 못했습니다. 정면 얼굴이 잘 보이는 사진을 사용해 주세요.",
        }
    except Exception:
        result = {
            "ok": False,
            "error": "internal_error",
            "message": "분석 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.",
        }
    return render_result(result)


with gr.Blocks(title="ToneAI") as demo:
    gr.Markdown("# ToneAI\n사진 한 장으로 나의 퍼스널 컬러를 찾아보세요.")
    with gr.Row():
        with gr.Column(scale=1):
            image_input = gr.Image(type="numpy", label="얼굴 사진", sources=["upload", "webcam"])
            white_paper_input = gr.Checkbox(
                label="흰 종이를 얼굴 옆에 함께 찍었어요",
                value=False,
            )
            analyze_button = gr.Button("진단하기", variant="primary")
        with gr.Column(scale=2):
            result_output = gr.HTML("<p>사진을 업로드한 뒤 진단하기 버튼을 눌러 주세요.</p>")

    analyze_button.click(
        fn=diagnose,
        inputs=[image_input, white_paper_input],
        outputs=result_output,
    )


if __name__ == "__main__":
    demo.launch()

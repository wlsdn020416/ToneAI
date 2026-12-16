"""ToneAI Gradio 웹 앱."""

from __future__ import annotations

import html

import gradio as gr

from toneai.palette import SEASONS, get_palette

PART_LABELS = {
    "skin": "피부",
    "hair": "머리카락",
    "eyes": "눈동자",
    "lips": "입술",
}

PALETTE_SECTIONS = [
    ("best", "베스트 컬러"),
    ("worst", "워스트 컬러"),
    ("lip", "추천 립"),
    ("hair", "추천 헤어"),
]


def analyze(image) -> dict:
    """임시 더미 분석 결과. 추후 face.parse_face / color.extract_colors로 교체."""
    colors = {
        "skin": {"hex": "#E8B89A", "label": PART_LABELS["skin"]},
        "hair": {"hex": "#3B2A20", "label": PART_LABELS["hair"]},
        "eyes": {"hex": "#5A4632", "label": PART_LABELS["eyes"]},
        "lips": {"hex": "#C96A6A", "label": PART_LABELS["lips"]},
    }
    probabilities = {
        "spring_warm": 0.20,
        "summer_cool": 0.10,
        "autumn_warm": 0.55,
        "winter_cool": 0.15,
    }
    season = max(probabilities, key=probabilities.get)
    return {
        "season": season,
        "palette": get_palette(season),
        "colors": colors,
        "probabilities": probabilities,
    }


def _swatch(hex_color: str) -> str:
    color = html.escape(hex_color)
    return (
        f'<div class="swatch">'
        f'<div class="chip" style="background:{color};"></div>'
        f'<div class="hex">{color}</div>'
        f"</div>"
    )


def render_result(result: dict) -> str:
    palette = result["palette"]
    season = result["season"]
    season_name = html.escape(palette["name"])

    color_swatches = "".join(
        f'<div class="part">'
        f'<div class="part-label">{html.escape(info["label"])}</div>'
        f"{_swatch(info['hex'])}"
        f"</div>"
        for info in result["colors"].values()
    )

    prob_rows = []
    for key in SEASONS:
        prob = float(result["probabilities"].get(key, 0.0))
        pct = max(0.0, min(100.0, prob * 100.0))
        name = html.escape(get_palette(key)["name"])
        active = " active" if key == season else ""
        prob_rows.append(
            f'<div class="prob-row{active}">'
            f'<div class="prob-name">{name}</div>'
            f'<div class="prob-track"><div class="prob-fill" style="width:{pct:.1f}%;"></div></div>'
            f'<div class="prob-value">{pct:.0f}%</div>'
            f"</div>"
        )

    palette_sections = []
    for key, title in PALETTE_SECTIONS:
        swatches = "".join(_swatch(color) for color in palette[key])
        palette_sections.append(
            f'<div class="palette-section">'
            f'<h4>{html.escape(title)}</h4>'
            f'<div class="swatch-grid">{swatches}</div>'
            f"</div>"
        )

    return f"""
<div class="result">
  <style>
    .result {{ color: #1f2328; }}
    .result h3 {{ margin: 0 0 4px; }}
    .result h4 {{ margin: 0 0 8px; font-size: 14px; color: #57606a; }}
    .result .desc {{ margin: 0 0 20px; color: #57606a; }}
    .result .block {{ margin-bottom: 24px; }}
    .result .parts {{ display: flex; flex-wrap: wrap; gap: 12px; }}
    .result .part {{ min-width: 110px; }}
    .result .part-label {{ font-size: 13px; color: #57606a; margin-bottom: 4px; }}
    .result .swatch {{ width: 96px; }}
    .result .chip {{ width: 96px; height: 56px; border-radius: 8px; border: 1px solid rgba(0,0,0,.1); }}
    .result .hex {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; margin-top: 4px; }}
    .result .prob-row {{ display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }}
    .result .prob-row.active .prob-name {{ font-weight: 700; }}
    .result .prob-name {{ width: 70px; font-size: 14px; }}
    .result .prob-track {{ flex: 1; max-width: 420px; height: 14px; background: #eaeef2; border-radius: 7px; overflow: hidden; }}
    .result .prob-fill {{ height: 100%; background: #6e7781; border-radius: 7px; }}
    .result .prob-row.active .prob-fill {{ background: #cf222e; }}
    .result .prob-value {{ width: 44px; text-align: right; font-size: 13px; color: #57606a; }}
    .result .palette-section {{ margin-bottom: 16px; }}
    .result .swatch-grid {{ display: flex; flex-wrap: wrap; gap: 10px; }}
  </style>
  <div class="block">
    <h3>진단 결과: {season_name}</h3>
    <p class="desc">{html.escape(palette["description"])}</p>
  </div>
  <div class="block">
    <h4>부위별 추출색</h4>
    <div class="parts">{color_swatches}</div>
  </div>
  <div class="block">
    <h4>시즌 확률</h4>
    {''.join(prob_rows)}
  </div>
  <div class="block">
    <h4>추천 팔레트</h4>
    {''.join(palette_sections)}
  </div>
</div>
"""


def diagnose(image) -> str:
    if image is None:
        return "<p>사진을 업로드한 뒤 진단하기 버튼을 눌러 주세요.</p>"
    return render_result(analyze(image))


with gr.Blocks(title="ToneAI") as demo:
    gr.Markdown("# ToneAI\n사진 한 장으로 나의 퍼스널 컬러를 찾아보세요.")
    with gr.Row():
        with gr.Column(scale=1):
            image_input = gr.Image(type="numpy", label="얼굴 사진", sources=["upload", "webcam"])
            analyze_button = gr.Button("진단하기", variant="primary")
        with gr.Column(scale=2):
            result_output = gr.HTML("<p>사진을 업로드한 뒤 진단하기 버튼을 눌러 주세요.</p>")

    analyze_button.click(fn=diagnose, inputs=image_input, outputs=result_output)


if __name__ == "__main__":
    demo.launch()

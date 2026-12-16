"""한국어 해설 생성: 로컬 문장 템플릿 + 선택적 Hugging Face 생성.

기본 동작은 네트워크나 키 없이 로컬 템플릿만 사용한다.
환경 변수 TONEAI_HF_TOKEN과 TONEAI_HF_MODEL이 모두 비어 있지 않을 때만
Hugging Face Inference API의 chat completion을 호출하고,
실패하면 로컬 해설을 반환한다.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from .classifier import TONE_SEASON, TONES, current_calibration, tone_conditional_scores

log = logging.getLogger(__name__)

SEASON_NAMES = {
    "spring_warm": "봄 웜",
    "summer_cool": "여름 쿨",
    "autumn_warm": "가을 웜",
    "winter_cool": "겨울 쿨",
}

TONE_NAMES = {
    "spring_light": "봄 웜 라이트",
    "spring_bright": "봄 웜 브라이트",
    "spring_true": "봄 웜 트루",
    "summer_light": "여름 쿨 라이트",
    "summer_true": "여름 쿨 트루",
    "summer_mute": "여름 쿨 뮤트",
    "autumn_mute": "가을 웜 뮤트",
    "autumn_true": "가을 웜 트루",
    "autumn_deep": "가을 웜 딥",
    "winter_true": "겨울 쿨 트루",
    "winter_bright": "겨울 쿨 브라이트",
    "winter_deep": "겨울 쿨 딥",
}

COLOR_NAMES = {
    "흰색": "#FFFFFF",
    "아이보리": "#FFFFF0",
    "크림": "#FFFDD0",
    "베이지": "#F5F5DC",
    "샌드": "#E3D5B8",
    "카멜": "#C19A6B",
    "브라운": "#8B5A3C",
    "다크 브라운": "#4A2C1A",
    "초콜릿": "#5C3317",
    "레드": "#FF0000",
    "비비드 레드": "#FF1744",
    "라즈베리": "#FF0055",
    "라즈베리 핑크": "#FF0066",
    "비비드 핑크": "#FF0080",
    "체리 핑크": "#FF2E63",
    "다크 와인": "#2A0A1A",
    "딥 네이비": "#1B1F3B",
    "미드나이트 블루": "#0F1A2E",
    "딥 레드": "#B00020",
    "버건디": "#800020",
    "와인": "#722F37",
    "브릭": "#B7410E",
    "테라코타": "#C0654A",
    "러스트": "#B4532A",
    "코랄": "#FF7F50",
    "살구": "#FFB5A0",
    "살몬": "#FA8072",
    "피치": "#FFDAB9",
    "핑크": "#FFC0CB",
    "코랄 핑크": "#FF8FA3",
    "핫 핑크": "#FF69B4",
    "로즈": "#D98695",
    "더스티 로즈": "#C08090",
    "마젠타": "#C2185B",
    "퍼플": "#800080",
    "플럼": "#8E4585",
    "라벤더": "#C3B1E1",
    "라일락": "#D9C7E8",
    "바이올렛": "#7F00FF",
    "네이비": "#191970",
    "로열 블루": "#0047AB",
    "블루": "#1E90FF",
    "스카이 블루": "#87CEEB",
    "베이비 블루": "#A9CCE3",
    "터쿼이즈": "#40E0D0",
    "틸": "#008080",
    "민트": "#98D98E",
    "그린": "#2E8B57",
    "에메랄드": "#0B6E4F",
    "라임": "#ADFF2F",
    "올리브": "#6B7043",
    "카키": "#C3B091",
    "머스터드": "#D4A017",
    "골드": "#FFD700",
    "옐로": "#FFE600",
    "골든 옐로": "#FFD166",
    "레몬": "#FFF44F",
    "오렌지": "#FF8C00",
    "코랄 오렌지": "#FF7F6E",
    "아쿠아": "#7FE7EC",
    "블랙": "#000000",
    "차콜": "#2F3E46",
    "그레이": "#808080",
    "라이트 그레이": "#C0C0C0",
    "실버": "#D3D3D3",
    "다크 그레이": "#4A4E69",
    "옐로 그린": "#9ACD32",
    "청록": "#00CED1",
    "인디고": "#4B0082",
    "세이지": "#9CAF88",
    "모스": "#7D8C5C",
    "버터": "#FFE9A8",
    "아프리콧": "#FFB347",
    "클레이": "#A9744F",
}

LABEL_SCORE = {"high": 0.6, "medium": 0.0, "low": -0.6}
UNDERTONE_SCORE = {"warm": 0.6, "cool": -0.6, "neutral": 0.0}
FEATURE_FORMS = {
    "lightness": {
        "higher": ("명도가 높고", "명도가 높아"),
        "lower": ("명도가 낮고", "명도가 낮아"),
    },
    "chroma": {
        "higher": ("채도가 높고", "채도가 높아"),
        "lower": ("채도가 낮고", "채도가 낮아"),
    },
    "contrast": {
        "higher": ("대비가 크고", "대비가 커"),
        "lower": ("대비가 작고", "대비가 작아"),
    },
}

UNDERTONE_NOUN = {
    "warm": "따뜻한 웜 언더톤",
    "cool": "차가운 쿨 언더톤",
    "neutral": "뉴트럴 언더톤",
}
LIGHTNESS_NOUN = {
    "high": "높은 명도",
    "medium": "중간 명도",
    "low": "낮은 명도",
}
CHROMA_NOUN = {
    "high": "선명한 고채도",
    "medium": "중간 채도",
    "low": "부드러운 저채도",
}
CONTRAST_NOUN = {
    "high": "큰 명도 대비",
    "medium": "중간 명도 대비",
    "low": "낮은 명도 대비",
}

CLOSE_MARGIN = 0.12
CLOSE_EPSILON = 1e-9
TONE_CLOSE_MARGIN = 0.15
TONE_CLOSE_EPSILON = 1e-9
DEFAULT_HF_TIMEOUT = 5.0

LIGHTING_GUIDE = "조명 색이 치우쳐 결과가 부정확할 수 있으니 흰 종이를 얼굴 옆에 두고 다시 촬영해 보세요."


def _hex_to_lab(hex_color: str) -> tuple[float, float, float]:
    value = hex_color.lstrip("#")
    r, g, b = (int(value[i : i + 2], 16) / 255.0 for i in (0, 2, 4))

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    r, g, b = linear(r), linear(g), linear(b)
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883

    def f(value_: float) -> float:
        return value_ ** (1 / 3) if value_ > 0.008856 else 7.787 * value_ + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


_COLOR_NAME_LABS = [
    (name, hex_color, _hex_to_lab(hex_color))
    for name, hex_color in COLOR_NAMES.items()
]


def _nearest_color_candidates(hex_color: str) -> list[tuple[float, str, str]]:
    lab = _hex_to_lab(hex_color)
    candidates = []
    for name, ref_hex, ref_lab in _COLOR_NAME_LABS:
        distance = (
            (lab[0] - ref_lab[0]) ** 2
            + (lab[1] - ref_lab[1]) ** 2
            + (lab[2] - ref_lab[2]) ** 2
        ) ** 0.5
        candidates.append((distance, name, ref_hex))
    candidates.sort(key=lambda item: item[0])
    return candidates


def color_name(hex_color: str) -> str:
    """hex 색에서 Lab ΔE76이 가장 가까운 한국어 색 이름을 고른다."""
    return _nearest_color_candidates(hex_color)[0][1]


def _format_palette_color(hex_color: str, used: dict[str, str]) -> str:
    h = hex_color.strip().upper()
    candidates = _nearest_color_candidates(h)
    pattern = r"^#[0-9A-F]{6}$"
    if not re.match(pattern, h):
        return h
    base = candidates[0][1]
    name = base
    if name in used:
        current_lab = _hex_to_lab(h)
        previous_lab = _hex_to_lab(used[name])
        modifiers = (
            ("밝은 ", "연한 ", "진한 ", "짙은 ")
            if current_lab[0] >= previous_lab[0]
            else ("짙은 ", "진한 ", "밝은 ", "연한 ")
        )
        for modifier in modifiers:
            candidate = modifier + base
            if candidate not in used:
                name = candidate
                break
        if name == base:
            for _, candidate, _ in candidates[1:]:
                if candidate not in used:
                    name = candidate
                    break
            else:
                suffix = 2
                while f"{base} {suffix}" in used:
                    suffix += 1
                name = f"{base} {suffix}"
    used[name] = h
    return f"{name}({h})"


def _palette_color_entries(
    palette: dict | None,
    best_limit: int = 3,
    lip_limit: int = 1,
    hair_limit: int = 1,
) -> dict[str, list[dict[str, str]]]:
    palette = palette or {}
    used: dict[str, str] = {}
    result: dict[str, list[dict[str, str]]] = {}
    for key, limit in (
        ("best", best_limit),
        ("lip", lip_limit),
        ("hair", hair_limit),
    ):
        entries = []
        for raw in list(palette.get(key) or [])[:limit]:
            h = str(raw).strip().upper()
            if not re.match(r"^#[0-9A-F]{6}$", h):
                continue
            label = _format_palette_color(h, used)
            name = label[: -len(f"({h})")]
            entries.append({"name": name, "hex": h, "label": label})
        result[key] = entries
    return result


def _season_name(season: str, palette: dict | None) -> str:
    if palette and palette.get("name") and palette.get("id", season) == season:
        return str(palette["name"])
    return SEASON_NAMES.get(season, season)


def _tone_name(tone: str, palette: dict | None) -> str:
    if palette and palette.get("name") and palette.get("id") == tone:
        return str(palette["name"])
    return TONE_NAMES.get(tone, tone)


def _with_ro(word: str) -> str:
    """받침 유무에 따라 '로' 또는 '으로'를 붙인다."""
    if not word:
        return word + "로"
    last = ord(word[-1])
    if 0xAC00 <= last <= 0xD7A3 and (last - 0xAC00) % 28 != 0:
        return word + "으로"
    return word + "로"


def _has_batchim(word: str) -> bool:
    """색 코드가 붙어 있으면 괄호 앞의 한글 음절로 조사 선택."""
    spoken = re.sub(r"\(#[0-9A-F]{6}\)$", "", word).rstrip()
    if not spoken or not "가" <= spoken[-1] <= "힣":
        return False
    return (ord(spoken[-1]) - ord("가")) % 28 != 0


def _with_wa(word: str) -> str:
    return word + ("과" if _has_batchim(word) else "와")


def _with_eul(word: str) -> str:
    return word + ("을" if _has_batchim(word) else "를")


def _tone_short(tone: str) -> str:
    name = TONE_NAMES.get(tone, tone)
    return name.split()[-1] if name.split() else name


def _feature_clauses(features: dict | None, keys=None) -> list[str]:
    features = features or {}
    clauses = []
    for key, nouns in (
        ("undertone", UNDERTONE_NOUN),
        ("lightness", LIGHTNESS_NOUN),
        ("chroma", CHROMA_NOUN),
        ("contrast", CONTRAST_NOUN),
    ):
        if keys is not None and key not in keys:
            continue
        value = features.get(key)
        if value in nouns:
            clauses.append(nouns[value])
    return clauses


def _measurement_sentence(features: dict | None) -> str:
    clauses = _feature_clauses(features)
    if not clauses:
        return "부위별 색 특징을 충분히 측정하지 못해 세부 특징은 생략했습니다."
    return f"측정 결과 {', '.join(clauses)} 특징이 나타났습니다."


def _resolve_feature_scores(
    features: dict | None, feature_scores: dict | None
) -> dict[str, float | None]:
    """숫자 특징 점수를 고른다. 없으면 화면용 라벨을 중간값으로 근사한다."""
    features = features or {}
    feature_scores = feature_scores or {}
    resolved: dict[str, float | None] = {}
    for key in ("undertone", "lightness", "chroma", "contrast"):
        value = feature_scores.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            resolved[key] = float(value)
            continue
        if key == "undertone":
            resolved[key] = UNDERTONE_SCORE.get(features.get(key))
        else:
            resolved[key] = LABEL_SCORE.get(features.get(key))
    return resolved


def _sibling_contributions(
    tone: str, feature_scores: dict[str, float | None], calibration: dict
) -> list[dict]:
    """선택 톤이 형제 2톤보다 가까운 정도를 특징별 가중 거리 이득으로 계산한다."""
    siblings = [
        other
        for other in TONES
        if TONE_SEASON.get(other) == TONE_SEASON.get(tone) and other != tone
    ]
    if not siblings:
        return []
    prototypes = calibration["PROTOTYPES"]
    weights = calibration["WEIGHTS"]
    contributions: list[dict] = []
    for feature in ("lightness", "chroma", "contrast"):
        value = feature_scores.get(feature)
        if value is None:
            continue
        p_tone = float(prototypes[tone][feature])
        weight = float(weights.get(feature, 1.0))
        entries = []
        for sibling in siblings:
            p_sibling = float(prototypes[sibling][feature])
            gain = weight * ((value - p_sibling) ** 2 - (value - p_tone) ** 2)
            entries.append((gain, sibling, p_sibling))
        best_gain, best_sibling, best_p_sibling = max(
            entries, key=lambda item: item[0]
        )
        average_gain = sum(item[0] for item in entries) / len(entries)
        if abs(p_tone - best_p_sibling) < 1e-12:
            direction = "higher" if value >= best_p_sibling else "lower"
        else:
            direction = "higher" if p_tone > best_p_sibling else "lower"
        contributions.append(
            {
                "feature": feature,
                "contribution": average_gain,
                "sibling": best_sibling,
                "sibling_gain": best_gain,
                "direction": direction,
            }
        )
    contributions.sort(key=lambda item: item["contribution"], reverse=True)
    return contributions


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _resolve_conditional_scores(
    tone: str,
    season: str,
    scores: dict[str, float] | None,
    tone_scores: dict[str, float] | None,
    feature_scores: dict | None,
    supplied: dict[str, float] | None,
) -> dict[str, float] | None:
    """P(톤 | 계절)을 얻는다. 명시값 → 숫자 특징 계산 → scores·tone_scores 비율 순."""
    season_tones = [t for t in TONES if TONE_SEASON.get(t) == season]
    if isinstance(supplied, dict) and all(
        _is_number(supplied.get(t)) for t in season_tones
    ):
        return {t: float(supplied[t]) for t in season_tones}

    if isinstance(feature_scores, dict) and any(
        _is_number(feature_scores.get(key)) for key in feature_scores
    ):
        computed = tone_conditional_scores(feature_scores)
        if all(_is_number(computed.get(t)) for t in season_tones):
            return {t: float(computed[t]) for t in season_tones}

    if isinstance(scores, dict) and isinstance(tone_scores, dict):
        season_score = scores.get(season)
        if _is_number(season_score) and float(season_score) > 0 and all(
            _is_number(tone_scores.get(t)) for t in season_tones
        ):
            return {
                t: float(tone_scores[t]) / float(season_score) for t in season_tones
            }
    return None


def _tone_boundary(tone: str, conditional_scores: dict[str, float] | None) -> dict:
    """P(톤 | 계절)에서 선택 톤과 같은 계절의 가장 가까운 다른 톤 차이를 본다."""
    if not isinstance(conditional_scores, dict) or not _is_number(
        conditional_scores.get(tone)
    ):
        return {
            "is_close": False,
            "other_tone": None,
            "other_tone_name": None,
            "margin": None,
            "threshold": TONE_CLOSE_MARGIN,
        }
    season = TONE_SEASON.get(tone)
    others = [
        other
        for other in TONES
        if TONE_SEASON.get(other) == season
        and other != tone
        and _is_number(conditional_scores.get(other))
    ]
    if not others:
        return {
            "is_close": False,
            "other_tone": None,
            "other_tone_name": None,
            "margin": None,
            "threshold": TONE_CLOSE_MARGIN,
        }
    other = max(others, key=lambda candidate: float(conditional_scores[candidate]))
    margin = float(conditional_scores[tone]) - float(conditional_scores[other])
    return {
        "is_close": margin <= TONE_CLOSE_MARGIN + TONE_CLOSE_EPSILON,
        "other_tone": other,
        "other_tone_name": TONE_NAMES.get(other, other),
        "margin": margin,
        "threshold": TONE_CLOSE_MARGIN,
    }


def _tone_rationale(
    season: str,
    tone: str,
    features: dict | None,
    feature_scores: dict | None,
    tone_scores: dict[str, float] | None,
    palette: dict | None,
    calibration: dict | None = None,
    scores: dict[str, float] | None = None,
    conditional_scores: dict[str, float] | None = None,
) -> dict:
    """형제 톤 비교 근거와 경계 여부를 로컬 문장 · HF 요약용 dict로 만든다."""
    cal = calibration or current_calibration()
    resolved = _resolve_feature_scores(features, feature_scores)
    contributions = _sibling_contributions(tone, resolved, cal)
    positives = [item for item in contributions if item["contribution"] > 1e-9]
    selected = positives[:2] if positives else []
    conditional = _resolve_conditional_scores(
        tone,
        season,
        scores,
        tone_scores,
        feature_scores,
        conditional_scores,
    )
    boundary = _tone_boundary(tone, conditional)
    season_name = SEASON_NAMES.get(season, season)
    tone_name = _tone_name(tone, palette)
    tone_short = _tone_short(tone)

    clauses = []
    for index, item in enumerate(selected):
        forms = FEATURE_FORMS[item["feature"]][item["direction"]]
        form = forms[0] if index < len(selected) - 1 else forms[1]
        clauses.append(f"{_tone_short(item['sibling'])}보다 {form}")
    clause_text = ", ".join(clauses)

    if boundary["is_close"] and boundary["other_tone"]:
        other_tone = boundary["other_tone"]
        other_name = _tone_name(other_tone, palette)
        if clause_text:
            comparison_text = (
                f"같은 {season_name} 3톤 중에서는 {clause_text} {tone_short} 쪽이지만, "
                f"{_with_wa(tone_name)} {other_name}의 경계에 가깝습니다."
            )
        else:
            comparison_text = (
                f"{_with_wa(tone_name)} {other_name}의 경계에 가깝습니다."
            )
    else:
        if clause_text:
            comparison_text = (
                f"같은 {season_name} 3톤 중에서는 {clause_text} {tone_name}에 가깝습니다."
            )
        else:
            comparison_text = (
                f"같은 {season_name} 3톤 중에서 특징을 비교해 {tone_name}에 가깝습니다."
            )

    return {
        "comparison_text": comparison_text,
        "comparisons": [
            {
                "tone": item["sibling"],
                "tone_name": TONE_NAMES.get(item["sibling"], item["sibling"]),
                "feature": item["feature"],
                "direction": item["direction"],
                "gain": round(float(item["contribution"]), 4),
            }
            for item in selected
        ],
        "boundary": {
            "is_close": bool(boundary["is_close"]),
            "other_tone": boundary["other_tone"],
            "other_tone_name": boundary["other_tone_name"],
            "margin": (
                None
                if boundary["margin"] is None
                else round(float(boundary["margin"]), 4)
            ),
            "threshold": TONE_CLOSE_MARGIN,
        },
    }


def _tone_measurement_sentence(rationale: dict, features: dict | None) -> str:
    text = rationale["comparison_text"]
    measured = _feature_clauses(features)
    if not measured:
        return text
    if text.endswith("가깝습니다."):
        return (
            text[: -len("가깝습니다.")]
            + f"가깝고, 측정 결과 {', '.join(measured)} 특징이 나타났습니다."
        )
    return f"{text} 측정 결과 {', '.join(measured)} 특징이 나타났습니다."


def _palette_sentence(
    season: str, palette: dict | None, tentative: bool, tone: str | None = None
) -> str:
    palette = palette or {}
    name = _tone_name(tone, palette) if tone else _season_name(season, palette)
    entries = _palette_color_entries(palette)

    parts = []
    if entries["best"]:
        parts.append(
            "베스트 컬러 " + ", ".join(item["label"] for item in entries["best"])
        )
    if entries["lip"]:
        parts.append(f"립 컬러 {entries['lip'][0]['label']}")
    if entries["hair"]:
        parts.append(f"헤어 컬러 {entries['hair'][0]['label']}")

    prefix = "참고로 추천 팔레트는" if tentative else "추천 팔레트는"
    if parts:
        return f"{prefix} {name}이며, {_with_eul(' / '.join(parts))} 활용해 보세요."
    return f"{prefix} {name}입니다."


def local_explanation(
    season: str,
    scores: dict[str, float] | None,
    features: dict | None,
    palette: dict | None,
    cast_warning: bool = False,
    tone: str | None = None,
    tone_scores: dict[str, float] | None = None,
    feature_scores: dict[str, float | None] | None = None,
    tone_conditional_scores: dict[str, float] | None = None,
) -> str:
    """진단 결과만으로 2~3문장의 한국어 해설을 만든다."""
    scores = scores or {}
    ordered = sorted(
        ((s, float(v)) for s, v in scores.items() if isinstance(v, (int, float))),
        key=lambda kv: kv[1],
        reverse=True,
    )
    top_season = season or (ordered[0][0] if ordered else "")
    top_name = _tone_name(tone, palette) if tone else _season_name(top_season, palette)
    second_season = ordered[1][0] if len(ordered) > 1 else None
    second_name = SEASON_NAMES.get(second_season, second_season) if second_season else ""
    close = (
        len(ordered) > 1
        and ordered[0][1] - ordered[1][1] <= CLOSE_MARGIN + CLOSE_EPSILON
    )

    if cast_warning and close:
        season_sentence = (
            f"현재 측정에서는 {top_name} 가능성이 가장 높지만 {_with_wa(second_name)} 점수가 비슷해 "
            f"단정하기 어렵고, {LIGHTING_GUIDE}"
        )
    elif cast_warning:
        season_sentence = (
            f"현재 측정에서는 {top_name} 가능성이 가장 높지만, {LIGHTING_GUIDE}"
        )
    elif close:
        season_sentence = (
            f"{_with_wa(top_name)} {second_name}의 점수가 비슷해 단정하기 어렵지만, "
            f"현재 측정에서는 {top_name} 가능성이 조금 더 높습니다."
        )
    else:
        season_sentence = f"측정된 색을 기준으로 {top_name} 가능성이 가장 높습니다."

    if tone:
        rationale = _tone_rationale(
            top_season,
            tone,
            features,
            feature_scores,
            tone_scores,
            palette,
            scores=scores,
            conditional_scores=tone_conditional_scores,
        )
        measurement_sentence = _tone_measurement_sentence(rationale, features)
    else:
        measurement_sentence = _measurement_sentence(features)
    palette_sentence = _palette_sentence(
        top_season, palette, close or cast_warning, tone=tone
    )
    return f"{season_sentence} {measurement_sentence} {palette_sentence}"


def _hf_config() -> tuple[str, str, float] | None:
    token = (os.environ.get("TONEAI_HF_TOKEN") or "").strip()
    model = (os.environ.get("TONEAI_HF_MODEL") or "").strip()
    if not token or not model:
        return None
    try:
        timeout = float(os.environ.get("TONEAI_HF_TIMEOUT", DEFAULT_HF_TIMEOUT))
        if timeout <= 0:
            timeout = DEFAULT_HF_TIMEOUT
    except ValueError:
        timeout = DEFAULT_HF_TIMEOUT
    return token, model, timeout


def _hf_payload(
    season: str,
    scores: dict[str, float] | None,
    features: dict | None,
    palette: dict | None,
    cast_warning: bool,
    tone: str | None = None,
    tone_scores: dict[str, float] | None = None,
    tone_rationale: dict | None = None,
) -> dict:
    """Hugging Face에 보낼 진단 결과만 추린다. 사진 · 파일명 · 색 픽셀은 넣지 않는다."""
    features = features or {}
    palette = palette or {}
    formatted = _palette_color_entries(palette, 4, 2, 2)
    payload = {
        "season": season,
        "scores": {str(k): float(v) for k, v in (scores or {}).items()},
        "features": {
            "undertone": features.get("undertone"),
            "undertone_score": features.get("undertone_score"),
            "lightness": features.get("lightness"),
            "chroma": features.get("chroma"),
            "contrast": features.get("contrast"),
        },
        "palette": {
            "name": palette.get("name"),
            "best": [
                {"name": item["name"], "hex": item["hex"]}
                for item in formatted["best"]
            ],
            "lip": [
                {"name": item["name"], "hex": item["hex"]}
                for item in formatted["lip"]
            ],
            "hair": [
                {"name": item["name"], "hex": item["hex"]}
                for item in formatted["hair"]
            ],
        },
        "cast_warning": bool(cast_warning),
    }
    if tone:
        payload["tone"] = tone
        if tone_scores:
            payload["tone_scores"] = {
                str(k): float(v) for k, v in tone_scores.items()
            }
        if tone_rationale:
            payload["tone_rationale"] = {
                "summary": tone_rationale["comparison_text"],
                "comparisons": tone_rationale["comparisons"],
                "boundary": tone_rationale["boundary"],
            }
    return payload


def _hf_system_prompt() -> str:
    return (
        "당신은 퍼스널 컬러 진단 결과를 한국어로 설명하는 도우미입니다. "
        "반드시 2~3문장으로 작성하고, 주어진 진단 결과에 없는 내용은 추측하지 마세요. "
        "측정되지 않은 특징(null)은 언급하지 마세요. "
        "시즌 점수가 비슷하거나 cast_warning이 true이면 단정하지 말고 조명 안내를 포함하세요. "
        "톤 근거(tone_rationale)가 있으면 같은 계절 형제 톤과 비교한 요약을 그대로 따르고, "
        "경계(boundary.is_close)이면 두 톤을 모두 언급하며 단정하지 마세요. "
        "추천색은 반드시 '한국어 색 이름(#RRGGBB)' 형식으로 표기하고, "
        "같은 문장에서 다른 색의 이름이 겹치면 밝은·진한·연한·짙은 같은 수식어로 구분하세요."
    )


def _hf_prompt(payload: dict) -> str:
    return (
        "다음 진단 결과를 설명해 주세요.\n"
        "진단 결과: "
        + json.dumps(payload, ensure_ascii=False, sort_keys=True)
    )


def _extract_content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                parts.append(str(part.get("text") or ""))
            else:
                parts.append(str(getattr(part, "text", "") or ""))
        return " ".join(part for part in parts if part)
    if content is None:
        return ""
    return str(content)


def _extract_chat_text(result: Any) -> str:
    """SDK chat_completion 응답에서 메시지 본문을 꺼낸다."""
    if result is None:
        return ""
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        choices = result.get("choices")
        if isinstance(choices, list) and choices:
            return _extract_chat_text(choices[0])
        if "message" in result:
            return _extract_chat_text(result["message"])
        if "content" in result:
            return _extract_content_text(result["content"])
        if "generated_text" in result:
            return str(result.get("generated_text") or "")
        return ""
    if isinstance(result, list):
        return _extract_chat_text(result[0]) if result else ""

    choices = getattr(result, "choices", None)
    if choices:
        return _extract_chat_text(choices[0])
    message = getattr(result, "message", None)
    if message is not None:
        return _extract_chat_text(message)
    content = getattr(result, "content", None)
    if content is not None:
        return _extract_content_text(content)
    generated = getattr(result, "generated_text", None)
    if generated is not None:
        return str(generated)
    return ""


def _call_hf_model(
    payload: dict, token: str, model: str, timeout: float
) -> str:
    from huggingface_hub import InferenceClient

    client = InferenceClient(model=model, token=token, timeout=timeout)
    result = client.chat_completion(
        messages=[
            {"role": "system", "content": _hf_system_prompt()},
            {"role": "user", "content": _hf_prompt(payload)},
        ],
        model=model,
        max_tokens=180,
        temperature=0.3,
    )
    return _extract_chat_text(result)


def _clean_hf_text(text: Any) -> str:
    if not isinstance(text, str):
        return ""
    text = text.strip().strip("\"'").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def generate_explanation(
    season: str,
    scores: dict[str, float] | None,
    features: dict | None,
    palette: dict | None,
    cast_warning: bool = False,
    tone: str | None = None,
    tone_scores: dict[str, float] | None = None,
    feature_scores: dict[str, float | None] | None = None,
    tone_conditional_scores: dict[str, float] | None = None,
) -> str:
    """HF가 설정되어 있으면 생성 결과를, 아니면 로컬 템플릿 해설을 반환한다."""
    local = local_explanation(
        season,
        scores,
        features,
        palette,
        cast_warning,
        tone=tone,
        tone_scores=tone_scores,
        feature_scores=feature_scores,
        tone_conditional_scores=tone_conditional_scores,
    )
    config = _hf_config()
    if config is None:
        return local

    token, model, timeout = config
    try:
        rationale = (
            _tone_rationale(
                season,
                tone,
                features,
                feature_scores,
                tone_scores,
                palette,
                scores=scores,
                conditional_scores=tone_conditional_scores,
            )
            if tone
            else None
        )
        payload = _hf_payload(
            season,
            scores,
            features,
            palette,
            cast_warning,
            tone=tone,
            tone_scores=tone_scores,
            tone_rationale=rationale,
        )
        generated = _call_hf_model(payload, token, model, timeout)
        cleaned = _clean_hf_text(generated)
        if not cleaned:
            log.info("HF explanation returned empty text; using local explanation")
            return local
        return cleaned
    except Exception as exc:  # noqa: BLE001 - 해설 실패가 분석 전체를 실패시키면 안 된다
        log.warning("HF explanation failed (%s); using local explanation", type(exc).__name__)
        return local

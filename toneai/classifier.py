"""퍼스널 컬러 판정 (규칙 기반).

부위별 대표색(ColorInfo)에서 4가지 특징을 -1 ~ +1 점수로 계산한다.
  - undertone: -1(쿨) ~ +1(웜)   피부 색상각 · b*, 입술 색상각, 머리카락 색상각
  - lightness: -1(어두움) ~ +1(밝음)  피부 L*
  - chroma:    -1(탁함) ~ +1(선명)    피부 · 입술 C*
  - contrast:  -1(낮음) ~ +1(높음)    피부와 머리카락 · 눈동자의 명도 차

각 시즌은 특징 공간의 기준점(prototype)을 가지며,
기준점과의 가중 거리를 softmax로 바꿔 시즌 확률을 만든다.

기준값(CENTER, SCALE)은 초기 추정치이며 실제 사진으로 보정이 필요하다.
"""

from __future__ import annotations

import math

SEASONS = ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]
FEATURES = ["undertone", "lightness", "chroma", "contrast"]

# 시즌 기준점: (undertone, lightness, chroma, contrast)
PROTOTYPES = {
    "spring_warm": {"undertone": 1.0, "lightness": 0.6, "chroma": 0.6, "contrast": 0.0},
    "summer_cool": {"undertone": -1.0, "lightness": 0.6, "chroma": -0.6, "contrast": -0.6},
    "autumn_warm": {"undertone": 1.0, "lightness": -0.6, "chroma": -0.6, "contrast": 0.0},
    "winter_cool": {"undertone": -1.0, "lightness": -0.2, "chroma": 0.8, "contrast": 0.8},
}

# 특징별 중요도: 웜/쿨 구분이 가장 중요하다
WEIGHTS = {"undertone": 2.0, "lightness": 1.0, "chroma": 1.0, "contrast": 0.8}

# softmax 온도: 작을수록 1위 확률이 커진다
TEMPERATURE = 0.6

# 측정값 → 점수 변환 기준 (center, scale): score = tanh((value - center) / scale)
SKIN_HUE = (57.0, 7.0)       # 피부 색상각(도). 높을수록 노란 기 → 웜
SKIN_B = (16.0, 4.0)         # 피부 b*. 높을수록 노란 기 → 웜
LIP_HUE = (25.0, 8.0)        # 입술 색상각. 높을수록 코랄 → 웜, 낮을수록 핑크 → 쿨
HAIR_HUE = (60.0, 12.0)      # 머리카락 색상각. 골드 · 레드브라운 → 웜
SKIN_L = (66.0, 8.0)         # 피부 명도
SKIN_C = (18.0, 4.0)         # 피부 채도
LIP_C = (30.0, 8.0)          # 입술 채도
CONTRAST = (42.0, 10.0)      # 피부와 머리 · 눈의 평균 명도 차


def _t(value: float, ref: tuple[float, float]) -> float:
    center, scale = ref
    return math.tanh((value - center) / scale)


def _hue(value: float) -> float:
    """색상각을 -180 ~ 180도로 바꾼다. 358도는 -2도(분홍 쪽)이지 '아주 노란색'이 아니다."""
    return (value + 180.0) % 360.0 - 180.0


def _weighted(parts: list[tuple[float, float]]) -> float | None:
    """(score, weight) 목록의 가중 평균. 비어 있으면 None."""
    total = sum(w for _, w in parts)
    if total == 0:
        return None
    return sum(s * w for s, w in parts) / total


def compute_features(colors: dict) -> dict[str, float | None]:
    """부위별 색에서 특징 점수(-1 ~ +1)를 계산한다. 계산할 수 없으면 None."""
    skin, hair, eyes, lips = (colors.get(k) for k in ("skin", "hair", "eyes", "lips"))

    undertone_parts = []
    if skin:
        skin_u = 0.6 * _t(_hue(skin["hue"]), SKIN_HUE) + 0.4 * _t(skin["lab"][2], SKIN_B)
        undertone_parts.append((skin_u, 0.65))
    if lips:
        undertone_parts.append((_t(_hue(lips["hue"]), LIP_HUE), 0.20))
    if hair and hair["chroma"] > 6:  # 무채색에 가까운 검은 머리는 색상각이 의미 없음
        undertone_parts.append((_t(_hue(hair["hue"]), HAIR_HUE), 0.15))

    lightness = _t(skin["lightness"], SKIN_L) if skin else None

    chroma_parts = []
    if skin:
        chroma_parts.append((_t(skin["chroma"], SKIN_C), 0.7))
    if lips:
        chroma_parts.append((_t(lips["chroma"], LIP_C), 0.3))

    contrast = None
    if skin:
        diffs = [abs(skin["lightness"] - p["lightness"]) for p in (hair, eyes) if p]
        if diffs:
            contrast = _t(sum(diffs) / len(diffs), CONTRAST)

    return {
        "undertone": _weighted(undertone_parts),
        "lightness": lightness,
        "chroma": _weighted(chroma_parts),
        "contrast": contrast,
    }


def season_scores(features: dict[str, float | None]) -> dict[str, float]:
    """특징 점수로 시즌 확률(합계 1)을 계산한다. 없는 특징은 제외한다."""
    available = [f for f in FEATURES if features.get(f) is not None]
    if not available:
        return {s: 1 / len(SEASONS) for s in SEASONS}

    total_w = sum(WEIGHTS[f] for f in available)
    logits = {}
    for season, proto in PROTOTYPES.items():
        dist = sum(WEIGHTS[f] * (features[f] - proto[f]) ** 2 for f in available) / total_w
        logits[season] = -dist / TEMPERATURE

    m = max(logits.values())
    exp = {s: math.exp(v - m) for s, v in logits.items()}
    z = sum(exp.values())
    return {s: exp[s] / z for s in SEASONS}


def _level(score: float | None) -> str | None:
    if score is None:
        return None
    if score > 0.33:
        return "high"
    if score < -0.33:
        return "low"
    return "medium"


def _undertone_label(score: float | None) -> str | None:
    if score is None:
        return None
    if score > 0.2:
        return "warm"
    if score < -0.2:
        return "cool"
    return "neutral"


def classify(colors: dict) -> dict:
    """SPEC 3.3: {"season", "scores", "features"} 반환. scores 합계 1."""
    feats = compute_features(colors)
    scores = season_scores(feats)

    # 반올림 후에도 합계가 정확히 1이 되도록 1위에 오차를 몰아준다
    rounded = {s: round(v, 3) for s, v in scores.items()}
    season = max(scores, key=scores.get)
    rounded[season] = round(rounded[season] + 1 - sum(rounded.values()), 3)

    return {
        "season": season,
        "scores": dict(sorted(rounded.items(), key=lambda kv: kv[1], reverse=True)),
        "features": {
            "undertone": _undertone_label(feats["undertone"]),
            "undertone_score": None if feats["undertone"] is None else round(feats["undertone"], 2),
            "lightness": _level(feats["lightness"]),
            "chroma": _level(feats["chroma"]),
            "contrast": _level(feats["contrast"]),
        },
    }

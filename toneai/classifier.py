"""퍼스널 컬러 판정 (규칙 기반, 12톤).

부위별 대표색(ColorInfo)에서 4가지 특징을 -1 ~ +1 점수로 계산한다.
  - undertone: -1(쿨) ~ +1(웜)   피부 색상각 · b*, 입술 색상각, 머리카락 색상각
  - lightness: -1(어두움) ~ +1(밝음)  피부 L*
  - chroma:    -1(탁함) ~ +1(선명)    피부 · 입술 C*
  - contrast:  -1(낮음) ~ +1(높음)    피부와 머리카락 · 눈동자의 명도 차

12개 톤은 특징 공간의 기준점(prototype)을 가지며,
기준점과의 가중 거리를 softmax로 바꿔 확률을 만든다.
계절 확률은 12톤 기준점에 TEMPERATURE를 적용한 softmax에서 소속 3톤을 합하고,
톤 조건부 확률 P(톤 | 계절)은 계절마다 소속 3톤만으로 TONE_TEMPERATURE softmax를 쓴다.
최종 tone_scores[톤]은 계절 확률 × P(톤 | 계절)이고, 계절을 먼저 고른 뒤 그 안에서 톤을 고른다.

기준값은 toneai/calibration.json에서 읽는다. 파일이 없으면 코드의 기본값을 쓴다.
"""

from __future__ import annotations

import copy
import json
import logging
import math
from pathlib import Path

SEASONS = ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]
TONES = [
    "spring_light",
    "spring_bright",
    "spring_true",
    "summer_light",
    "summer_true",
    "summer_mute",
    "autumn_mute",
    "autumn_true",
    "autumn_deep",
    "winter_true",
    "winter_bright",
    "winter_deep",
]
TONE_SEASON = {
    "spring_light": "spring_warm",
    "spring_bright": "spring_warm",
    "spring_true": "spring_warm",
    "summer_light": "summer_cool",
    "summer_true": "summer_cool",
    "summer_mute": "summer_cool",
    "autumn_mute": "autumn_warm",
    "autumn_true": "autumn_warm",
    "autumn_deep": "autumn_warm",
    "winter_true": "winter_cool",
    "winter_bright": "winter_cool",
    "winter_deep": "winter_cool",
}
FEATURES = ["undertone", "lightness", "chroma", "contrast"]

CALIBRATION_PATH = Path(__file__).with_name("calibration.json")

log = logging.getLogger(__name__)

REF_KEYS = (
    "SKIN_HUE",
    "SKIN_B",
    "LIP_HUE",
    "HAIR_HUE",
    "SKIN_L",
    "SKIN_C",
    "LIP_C",
    "CONTRAST",
)

_DEFAULT_CALIBRATION = {
    "SKIN_HUE": (57.0, 7.0),
    "SKIN_B": (16.0, 4.0),
    "LIP_HUE": (25.0, 8.0),
    "HAIR_HUE": (60.0, 12.0),
    "SKIN_L": (66.0, 8.0),
    "SKIN_C": (18.0, 4.0),
    "LIP_C": (30.0, 8.0),
    "CONTRAST": (42.0, 10.0),
    "PROTOTYPES": {
        "spring_light": {"undertone": 1.0, "lightness": 1.0, "chroma": 0.5009, "contrast": -0.2543},
        "spring_bright": {"undertone": 1.0, "lightness": 0.5862, "chroma": 0.8477, "contrast": 0.3312},
        "spring_true": {"undertone": 1.0, "lightness": 0.2138, "chroma": 0.4514, "contrast": -0.0769},
        "summer_light": {"undertone": -1.0, "lightness": 0.8899, "chroma": -0.443, "contrast": -0.9636},
        "summer_true": {"undertone": -1.0, "lightness": 0.3883, "chroma": -0.357, "contrast": -0.3105},
        "summer_mute": {"undertone": -1.0, "lightness": 0.5218, "chroma": -1.0, "contrast": -0.5259},
        "autumn_mute": {"undertone": 1.0, "lightness": -0.3909, "chroma": -0.8999, "contrast": -0.1381},
        "autumn_true": {"undertone": 1.0, "lightness": -0.4091, "chroma": -0.2836, "contrast": -0.1384},
        "autumn_deep": {"undertone": 1.0, "lightness": -1.0, "chroma": -0.6165, "contrast": 0.2765},
        "winter_true": {"undertone": -1.0, "lightness": -0.1885, "chroma": 0.5, "contrast": 0.98},
        "winter_bright": {"undertone": -1.0, "lightness": 0.2157, "chroma": 1.0, "contrast": 0.4454},
        "winter_deep": {"undertone": -1.0, "lightness": -0.6272, "chroma": 0.9, "contrast": 0.9746},
    },
    "WEIGHTS": {"undertone": 2.0, "lightness": 1.0, "chroma": 1.0, "contrast": 0.8},
    "TEMPERATURE": 0.6,
    "TONE_TEMPERATURE": 0.05,
}


def default_calibration() -> dict:
    return copy.deepcopy(_DEFAULT_CALIBRATION)


def normalize_calibration(raw: dict) -> dict:
    """빠진 항목은 기본값으로 채우고 숫자 · 구조를 검사한다."""
    cal = default_calibration()
    if not isinstance(raw, dict):
        raise ValueError("calibration 설정은 JSON 객체여야 합니다.")

    for key in REF_KEYS:
        if key in raw:
            value = raw[key]
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                raise ValueError(f"{key}는 [center, scale] 두 숫자여야 합니다.")
            center, scale = float(value[0]), float(value[1])
            if scale <= 0:
                raise ValueError(f"{key}의 scale은 0보다 커야 합니다.")
            cal[key] = (center, scale)

    if "PROTOTYPES" in raw and isinstance(raw["PROTOTYPES"], dict):
        raw_protos = raw["PROTOTYPES"]
        tone_keys = [tone for tone in TONES if tone in raw_protos]
        season_keys = [season for season in SEASONS if season in raw_protos]
        if season_keys and not tone_keys:
            log.warning(
                "calibration.json has legacy 4-season PROTOTYPES; using default 12-tone prototypes"
            )
        else:
            for tone in TONES:
                values = raw_protos.get(tone)
                if not isinstance(values, dict):
                    continue
                for feature in FEATURES:
                    if feature in values:
                        cal["PROTOTYPES"][tone][feature] = float(values[feature])

    if "WEIGHTS" in raw and isinstance(raw["WEIGHTS"], dict):
        for feature in FEATURES:
            if feature in raw["WEIGHTS"]:
                weight = float(raw["WEIGHTS"][feature])
                if weight < 0:
                    raise ValueError(f"WEIGHTS[{feature}]는 0 이상이어야 합니다.")
                cal["WEIGHTS"][feature] = weight

    if "TEMPERATURE" in raw:
        temperature = float(raw["TEMPERATURE"])
        if temperature <= 0:
            raise ValueError("TEMPERATURE는 0보다 커야 합니다.")
        cal["TEMPERATURE"] = temperature

    if "TONE_TEMPERATURE" in raw:
        tone_temperature = float(raw["TONE_TEMPERATURE"])
        if tone_temperature <= 0:
            raise ValueError("TONE_TEMPERATURE는 0보다 커야 합니다.")
        cal["TONE_TEMPERATURE"] = tone_temperature

    return cal


def load_calibration(path: str | Path | None = None) -> dict:
    """calibration.json을 읽는다. 파일이 없으면 코드의 기본값을 반환한다."""
    path = Path(path) if path is not None else CALIBRATION_PATH
    if not path.exists():
        return default_calibration()
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    return normalize_calibration(raw)


_LOADED_CALIBRATION = load_calibration()


def current_calibration() -> dict:
    """현재 classifier가 사용 중인 기준값의 복사본을 반환한다."""
    return copy.deepcopy(_LOADED_CALIBRATION)


# 톤 기준점: (undertone, lightness, chroma, contrast)
PROTOTYPES = _LOADED_CALIBRATION["PROTOTYPES"]

# 특징별 중요도: 웜/쿨 구분이 가장 중요하다
WEIGHTS = _LOADED_CALIBRATION["WEIGHTS"]

# softmax 온도: 계절 확률(12톤 전체 softmax 합산)에 쓴다
TEMPERATURE = _LOADED_CALIBRATION["TEMPERATURE"]

# 같은 계절 3톤 안에서 P(톤 | 계절)을 정하는 별도 softmax 온도
TONE_TEMPERATURE = _LOADED_CALIBRATION["TONE_TEMPERATURE"]

# 측정값 → 점수 변환 기준 (center, scale): score = tanh((value - center) / scale)
SKIN_HUE = _LOADED_CALIBRATION["SKIN_HUE"]       # 피부 색상각(도). 높을수록 노란 기 → 웜
SKIN_B = _LOADED_CALIBRATION["SKIN_B"]           # 피부 b*. 높을수록 노란 기 → 웜
LIP_HUE = _LOADED_CALIBRATION["LIP_HUE"]         # 입술 색상각. 높을수록 코랄 → 웜, 낮을수록 핑크 → 쿨
HAIR_HUE = _LOADED_CALIBRATION["HAIR_HUE"]       # 머리카락 색상각. 골드 · 레드브라운 → 웜
SKIN_L = _LOADED_CALIBRATION["SKIN_L"]           # 피부 명도
SKIN_C = _LOADED_CALIBRATION["SKIN_C"]           # 피부 채도
LIP_C = _LOADED_CALIBRATION["LIP_C"]             # 입술 채도
CONTRAST = _LOADED_CALIBRATION["CONTRAST"]       # 피부와 머리 · 눈의 평균 명도 차


def _resolve(calibration: dict | None) -> dict:
    return _LOADED_CALIBRATION if calibration is None else calibration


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


def compute_features(colors: dict, calibration: dict | None = None) -> dict[str, float | None]:
    """부위별 색에서 특징 점수(-1 ~ +1)를 계산한다. 계산할 수 없으면 None."""
    cal = _resolve(calibration)
    skin, hair, eyes, lips = (colors.get(k) for k in ("skin", "hair", "eyes", "lips"))

    undertone_parts = []
    if skin:
        skin_u = (
            0.6 * _t(_hue(skin["hue"]), cal["SKIN_HUE"])
            + 0.4 * _t(skin["lab"][2], cal["SKIN_B"])
        )
        undertone_parts.append((skin_u, 0.65))
    if lips:
        undertone_parts.append((_t(_hue(lips["hue"]), cal["LIP_HUE"]), 0.20))
    if hair and hair["chroma"] > 6:  # 무채색에 가까운 검은 머리는 색상각이 의미 없음
        undertone_parts.append((_t(_hue(hair["hue"]), cal["HAIR_HUE"]), 0.15))

    lightness = _t(skin["lightness"], cal["SKIN_L"]) if skin else None

    chroma_parts = []
    if skin:
        chroma_parts.append((_t(skin["chroma"], cal["SKIN_C"]), 0.7))
    if lips:
        chroma_parts.append((_t(lips["chroma"], cal["LIP_C"]), 0.3))

    contrast = None
    if skin:
        diffs = [abs(skin["lightness"] - p["lightness"]) for p in (hair, eyes) if p]
        if diffs:
            contrast = _t(sum(diffs) / len(diffs), cal["CONTRAST"])

    return {
        "undertone": _weighted(undertone_parts),
        "lightness": lightness,
        "chroma": _weighted(chroma_parts),
        "contrast": contrast,
    }


def _softmax_over(
    features: dict[str, float | None],
    calibration: dict,
    temperature: float,
    keys: list[str],
) -> dict[str, float]:
    available = [f for f in FEATURES if features.get(f) is not None]
    if not available:
        return {key: 1 / len(keys) for key in keys}

    weights = calibration["WEIGHTS"]
    prototypes = calibration["PROTOTYPES"]
    total_w = sum(weights[f] for f in available)
    if total_w == 0:
        return {key: 1 / len(keys) for key in keys}

    logits = {}
    for key in keys:
        proto = prototypes[key]
        dist = sum(weights[f] * (features[f] - proto[f]) ** 2 for f in available) / total_w
        logits[key] = -dist / temperature

    m = max(logits.values())
    exp = {key: math.exp(v - m) for key, v in logits.items()}
    z = sum(exp.values())
    return {key: exp[key] / z for key in keys}


def _base_tone_scores(
    features: dict[str, float | None], calibration: dict
) -> dict[str, float]:
    """12톤 전체 softmax. 계절 확률 계산의 기반이 된다."""
    return _softmax_over(features, calibration, calibration["TEMPERATURE"], TONES)


def tone_conditional_scores(
    features: dict[str, float | None], calibration: dict | None = None
) -> dict[str, float]:
    """P(톤 | 계절). 각 계절의 소속 3톤만으로 TONE_TEMPERATURE softmax를 계산한다."""
    cal = _resolve(calibration)
    result: dict[str, float] = {}
    for season in SEASONS:
        tones = [tone for tone in TONES if TONE_SEASON[tone] == season]
        result.update(
            _softmax_over(features, cal, cal["TONE_TEMPERATURE"], tones)
        )
    return result


conditional_tone_scores = tone_conditional_scores


def season_scores(features: dict[str, float | None], calibration: dict | None = None) -> dict[str, float]:
    """특징 점수로 시즌 확률(합계 1)을 계산한다. 12톤 softmax에서 소속 3톤을 합한다."""
    cal = _resolve(calibration)
    base = _base_tone_scores(features, cal)
    return {
        season: sum(base[tone] for tone in TONES if TONE_SEASON[tone] == season)
        for season in SEASONS
    }


def tone_scores(features: dict[str, float | None], calibration: dict | None = None) -> dict[str, float]:
    """최종 12톤 확률(합계 1). scores[계절] × P(톤 | 계절)."""
    cal = _resolve(calibration)
    seasons = season_scores(features, cal)
    conditional = tone_conditional_scores(features, cal)
    return {
        tone: seasons[TONE_SEASON[tone]] * conditional[tone]
        for tone in TONES
    }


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


def _round_scores(raw: dict[str, float], keys: list[str]) -> dict[str, float]:
    """소수 셋째 자리로 반올림하고 1위에 오차를 몰아 합계를 1로 맞춘 뒤 높은 순으로 정렬한다."""
    rounded = {key: round(float(raw[key]), 3) for key in keys}
    top = max(keys, key=lambda key: raw[key])
    rounded[top] = round(rounded[top] + 1 - sum(rounded.values()), 3)
    return dict(sorted(rounded.items(), key=lambda kv: kv[1], reverse=True))


def _round_tone_scores(
    raw: dict[str, float], rounded_scores: dict[str, float]
) -> dict[str, float]:
    """톤 점수를 반올림하되 계절별 합이 반올림된 scores와 정확히 같도록 각 계절 1위에 오차를 몰아준다."""
    rounded = {tone: round(float(raw[tone]), 3) for tone in TONES}
    for season in SEASONS:
        tones = [tone for tone in TONES if TONE_SEASON[tone] == season]
        top = max(tones, key=lambda tone: raw[tone])
        delta = round(float(rounded_scores[season]) - sum(rounded[t] for t in tones), 3)
        rounded[top] = round(rounded[top] + delta, 3)
    return dict(sorted(rounded.items(), key=lambda kv: kv[1], reverse=True))


def classify(colors: dict, calibration: dict | None = None) -> dict:
    """SPEC 10.2: 계층 판정으로 12톤과 4계절 결과를 반환한다."""
    cal = _resolve(calibration)
    feats = compute_features(colors, cal)
    tone_raw = tone_scores(feats, cal)
    season_raw = season_scores(feats, cal)
    season = max(season_raw, key=season_raw.get)
    season_tones = [tone for tone in TONES if TONE_SEASON[tone] == season]
    tone = max(season_tones, key=lambda candidate: tone_raw[candidate])
    rounded_scores = _round_scores(season_raw, SEASONS)

    return {
        "season": season,
        "scores": rounded_scores,
        "tone": tone,
        "tone_scores": _round_tone_scores(tone_raw, rounded_scores),
        "features": {
            "undertone": _undertone_label(feats["undertone"]),
            "undertone_score": None if feats["undertone"] is None else round(feats["undertone"], 2),
            "lightness": _level(feats["lightness"]),
            "chroma": _level(feats["chroma"]),
            "contrast": _level(feats["contrast"]),
        },
    }

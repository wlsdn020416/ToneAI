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

TONE_RATIONALE_FEATURES = {
    "spring_light": ("lightness", "contrast"),
    "spring_bright": ("chroma", "contrast"),
    "spring_true": ("lightness", "chroma"),
    "summer_light": ("lightness", "contrast"),
    "summer_true": ("chroma", "contrast"),
    "summer_mute": ("chroma",),
    "autumn_mute": ("chroma",),
    "autumn_true": ("lightness", "chroma"),
    "autumn_deep": ("lightness", "contrast"),
    "winter_true": ("chroma", "contrast"),
    "winter_bright": ("chroma",),
    "winter_deep": ("lightness", "contrast"),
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
DEFAULT_HF_TIMEOUT = 5.0

LIGHTING_GUIDE = "조명 색이 치우쳐 결과가 부정확할 수 있으니 흰 종이를 얼굴 옆에 두고 다시 촬영해 보세요."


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


def _tone_measurement_sentence(
    season: str, tone: str, features: dict | None, palette: dict | None
) -> str:
    season_name = SEASON_NAMES.get(season, season)
    tone_name = _tone_name(tone, palette)
    evidence = _feature_clauses(features, TONE_RATIONALE_FEATURES.get(tone))
    measured = _feature_clauses(features)
    if evidence:
        rationale = (
            f"같은 {season_name} 3톤 중에서도 {', '.join(evidence)}가 두드러져 "
            f"{_with_ro(tone_name)} 판정했고"
        )
    else:
        rationale = (
            f"같은 {season_name} 3톤 중에서 특징을 비교해 {_with_ro(tone_name)} 판정했고"
        )
    if not measured:
        return f"{rationale}, 부위별 색 특징을 충분히 측정하지 못해 세부 특징은 생략했습니다."
    return f"{rationale}, 측정 결과 {', '.join(measured)} 특징이 나타났습니다."


def _palette_sentence(
    season: str, palette: dict | None, tentative: bool, tone: str | None = None
) -> str:
    palette = palette or {}
    name = _tone_name(tone, palette) if tone else _season_name(season, palette)
    best = list(palette.get("best") or [])
    lip = list(palette.get("lip") or [])
    hair = list(palette.get("hair") or [])

    parts = []
    if best:
        parts.append("베스트 컬러 " + ", ".join(best[:3]))
    if lip:
        parts.append(f"립 컬러 {lip[0]}")
    if hair:
        parts.append(f"헤어 컬러 {hair[0]}")

    prefix = "참고로 추천 팔레트는" if tentative else "추천 팔레트는"
    if parts:
        return f"{prefix} {name}이며, {' / '.join(parts)}를 활용해 보세요."
    return f"{prefix} {name}입니다."


def local_explanation(
    season: str,
    scores: dict[str, float] | None,
    features: dict | None,
    palette: dict | None,
    cast_warning: bool = False,
    tone: str | None = None,
    tone_scores: dict[str, float] | None = None,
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
            f"현재 측정에서는 {top_name} 가능성이 가장 높지만 {second_name}와 점수가 비슷해 "
            f"단정하기 어렵고, {LIGHTING_GUIDE}"
        )
    elif cast_warning:
        season_sentence = (
            f"현재 측정에서는 {top_name} 가능성이 가장 높지만, {LIGHTING_GUIDE}"
        )
    elif close:
        season_sentence = (
            f"{top_name}와 {second_name}의 점수가 비슷해 단정하기 어렵지만, "
            f"현재 측정에서는 {top_name} 가능성이 조금 더 높습니다."
        )
    else:
        season_sentence = f"측정된 색을 기준으로 {top_name} 가능성이 가장 높습니다."

    if tone:
        measurement_sentence = _tone_measurement_sentence(
            top_season, tone, features, palette
        )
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
) -> dict:
    """Hugging Face에 보낼 진단 결과만 추린다. 사진 · 파일명 · 색 픽셀은 넣지 않는다."""
    features = features or {}
    palette = palette or {}
    return {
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
            "best": list(palette.get("best") or [])[:4],
            "lip": list(palette.get("lip") or [])[:2],
            "hair": list(palette.get("hair") or [])[:2],
        },
        "cast_warning": bool(cast_warning),
    }


def _hf_system_prompt() -> str:
    return (
        "당신은 퍼스널 컬러 진단 결과를 한국어로 설명하는 도우미입니다. "
        "반드시 2~3문장으로 작성하고, 주어진 진단 결과에 없는 내용은 추측하지 마세요. "
        "측정되지 않은 특징(null)은 언급하지 마세요. "
        "시즌 점수가 비슷하거나 cast_warning이 true이면 단정하지 말고 조명 안내를 포함하세요."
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
    )
    config = _hf_config()
    if config is None:
        return local

    token, model, timeout = config
    try:
        payload = _hf_payload(season, scores, features, palette, cast_warning)
        generated = _call_hf_model(payload, token, model, timeout)
        cleaned = _clean_hf_text(generated)
        if not cleaned:
            log.info("HF explanation returned empty text; using local explanation")
            return local
        return cleaned
    except Exception as exc:  # noqa: BLE001 - 해설 실패가 분석 전체를 실패시키면 안 된다
        log.warning("HF explanation failed (%s); using local explanation", type(exc).__name__)
        return local

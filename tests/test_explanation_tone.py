import json

import pytest

from toneai import classifier, explanation
from toneai.palette import get_palette

EXPECTED_DIRECTIONS = {
    "spring_light": "명도가 높",
    "spring_bright": "채도가 높",
    "spring_true": "명도가 낮",
    "summer_light": "명도가 높",
    "summer_true": "채도가 높",
    "summer_mute": "채도가 낮",
    "autumn_mute": "명도가 높",
    "autumn_true": "명도가 높",
    "autumn_deep": "명도가 낮",
    "winter_true": "명도가 높",
    "winter_bright": "명도가 높",
    "winter_deep": "명도가 낮",
}


def _tone_inputs(tone):
    calibration = classifier.default_calibration()
    proto = dict(calibration["PROTOTYPES"][tone])
    features = {
        "undertone": classifier._undertone_label(proto["undertone"]),
        "undertone_score": round(proto["undertone"], 2),
        "lightness": classifier._level(proto["lightness"]),
        "chroma": classifier._level(proto["chroma"]),
        "contrast": classifier._level(proto["contrast"]),
    }
    season = classifier.TONE_SEASON[tone]
    scores = classifier.season_scores(proto, calibration)
    tone_scores = classifier.tone_scores(proto, calibration)
    palette = get_palette(tone)
    return season, scores, features, palette, tone_scores, proto


@pytest.mark.parametrize("tone", classifier.TONES)
def test_tone_prototype_explanation_names_tone_and_direction(tone):
    season, scores, features, palette, tone_scores, proto = _tone_inputs(tone)

    text = explanation.local_explanation(
        season,
        scores,
        features,
        palette,
        tone=tone,
        tone_scores=tone_scores,
        feature_scores=proto,
    )

    assert explanation.TONE_NAMES[tone] in text
    assert EXPECTED_DIRECTIONS[tone] in text
    assert "가깝" in text


def test_tone_boundary_mentions_both_tones():
    season, scores, features, _, _, proto = _tone_inputs("spring_true")
    tone_scores = {tone: 0.0 for tone in classifier.TONES}
    tone_scores["spring_true"] = 0.205
    tone_scores["spring_light"] = 0.202
    tone_scores["spring_bright"] = 0.10

    text = explanation.local_explanation(
        season,
        scores,
        features,
        get_palette("spring_true"),
        tone="spring_true",
        tone_scores=tone_scores,
        feature_scores=proto,
    )

    assert "봄 웜 트루" in text
    assert "봄 웜 라이트" in text
    assert "경계" in text


def test_tone_clear_margin_is_not_boundary():
    season, scores, features, _, _, proto = _tone_inputs("spring_light")
    tone_scores = {tone: 0.0 for tone in classifier.TONES}
    tone_scores["spring_light"] = 0.30
    tone_scores["spring_true"] = 0.12
    tone_scores["spring_bright"] = 0.10

    text = explanation.local_explanation(
        season,
        scores,
        features,
        get_palette("spring_light"),
        tone="spring_light",
        tone_scores=tone_scores,
        feature_scores=proto,
    )

    assert "경계" not in text
    assert "명도가 높" in text


def test_hf_payload_contains_sibling_rationale_and_boundary(monkeypatch):
    from types import SimpleNamespace

    import huggingface_hub

    for key in ("TONEAI_HF_TOKEN", "TONEAI_HF_MODEL", "TONEAI_HF_TIMEOUT"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TONEAI_HF_TOKEN", "test-token")
    monkeypatch.setenv("TONEAI_HF_MODEL", "mock/model")
    calls = {}

    class FakeInferenceClient:
        def __init__(self, model=None, token=None, timeout=None):
            pass

        def chat_completion(self, **kwargs):
            calls["kwargs"] = kwargs
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="모의 해설입니다.")
                    )
                ]
            )

    monkeypatch.setattr(huggingface_hub, "InferenceClient", FakeInferenceClient)
    season, scores, features, palette, tone_scores, proto = _tone_inputs("spring_true")
    tone_scores = dict(tone_scores)
    tone_scores["spring_true"] = 0.204
    tone_scores["spring_light"] = 0.202

    text = explanation.generate_explanation(
        season,
        scores,
        features,
        palette,
        tone="spring_true",
        tone_scores=tone_scores,
        feature_scores=proto,
    )

    assert text == "모의 해설입니다."
    messages = calls["kwargs"]["messages"]
    user_prompt = messages[1]["content"]
    payload = json.loads(user_prompt.split("진단 결과: ", 1)[1])
    assert payload["tone"] == "spring_true"
    assert "tone_scores" in payload
    rationale = payload["tone_rationale"]
    assert rationale["summary"]
    assert rationale["comparisons"]
    assert rationale["boundary"]["is_close"] is True
    assert rationale["boundary"]["other_tone"] == "spring_light"
    assert rationale["boundary"]["threshold"] == explanation.TONE_CLOSE_MARGIN
    assert "tone_rationale" in messages[0]["content"]
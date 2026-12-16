import json

import pytest

from toneai import classifier, explanation
from toneai.palette import SEASONS, TONES, get_palette

EXPECTED_DIRECTIONS = {
    "spring_light": "명도가 높",
    "spring_bright": "명도가 낮",
    "spring_true": "명도가 낮",
    "summer_light": "명도가 높",
    "summer_true": "채도가 높",
    "summer_mute": "채도가 낮",
    "autumn_mute": "채도가 낮",
    "autumn_true": "채도가 높",
    "autumn_deep": "명도가 낮",
    "winter_true": "명도가 높",
    "winter_bright": "명도가 높",
    "winter_deep": "명도가 낮",
}


def _tone_inputs(tone):
    calibration = classifier.current_calibration()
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
    conditional = classifier.tone_conditional_scores(proto, calibration)
    palette = get_palette(tone)
    return season, scores, features, palette, tone_scores, conditional, proto


@pytest.mark.parametrize("tone", classifier.TONES)
def test_tone_prototype_explanation_names_tone_and_direction(tone):
    (
        season,
        scores,
        features,
        palette,
        tone_scores,
        conditional,
        proto,
    ) = _tone_inputs(tone)

    text = explanation.local_explanation(
        season,
        scores,
        features,
        palette,
        tone=tone,
        tone_scores=tone_scores,
        feature_scores=proto,
        tone_conditional_scores=conditional,
    )

    assert explanation.TONE_NAMES[tone] in text
    assert EXPECTED_DIRECTIONS[tone] in text
    assert "가깝" in text
    assert "경계" not in text


@pytest.mark.parametrize(
    "tone_a,tone_b",
    [
        ("spring_light", "spring_true"),
        ("spring_bright", "spring_true"),
        ("summer_light", "summer_true"),
        ("summer_true", "summer_mute"),
        ("autumn_mute", "autumn_true"),
        ("autumn_true", "autumn_deep"),
        ("winter_true", "winter_bright"),
    ],
)
def test_tone_midpoint_is_boundary(tone_a, tone_b):
    calibration = classifier.current_calibration()
    prototypes = calibration["PROTOTYPES"]
    mid = {
        feature: (prototypes[tone_a][feature] + prototypes[tone_b][feature]) / 2
        for feature in classifier.FEATURES
    }
    season = classifier.TONE_SEASON[tone_a]
    features = {
        "undertone": classifier._undertone_label(mid["undertone"]),
        "undertone_score": round(mid["undertone"], 2),
        "lightness": classifier._level(mid["lightness"]),
        "chroma": classifier._level(mid["chroma"]),
        "contrast": classifier._level(mid["contrast"]),
    }
    conditional = classifier.tone_conditional_scores(mid, calibration)
    season_tones = [
        tone
        for tone in classifier.TONES
        if classifier.TONE_SEASON[tone] == season
    ]
    tone = max(season_tones, key=lambda candidate: conditional[candidate])
    scores = classifier.season_scores(mid, calibration)
    tone_scores = classifier.tone_scores(mid, calibration)

    text = explanation.local_explanation(
        season,
        scores,
        features,
        get_palette(tone),
        tone=tone,
        tone_scores=tone_scores,
        feature_scores=mid,
        tone_conditional_scores=conditional,
    )

    assert "경계" in text
    assert explanation.TONE_NAMES[tone] in text
    other = tone_b if tone == tone_a else tone_a
    assert explanation.TONE_NAMES[other] in text


def test_tone_clear_margin_is_not_boundary():
    season, scores, features, palette, tone_scores, conditional, proto = _tone_inputs(
        "spring_light"
    )

    text = explanation.local_explanation(
        season,
        scores,
        features,
        palette,
        tone="spring_light",
        tone_scores=tone_scores,
        feature_scores=proto,
        tone_conditional_scores=conditional,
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
    calibration = classifier.current_calibration()
    prototypes = calibration["PROTOTYPES"]
    mid = {
        feature: (prototypes["spring_true"][feature] + prototypes["spring_light"][feature])
        / 2
        for feature in classifier.FEATURES
    }
    season = "spring_warm"
    features = {
        "undertone": classifier._undertone_label(mid["undertone"]),
        "undertone_score": round(mid["undertone"], 2),
        "lightness": classifier._level(mid["lightness"]),
        "chroma": classifier._level(mid["chroma"]),
        "contrast": classifier._level(mid["contrast"]),
    }
    scores = classifier.season_scores(mid, calibration)
    conditional = classifier.tone_conditional_scores(mid, calibration)
    tone_scores = classifier.tone_scores(mid, calibration)

    text = explanation.generate_explanation(
        season,
        scores,
        features,
        get_palette("spring_true"),
        tone="spring_true",
        tone_scores=tone_scores,
        feature_scores=mid,
        tone_conditional_scores=conditional,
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
    assert rationale["boundary"]["threshold"] == explanation.TONE_CLOSE_MARGIN
    assert "tone_rationale" in messages[0]["content"]


@pytest.mark.parametrize("name, obj, conjunction", [
    ("브라운", "을", "과"),
    ("레몬", "을", "과"),
    ("코랄 오렌지", "를", "와"),
    ("피치", "를", "와"),
])
def test_color_particles_ignore_hex(name, obj, conjunction):
    color = explanation.COLOR_NAMES[name]
    label = f"{name}({color})"
    assert explanation._with_wa(label) == label + conjunction
    sentence = explanation._palette_sentence("spring_warm", {"hair": [color]}, False)
    assert f"{label}{obj} 활용해" in sentence


@pytest.mark.parametrize("palette_id", SEASONS + TONES)
def test_recommended_color_names_are_close(palette_id):
    palette = get_palette(palette_id)
    colors = palette["best"][:3] + palette["lip"][:1] + palette["hair"][:1]
    for color in colors:
        distance, name, _ = explanation._nearest_color_candidates(color)[0]
        assert distance < 15, (color, name, distance)

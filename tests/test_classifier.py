import json
import logging

import pytest

from toneai import classifier

EXPECTED_TONES = [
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
EXPECTED_TONE_SEASON = {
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

SAMPLE_COLORS = {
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
}


def test_tone_list_and_season_mapping():
    assert classifier.TONES == EXPECTED_TONES
    assert classifier.TONE_SEASON == EXPECTED_TONE_SEASON
    for season in classifier.SEASONS:
        members = [tone for tone in classifier.TONES if classifier.TONE_SEASON[tone] == season]
        assert len(members) == 3


def test_classify_tone_belongs_to_season_and_scores_sum_to_one():
    result = classifier.classify(SAMPLE_COLORS)

    assert set(result) >= {"season", "scores", "tone", "tone_scores", "features"}
    assert result["tone"] in classifier.TONES
    assert classifier.TONE_SEASON[result["tone"]] == result["season"]
    assert set(result["scores"]) == set(classifier.SEASONS)
    assert set(result["tone_scores"]) == set(classifier.TONES)
    assert sum(result["scores"].values()) == pytest.approx(1.0, abs=1e-9)
    assert sum(result["tone_scores"].values()) == pytest.approx(1.0, abs=1e-9)
    assert list(result["scores"].values()) == sorted(result["scores"].values(), reverse=True)
    assert list(result["tone_scores"].values()) == sorted(
        result["tone_scores"].values(), reverse=True
    )


def test_season_scores_equal_sum_of_member_tone_scores():
    result = classifier.classify(SAMPLE_COLORS)
    for season in classifier.SEASONS:
        expected = sum(
            result["tone_scores"][tone]
            for tone in classifier.TONES
            if classifier.TONE_SEASON[tone] == season
        )
        assert result["scores"][season] == pytest.approx(expected, abs=1e-9)

    feats = classifier.compute_features(SAMPLE_COLORS)
    raw_seasons = classifier.season_scores(feats)
    raw_tones = classifier.tone_scores(feats)
    for season in classifier.SEASONS:
        expected = sum(
            raw_tones[tone]
            for tone in classifier.TONES
            if classifier.TONE_SEASON[tone] == season
        )
        assert raw_seasons[season] == pytest.approx(expected, abs=1e-12)


def test_prototype_conditional_probability_at_least_point_six():
    calibration = classifier.current_calibration()
    prototypes = calibration["PROTOTYPES"]
    for tone in classifier.TONES:
        conditional = classifier.tone_conditional_scores(
            prototypes[tone], calibration
        )
        for season in classifier.SEASONS:
            season_tones = [
                item
                for item in classifier.TONES
                if classifier.TONE_SEASON[item] == season
            ]
            assert sum(conditional[item] for item in season_tones) == pytest.approx(1.0)
        assert conditional[tone] >= 0.6


def test_tone_with_missing_features_still_belongs_to_season():
    colors = {"skin": None, "hair": None, "eyes": None, "lips": None}
    result = classifier.classify(colors)
    assert classifier.TONE_SEASON[result["tone"]] == result["season"]
    assert sum(result["tone_scores"].values()) == pytest.approx(1.0, abs=1e-9)


def _probs(features):
    return classifier.tone_scores(features)


def test_monotonic_spring_lightness_increases_spring_light():
    values = [-0.4 + i * 0.1 for i in range(15)]
    probs = [
        _probs({"undertone": 1.0, "lightness": value, "chroma": 0.6, "contrast": 0.0})[
            "spring_light"
        ]
        for value in values
    ]
    assert all(b >= a - 1e-12 for a, b in zip(probs, probs[1:]))
    assert probs[-1] > probs[0]


def test_monotonic_summer_chroma_down_increases_summer_mute():
    values = [0.9 - i * 0.1 for i in range(19)]
    probs = [
        _probs({"undertone": -1.0, "lightness": 0.6, "chroma": value, "contrast": -0.6})[
            "summer_mute"
        ]
        for value in values
    ]
    assert all(b >= a - 1e-12 for a, b in zip(probs, probs[1:]))
    assert probs[-1] > probs[0]


def test_monotonic_autumn_lightness_down_increases_autumn_deep():
    values = [0.9 - i * 0.1 for i in range(19)]
    probs = [
        _probs({"undertone": 1.0, "lightness": value, "chroma": -0.6, "contrast": 0.0})[
            "autumn_deep"
        ]
        for value in values
    ]
    assert all(b >= a - 1e-12 for a, b in zip(probs, probs[1:]))
    assert probs[-1] > probs[0]


def test_monotonic_winter_chroma_up_increases_winter_bright():
    values = [-0.9 + i * 0.1 for i in range(19)]
    probs = [
        _probs({"undertone": -1.0, "lightness": -0.2, "chroma": value, "contrast": 0.8})[
            "winter_bright"
        ]
        for value in values
    ]
    assert all(b >= a - 1e-12 for a, b in zip(probs, probs[1:]))
    assert probs[-1] > probs[0]


def test_default_prototypes_average_to_v1_season_prototypes():
    v1 = {
        "spring_warm": {"undertone": 1.0, "lightness": 0.6, "chroma": 0.6, "contrast": 0.0},
        "summer_cool": {"undertone": -1.0, "lightness": 0.6, "chroma": -0.6, "contrast": -0.6},
        "autumn_warm": {"undertone": 1.0, "lightness": -0.6, "chroma": -0.6, "contrast": 0.0},
        "winter_cool": {"undertone": -1.0, "lightness": -0.2, "chroma": 0.8, "contrast": 0.8},
    }
    prototypes = classifier.default_calibration()["PROTOTYPES"]
    assert list(prototypes) == classifier.TONES
    for season, expected in v1.items():
        tones = [t for t in classifier.TONES if classifier.TONE_SEASON[t] == season]
        for feature in classifier.FEATURES:
            average = sum(prototypes[t][feature] for t in tones) / len(tones)
            assert average == pytest.approx(expected[feature], abs=1e-6)


def test_legacy_four_season_calibration_uses_default_12_tone_and_warns(tmp_path, caplog):
    legacy = {
        "SKIN_HUE": [57.0, 7.0],
        "PROTOTYPES": {
            "spring_warm": {"undertone": 0.9, "lightness": 0.5, "chroma": 0.4, "contrast": 0.1},
            "summer_cool": {"undertone": -0.9, "lightness": 0.5, "chroma": -0.4, "contrast": -0.1},
            "autumn_warm": {"undertone": 0.9, "lightness": -0.5, "chroma": -0.4, "contrast": 0.1},
            "winter_cool": {"undertone": -0.9, "lightness": -0.1, "chroma": 0.4, "contrast": 0.1},
        },
        "WEIGHTS": {"undertone": 2.0, "lightness": 1.0, "chroma": 1.0, "contrast": 0.8},
        "TEMPERATURE": 0.6,
    }
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(legacy), encoding="utf-8")

    with caplog.at_level(logging.WARNING, logger="toneai.classifier"):
        loaded = classifier.load_calibration(path)

    assert loaded["PROTOTYPES"] == classifier.default_calibration()["PROTOTYPES"]
    assert list(loaded["PROTOTYPES"]) == classifier.TONES
    assert (
        loaded["TONE_TEMPERATURE"]
        == classifier.default_calibration()["TONE_TEMPERATURE"]
    )
    assert any("legacy" in record.getMessage() for record in caplog.records)


def test_calibration_without_tone_temperature_uses_default(tmp_path):
    raw = classifier.default_calibration()
    raw.pop("TONE_TEMPERATURE")
    raw["PROTOTYPES"] = {
        tone: dict(values) for tone, values in raw["PROTOTYPES"].items()
    }
    raw = {
        **raw,
        **{
            key: list(raw[key]) if isinstance(raw[key], tuple) else raw[key]
            for key in classifier.REF_KEYS
        },
    }
    path = tmp_path / "calibration.json"
    path.write_text(json.dumps(raw), encoding="utf-8")

    loaded = classifier.load_calibration(path)

    assert (
        loaded["TONE_TEMPERATURE"]
        == classifier.default_calibration()["TONE_TEMPERATURE"]
    )
    assert loaded["PROTOTYPES"] == classifier.default_calibration()["PROTOTYPES"]

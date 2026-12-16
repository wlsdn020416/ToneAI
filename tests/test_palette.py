import re

import numpy as np
import pytest
from jsonschema import Draft202012Validator

palette_module = pytest.importorskip("toneai.palette")
SEASONS = palette_module.SEASONS
TONES = palette_module.TONES
get_palette = palette_module.get_palette

HEX_PATTERN = re.compile(r"^#[0-9A-F]{6}$")
EXPECTED_COUNTS = {"best": 12, "worst": 6, "lip": 4, "hair": 4}

TONE_ORDER = [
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

ALL_IDS = SEASONS + TONE_ORDER


@pytest.fixture(scope="session")
def palette_validator(result_schema):
    schema = {
        "$schema": result_schema["$schema"],
        "$defs": result_schema["$defs"],
        "$ref": "#/$defs/palette",
    }
    return Draft202012Validator(schema)


def _mean_best_lc(palette_id):
    from skimage.color import rgb2lab

    colors = get_palette(palette_id)["best"]
    rgbs = [[int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)] for c in colors]
    labs = rgb2lab(np.asarray(rgbs, dtype=float).reshape(1, -1, 3))[0]
    lightness = labs[:, 0].mean()
    chroma = np.hypot(labs[:, 1], labs[:, 2]).mean()
    return lightness, chroma


def test_seasons_list():
    assert SEASONS == ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]


def test_tones_list_order():
    assert TONES == TONE_ORDER


@pytest.mark.parametrize("palette_id", ALL_IDS)
def test_palette_format(palette_id, palette_validator):
    palette = get_palette(palette_id)

    palette_validator.validate(palette)
    assert palette["id"] == palette_id
    assert palette["season"] in SEASONS
    if palette_id in SEASONS:
        assert palette["season"] == palette_id
    else:
        assert palette["season"] == TONE_SEASON[palette_id]
    assert isinstance(palette["name"], str) and palette["name"]
    if palette_id in TONE_NAMES:
        assert palette["name"] == TONE_NAMES[palette_id]
    assert isinstance(palette["description"], str) and palette["description"]
    assert 2 <= len(re.findall(r"[.!?](?:\s|$)", palette["description"])) <= 3

    for key, count in EXPECTED_COUNTS.items():
        colors = palette[key]
        assert len(colors) == count
        assert all(HEX_PATTERN.fullmatch(color) for color in colors)


@pytest.mark.parametrize(
    "palette_id",
    ["", "spring", "autumn_cool", "spring_warm ", "spring_medium", "summer_bright", "SPRING_LIGHT"],
)
def test_unknown_id_raises_value_error(palette_id):
    with pytest.raises(ValueError):
        get_palette(palette_id)


@pytest.mark.parametrize(
    "lighter, darker",
    [
        ("spring_light", "spring_true"),
        ("summer_light", "summer_true"),
        ("autumn_true", "autumn_deep"),
        ("winter_true", "winter_deep"),
    ],
)
def test_lighter_tone_has_higher_lightness(lighter, darker):
    lighter_l, _ = _mean_best_lc(lighter)
    darker_l, _ = _mean_best_lc(darker)
    assert lighter_l > darker_l


@pytest.mark.parametrize(
    "mute, true",
    [
        ("summer_mute", "summer_true"),
        ("autumn_mute", "autumn_true"),
    ],
)
def test_mute_tone_has_lower_chroma(mute, true):
    _, mute_c = _mean_best_lc(mute)
    _, true_c = _mean_best_lc(true)
    assert mute_c < true_c


@pytest.mark.parametrize(
    "bright, true",
    [
        ("spring_bright", "spring_true"),
        ("winter_bright", "winter_true"),
    ],
)
def test_bright_tone_has_higher_chroma(bright, true):
    _, bright_c = _mean_best_lc(bright)
    _, true_c = _mean_best_lc(true)
    assert bright_c > true_c

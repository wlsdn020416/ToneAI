import re

import pytest
from jsonschema import Draft202012Validator

palette_module = pytest.importorskip("toneai.palette")
SEASONS = palette_module.SEASONS
get_palette = palette_module.get_palette

HEX_PATTERN = re.compile(r"^#[0-9A-F]{6}$")
EXPECTED_COUNTS = {"best": 12, "worst": 6, "lip": 4, "hair": 4}


@pytest.fixture(scope="session")
def palette_validator(result_schema):
    schema = {
        "$schema": result_schema["$schema"],
        "$defs": result_schema["$defs"],
        "$ref": "#/$defs/palette",
    }
    return Draft202012Validator(schema)


def test_seasons_list():
    assert SEASONS == ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]


@pytest.mark.parametrize("season", SEASONS)
def test_palette_format(season, palette_validator):
    palette = get_palette(season)

    palette_validator.validate(palette)
    assert palette["id"] == season
    assert isinstance(palette["name"], str) and palette["name"]
    assert isinstance(palette["description"], str) and palette["description"]

    for key, count in EXPECTED_COUNTS.items():
        colors = palette[key]
        assert len(colors) == count
        assert all(HEX_PATTERN.fullmatch(color) for color in colors)


@pytest.mark.parametrize("season", ["", "spring", "autumn_cool", "spring_warm "])
def test_unknown_season_raises_value_error(season):
    with pytest.raises(ValueError):
        get_palette(season)

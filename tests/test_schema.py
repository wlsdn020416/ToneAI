import json
import re
from copy import deepcopy
from pathlib import Path

import pytest
from jsonschema import ValidationError

ROOT = Path(__file__).resolve().parent.parent


def _spec_section_4_json_blocks():
    spec = (ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8")
    section = spec.split("## 4.", 1)[1].split("## 5.", 1)[0]
    blocks = re.findall(r"```json\s*(.*?)\s*```", section, re.S)
    return [json.loads(block) for block in blocks]


def test_spec_section_4_examples_pass_schema(validator):
    blocks = _spec_section_4_json_blocks()
    assert len(blocks) >= 2
    success, failure = blocks[0], blocks[1]
    assert success["ok"] is True
    assert failure["ok"] is False
    validator.validate(success)
    validator.validate(failure)


def test_mock_analyze_passes_schema(validator):
    from app import _mock_analyze

    validator.validate(_mock_analyze(None))


def test_web_mock_result_passes_schema(validator):
    path = ROOT / "web" / "mock" / "result.json"
    if not path.exists():
        pytest.skip("web/mock/result.json 이 없습니다.")
    data = json.loads(path.read_text(encoding="utf-8"))
    validator.validate(data)


def test_schema_allows_null_features(validator):
    from app import _mock_analyze

    result = _mock_analyze(None)
    result["features"] = {
        "undertone": None,
        "undertone_score": None,
        "lightness": None,
        "chroma": None,
        "contrast": None,
    }
    validator.validate(result)


def test_schema_rejects_missing_required_fields(validator):
    from app import _mock_analyze

    result = _mock_analyze(None)
    for field in ("ok", "season", "scores", "tone", "tone_scores", "colors", "features", "palette", "explanation"):
        missing = deepcopy(result)
        del missing[field]
        with pytest.raises(ValidationError):
            validator.validate(missing)

    failure = {"ok": False, "error": "face_not_found", "message": "실패"}
    for field in ("ok", "error", "message"):
        missing_failure = deepcopy(failure)
        del missing_failure[field]
        with pytest.raises(ValidationError):
            validator.validate(missing_failure)


def test_schema_rejects_invalid_white_balance(validator):
    from app import _mock_analyze

    valid = {
        "method": "white_patch",
        "gain": [1.0, 1.0, 1.0],
        "applied": False,
        "strength": 0.0,
        "estimated_gain": [0.878, 0.962, 1.217],
        "cast_warning": True,
    }
    result = _mock_analyze(None)
    result["white_balance"] = valid
    validator.validate(result)

    invalid_cases = [
        {**valid, "method": "manual"},
        {**valid, "gain": [1.0, 1.0]},
        {**valid, "gain": ["1.0", 1.0, 1.0]},
        {**valid, "applied": "false"},
        {**valid, "strength": "full"},
        {**valid, "estimated_gain": [1.0, 1.0, 1.0, 1.0]},
        {**valid, "cast_warning": 1},
        {k: v for k, v in valid.items() if k != "gain"},
    ]
    for bad in invalid_cases:
        bad_result = deepcopy(result)
        bad_result["white_balance"] = bad
        with pytest.raises(ValidationError):
            validator.validate(bad_result)


@pytest.mark.parametrize("strength", [0.0, 1.0])
def test_schema_allows_valid_white_balance_strength(validator, strength):
    from app import _mock_analyze

    result = _mock_analyze(None)
    result["white_balance"]["strength"] = strength
    validator.validate(result)


@pytest.mark.parametrize("strength", [0.5, -1.0])
def test_schema_rejects_invalid_white_balance_strength(validator, strength):
    from app import _mock_analyze

    result = _mock_analyze(None)
    result["white_balance"]["strength"] = strength
    with pytest.raises(ValidationError):
        validator.validate(result)


def test_schema_rejects_ok_result_without_tone(validator):
    from app import _mock_analyze

    result = _mock_analyze(None)
    missing_tone = deepcopy(result)
    del missing_tone["tone"]
    assert missing_tone["ok"] is True
    with pytest.raises(ValidationError):
        validator.validate(missing_tone)

    missing_tone_scores = deepcopy(result)
    del missing_tone_scores["tone_scores"]
    with pytest.raises(ValidationError):
        validator.validate(missing_tone_scores)


def test_schema_rejects_invalid_tone_values(validator):
    from app import _mock_analyze

    result = _mock_analyze(None)

    bad_tone = deepcopy(result)
    bad_tone["tone"] = "spring_medium"
    with pytest.raises(ValidationError):
        validator.validate(bad_tone)

    missing_tone_score = deepcopy(result)
    del missing_tone_score["tone_scores"]["winter_deep"]
    with pytest.raises(ValidationError):
        validator.validate(missing_tone_score)

    bad_palette_id = deepcopy(result)
    bad_palette_id["palette"]["id"] = "spring_medium"
    with pytest.raises(ValidationError):
        validator.validate(bad_palette_id)


def test_white_balance_is_optional(validator):
    from app import _mock_analyze

    result = _mock_analyze(None)
    del result["white_balance"]
    validator.validate(result)


def test_schema_rejects_invalid_results(validator):
    from app import _mock_analyze

    result = _mock_analyze(None)

    missing_score = deepcopy(result)
    del missing_score["scores"]["summer_cool"]
    with pytest.raises(ValidationError):
        validator.validate(missing_score)

    bad_hex = deepcopy(result)
    bad_hex["colors"]["skin"]["hex"] = "#abc"
    with pytest.raises(ValidationError):
        validator.validate(bad_hex)

    bad_error = {"ok": False, "error": "unknown_error", "message": "실패"}
    with pytest.raises(ValidationError):
        validator.validate(bad_error)

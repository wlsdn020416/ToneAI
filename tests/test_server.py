"""server.py API 테스트 (mock 모드)와 해설 생성 테스트."""

import importlib
import io
import json
import logging
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _explanation_inputs(season="spring_warm", scores=None, features=None):
    from toneai.palette import get_palette

    if scores is None:
        scores = {
            "spring_warm": 0.6,
            "autumn_warm": 0.25,
            "summer_cool": 0.1,
            "winter_cool": 0.05,
        }
    if features is None:
        features = {
            "undertone": "warm",
            "undertone_score": 0.6,
            "lightness": "high",
            "chroma": "high",
            "contrast": "medium",
        }
    palette = get_palette(season)
    return season, scores, features, palette


def _clear_hf_env(monkeypatch):
    for key in (
        "TONEAI_HF_TOKEN",
        "TONEAI_HF_MODEL",
        "TONEAI_HF_TIMEOUT",
        "HF_TOKEN",
        "HF_MODEL",
    ):
        monkeypatch.delenv(key, raising=False)


def test_explanation_local_template_without_hf(monkeypatch):
    import huggingface_hub
    from toneai import explanation

    _clear_hf_env(monkeypatch)

    class FailClient:
        def __init__(self, *args, **kwargs):
            raise AssertionError("HF client must not be created when environment is not configured")

    monkeypatch.setattr(huggingface_hub, "InferenceClient", FailClient)
    season, scores, features, palette = _explanation_inputs()

    text = explanation.generate_explanation(season, scores, features, palette)

    assert "봄 웜" in text
    assert "따뜻한 웜 언더톤" in text
    assert "높은 명도" in text
    assert "선명한 고채도" in text
    assert "중간 명도 대비" in text
    assert palette["best"][0] in text
    assert text.count(".") in (2, 3)


@pytest.mark.parametrize(
    "env",
    [
        {"TONEAI_HF_TOKEN": "token-only"},
        {"TONEAI_HF_MODEL": "model-only"},
        {"TONEAI_HF_TOKEN": "", "TONEAI_HF_MODEL": ""},
        {"TONEAI_HF_TOKEN": "   ", "TONEAI_HF_MODEL": "   "},
    ],
)
def test_explanation_requires_both_token_and_model(monkeypatch, env):
    import huggingface_hub
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    called = {"count": 0}

    class FailClient:
        def __init__(self, *args, **kwargs):
            called["count"] += 1
            raise AssertionError("HF client must not be created without token and model")

    monkeypatch.setattr(huggingface_hub, "InferenceClient", FailClient)
    season, scores, features, palette = _explanation_inputs()
    text = explanation.generate_explanation(season, scores, features, palette)

    assert called["count"] == 0
    assert "봄 웜" in text


def test_explanation_color_names_and_hex_format():
    import re

    from toneai import explanation

    season, scores, features, palette = _explanation_inputs()
    text = explanation.local_explanation(season, scores, features, palette)
    hexes = re.findall(r"\((#[0-9A-F]{6})\)", text)

    assert len(hexes) == 5
    assert len(set(hexes)) == 5
    for hex_color in palette["best"][:3] + palette["lip"][:1] + palette["hair"][:1]:
        assert f"({hex_color})" in text
    entries = explanation._palette_color_entries(palette)
    for key in ("best", "lip", "hair"):
            for entry in entries[key]:
                assert entry["label"] in text
                assert any(
                    entry["name"] == name or entry["name"].endswith(" " + name)
                    for name in explanation.COLOR_NAMES
                )


def test_explanation_duplicate_color_names_are_distinguished():
    import re

    from toneai import explanation

    season, scores, features, palette = _explanation_inputs()
    palette = dict(palette)
    palette["best"] = ["#FF7F50", "#FF7F51", "#FF7F52"]
    palette["lip"] = ["#FF7F53"]
    palette["hair"] = ["#FF7F54"]
    text = explanation.local_explanation(season, scores, features, palette)
    hexes = re.findall(r"\((#[0-9A-F]{6})\)", text)
    entries = explanation._palette_color_entries(palette)
    names = [
        entry["name"]
        for key in ("best", "lip", "hair")
        for entry in entries[key]
    ]

    assert len(hexes) == 5
    assert len(names) == 5
    assert len(names) == len(set(names))
    assert len(set(explanation.color_name(h) for h in hexes)) == 1


def test_all_palette_colors_have_korean_names():
    from toneai import explanation
    from toneai.palette import TONES, get_palette

    assert len(explanation.COLOR_NAMES) >= 30
    for tone in TONES:
        palette = get_palette(tone)
        for key in ("best", "worst", "lip", "hair"):
            for hex_color in palette[key]:
                name = explanation.color_name(hex_color)
                assert name in explanation.COLOR_NAMES


def test_explanation_omits_unmeasured_features(monkeypatch):
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    season, scores, _, palette = _explanation_inputs(
        features={
            "undertone": None,
            "undertone_score": None,
            "lightness": None,
            "chroma": None,
            "contrast": None,
        }
    )
    text = explanation.local_explanation(
        season, scores, {
            "undertone": None,
            "undertone_score": None,
            "lightness": None,
            "chroma": None,
            "contrast": None,
        }, palette
    )

    assert "언더톤" not in text
    assert "고채도" not in text
    assert "명도 대비" not in text
    assert "부위별 색 특징을 충분히 측정하지 못해" in text


def test_explanation_close_scores_and_cast_warning_are_tentative():
    from toneai import explanation

    season, _, features, palette = _explanation_inputs(
        scores={
            "spring_warm": 0.42,
            "autumn_warm": 0.38,
            "summer_cool": 0.12,
            "winter_cool": 0.08,
        }
    )
    close_scores = {
        "spring_warm": 0.42,
        "autumn_warm": 0.38,
        "summer_cool": 0.12,
        "winter_cool": 0.08,
    }
    close_text = explanation.local_explanation(
        season, close_scores, features, palette
    )
    assert "단정하기 어렵" in close_text
    assert "가장 높습니다" not in close_text

    warning_text = explanation.local_explanation(
        season, close_scores, features, palette, cast_warning=True
    )
    assert "단정하기 어렵" in warning_text
    assert "조명" in warning_text
    assert "흰 종이" in warning_text
    assert "가장 높습니다" not in warning_text


def test_explanation_close_margin_boundary():
    from toneai import explanation

    season, _, features, palette = _explanation_inputs()
    exact_margin = {
        "spring_warm": 0.55,
        "autumn_warm": 0.43,
        "summer_cool": 0.01,
        "winter_cool": 0.01,
    }
    assert exact_margin["spring_warm"] - exact_margin["autumn_warm"] > 0.12
    marginal_text = explanation.local_explanation(
        season, exact_margin, features, palette
    )
    assert "단정하기 어렵" in marginal_text
    assert "가장 높습니다" not in marginal_text

    over_margin = {
        "spring_warm": 0.56,
        "autumn_warm": 0.43,
        "summer_cool": 0.005,
        "winter_cool": 0.005,
    }
    clear_text = explanation.local_explanation(
        season, over_margin, features, palette
    )
    assert "단정하기 어렵" not in clear_text
    assert "가장 높습니다" in clear_text


def test_explanation_hf_success_uses_mock_sdk_chat_completion(monkeypatch):
    from types import SimpleNamespace

    import huggingface_hub
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    monkeypatch.setenv("TONEAI_HF_TOKEN", "secret-test-token")
    monkeypatch.setenv("TONEAI_HF_MODEL", "mock/model")
    calls = {}

    class FakeInferenceClient:
        def __init__(self, model=None, token=None, timeout=None):
            calls["init"] = {"model": model, "token": token, "timeout": timeout}

        def chat_completion(self, **kwargs):
            calls["method"] = "chat_completion"
            calls["kwargs"] = kwargs
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content="  모의 해설 첫 문장입니다. 두 번째 문장입니다.  "
                        )
                    )
                ]
            )

    monkeypatch.setattr(huggingface_hub, "InferenceClient", FakeInferenceClient)
    season, scores, features, palette = _explanation_inputs()

    text = explanation.generate_explanation(
        season, scores, features, palette, cast_warning=False
    )

    assert text == "모의 해설 첫 문장입니다. 두 번째 문장입니다."
    assert "secret-test-token" not in text
    assert calls["method"] == "chat_completion"
    assert calls["init"] == {
        "model": "mock/model",
        "token": "secret-test-token",
        "timeout": explanation.DEFAULT_HF_TIMEOUT,
    }
    assert calls["kwargs"]["model"] == "mock/model"
    assert calls["kwargs"]["max_tokens"] == 180
    assert calls["kwargs"]["temperature"] == 0.3
    messages = calls["kwargs"]["messages"]
    assert [message["role"] for message in messages] == ["system", "user"]

    user_prompt = messages[1]["content"]
    payload = json.loads(user_prompt.split("진단 결과: ", 1)[1])
    assert set(payload) == {
        "season",
        "scores",
        "features",
        "palette",
        "cast_warning",
    }
    payload_text = json.dumps(payload, ensure_ascii=False)
    assert "filename" not in payload_text
    assert "image" not in payload_text
    assert "photo" not in payload_text
    assert "colors" not in payload


@pytest.mark.parametrize("behavior", ["timeout", "auth_error", "empty", "none"])
def test_explanation_hf_failure_falls_back_to_local(monkeypatch, caplog, behavior):
    from types import SimpleNamespace

    import huggingface_hub
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    monkeypatch.setenv("TONEAI_HF_TOKEN", "super-secret-token-value")
    monkeypatch.setenv("TONEAI_HF_MODEL", "mock/model")

    class FakeInferenceClient:
        def __init__(self, model=None, token=None, timeout=None):
            pass

        def chat_completion(self, **kwargs):
            if behavior == "timeout":
                raise TimeoutError("timeout with super-secret-token-value")
            if behavior == "auth_error":
                raise RuntimeError("401 unauthorized super-secret-token-value")
            if behavior == "empty":
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(content="   \n\t ")
                        )
                    ]
                )
            return None

    monkeypatch.setattr(huggingface_hub, "InferenceClient", FakeInferenceClient)
    season, scores, features, palette = _explanation_inputs()
    expected = explanation.local_explanation(season, scores, features, palette)

    with caplog.at_level(logging.DEBUG):
        text = explanation.generate_explanation(season, scores, features, palette)

    assert text == expected
    assert "super-secret-token-value" not in text
    assert all(
        "super-secret-token-value" not in record.getMessage()
        for record in caplog.records
    )


def test_server_loads_dotenv_at_startup(tmp_path):
    import server

    keys = ("TONEAI_HF_TOKEN", "TONEAI_HF_MODEL", "TONEAI_HF_TIMEOUT")
    originals = {key: os.environ.get(key) for key in keys}
    try:
        for key in keys:
            os.environ.pop(key, None)
        env_path = tmp_path / ".env"
        env_path.write_text(
            "TONEAI_HF_TOKEN=dotenv-token\n"
            "TONEAI_HF_MODEL=dotenv/model\n"
            "TONEAI_HF_TIMEOUT=3.5\n",
            encoding="utf-8",
        )
        assert server.load_env(env_path) is True
        assert os.environ["TONEAI_HF_TOKEN"] == "dotenv-token"
        assert os.environ["TONEAI_HF_MODEL"] == "dotenv/model"
        assert os.environ["TONEAI_HF_TIMEOUT"] == "3.5"
    finally:
        for key, value in originals.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    os.environ["TONEAI_MOCK"] = "1"
    import server

    importlib.reload(server)
    with TestClient(server.app) as c:
        yield c
    os.environ.pop("TONEAI_MOCK", None)


def _png() -> bytes:
    img = np.full((64, 64, 3), 200, np.uint8)
    return cv2.imencode(".png", img)[1].tobytes()


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "mock": True}


def test_analyze_mock(client):
    from toneai.classifier import SEASONS, TONES

    r = client.post("/api/analyze", files={"image": ("a.png", _png(), "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert set(body["scores"]) == set(SEASONS)
    assert body["tone"] in TONES
    assert set(body["tone_scores"]) == set(TONES)
    assert sum(body["tone_scores"].values()) == pytest.approx(1.0)
    assert body["palette"]["id"] == body["tone"]
    assert body["palette"]["season"] == body["season"]


def test_analyze_not_image(client):
    r = client.post("/api/analyze", files={"image": ("a.txt", io.BytesIO(b"hello"), "text/plain")})
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_image"


def test_analyze_too_large(client):
    big = b"\x00" * (10 * 1024 * 1024 + 1)
    r = client.post("/api/analyze", files={"image": ("a.png", big, "image/png")})
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_image"


@pytest.mark.parametrize(
    "palette_id",
    ["winter_cool", "spring_light", "summer_mute", "autumn_deep", "winter_bright"],
)
def test_palette(client, palette_id):
    r = client.get(f"/api/palettes/{palette_id}")
    assert r.status_code == 200
    assert r.json()["id"] == palette_id
    assert client.get("/api/palettes/nope").status_code == 404


def test_cloth_mask_mock(client):
    import base64
    import re

    r = client.post("/api/cloth-mask", files={"image": ("a.png", _png(), "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["width"] == 64
    assert body["height"] == 64
    assert body["coverage"] == pytest.approx(0.4, abs=0.05)
    assert body["mask"].startswith("data:image/png;base64,")
    encoded = body["mask"].split(",", 1)[1]
    raw = base64.b64decode(encoded)
    img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
    assert img is not None
    assert img.shape == (64, 64)
    assert set(np.unique(img)) <= {0, 255}
    assert img[0, 0] == 0
    assert img[-1, 0] == 255
    assert body["coverage"] == pytest.approx(float((img == 255).mean()), abs=0.002)
    assert re.fullmatch(r"data:image/png;base64,[A-Za-z0-9+/=]+", body["mask"])


def test_cloth_mask_not_image(client):
    r = client.post(
        "/api/cloth-mask",
        files={"image": ("a.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_image"


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "ToneAI" in r.text
    assert client.get("/app.js").status_code == 200

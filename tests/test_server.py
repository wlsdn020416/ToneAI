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
    from toneai import explanation

    _clear_hf_env(monkeypatch)

    def fail_if_called(*args, **kwargs):
        raise AssertionError("HF must not be called when environment is not configured")

    monkeypatch.setattr(explanation, "_call_hf_model", fail_if_called)
    season, scores, features, palette = _explanation_inputs()

    text = explanation.generate_explanation(season, scores, features, palette)

    assert "봄 웜" in text
    assert "따뜻한 웜 언더톤" in text
    assert "높은 명도" in text
    assert "선명한 고채도" in text
    assert "중간 명도 대비" in text
    assert palette["best"][0] in text
    assert text.count(".") in (2, 3)


def test_explanation_requires_both_token_and_model(monkeypatch):
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    monkeypatch.setenv("TONEAI_HF_TOKEN", "token-only")
    called = {"count": 0}

    def fake(*args, **kwargs):
        called["count"] += 1
        return "모의 해설입니다."

    monkeypatch.setattr(explanation, "_call_hf_model", fake)
    season, scores, features, palette = _explanation_inputs()
    text = explanation.generate_explanation(season, scores, features, palette)

    assert called["count"] == 0
    assert "봄 웜" in text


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
    close_text = explanation.local_explanation(
        season, {
            "spring_warm": 0.42,
            "autumn_warm": 0.38,
            "summer_cool": 0.12,
            "winter_cool": 0.08,
        }, features, palette
    )
    assert "단정하기 어렵" in close_text
    assert "가장 높습니다" not in close_text

    warning_text = explanation.local_explanation(
        season, {
            "spring_warm": 0.42,
            "autumn_warm": 0.38,
            "summer_cool": 0.12,
            "winter_cool": 0.08,
        }, features, palette, cast_warning=True
    )
    assert "단정하기 어렵" in warning_text
    assert "조명" in warning_text
    assert "흰 종이" in warning_text
    assert "가장 높습니다" not in warning_text


def test_explanation_hf_success_uses_mock_response(monkeypatch):
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    monkeypatch.setenv("TONEAI_HF_TOKEN", "secret-test-token")
    monkeypatch.setenv("TONEAI_HF_MODEL", "mock/model")
    captured = {}

    def fake_call(payload, token, model, timeout):
        captured.update(payload=payload, token=token, model=model, timeout=timeout)
        return "  모의 해설 첫 문장입니다. 두 번째 문장입니다.  "

    monkeypatch.setattr(explanation, "_call_hf_model", fake_call)
    season, scores, features, palette = _explanation_inputs()

    text = explanation.generate_explanation(
        season, scores, features, palette, cast_warning=False
    )

    assert text == "모의 해설 첫 문장입니다. 두 번째 문장입니다."
    assert "secret-test-token" not in text
    assert captured["token"] == "secret-test-token"
    assert captured["model"] == "mock/model"
    assert set(captured["payload"]) == {
        "season",
        "scores",
        "features",
        "palette",
        "cast_warning",
    }
    payload_text = json.dumps(captured["payload"], ensure_ascii=False)
    assert "filename" not in payload_text
    assert "image" not in payload_text
    assert "photo" not in payload_text
    assert "colors" not in captured["payload"]


@pytest.mark.parametrize("behavior", ["timeout", "auth_error", "empty", "none"])
def test_explanation_hf_failure_falls_back_to_local(monkeypatch, caplog, behavior):
    from toneai import explanation

    _clear_hf_env(monkeypatch)
    monkeypatch.setenv("TONEAI_HF_TOKEN", "super-secret-token-value")
    monkeypatch.setenv("TONEAI_HF_MODEL", "mock/model")

    def fake_call(payload, token, model, timeout):
        if behavior == "timeout":
            raise TimeoutError("timeout with super-secret-token-value")
        if behavior == "auth_error":
            raise RuntimeError("401 unauthorized super-secret-token-value")
        if behavior == "empty":
            return "   \n\t "
        return None

    monkeypatch.setattr(explanation, "_call_hf_model", fake_call)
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
    r = client.post("/api/analyze", files={"image": ("a.png", _png(), "image/png")})
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert set(body["scores"]) == {"spring_warm", "summer_cool", "autumn_warm", "winter_cool"}


def test_analyze_not_image(client):
    r = client.post("/api/analyze", files={"image": ("a.txt", io.BytesIO(b"hello"), "text/plain")})
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_image"


def test_analyze_too_large(client):
    big = b"\x00" * (10 * 1024 * 1024 + 1)
    r = client.post("/api/analyze", files={"image": ("a.png", big, "image/png")})
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_image"


def test_palette(client):
    r = client.get("/api/palettes/winter_cool")
    assert r.status_code == 200
    assert r.json()["id"] == "winter_cool"
    assert client.get("/api/palettes/nope").status_code == 404


def test_index(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "ToneAI" in r.text
    assert client.get("/app.js").status_code == 200

"""server.py API 테스트 (mock 모드)."""

import importlib
import io
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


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

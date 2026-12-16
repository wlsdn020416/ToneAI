"""ToneAI API 서버 (docs/spec/05-http-api.md).

실행:
    uvicorn server:app --reload
    TONEAI_MOCK=1 uvicorn server:app      # 모델 없이 고정 결과로 동작
"""

from __future__ import annotations

import base64
import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from toneai.palette import get_palette

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
MOCK_PATH = WEB_DIR / "mock" / "result.json"
MAX_BYTES = 10 * 1024 * 1024

log = logging.getLogger("toneai")


def load_env(path: Path | None = None) -> bool:
    """프로젝트 루트 .env를 서버 시작 시 읽는다. 이미 설정된 환경 변수는 유지한다."""
    return load_dotenv(dotenv_path=path or ROOT / ".env", override=False)


load_env()

MESSAGES = {
    "face_not_found": "얼굴을 찾지 못했습니다. 정면 얼굴이 잘 보이는 사진을 사용해 주세요.",
    "invalid_image": "사진을 읽을 수 없습니다. 10MB 이하의 JPG 또는 PNG 사진을 사용해 주세요.",
    "internal_error": "분석 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.",
}
STATUS = {"face_not_found": 422, "invalid_image": 422, "internal_error": 500}

USE_MOCK = os.environ.get("TONEAI_MOCK") == "1"
_analyze = None
_parse_cloth = None
FaceNotFoundError: type[Exception] = type("FaceNotFoundError", (Exception,), {})
if not USE_MOCK:
    try:
        from toneai.face import FaceNotFoundError, parse_cloth as _parse_cloth  # noqa: F811
        from toneai.pipeline import analyze as _analyze
    except ImportError as exc:  # 분석 모듈을 쓸 수 없으면 mock으로 동작
        log.warning("pipeline unavailable, falling back to mock: %s", exc)
        USE_MOCK = True

# MediaPipe · PyTorch 모델은 동시 호출에 안전하지 않을 수 있어 한 번에 하나씩 분석
_lock = threading.Lock()


def _warmup() -> None:
    """첫 요청이 느리지 않도록 모델을 미리 불러온다 (백그라운드)."""
    if USE_MOCK:
        return

    def run():
        from skimage import data

        try:
            with _lock:
                _analyze(data.astronaut())
            log.info("model warm-up done")
        except Exception:  # 워밍업 실패는 서비스에 영향 없음
            log.exception("model warm-up failed")

    threading.Thread(target=run, daemon=True).start()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _warmup()
    yield


app = FastAPI(title="ToneAI", lifespan=lifespan)


def _error(code: str) -> JSONResponse:
    return JSONResponse({"ok": False, "error": code, "message": MESSAGES[code]}, status_code=STATUS[code])


def _decode(data: bytes) -> np.ndarray | None:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    return None if img is None else cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def _mock_result() -> dict:
    return json.loads(MOCK_PATH.read_text(encoding="utf-8"))


def _resize_mask_image(image: np.ndarray) -> np.ndarray:
    h, w = image.shape[:2]
    scale = 1024 / max(h, w)
    if scale >= 1:
        return image
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)


def _mask_response(mask: np.ndarray) -> dict:
    h, w = mask.shape[:2]
    coverage = round(float(mask.mean()), 3)
    if coverage < 0.02:
        return {
            "ok": True,
            "width": int(w),
            "height": int(h),
            "coverage": coverage,
            "mask": None,
        }
    image = (mask.astype(np.uint8) * 255)
    ok, encoded = cv2.imencode(".png", image)
    data_url = (
        "data:image/png;base64,"
        + base64.b64encode(encoded.tobytes()).decode("ascii")
        if ok
        else None
    )
    return {
        "ok": True,
        "width": int(w),
        "height": int(h),
        "coverage": coverage,
        "mask": data_url,
    }


def _mock_cloth_mask(image: np.ndarray) -> np.ndarray:
    h, w = image.shape[:2]
    mask = np.zeros((h, w), dtype=bool)
    mask[int(round(h * 0.6)) :, :] = True
    return mask


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "mock": USE_MOCK}


@app.post("/api/analyze")
def analyze(image: UploadFile = File(...), white_paper: bool = Form(False)):
    data = image.file.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        return _error("invalid_image")
    rgb = _decode(data)
    if rgb is None:
        return _error("invalid_image")

    if USE_MOCK:
        return _mock_result()
    try:
        with _lock:
            return _analyze(rgb, white_paper=white_paper)
    except FaceNotFoundError:
        return _error("face_not_found")
    except Exception:
        log.exception("analysis failed")
        return _error("internal_error")


@app.post("/api/cloth-mask")
def cloth_mask(image: UploadFile = File(...)):
    data = image.file.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        return _error("invalid_image")
    rgb = _decode(data)
    if rgb is None:
        return _error("invalid_image")

    resized = _resize_mask_image(rgb)
    if USE_MOCK:
        return _mask_response(_mock_cloth_mask(resized))
    try:
        with _lock:
            mask = _parse_cloth(resized)
        return _mask_response(mask)
    except FaceNotFoundError:
        return _error("face_not_found")
    except Exception:
        log.exception("cloth mask failed")
        return _error("internal_error")


@app.get("/api/palettes/{palette_id}")
def palette(palette_id: str):
    try:
        return get_palette(palette_id)
    except ValueError:
        return JSONResponse(
            {
                "ok": False,
                "error": "not_found",
                "message": f"알 수 없는 팔레트: {palette_id}",
            },
            status_code=404,
        )


@app.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")


app.mount("/", StaticFiles(directory=WEB_DIR), name="web")

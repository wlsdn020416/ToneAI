"""전체 분석 파이프라인: 사진 → AnalysisResult (docs/SPEC.md 4장)."""

from __future__ import annotations

import cv2
import numpy as np

from .classifier import classify
from .color import extract_colors
from .face import parse_face
from .palette import get_palette

MAX_SIDE = 1024  # 큰 사진은 줄여서 분석 (속도)


def prepare_image(image: np.ndarray) -> np.ndarray:
    """흑백 · RGBA · float 이미지를 (H, W, 3) uint8 RGB로 맞추고 크기를 제한한다."""
    image = np.asarray(image)
    if image.dtype != np.uint8:
        image = np.clip(image * 255 if image.max() <= 1.0 else image, 0, 255).astype(np.uint8)
    if image.ndim == 2:
        image = np.stack([image] * 3, axis=-1)
    elif image.shape[2] == 4:
        image = image[:, :, :3]

    h, w = image.shape[:2]
    scale = MAX_SIDE / max(h, w)
    if scale < 1:
        image = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(image)


def analyze(image_rgb: np.ndarray) -> dict:
    """사진 한 장을 분석해 AnalysisResult를 반환한다.

    Raises:
        toneai.face.FaceNotFoundError: 얼굴이 없을 때
    """
    image = prepare_image(image_rgb)
    masks = parse_face(image)
    colors = extract_colors(image, masks)
    result = classify(colors)
    return {
        "ok": True,
        "season": result["season"],
        "scores": result["scores"],
        "colors": colors,
        "features": result["features"],
        "palette": get_palette(result["season"]),
        "explanation": None,
    }

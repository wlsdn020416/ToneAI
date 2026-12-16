"""얼굴 검출 및 부위 분리.

1. MediaPipe Face Landmarker로 얼굴 위치와 홍채 랜드마크를 찾는다.
2. 얼굴 주변(머리카락 포함)을 잘라 SegFormer face-parsing 모델로 부위를 분리한다.
3. 부위별 마스크(skin, hair, eyes, lips)를 원본 이미지 크기로 돌려준다.
"""

from __future__ import annotations

import logging
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
LANDMARKER_PATH = ROOT / "models" / "face_landmarker.task"
LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/latest/face_landmarker.task"
)
PARSER_ID = "jonathandinu/face-parsing"

# face-parsing 라벨 (CelebAMask-HQ 19 classes)
LABELS = {
    "skin": [1],
    "hair": [13],
    "eyes": [4, 5],
    "lips": [11, 12],
}

# MediaPipe 홍채 랜드마크 (refine 모델 기준 468~477)
LEFT_IRIS = [468, 469, 470, 471, 472]
RIGHT_IRIS = [473, 474, 475, 476, 477]


class FaceNotFoundError(Exception):
    """사진에서 얼굴을 찾지 못했을 때."""


@lru_cache(maxsize=1)
def _landmarker():
    from mediapipe.tasks.python import BaseOptions, vision

    if not LANDMARKER_PATH.exists():
        LANDMARKER_PATH.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(LANDMARKER_URL, LANDMARKER_PATH)
    options = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(LANDMARKER_PATH)),
        num_faces=1,
    )
    return vision.FaceLandmarker.create_from_options(options)


@lru_cache(maxsize=1)
def _parser():
    import torch
    from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor

    processor = SegformerImageProcessor.from_pretrained(PARSER_ID)
    model = SegformerForSemanticSegmentation.from_pretrained(PARSER_ID).eval()
    torch.set_grad_enabled(False)
    return processor, model


def detect_landmarks(image_rgb: np.ndarray) -> np.ndarray:
    """얼굴 랜드마크를 픽셀 좌표 (N, 2) 배열로 반환한다."""
    import mediapipe as mp

    h, w = image_rgb.shape[:2]
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(image_rgb))
    result = _landmarker().detect(mp_image)
    if not result.face_landmarks:
        raise FaceNotFoundError("얼굴을 찾지 못했습니다. 정면 얼굴이 잘 보이는 사진을 사용해 주세요.")
    pts = np.array([(p.x * w, p.y * h) for p in result.face_landmarks[0]], dtype=np.float32)
    return pts


def _face_box(landmarks: np.ndarray, shape: tuple[int, int], margin: float = 0.6) -> tuple[int, int, int, int]:
    """머리카락까지 포함하도록 여유를 둔 얼굴 영역 (x0, y0, x1, y1)."""
    h, w = shape
    x0, y0 = landmarks.min(axis=0)
    x1, y1 = landmarks.max(axis=0)
    bw, bh = x1 - x0, y1 - y0
    x0 = int(max(0, x0 - bw * margin))
    x1 = int(min(w, x1 + bw * margin))
    y0 = int(max(0, y0 - bh * margin * 1.2))  # 머리카락 위쪽 여유
    y1 = int(min(h, y1 + bh * margin * 0.4))
    return x0, y0, x1, y1


def segment(image_rgb: np.ndarray) -> np.ndarray:
    """face-parsing 라벨 맵 (H, W)을 반환한다."""
    import torch

    processor, model = _parser()
    inputs = processor(images=image_rgb, return_tensors="pt")
    logits = model(**inputs).logits
    logits = torch.nn.functional.interpolate(
        logits, size=image_rgb.shape[:2], mode="bilinear", align_corners=False
    )
    return logits.argmax(dim=1)[0].numpy().astype(np.uint8)


def _iris_mask(landmarks: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """홍채 랜드마크로 만든 원형 마스크."""
    mask = np.zeros(shape, dtype=np.uint8)
    if len(landmarks) < 478:
        return mask.astype(bool)
    for idx in (LEFT_IRIS, RIGHT_IRIS):
        center = landmarks[idx[0]]
        radius = np.linalg.norm(landmarks[idx[1:]] - center, axis=1).mean()
        cv2.circle(mask, tuple(int(v) for v in center), max(1, int(radius * 0.85)), 1, -1)
    return mask.astype(bool)


def _erode(mask: np.ndarray, px: int) -> np.ndarray:
    if px <= 0 or not mask.any():
        return mask
    kernel = np.ones((px * 2 + 1, px * 2 + 1), np.uint8)
    return cv2.erode(mask.astype(np.uint8), kernel).astype(bool)


def _cloth_box(
    landmarks: np.ndarray, shape: tuple[int, int]
) -> tuple[int, int, int, int]:
    """상의 영역을 포함하도록 얼굴 아래쪽으로 넓힌 크롭 (x0, y0, x1, y1)."""
    h, w = shape
    x0, y0 = landmarks.min(axis=0)
    x1, y1 = landmarks.max(axis=0)
    bw, bh = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    left = int(max(0, cx - bw * 1.2))
    right = int(min(w, cx + bw * 1.2))
    top = int(max(0, y0))
    bottom = int(min(h, y1 + bh * 2.0))
    if right <= left:
        right = min(w, left + 1)
    if bottom <= top:
        bottom = min(h, top + 1)
    return left, top, right, bottom


def parse_cloth(image_rgb: np.ndarray) -> np.ndarray:
    """얼굴 아래쪽 상의 영역 마스크 (H, W) bool을 반환한다."""
    h, w = image_rgb.shape[:2]
    landmarks = detect_landmarks(image_rgb)
    x0, y0, x1, y1 = _cloth_box(landmarks, (h, w))
    labels = segment(image_rgb[y0:y1, x0:x1])
    cloth = (labels == 18).astype(np.uint8)

    size = max(cloth.shape[:2])
    k = max(3, (size // 80) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    cloth = cv2.morphologyEx(cloth, cv2.MORPH_CLOSE, kernel)
    cloth = cv2.morphologyEx(cloth, cv2.MORPH_OPEN, kernel)

    full = np.zeros((h, w), dtype=bool)
    full[y0:y1, x0:x1] = cloth.astype(bool)
    return full


def parse_face(image_rgb: np.ndarray) -> dict[str, np.ndarray]:
    """부위별 마스크를 반환한다.

    Returns:
        {"skin", "hair", "eyes", "lips"}: 원본 크기 (H, W) bool 배열
    Raises:
        FaceNotFoundError: 얼굴이 없을 때
    """
    h, w = image_rgb.shape[:2]
    stage = time.perf_counter()
    landmarks = detect_landmarks(image_rgb)
    logger.debug("timing stage=face_detect elapsed=%.3fs", time.perf_counter() - stage)
    x0, y0, x1, y1 = _face_box(landmarks, (h, w))
    crop = image_rgb[y0:y1, x0:x1]
    stage = time.perf_counter()
    labels = segment(crop)
    logger.debug("timing stage=segment elapsed=%.3fs", time.perf_counter() - stage)

    face_size = max(x1 - x0, y1 - y0)
    erode_px = max(1, face_size // 150)

    masks: dict[str, np.ndarray] = {}
    for name, ids in LABELS.items():
        crop_mask = np.isin(labels, ids)
        full = np.zeros((h, w), dtype=bool)
        full[y0:y1, x0:x1] = crop_mask
        masks[name] = full

    # 경계의 그림자·배경 섞임을 줄이기 위해 피부와 머리카락은 안쪽만 사용
    masks["skin"] = _erode(masks["skin"], erode_px * 2)
    masks["hair"] = _erode(masks["hair"], erode_px)

    # 눈은 흰자를 빼고 홍채만 사용
    iris = _iris_mask(landmarks, (h, w))
    if (masks["eyes"] & iris).sum() > 20:
        masks["eyes"] = masks["eyes"] & iris
    elif iris.any():
        masks["eyes"] = iris

    return masks

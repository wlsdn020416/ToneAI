"""전체 분석 파이프라인: 사진 → AnalysisResult (docs/spec/04-result-json.md)."""

from __future__ import annotations

import logging
import time

import cv2
import numpy as np

from .classifier import classify, compute_features, tone_conditional_scores
from .color import extract_colors
from .explanation import generate_explanation
from .face import parse_face
from .palette import get_palette
from .whitebalance import correct_white_balance

logger = logging.getLogger(__name__)

MAX_SIDE = 1024  # 큰 사진은 줄여서 분석 (속도)

# 흰 종이가 있다고 확인되지 않으면 보정하지 않는다 (추정치만 보고).
# 판정은 조명에 매우 민감해서, 베이지 벽을 흰색으로 착각해 절반만 보정해도
# 웜이 쿨로 뒤집혔다. 잘못된 보정이 보정하지 않는 것보다 위험하다.
NO_PAPER_STRENGTH = 0.0

# 추정 배율이 이 이상 벗어나면 조명이 치우쳤다고 보고 재촬영을 안내한다
CAST_WARNING = 0.06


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


def balance(image: np.ndarray, masks: dict[str, np.ndarray], white_paper: bool) -> tuple[np.ndarray, dict]:
    """얼굴 · 머리카락을 제외한 영역을 기준으로 화이트밸런스를 보정한다."""
    person = np.zeros(image.shape[:2], dtype=bool)
    for m in masks.values():
        person |= m
    # 마스크 경계(목, 귀, 머리카락 끝)도 기준 추정에서 빼기 위해 넓힌다
    k = max(3, max(image.shape[:2]) // 40) | 1
    person = cv2.dilate(person.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)

    corrected, info = correct_white_balance(image, person)
    estimated = np.asarray(info["gain"], dtype=np.float32)
    strength = 1.0 if white_paper else NO_PAPER_STRENGTH

    applied = info["applied"] and strength > 0
    if not applied:
        corrected, gain = image, np.ones(3, dtype=np.float32)
    elif strength < 1.0:
        gain = estimated ** strength
        corrected = np.clip(np.rint(image.astype(np.float32) * gain), 0, 255).astype(np.uint8)
    else:
        gain = estimated

    return corrected, {
        "method": info["method"],
        "gain": [round(float(g), 3) for g in gain],
        "applied": bool(applied),
        "strength": strength,
        "estimated_gain": [round(float(g), 3) for g in estimated],
        "cast_warning": bool(not applied and np.abs(estimated - 1).max() >= CAST_WARNING),
    }


def analyze(image_rgb: np.ndarray, white_paper: bool = False) -> dict:
    """사진 한 장을 분석해 AnalysisResult를 반환한다.

    Args:
        white_paper: 사용자가 흰 종이를 함께 촬영했다고 표시했는지. True일 때만 보정한다.
    Raises:
        toneai.face.FaceNotFoundError: 얼굴이 없을 때
    """
    started = time.perf_counter()
    image = prepare_image(image_rgb)
    logger.debug("timing stage=prepare elapsed=%.3fs", time.perf_counter() - started)

    stage = time.perf_counter()
    masks = parse_face(image)  # 보정은 채널별 배율이라 마스크 위치는 그대로 쓸 수 있다
    logger.debug("timing stage=face elapsed=%.3fs", time.perf_counter() - stage)

    stage = time.perf_counter()
    corrected, wb = balance(image, masks, white_paper)
    logger.debug("timing stage=white_balance elapsed=%.3fs", time.perf_counter() - stage)

    stage = time.perf_counter()
    colors = extract_colors(corrected, masks)
    logger.debug("timing stage=colors elapsed=%.3fs", time.perf_counter() - stage)

    stage = time.perf_counter()
    result = classify(colors)
    feature_scores = compute_features(colors)
    conditional_scores = tone_conditional_scores(feature_scores)
    logger.debug("timing stage=classify elapsed=%.3fs", time.perf_counter() - stage)

    stage = time.perf_counter()
    palette = get_palette(result["tone"])
    explanation = generate_explanation(
        result["season"],
        result["scores"],
        result["features"],
        palette,
        bool(wb.get("cast_warning")),
        tone=result["tone"],
        tone_scores=result["tone_scores"],
        feature_scores=feature_scores,
        tone_conditional_scores=conditional_scores,
    )
    logger.debug("timing stage=explanation elapsed=%.3fs", time.perf_counter() - stage)
    logger.debug("timing stage=total elapsed=%.3fs", time.perf_counter() - started)
    return {
        "ok": True,
        "season": result["season"],
        "scores": result["scores"],
        "tone": result["tone"],
        "tone_scores": result["tone_scores"],
        "colors": colors,
        "features": result["features"],
        "palette": palette,
        "explanation": explanation,
        "white_balance": wb,
    }

"""부위별 대표색 추출.

마스크 영역의 픽셀을 CIE Lab으로 바꾸고, 하이라이트·그림자를 걸러낸 뒤
채널별 중앙값을 대표색으로 쓴다.
"""

from __future__ import annotations

import numpy as np
from skimage.color import lab2rgb, rgb2lab

MIN_PIXELS = 30
MAX_SAMPLES = 20000

# 부위별로 남길 명도(L*) 백분위 구간: 반사광과 그림자 제거
L_RANGE = {
    "skin": (10, 90),
    "hair": (5, 85),
    "eyes": (5, 75),  # 홍채 위 반사광(밝은 점) 제거
    "lips": (10, 90),
}


def _to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def dominant_lab(pixels_rgb: np.ndarray, part: str = "skin", seed: int = 0) -> np.ndarray | None:
    """(N, 3) uint8 RGB 픽셀에서 대표 Lab 색을 구한다.

    하이라이트 · 그림자를 명도 백분위로 걸러낸 뒤 채널별 중앙값을 쓴다.
    (K-Means의 최대 군집을 쓰면 군집 크기가 비슷할 때 대표색이 갑자기 바뀌어
    작은 색 변화에도 판정이 크게 흔들렸다.)
    """
    if len(pixels_rgb) < MIN_PIXELS:
        return None
    rng = np.random.default_rng(seed)
    if len(pixels_rgb) > MAX_SAMPLES:
        pixels_rgb = pixels_rgb[rng.choice(len(pixels_rgb), MAX_SAMPLES, replace=False)]

    lab = rgb2lab(pixels_rgb.reshape(-1, 1, 3) / 255.0).reshape(-1, 3)
    lo, hi = np.percentile(lab[:, 0], L_RANGE.get(part, (5, 95)))
    lab = lab[(lab[:, 0] >= lo) & (lab[:, 0] <= hi)]
    if len(lab) < MIN_PIXELS:
        return None

    return np.median(lab, axis=0)


def describe_lab(lab: np.ndarray) -> dict:
    """Lab 값을 hex / rgb / 명도·채도·색상각 정보로 정리한다."""
    L, a, b = (float(v) for v in lab)
    rgb = np.clip(lab2rgb(np.array([[[L, a, b]]]))[0, 0] * 255, 0, 255).round().astype(int)
    rgb_l = [int(v) for v in rgb]
    return {
        "hex": _to_hex(tuple(rgb_l)),
        "rgb": rgb_l,
        "lab": [round(L, 1), round(a, 1), round(b, 1)],
        "lightness": round(L, 1),                       # 명도 L*
        "chroma": round(float(np.hypot(a, b)), 1),      # 채도 C*
        "hue": round(float(np.degrees(np.arctan2(b, a)) % 360), 1),  # 색상각 h
    }


def extract_colors(image_rgb: np.ndarray, masks: dict[str, np.ndarray]) -> dict[str, dict | None]:
    """부위별 대표색을 반환한다.

    Returns:
        {"skin": {"hex", "rgb", "lab", "lightness", "chroma", "hue"}, "hair": ..., ...}
        픽셀이 부족한 부위는 None
    """
    result: dict[str, dict | None] = {}
    for part, mask in masks.items():
        lab = dominant_lab(image_rgb[mask], part=part)
        result[part] = describe_lab(lab) if lab is not None else None
    return result

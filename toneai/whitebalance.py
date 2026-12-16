"""얼굴 밖의 흰색 후보 또는 평균색으로 RGB 조명 편향을 추정한다."""

import numpy as np


def correct_white_balance(
    image_rgb: np.ndarray, face_mask: np.ndarray | None = None
) -> tuple[np.ndarray, dict]:
    """uint8 RGB 이미지와 선택적 H×W 얼굴 마스크를 받는다.

    마스크의 0이 아닌 픽셀은 추정에서만 제외한다.
    gain은 실제 적용한 RGB 배율이며 보정을 생략하면 모두 1이다.
    """
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3 or image_rgb.dtype != np.uint8:
        raise ValueError("image_rgb must be an H x W x 3 uint8 array")
    if face_mask is not None and face_mask.shape != image_rgb.shape[:2]:
        raise ValueError("face_mask must match the image height and width")

    pixels = image_rgb.reshape(-1, 3)
    if face_mask is not None:
        pixels = image_rgb[face_mask == 0]

    def unchanged(method: str) -> tuple[np.ndarray, dict]:
        return image_rgb.copy(), {"method": method, "gain": [1.0] * 3, "applied": False}

    # 암부 노이즈와 채널이 포화된 하이라이트는 기준색에서 제외한다.
    peak = pixels.max(axis=1)
    usable = (peak >= 32) & (peak < 250)
    spread = peak - pixels.min(axis=1)
    white = usable & (peak >= 180) & (spread <= 0.32 * peak)
    min_samples = max(64, int(np.ceil(len(pixels) * 0.005)))
    if np.count_nonzero(white) >= min_samples:
        method = "white_patch"
        reference = np.median(pixels[white], axis=0)
    else:
        method = "gray_world"
        background = pixels[usable]
        if len(background) < min_samples:
            return unchanged(method)
        reference = background.mean(axis=0)
        # 단색 배경이나 한 채널의 정보가 거의 없는 장면은 평균색을 신뢰하기 어렵다.
        if reference.min() < 16 or background.std(axis=0).max() < 8:
            return unchanged(method)

    # 기준색의 평균 밝기를 유지하면서 세 채널을 중립색으로 맞춘다.
    gain = np.clip(reference.mean() / reference, 0.7, 1.4)
    if np.max(np.abs(gain - 1)) < 0.01:
        return unchanged(method)
    corrected = image_rgb.astype(np.float32) * gain.astype(np.float32)
    return np.clip(np.rint(corrected), 0, 255).astype(np.uint8), {
        "method": method, "gain": gain.tolist(), "applied": True
    }

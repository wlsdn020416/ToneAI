"""1단계 확인용: 사진 한 장의 부위 마스크와 대표색을 시각화한다.

사용법:
    python scripts/demo_step1.py [이미지 경로] [-o 출력 경로]
이미지를 생략하면 scikit-image 내장 샘플(astronaut)을 사용한다.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from toneai.color import extract_colors  # noqa: E402
from toneai.face import parse_face  # noqa: E402

OVERLAY = {
    "skin": (255, 200, 0),
    "hair": (0, 120, 255),
    "eyes": (0, 255, 0),
    "lips": (255, 0, 120),
}


def load(path: str | None) -> np.ndarray:
    if path is None:
        from skimage import data

        return data.astronaut()
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise SystemExit(f"이미지를 읽을 수 없습니다: {path}")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def render(image: np.ndarray, masks: dict, colors: dict) -> np.ndarray:
    overlay = image.copy()
    for part, mask in masks.items():
        overlay[mask] = (0.5 * overlay[mask] + 0.5 * np.array(OVERLAY[part])).astype(np.uint8)

    h = image.shape[0]
    panel = np.full((h, 260, 3), 255, np.uint8)
    for i, (part, info) in enumerate(colors.items()):
        y = 20 + i * 70
        if info is None:
            cv2.putText(panel, f"{part}: N/A", (10, y + 35), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
            continue
        cv2.rectangle(panel, (10, y), (60, y + 50), info["rgb"], -1)
        cv2.putText(panel, f"{part} {info['hex']}", (70, y + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
        L, a, b = info["lab"]
        cv2.putText(panel, f"L{L} a{a} b{b}", (70, y + 42), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (60, 60, 60), 1)
    return np.hstack([image, overlay, panel])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", nargs="?")
    ap.add_argument("-o", "--output", default="outputs/step1.png")
    args = ap.parse_args()

    image = load(args.image)
    t = time.perf_counter()
    masks = parse_face(image)
    t_parse = time.perf_counter() - t
    colors = extract_colors(image, masks)
    t_total = time.perf_counter() - t

    for part, info in colors.items():
        px = int(masks[part].sum())
        print(f"{part:5s} pixels={px:7d}  " + (f"{info['hex']}  Lab={info['lab']}  C={info['chroma']}  h={info['hue']}" if info else "N/A"))
    print(f"time: parse {t_parse:.1f}s / total {t_total:.1f}s")

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imencode(".png", cv2.cvtColor(render(image, masks, colors), cv2.COLOR_RGB2BGR))[1].tofile(str(out))
    print(f"saved: {out}")


if __name__ == "__main__":
    main()

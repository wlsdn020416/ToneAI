"""Save original, tinted and corrected astronaut images side by side."""

from pathlib import Path
import sys

import cv2
import numpy as np
from skimage import data

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from toneai.whitebalance import correct_white_balance


def main() -> None:
    output = ROOT / "outputs"
    output.mkdir(exist_ok=True)
    original = data.astronaut()
    # Approximate face region for the fixed 512 x 512 astronaut sample.
    face = np.zeros(original.shape[:2], dtype=np.uint8)
    cv2.ellipse(face, (224, 113), (53, 64), 0, 0, 360, 1, -1)
    lights = {"yellow": (1.10, 1.05, 0.85), "blue": (0.85, 1.0, 1.15)}
    for name, light in lights.items():
        tinted = np.clip(np.rint(original * light), 0, 255).astype(np.uint8)
        corrected, info = correct_white_balance(tinted, face)
        before = cv2.absdiff(original, tinted).mean()
        after = cv2.absdiff(original, corrected).mean()
        print(f"{name}: RGB MAE {before:.2f} -> {after:.2f}, {info}")

        panels = []
        for title, image in [("Original", original), (name.title(), tinted), ("Corrected", corrected)]:
            panel = cv2.copyMakeBorder(image, 40, 0, 0, 0, cv2.BORDER_CONSTANT)
            cv2.putText(panel, title, (12, 27), cv2.FONT_HERSHEY_SIMPLEX,
                        0.7, (255, 255, 255), 1, cv2.LINE_AA)
            panels.append(panel)
        comparison = cv2.cvtColor(np.hstack(panels), cv2.COLOR_RGB2BGR)
        path = output / f"whitebalance_{name}.png"
        if not cv2.imwrite(str(path), comparison):
            raise OSError(f"Could not save {path}")


if __name__ == "__main__":
    main()

import numpy as np
import pytest

pytestmark = pytest.mark.slow


def test_parse_cloth_astronaut_coverage():
    face = pytest.importorskip("toneai.face")
    from skimage import data

    image = data.astronaut()
    mask = face.parse_cloth(image)

    assert mask.shape == image.shape[:2]
    assert mask.dtype == np.bool_
    assert 0.153 < float(mask.mean()) <= 1.0
    assert mask[int(mask.shape[0] * 0.95):].any()

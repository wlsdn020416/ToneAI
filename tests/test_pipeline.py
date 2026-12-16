import numpy as np
import pytest

pytestmark = pytest.mark.slow


def test_pipeline_analyze_passes_schema(validator):
    pipeline = pytest.importorskip("toneai.pipeline")
    palette = pytest.importorskip("toneai.palette")
    from skimage import data

    result = pipeline.analyze(data.astronaut())
    validator.validate(result)
    assert result["tone"] in palette.TONES
    assert palette.get_palette(result["tone"])["season"] == result["season"]
    assert result["palette"]["id"] == result["tone"]
    assert result["palette"]["season"] == result["season"]


def test_pipeline_solid_image_raises_face_not_found():
    pipeline = pytest.importorskip("toneai.pipeline")
    face = pytest.importorskip("toneai.face")

    image = np.full((256, 256, 3), 255, dtype=np.uint8)
    with pytest.raises(face.FaceNotFoundError):
        pipeline.analyze(image)


def test_classifier_with_skin_only_scores_sum_to_one():
    classifier = pytest.importorskip("toneai.classifier")

    colors = {
        "skin": {
            "hex": "#E3B9A0",
            "rgb": [227, 185, 160],
            "lab": [78.4, 10.2, 17.9],
            "lightness": 78.4,
            "chroma": 20.6,
            "hue": 60.3,
        },
        "hair": None,
        "eyes": None,
        "lips": None,
    }
    result = classifier.classify(colors)

    assert set(result["scores"]) == set(classifier.SEASONS)
    assert sum(result["scores"].values()) == pytest.approx(1.0)

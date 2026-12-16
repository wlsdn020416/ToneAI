import pytest


@pytest.mark.slow
def test_pipeline_analyze_passes_schema(validator):
    pytest.importorskip("toneai.pipeline")
    from skimage import data
    from toneai.pipeline import analyze

    result = analyze(data.astronaut())
    validator.validate(result)

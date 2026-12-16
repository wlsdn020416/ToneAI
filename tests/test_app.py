from copy import deepcopy

from app import _mock_analyze, render_result
from toneai.palette import get_palette


def test_render_result_shows_tone_title_season_and_tone_bars():
    result = _mock_analyze(None)

    output = render_result(result)

    assert "진단 결과: 봄 웜 라이트" in output
    assert '<p class="season-label">봄 웜</p>' in output
    assert "세부 톤 확률" in output
    assert "봄 웜 브라이트" in output
    assert "봄 웜 트루" in output
    assert "여름 쿨 뮤트" not in output
    assert output.index("봄 웜 라이트") < output.index("봄 웜 트루") < output.index("봄 웜 브라이트")
    assert "<h4>시즌 확률</h4>" in output


def test_render_result_uses_tone_palette():
    result = _mock_analyze(None)

    output = render_result(result)

    tone_palette = get_palette("spring_light")
    season_palette = get_palette("spring_warm")
    assert tone_palette["best"][0] in output
    assert season_palette["best"][0] not in output


def test_render_result_legacy_without_tone_falls_back_to_v1():
    result = _mock_analyze(None)
    del result["tone"]
    del result["tone_scores"]
    result["palette"] = get_palette("spring_warm")

    output = render_result(result)

    assert "진단 결과: 봄 웜" in output
    assert "세부 톤 확률" not in output
    assert 'class="season-label"' not in output
    assert get_palette("spring_warm")["best"][0] in output


def test_render_result_shows_explanation_after_palette_and_warning():
    result = _mock_analyze(None)
    result["explanation"] = "테스트 해설 첫 줄입니다.\n두 번째 줄입니다."

    output = render_result(result)

    assert "AI 해설" in output
    assert "테스트 해설 첫 줄입니다." in output
    assert "두 번째 줄입니다." in output
    assert "조명 색이 치우쳐 결과가 부정확할 수 있습니다." in output
    assert output.index("추천 팔레트") < output.index("AI 해설")
    assert output.index("조명 색이 치우쳐") < output.index("AI 해설")


def test_render_result_hides_explanation_when_null_or_empty():
    base = _mock_analyze(None)

    for explanation in (None, "", "   ", "\n\t"):
        result = deepcopy(base)
        result["explanation"] = explanation
        output = render_result(result)
        assert "AI 해설" not in output
        assert '<p class="explanation-text">' not in output


def test_render_result_escapes_html_like_explanation():
    result = _mock_analyze(None)
    result["explanation"] = '<script>alert("x")</script><b>굵게</b> & 설명'

    output = render_result(result)

    assert "<script>" not in output
    assert "<b>굵게</b>" not in output
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in output
    assert "&lt;b&gt;굵게&lt;/b&gt; &amp; 설명" in output

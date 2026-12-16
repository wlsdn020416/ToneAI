from copy import deepcopy

from app import _mock_analyze, render_result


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

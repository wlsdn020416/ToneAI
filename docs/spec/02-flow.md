# 2. 전체 흐름

```
[web/index.html]  ──POST /api/analyze (이미지)──▶  [server.py]  ──▶  pipeline.analyze()
[app.py (Gradio)] ─────────────── 직접 호출 ──────────────────────▶  pipeline.analyze()

pipeline.analyze(image)
  ├─ face.parse_face(image)            -> masks
  ├─ color.extract_colors(image, masks) -> colors
  ├─ classifier.classify(colors)       -> scores, features
  └─ palette.get_palette(season)       -> palette
  => AnalysisResult (JSON, 4장)
```

- Gradio(`app.py`)는 개발 · 테스트용 화면, `web/`은 사용자용 최종 화면이다.


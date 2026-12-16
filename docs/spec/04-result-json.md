# 4. 분석 결과 JSON (`AnalysisResult`)

모든 화면(Gradio, web)은 이 형식만 보고 그린다.

```json
{
  "ok": true,
  "season": "spring_warm",
  "scores": {
    "spring_warm": 0.58,
    "autumn_warm": 0.27,
    "summer_cool": 0.10,
    "winter_cool": 0.05
  },
  "tone": "spring_light",
  "tone_scores": {
    "spring_light": 0.31,
    "spring_true": 0.16,
    "autumn_mute": 0.12,
    "spring_bright": 0.11,
    "autumn_true": 0.09,
    "autumn_deep": 0.06,
    "summer_light": 0.05,
    "summer_true": 0.03,
    "summer_mute": 0.02,
    "winter_bright": 0.02,
    "winter_true": 0.02,
    "winter_deep": 0.01
  },
  "colors": {
    "skin": {"hex": "#E3B9A0", "rgb": [227, 185, 160], "lab": [78.4, 10.2, 17.9], "lightness": 78.4, "chroma": 20.6, "hue": 60.3},
    "hair": {"hex": "#3A2A22", "rgb": [58, 42, 34], "lab": [19.2, 5.1, 7.9], "lightness": 19.2, "chroma": 9.4, "hue": 57.2},
    "eyes": {"hex": "#4B3426", "rgb": [75, 52, 38], "lab": [24.6, 7.3, 11.8], "lightness": 24.6, "chroma": 13.9, "hue": 58.3},
    "lips": {"hex": "#C97B78", "rgb": [201, 123, 120], "lab": [59.1, 30.2, 13.6], "lightness": 59.1, "chroma": 33.1, "hue": 24.2}
  },
  "features": {
    "undertone": "warm",
    "undertone_score": 0.42,
    "lightness": "high",
    "chroma": "high",
    "contrast": "medium"
  },
  "palette": {
    "id": "spring_light",
    "season": "spring_warm",
    "name": "봄 웜 라이트",
    "description": "밝고 부드러운 웜 컬러가 잘 어울립니다. 노란 기가 도는 연한 색으로 얼굴이 화사해 보입니다.",
    "best":  ["#FF8C69", "#FFB347", "#F5DEB3", "#98D98E", "#40E0D0", "#FFD700", "#FA8072", "#F4A460", "#ADFF2F", "#FFDAB9", "#E9967A", "#87CEEB"],
    "worst": ["#000000", "#2F4F4F", "#800080", "#708090", "#191970", "#C0C0C0"],
    "lip":   ["#FF7F50", "#FA8072", "#E9967A", "#FF6347"],
    "hair":  ["#A0522D", "#CD853F", "#D2691E", "#DEB887"]
  },
  "explanation": null,
  "white_balance": {"method": "white_patch", "gain": [1.0, 1.0, 1.0], "applied": false, "strength": 0.0, "estimated_gain": [0.878, 0.962, 1.217], "cast_warning": true}
}
```

필드 규칙
- `colors`의 각 부위는 값이 없으면 `null`이다. 화면은 "측정 불가"로 표시한다.
- `scores`는 4개 시즌 모두 포함하며 합계 1.0이다. 화면은 높은 순으로 정렬해 막대로 보여준다.
- `features` 값: `undertone` = `warm | cool | neutral`, `lightness` · `chroma` · `contrast` = `low | medium | high`. `undertone_score`는 -1(쿨) ~ +1(웜). 측정에 필요한 부위가 없으면 해당 값은 `null`이다 (예: 머리카락 · 눈이 모두 없으면 `contrast`가 `null`). 화면은 "-"로 표시한다.
- `scores`의 키 순서는 확률이 높은 순이다.
- `explanation`: 분석 결과를 설명하는 문자열. 실제 분석은 로컬 한국어 문장을 기본으로 제공하고, 서버 설정에 따라 Hugging Face 해설을 사용할 수 있다. 예시와 모의 응답에서는 `null`을 허용한다.
- `white_balance` (선택 필드): 화이트밸런스 보정 정보.
  - 보정은 `white_paper=true`(흰 종이를 함께 촬영)일 때만 적용한다. 흰색이 아닌 밝은 배경(베이지 벽 등)을 기준으로 잘못 보정하면 웜/쿨이 뒤집히기 때문이다.
  - `method` = `white_patch | gray_world`, `gain` = 실제 적용한 RGB 배율, `applied` = 보정 여부, `strength` = 1.0 또는 0.0, `estimated_gain` = 추정한 배율(적용 여부와 무관).
  - `cast_warning`: 보정하지 않았는데 조명이 치우친 것으로 추정되면 `true`. 화면은 "조명 색이 치우쳐 결과가 부정확할 수 있습니다. 흰 종이를 얼굴 옆에 두고 다시 촬영해 보세요." 같은 안내를 보여준다.

실패 응답
```json
{"ok": false, "error": "face_not_found", "message": "얼굴을 찾지 못했습니다. 정면 얼굴이 잘 보이는 사진을 사용해 주세요."}
```
`error` 값: `face_not_found` | `invalid_image` | `internal_error`


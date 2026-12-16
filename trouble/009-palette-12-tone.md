# 009. 12톤 팔레트 색을 Lab 통계로 구별되게 정한 기준

- 날짜: 2026-12-16
- 작성: OpenCode
- 관련 파일: `toneai/palette.py`, `app.py`, `docs/result.schema.json`, `tests/test_palette.py`
- 관련 커밋: `35321c5`
- 상태: 결정

## 증상

SPEC 10.3은 같은 시즌 3톤 팔레트가 서로 구별되어야 한다고만 정하고, 톤별 색상 값과 구별 기준의 수치를 정하지 않았다. 색을 대충 만들면 라이트 · 트루 · 딥의 평균 밝기나 뮤트 · 트루 · 브라이트의 평균 채도가 뒤집힐 수 있었다.

## 원인

기존 v1 4계절 팔레트만으로는 톤 차이를 보장할 기준이 없었고, 톤별로 새 팔레트 12개가 필요했다. 눈으로만 보고 고르면 평균 Lab 값이 경계에서 겹치는지 확인할 수 없다.

## 해결

- v1 4계절 팔레트는 색을 바꾸지 않고 `season` 필드만 추가했다 (`season == id`).
- 계열(tone family)을 복제해 톤별 팔레트를 만들되, 같은 시즌 안에서 방향을 분명히 했다.
  - 라이트: 밝은 파스텔 위주, 트루: 중간 밝기, 딥: 어두운 색 위주.
  - 뮤트: 회색 기가 도는 낮은 채도, 브라이트: 높은 채도.
- 테스트(`tests/test_palette.py`)가 `skimage.color.rgb2lab`으로 베스트 12색의 평균 L*, 평균 C*를 계산해 다음을 수치로 확인한다.
  - L*: `spring_light > spring_true`, `summer_light > summer_true`, `autumn_true > autumn_deep`, `winter_true > winter_deep`
  - C*: `summer_mute < summer_true`, `autumn_mute < autumn_true`, `spring_bright > spring_true`, `winter_bright > winter_true`
- 고려했지만 버린 방법: 모든 시즌에 라이트 · 트루 · 딥 3개를 같은 색조에서 파생시키기. 실제 10.1 표에는 시즌마다 라이트 · 뮤트 · 딥 · 브라이트가 일부만 있고, 기준점과 마찬가지로 톤별 대표 색을 독립적으로 두는 편이 팔레트 품질이 낫다.

## 확인

베스트 12색 평균 L*, C* (skimage 0.26.0, `rgb2lab`):

| ToneId | 평균 L* | 평균 C* |
|---|---:|---:|
| `spring_light` | 86.55 | 27.09 |
| `spring_bright` | 68.43 | 77.62 |
| `spring_true` | 79.78 | 42.15 |
| `summer_light` | 87.20 | 11.45 |
| `summer_true` | 74.64 | 20.75 |
| `summer_mute` | 64.02 | 7.94 |
| `autumn_mute` | 60.85 | 12.73 |
| `autumn_true` | 49.94 | 43.19 |
| `autumn_deep` | 22.88 | 24.06 |
| `winter_true` | 40.37 | 39.93 |
| `winter_bright` | 57.81 | 85.21 |
| `winter_deep` | 10.84 | 18.98 |

## 교훈 / 이후 주의할 점

팔레트 색을 바꿀 때는 `tests/test_palette.py`의 L* · C* 비교가 깨지지 않는지 확인한다. 시즌 팔레트 색 자체는 10.3에 따라 바꾸지 않는다.

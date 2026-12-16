# 008. 12톤 판정은 계층 판정과 기준점 평균 보존으로 설계했다

- 날짜: 2026-12-16
- 작성: OpenCode
- 관련 파일: `toneai/classifier.py`, `toneai/calibration.json`, `toneai/pipeline.py`, `toneai/explanation.py`, `server.py`, `scripts/calibrate.py`, `tests/test_classifier.py`, `tests/test_server.py`, `docs/CALIBRATION.md`
- 관련 커밋: 이번 feat/core 커밋
- 상태: 결정

## 증상

v1은 4계절 기준점만 있어 12톤 판정을 추가하면 기존 `season`, `scores`와의 호환을 유지해야 했다.
톤 확률만으로 계절을 고르면 `tone_scores` 전체 1위와 계절 1위가 어긋날 수 있고,
기준점을 12개로 늘리면 softmax 확률 분포와 astronaut의 v1 시즌 판정이 달라질 수 있었다.

## 원인

4계절 기준점을 12톤으로 나눌 때 각 계절 3톤의 기준점 위치와 확률 계산 순서, softmax 온도를 정해야 했다.
기준점 평균이 v1 계절 기준점에서 멀어지면 같은 특징 입력에서도 계절 점수가 이동한다.
또한 각 계절 3톤이 비슷한 위치에 몰리면 12개 softmax에서 계절 간 상대 비율이 흔들린다.

## 해결

- 계층 판정을 사용한다. 12톤 기준점으로 `tone_scores` softmax를 먼저 계산하고,
  `scores`(4계절)는 소속 3톤 확률의 합으로 만든다. `season`은 `scores` 1위,
  `tone`은 그 `season`에 속한 3톤 중 `tone_scores` 1위다.
  이렇게 하면 `tone`은 항상 `season`에 속하고 기존 4계절 필드의 의미가 유지된다.
  반올림은 기존과 같이 소수 셋째 자리 반올림 후 1위에 오차를 몰아 합계를 정확히 1.0으로 맞추고 높은 순으로 정렬한다.
- 계절별 3톤 기준점의 평균이 v1 계절 기준점과 정확히 같도록 배치했다.
  각 계절에서 밝기 · 채도 · 대비의 방향이 표 10.1과 맞고, 단조성 확인에 쓰는 특징의 극단값은 12톤 전체에서 유일하게 두었다.

| ToneId | undertone | lightness | chroma | contrast |
|---|---|---|---|---|
| `spring_light` | 1.0 | 0.95 | 0.45 | -0.35 |
| `spring_bright` | 1.0 | 0.55 | 0.95 | 0.20 |
| `spring_true` | 1.0 | 0.30 | 0.40 | 0.15 |
| `summer_light` | -1.0 | 0.90 | -0.45 | -0.95 |
| `summer_true` | -1.0 | 0.60 | -0.40 | -0.45 |
| `summer_mute` | -1.0 | 0.30 | -0.95 | -0.40 |
| `autumn_mute` | 1.0 | -0.25 | -0.85 | -0.15 |
| `autumn_true` | 1.0 | -0.55 | -0.50 | 0.0 |
| `autumn_deep` | 1.0 | -1.0 | -0.45 | 0.15 |
| `winter_true` | -1.0 | -0.15 | 0.80 | 0.95 |
| `winter_bright` | -1.0 | 0.15 | 1.0 | 0.65 |
| `winter_deep` | -1.0 | -0.60 | 0.60 | 0.80 |

- 계절별 3톤 평균은 v1 그대로 `spring_warm (1.0, 0.6, 0.6, 0.0)`,
  `summer_cool (-1.0, 0.6, -0.6, -0.6)`, `autumn_warm (1.0, -0.6, -0.6, 0.0)`,
  `winter_cool (-1.0, -0.2, 0.8, 0.8)`이다.
- 온도 `TEMPERATURE`는 v1의 0.6을 그대로 두었다. 3톤이 계절 기준점 주변에 고르게 분포해
  계절 합 확률의 상대 비율이 거의 유지되므로 온도를 바꿀 근거가 없었다.
- 예전 `calibration.json`처럼 `PROTOTYPES`에 4계절 키만 있으면 기본 12톤 기준점을 사용하고 경고 로그를 남긴다.
- 로컬 해설에는 톤 이름과 같은 계절 3톤 중 그 톤을 고른 근거(측정된 명도 · 채도 · 대비 중 두드러진 특징)를 넣는다.
  Hugging Face 요청 payload는 기존 필드를 유지한다.

## 확인

- `skimage.data.astronaut()` 분석 전후 비교 (`TEMPERATURE` 0.6 유지)

| 항목 | v1 | v2 |
|---|---|---|
| season | `spring_warm` | `spring_warm` |
| scores | spring 0.607, autumn 0.290, summer 0.056, winter 0.047 | spring 0.599, autumn 0.297, summer 0.056, winter 0.048 |
| tone | - | `spring_true` |
| tone_scores 상위 | - | spring_true 0.214, spring_light 0.203, spring_bright 0.182, autumn_mute 0.117, autumn_true 0.111 |

- features는 전후 동일: undertone warm 0.76, lightness high, chroma medium, contrast high.
- `tests/test_classifier.py`에서 `tone` 소속 시즌, 두 점수 합계 1.0, 계절 점수와 톤 점수 합의 반올림 오차 범위 일치,
  네 방향 단조성, v1 기준점 평균 보존, 예전 4계절 calibration 파일 경고와 12톤 기본값 사용을 확인했다.
- `python scripts/calibrate.py --synthetic`과 `--synthetic --fit` 동작을 확인했다.

## 교훈 / 이후 주의할 점

- 기준점을 늘릴 때는 새 기준점의 평균이 기존 기준점과 같은지 확인하면 기존 계절 판정을 크게 흔들지 않고 확장할 수 있다.
- 단조성은 기준점이 해당 특징에서 12톤 전체의 극단값이어야 보장된다. 기준점을 다시 보정하면 이 조건과 테스트를 함께 확인한다.
- `trouble/README.md`의 다음 번호는 007이었지만 `007-run-local.md`가 이미 있어 중복을 피하려고 008을 사용했다.

# 008. 12톤 판정은 계층 판정과 기준점 평균 보존으로 설계했다

- 날짜: 2026-12-16
- 작성: OpenCode
- 관련 파일: `toneai/classifier.py`, `toneai/calibration.json`, `toneai/pipeline.py`, `toneai/explanation.py`, `server.py`, `scripts/calibrate.py`, `tests/test_classifier.py`, `tests/test_server.py`, `docs/CALIBRATION.md`
- 관련 커밋: `ac5034d`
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

## 추가 결정

### 배경

12톤 기준점을 그대로 넣어도 같은 계절 안 1위 톤 확률이 0.22~0.30, 2위와 차이가 0.02~0.05라서
12톤 중 9톤의 해설이 "경계에 가깝습니다"로 나오고 3톤 막대가 거의 같은 길이로 보였다.
원인은 `TEMPERATURE` 하나로 계절 구분(12톤 전체 softmax)과 계절 안 톤 구분을 함께 하기 때문이었다.

### 온도 분리와 기준점 확장

- 계절 확률 `scores`는 기존 방식 그대로 `TEMPERATURE = 0.6`으로 12톤 전체 softmax를 계산하고 소속 3톤을 합한다.
- 톤 조건부 확률 P(톤 | 계절)은 계절마다 소속 3톤만으로 `TONE_TEMPERATURE` softmax를 따로 계산한다.
- `tone_scores[톤] = scores[계절] × P(톤 | 계절)`로 만들고, `tone`은 `season`에 속한 3톤 중 P 1위다.
- `calibration.json`에 `TONE_TEMPERATURE`를 추가했다. 이 키가 없는 예전 파일은 코드 기본값을 쓴다.
- 계절별 3톤 평균은 v1 계절 기준점과 그대로 같게 유지하고, 같은 계절 기준점 사이 간격을 넓혀
  각 톤 기준점 입력에서 P(톤 | 계절) ≥ 0.6을 만족하도록 했다.
  단조성 확인에 쓰는 극단값(`spring_light` 최고 명도, `summer_mute` 최저 채도, `autumn_deep` 최저 명도,
  `winter_bright` 최고 채도)은 12톤 전체에서 유일하게 유지했다.

| ToneId | undertone | lightness | chroma | contrast |
|---|---|---|---|---|
| `spring_light` | 1.0 | 1.0 | 0.5009 | -0.2543 |
| `spring_bright` | 1.0 | 0.5862 | 0.8477 | 0.3312 |
| `spring_true` | 1.0 | 0.2138 | 0.4514 | -0.0769 |
| `summer_light` | -1.0 | 0.8899 | -0.443 | -0.9636 |
| `summer_true` | -1.0 | 0.3883 | -0.357 | -0.3105 |
| `summer_mute` | -1.0 | 0.5218 | -1.0 | -0.5259 |
| `autumn_mute` | 1.0 | -0.3909 | -0.8999 | -0.1381 |
| `autumn_true` | 1.0 | -0.4091 | -0.2836 | -0.1384 |
| `autumn_deep` | 1.0 | -1.0 | -0.6165 | 0.2765 |
| `winter_true` | -1.0 | -0.1885 | 0.5 | 0.98 |
| `winter_bright` | -1.0 | 0.2157 | 1.0 | 0.4454 |
| `winter_deep` | -1.0 | -0.6272 | 0.9 | 0.9746 |

### TONE_TEMPERATURE 후보 비교

`scripts/calibrate.py --synthetic` 기본 데이터(48장, Lab 잡음 2.5, 시드 42)로 후보별 톤 정확도와
평균 log-loss(낮을수록 좋음)를 비교했다. 톤 정확도는 같은 계절 3톤 softmax의 순위만 보므로 온도와 무관하게 62.5%로 같다.
log-loss는 최종 12톤 확률(`label_ll`)과 계절을 정답으로 둔 조건부 확률(`cond_ll`)을 함께 적었다.

| TONE_TEMPERATURE | 톤 정확도 | label log-loss | conditional log-loss |
|---|---:|---:|---:|
| 0.02 | 62.5% | 1.0028 | 0.3313 |
| 0.03 | 62.5% | 0.9749 | 0.3034 |
| 0.04 | 62.5% | 0.9826 | 0.3111 |
| 0.05 | 62.5% | 1.0024 | 0.3309 |
| 0.06 | 62.5% | 1.0268 | 0.3553 |
| 0.08 | 62.5% | 1.0790 | 0.4075 |
| 0.10 | 62.5% | 1.1301 | 0.4586 |
| 0.12 | 62.5% | 1.1776 | 0.5062 |
| 0.15 | 62.5% | 1.2409 | 0.5694 |

- 잡음 4.0 합성 데이터에서는 log-loss가 0.04에서 가장 낮았고(1.1590), 0.03(1.1744), 0.05(1.1631)가 근접했다.
- 기본 잡음의 최저점은 0.03이지만 0.02에서 log-loss가 다시 오르고(과도하게 날카로워 측정 잡음에 민감),
  잡음이 큰 경우 최저점이 0.04 쪽으로 이동했다. 그래서 잡음에 덜 민감하면서 최저점 근처인
  `TONE_TEMPERATURE = 0.05`를 골랐다. 이 값에서 12개 기준점의 P(톤 | 계절)은 0.770~0.919로 모두 0.6 이상이다.
- astronaut `scores`는 바꾸지 않았다: `spring_warm 0.599`, `autumn_warm 0.297`, `summer_cool 0.056`, `winter_cool 0.048`.
- astronaut `tone`은 `spring_true`에서 `spring_light`로 바뀌었다. 진단 계절 3톤 `tone_scores`는
  `spring_light 0.297`, `spring_bright 0.173`, `spring_true 0.129`이고 조건부 확률은 0.495, 0.289, 0.216이다.

### 해설 경계 기준값

- 톤 경계 판단을 `tone_scores` 전체 비율이 아니라 P(톤 | 계절)의 1·2위 차이로 바꿨다.
- 새 분포에서 기준점 입력의 1·2위 조건부 확률 차이는 최소 0.593(`winter_true`), 두 기준점 중간점 입력은 0.000이었다.
- 두 값 사이에서 `TONE_CLOSE_MARGIN = 0.15`로 정했다. 기준점 입력 12개는 모두 단정 표현이 되고,
  두 기준점의 중간점 입력은 모두 "경계에 가깝습니다" 표현이 된다.
- `scripts/calibrate.py --fit`은 `TONE_TEMPERATURE`도 무작위 탐색과 좌표 탐색으로 함께 탐색하고 제안 JSON에 저장한다.

## 추가 결정 2

### 배경

이전 추가 결정의 기준점은 영점 평균과 P(톤 | 계절) ≥ 0.6은 만족했지만 일부 톤의 순서가 톤 의미와
트랙 B 팔레트의 밝기 · 채도 순서(trouble/009)와 반대였다.
- 여름 lightness: `summer_true 0.39 < summer_mute 0.52` (팔레트 평균 L*는 true 74.6 > mute 64.0)
- 봄 chroma: `spring_true 0.45 < spring_light 0.50` (팔레트 평균 C*는 true 42.2 > light 27.1)
- 겨울 chroma: `winter_true 0.50 < winter_deep 0.90` (팔레트 평균 C*는 true 39.9 > deep 19.0)
- 봄 lightness: `spring_bright 0.59 > spring_true 0.21` (팔레트 평균 L*는 true 79.8 > bright 68.4)

### 원인과 순서 제약

합성 데이터는 기준점에서 Lab 값을 파생시켜 만들기 때문에, 합성 정확도와 log-loss는
"기준점이 실제 톤 의미와 맞는가"를 검사하지 못한다. 기준점 순서가 뒤집혀도 합성 데이터 라벨도 같이 뒤집혀
정확도가 높게 나올 수 있었다. 그래서 SPEC 10.2 조건 (4)의 팔레트 L* · C* 순서를 기준점의 명시적 제약으로 두었다.

- 기본 기준점은 SPEC 10.2 조건 (4) 순서표와 이웃 값 0.15 이상 간격을 만족한다.
- 계절별 3톤 평균은 v1 계절 기준점과 같게 유지했다.
- 각 톤 기준점 입력의 P(톤 | 계절)은 `TONE_TEMPERATURE = 0.05`에서 최소 0.603으로 0.6 이상이다.
- 단조성용 극단값(`spring_light` 최고 명도, `summer_mute` 최저 채도, `autumn_deep` 최저 명도,
  `winter_bright` 최고 채도)은 12톤 전체에서 유일하게 유지했다.
- 값은 사람이 읽기 쉽게 소수 둘째 자리로 정리했다.

| ToneId | undertone | lightness | chroma | contrast |
|---|---|---|---|---|
| `spring_light` | 1.0 | 1.00 | 0.41 | -0.41 |
| `spring_bright` | 1.0 | 0.31 | 0.81 | 0.10 |
| `spring_true` | 1.0 | 0.49 | 0.58 | 0.31 |
| `summer_light` | -1.0 | 0.89 | -0.56 | -0.87 |
| `summer_true` | -1.0 | 0.60 | -0.24 | -0.48 |
| `summer_mute` | -1.0 | 0.31 | -1.00 | -0.45 |
| `autumn_mute` | 1.0 | -0.28 | -0.84 | -0.23 |
| `autumn_true` | 1.0 | -0.52 | -0.29 | 0.00 |
| `autumn_deep` | 1.0 | -1.00 | -0.67 | 0.23 |
| `winter_true` | -1.0 | -0.01 | 0.78 | 0.92 |
| `winter_bright` | -1.0 | 0.14 | 1.00 | 0.54 |
| `winter_deep` | -1.0 | -0.73 | 0.62 | 0.94 |

- `scripts/calibrate.py --fit`은 후보를 만들거나 좌표 탐색으로 바꾼 뒤마다 기준점을 보정해
  계절별 3톤 평균(v1)과 순서 간격(`ORDER_GAP = 0.16`)을 강제한다. 제안 JSON은 4자리 반올림 뒤에도
  최소 간격 0.15를 유지한다.
- astronaut `scores`와 `season`은 그대로다: `spring_warm 0.599`, `autumn_warm 0.297`, `summer_cool 0.056`, `winter_cool 0.048`, `season = spring_warm`.
- `tests/test_classifier.py`가 기본 기준점과 `--fit` 합성 제안의 순서 · 간격 · 평균, 그리고
  팔레트 평균 L* · C* 순서와 기준점 lightness · chroma 순서의 일치를 검사한다.

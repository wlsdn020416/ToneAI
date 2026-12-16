# 005. 판정 기준값 보정 도구의 설계 결정

- 날짜: 2026-12-16
- 작성: OpenCode
- 관련 파일: `toneai/classifier.py`, `toneai/calibration.json`, `scripts/calibrate.py`, `docs/CALIBRATION.md`
- 관련 커밋: 이번 feat/core 커밋
- 상태: 결정

## 증상

`toneai/classifier.py`의 CENTER/SCALE과 시즌 PROTOTYPES는 실제 사진이 아니라 추정치로 정했다.
실제 진단 결과를 아는 사진으로 기준값을 맞출 도구가 필요했다.
사진이 적을 때 탐색 결과를 그대로 덮어쓰면 과적합된 기준값이 저장될 위험이 있었다.

## 원인

기준값을 코드 상수로 두면 사진을 모아 다시 보정할 때마다 코드를 고쳐야 하고,
탐색 결과가 실제 일반화 성능과 같은지 확인할 방법이 없었다.

## 해결

- 기준값을 `toneai/calibration.json`으로 분리했다. 파일이 없거나 일부 항목이 빠지면 코드의 기본값을 쓰므로 기존 결과가 그대로 유지된다.
- `scripts/calibrate.py`는 사진마다 한 번만 `pipeline.analyze`를 돌려 CSV에 색 데이터를 저장하고,
  `--fit`은 CSV의 Lab 값만으로 특징과 확률을 다시 계산해 기준값을 탐색한다. 모델을 재실행하지 않는다.
- 탐색 목적 함수는 정확도를 우선하고 평균 로그확률을 tie-break로 작게 반영했다.
  기준값(center/scale), 시즌 prototype, 가중치, 온도를 제한 범위 안에서 무작위 탐색 후 좌표 탐색으로 다듬는다.
- 과적합을 확인하기 위해 사람 ID(`person`) 단위로 나눈 k-fold 교차 검증(사람 수가 적으면 leave-one-person-out) 정확도를 함께 출력한다.
  같은 사람의 사진이 학습과 검증에 동시에 들어가지 않게 했다. 사람 ID가 없거나 독립적인 사람이 2명 미만이면 정확도를 산출할 수 없다고 안내한다.
- 탐색의 현재 정확도와 출발점은 `toneai/calibration.json`에서 실제로 로드한 값을 쓴다.
- 탐색 결과는 `outputs/calibration.suggested.json`으로만 저장하고 `calibration.json`은 자동으로 덮어쓰지 않는다.
  사용자가 교차 검증 값을 확인한 뒤 직접 적용하게 했다.
- 사진이 없어도 도구를 확인할 수 있도록 시즌별 전형적 Lab에 잡음을 섞는 `--synthetic` 옵션을 두었다.
  합성 결과는 `outputs/calibration.synthetic.csv`, `outputs/calibration.synthetic.suggested.json`으로 분리해 실제 보정 결과를 덮어쓰지 않는다.

## 확인

- 기준값 분리 전후 `skimage.data.astronaut()` 분석 JSON이 완전히 동일했다.
- `python scripts/calibrate.py --synthetic`: 48장 합성 데이터로 93.8% 정확도, 혼동 행렬과 특징 통계 출력.
- `python scripts/calibrate.py --synthetic --fit`: 학습 정확도 100%, 5-fold 교차 검증 100%, 제안 JSON 생성, `calibration.json` 유지.
- `python scripts/calibrate.py --fit`: 기존 CSV만 읽어 모델 재실행 없이 6초 안에 완료.
- `tests/test_pipeline.py::test_pipeline_solid_image_raises_face_not_found`, `test_classifier_with_skin_only_scores_sum_to_one` 통과.
  기존 알려진 스키마 실패 2개는 트랙 B 담당.

## 교훈 / 이후 주의할 점

- 실제 사진이 적을 때는 학습 정확도만 보지 말고 교차 검증 정확도를 기준으로 판단한다.
- 합성 데이터로 탐색한 제안값은 도구 확인용이며 실제 `calibration.json`에 적용하면 안 된다.
- 기준값 파일을 바꾼 뒤에는 astronaut 등 고정 샘플 결과를 전후 비교하고 테스트를 다시 돌린다.

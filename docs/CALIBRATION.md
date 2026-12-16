# 판정 기준값 보정 가이드

ToneAI의 퍼스널 컬러 판정은 `toneai/classifier.py`의 기준값을 사용합니다.
이 값들은 초기 추정치이므로, 진단 결과를 아는 실제 사진으로 보정하면 정확도를 높일 수 있습니다.
기준값은 `toneai/calibration.json` 파일로 분리되어 있으며, 이 파일이 없으면 코드에 들어 있는 기본값을 사용합니다.

## 1. 준비할 사진

아래 폴더 구조로 사진을 넣습니다. `data/`는 `.gitignore`에 있어 저장소에 커밋되지 않습니다.

```
data/
└── labeled/
    ├── spring_warm/          # 시즌 라벨 (4계절)
    │   ├── person01.jpg
    │   └── person02_paper.png
    ├── summer_cool/
    ├── autumn_warm/
    ├── winter_cool/
    ├── spring_light/         # 톤 라벨 (12톤)
    │   └── person03.jpg
    ├── spring_bright/
    ├── spring_true/
    ├── summer_light/
    ├── summer_true/
    ├── summer_mute/
    ├── autumn_mute/
    ├── autumn_true/
    ├── autumn_deep/
    ├── winter_true/
    ├── winter_bright/
    └── winter_deep/
```

- 폴더 이름은 시즌 ID 4개(`spring_warm`, `summer_cool`, `autumn_warm`, `winter_cool`) 또는 톤 ID 12개 중 하나여야 합니다.
  톤 ID는 `spring_light`, `spring_bright`, `spring_true`, `summer_light`, `summer_true`, `summer_mute`,
  `autumn_mute`, `autumn_true`, `autumn_deep`, `winter_true`, `winter_bright`, `winter_deep`입니다.
- 지원 형식: `.jpg`, `.jpeg`, `.png` (대소문자 구분 없음).
- 폴더 안의 사진마다 폴더 이름을 정답으로 사용합니다. 톤 라벨 사진은 소속 시즌 정답도 함께 계산합니다.
- 흰 종이를 함께 찍은 사진은 파일명에 `_paper`를 넣습니다. 예: `kim_paper.jpg`.
  파일명에 `_paper`가 있으면 `white_paper=True`로 분석해 화이트밸런스를 보정합니다.
  흰 종이가 없는 사진에는 넣지 마세요. 베이지 벽을 흰색으로 잘못 보정하면 결과가 뒤집힐 수 있습니다.
- 같은 사람의 사진은 파일명의 첫 `_` 앞부분을 같은 사람 ID로 맞춥니다.
  예: `kim_01.jpg`, `kim_02_paper.png`는 모두 사람 ID `kim`으로 기록됩니다.
  사진마다 다른 사람이면 첫 `_` 앞부분을 다르게 지어 주세요.
- 각 사진의 사람 ID는 `outputs/calibration.csv`의 `person` 열에 저장됩니다.
  나중에 파일명 규칙과 상관없이 CSV의 `person` 열을 직접 고쳐도 됩니다.

### 촬영 권장 사항

- 자연광이 드는 곳에서 정면을 보고 촬영
- 메이크업과 컬러 렌즈 없이 촬영
- 필터나 보정 앱 사용 금지
- 가능하면 같은 사람의 사진을 여러 장, 시즌별로 비슷한 장수를 준비
- 최소 시즌당 5~10장, 전체 20장 이상을 권장
- 진단 결과를 확실히 아는 사진만 넣습니다. 잘못된 정답은 기준값을 망칩니다.

## 2. 분석 실행

```powershell
conda activate toneai
python scripts/calibrate.py
```

실행 결과:

- `outputs/calibration.csv`: 사진별 분석 결과
  - 파일, 사람 ID (`person`), 정답 (`label`), 라벨 종류 (`label_type`), 정답 시즌 (`season_label`), 예측 시즌 (`pred`), 예측 톤 (`tone_pred`)
  - 시즌 확률 4개 (`prob_spring_warm` 등), 톤 확률 12개 (`prob_spring_light` 등)
  - 부위별 Lab (`skin_L`, `skin_a`, `skin_b`, `hair_*`, `eyes_*`, `lips_*`)
  - 특징 점수 4개 (`feat_undertone`, `feat_lightness`, `feat_chroma`, `feat_contrast`)
  - 화이트밸런스 정보 (`white_paper`, `wb_method`, `wb_applied`, `wb_gain_*`, `wb_estimated_*`, `wb_cast_warning`)
  - 처리 시간 (`elapsed_sec`)
- 화면 출력
  - 계절 정확도: 전체 사진 기준 (톤 라벨 사진은 소속 시즌을 정답으로 사용)
  - 톤 정확도: ToneId 폴더에 들어 있는 톤 라벨 사진만 기준
  - 계절 · 톤 혼동 행렬, 시즌별 특징 점수 평균과 표준편차

얼굴을 찾지 못한 사진은 건너뛰고 계속 진행합니다.
사진 분석은 CPU에서 장당 수 초가 걸립니다.

## 3. 기준값 탐색 (--fit)

```powershell
python scripts/calibrate.py --fit
```

`outputs/calibration.csv`에 저장된 색 데이터만 사용하므로 모델을 다시 실행하지 않습니다.
CSV가 없으면 사진을 분석한 뒤 이어서 탐색합니다. 사진을 새로 분석해 다시 탐색하려면 `--reanalyze`를 함께 씁니다.
`--synthetic`으로 만든 합성 CSV(`outputs/calibration.synthetic.csv`)는 일반 `--fit`이 기본 입력으로 읽지 않습니다.

현재 기준값 정확도와 탐색 출발점은 `toneai/calibration.json`에서 실제로 로드한 값을 사용합니다.
그 파일을 수정해 두면 수정된 기준값이 현재 정확도와 탐색 출발점이 됩니다.

탐색 결과:

- `toneai/calibration.json`에서 로드한 기준값의 현재 계절 정확도 · 톤 정확도와 탐색한 기준값 정확도
- 12개 톤 기준점(`PROTOTYPES`)과 `TONE_TEMPERATURE`를 탐색한 결과
  - 탐색 중에도 계절별 3톤 평균은 v1 계절 기준점으로 유지하고,
    SPEC 10.2 조건 (4)의 톤 순서와 이웃 간격 0.15 이상을 만족하도록 기준점을 보정합니다.
- 사람 단위 교차 검증의 계절 정확도 · 톤 정확도 (기본 사람 단위 5-fold, 사람 수가 적으면 leave-one-person-out)
- `outputs/calibration.suggested.json`: 제안된 기준값 (PROTOTYPES 키 12개 ToneId, `TONE_TEMPERATURE` 포함)

주의 사항:

- `toneai/calibration.json`은 자동으로 덮어쓰지 않습니다. 제안 파일을 검토한 뒤 직접 복사하세요.
- 사진이 적을수록 학습 데이터 정확도는 실제보다 높게 나오기 쉽습니다. 교차 검증 정확도를 함께 보고 판단하세요.
- 교차 검증 정확도가 현재 정확도보다 낮다면 사진을 더 모으는 것이 좋습니다.

### 사람 단위 교차 검증

같은 사람의 사진이 학습과 검증에 동시에 들어가면 실제보다 정확도가 높게 나오므로,
교차 검증은 `person` 열을 기준으로 사람 단위로 나눕니다.
사람 ID를 CSV에 남기려면 파일명을 `<사람ID>_<번호>.jpg` 형식으로 짓거나, CSV의 `person` 열을 직접 채우면 됩니다.

다음 경우에는 사람 단위 교차 검증 정확도를 산출할 수 없다는 안내가 출력됩니다.

- 기존 CSV처럼 `person` 열이 없거나 비어 있는 행이 있는 경우
- 서로 다른 독립적인 사람이 2명 미만인 경우

정확한 교차 검증을 위해 서로 다른 사람의 사진을 5명 이상 준비하는 것을 권장합니다.
같은 사람의 사진은 여러 장이어도 같은 `person` 값으로 묶습니다.

제안값을 적용하는 방법:

```powershell
copy outputs\calibration.suggested.json toneai\calibration.json
```

적용 후에는 `python -m pytest -m "not slow"`와 `python -m pytest -m slow`로 결과가 망가지지 않았는지 확인하고,
필요하면 적용 전 결과와 비교하세요. 문제가 있으면 `git checkout -- toneai/calibration.json`으로 되돌립니다.

## 4. 사진 없이 도구 확인 (--synthetic)

실제 사진이 없을 때도 도구 동작을 확인할 수 있습니다.

```powershell
python scripts/calibrate.py --synthetic
python scripts/calibrate.py --synthetic --fit
```

12톤별 전형적인 Lab 값에 잡음을 섞은 가짜 데이터를 만들어 CSV 저장, 요약 출력, 기준값 탐색, 교차 검증까지 실행합니다.
`--synthetic-per-season`은 시즌당 샘플 수 기준이며, 톤당 `ceil(값/3)`장을 생성합니다 (기본 12 -> 톤당 4장, 총 48장).
합성 데이터는 도구 확인용이며, 이 결과를 실제 `toneai/calibration.json`에 적용하면 안 됩니다.

합성 결과는 실제 보정 결과와 파일을 분리해서 저장합니다.

- `outputs/calibration.synthetic.csv`
- `outputs/calibration.synthetic.suggested.json`

실제 보정용 `outputs/calibration.csv`, `outputs/calibration.suggested.json`은 합성 실행으로 덮어쓰지 않습니다.
`--csv`나 `--suggested`를 직접 지정하면 그 경로를 사용합니다.

옵션:

- `--synthetic-per-season 12`: 시즌별 합성 샘플 수
- `--noise 2.5`: Lab 잡음 표준편차
- `--seed 42`: 난수 시드
- `--cv-folds 5`: 사람 단위 교차 검증 폴딩 수 (사람 수 이상이면 leave-one-person-out)
- `--data-dir`: 다른 입력 폴더 지정
- `--csv`: 다른 CSV 경로 지정
- `--suggested`: 다른 제안 JSON 경로 지정

## 5. 기준값 파일 구조

`toneai/calibration.json`의 항목:

- `SKIN_HUE`, `SKIN_B`, `LIP_HUE`, `HAIR_HUE`, `SKIN_L`, `SKIN_C`, `LIP_C`, `CONTRAST`: `[center, scale]`
  측정값을 `tanh((value - center) / scale)`로 -1 ~ +1 점수로 바꿉니다.
- `PROTOTYPES`: 12개 톤(ToneId)별 특징 기준점. 키 순서는 `toneai/classifier.py`의 `TONES`와 같습니다.
  - 4계절 키만 있는 예전 파일을 읽으면 기본 12톤 기준점을 사용하고 경고 로그를 남깁니다.
- `WEIGHTS`: 특징별 가중치
- `TEMPERATURE`: 계절 확률을 만드는 12톤 전체 softmax 온도
- `TONE_TEMPERATURE`: 같은 계절 3톤 안에서 P(톤 | 계절)을 만드는 softmax 온도.
  없는 예전 파일은 코드 기본값을 사용합니다. `--fit`은 이 값도 함께 탐색합니다.

파일 일부 항목이 빠져 있으면 빠진 항목은 기본값을 사용합니다.
값을 손으로 고친 뒤에는 반드시 테스트와 샘플 사진 결과를 비교하세요.

## 6. 처리 단계별 시간 확인

분석 단계별 시간은 `logging`의 `DEBUG` 레벨로 남습니다.

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

기록되는 단계: `face_detect`(얼굴 인식), `segment`(부위 분리), `white_balance`(보정), `colors`(색 추출), `classify`(판정).

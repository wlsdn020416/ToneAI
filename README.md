# ToneAI

ToneAI는 얼굴 사진에서 부위별 색을 측정해 4계절과 12톤 퍼스널 컬러를 추정하는 로컬 웹 프로토타입입니다.

## 기능

ToneAI는 "어떤 계절인지"만 알려주지 않고, 얼굴에서 잰 색과 그 색에서 나온 근거를 함께 보여줍니다.

### 1. 4개 부위의 색을 따로 측정

- MediaPipe로 얼굴을 찾고 SegFormer로 피부, 머리카락, 눈동자, 입술을 나눕니다.
- 부위마다 CIE Lab 색공간에서 반사광과 그림자를 명도 백분위로 걸러낸 뒤 중앙값을 대표색으로 씁니다. 색이 조금 바뀌어도 대표색이 갑자기 튀지 않습니다. ([trouble/002](trouble/002-kmeans-unstable-color.md))
- 측정할 픽셀이 부족한 부위는 추정하지 않고 "측정 불가"로 표시합니다.

### 2. 근거가 보이는 4계절 · 12톤 판정

- 피부·입술·머리카락 색에서 언더톤, 명도, 채도, 대비 4개 특징을 계산하고, 12톤 기준형과의 거리로 톤 확률을 냅니다. 계절 확률은 소속 3톤의 합입니다.
- 계절을 먼저 고른 뒤 그 계절의 라이트·트루·뮤트·브라이트·딥 중 가장 가까운 톤을 고르므로, 톤은 항상 진단 계절에 속합니다. ([trouble/008](trouble/008-12-tone-classification.md))
- 판정은 블랙박스 모델이 아닌 규칙 기반이며, 기준값은 코드와 분리된 `toneai/calibration.json`에 있습니다. 라벨 사진으로 정확도를 재고 기준값을 다시 찾는 보정 도구(`scripts/calibrate.py`)를 함께 제공합니다. ([보정 가이드](docs/CALIBRATION.md))
- 결과 화면은 1위 톤만이 아니라 4계절 점수, 진단 계절의 3톤 점수, 부위별 측정색, 특징값을 모두 보여줍니다.

### 3. 조명에 속지 않는 화이트밸런스

- 퍼스널 컬러는 조명에 민감해, 파란 쪽으로 몇 % 치우치는 것만으로 웜이 쿨로 바뀔 수 있습니다.
- 흰 종이를 얼굴 옆에 두고 찍었다고 표시하면 그 흰색을 기준으로 보정합니다. 베이지 벽 같은 배경을 흰색으로 착각해 웜·쿨이 뒤집히는 일을 막으려고, 표시가 없으면 보정하지 않습니다. ([trouble/003](trouble/003-white-balance-policy.md))
- 보정하지 않은 사진에서 조명 치우침이 추정되면 결과와 함께 재촬영을 안내합니다.

### 4. 결과를 바로 써볼 수 있는 팔레트와 드레이핑

- 12톤별로 베스트 12색, 워스트 6색, 립 4색, 헤어 4색을 추천합니다. 같은 계절의 톤끼리 밝기와 채도가 구별되도록 Lab 수치로 검사합니다. ([trouble/009](trouble/009-palette-12-tone.md))
- 가상 드레이핑에서 팔레트의 색을 누르면 사진 속 상의가 그 색으로 바뀝니다. 같은 얼굴 분할 모델로 옷 영역을 찾고, 주름과 그림자의 명암은 유지한 채 색상만 바꿉니다. 원본 보기로 비교할 수 있고, 옷을 찾지 못한 사진은 사진 아래에 색 띠를 대어 비교합니다.
- 옷 영역은 결과를 먼저 보여 준 뒤 별도 요청(`/api/cloth-mask`)으로 받아 분석 시간을 늘리지 않습니다.

### 5. 신중하게 말하는 한국어 해설

- 측정값을 바탕으로 2~3문장의 해설을 API 토큰 없이 로컬에서 만듭니다.
- 1·2위 점수가 비슷하거나 조명 경고가 있으면 단정하지 않고 "가능성이 조금 더 높다"는 식으로 표현을 낮춥니다.
- 추천색은 hex 대신 "코랄 오렌지", "살구"처럼 가장 가까운 한국어 색 이름으로 말하고, 웹 화면에서는 이름 옆에 색 칩을 붙여 보여 줍니다.
- 원하면 Hugging Face 모델로 해설을 생성할 수 있으며, 실패하면 로컬 해설로 돌아갑니다. ([trouble/006](trouble/006-explanation.md))

### 6. 사진이 밖으로 나가지 않는 로컬 분석

- 얼굴 검출, 부위 분리, 색 측정, 판정은 모두 내 PC의 CPU에서 실행하며 업로드한 사진은 저장하지 않습니다.
- HF 해설을 켜도 외부로 보내는 것은 계절, 점수, 특징, 추천색 같은 진단 결과뿐입니다.
- 사용자용 웹 화면(PC·모바일)과 개발용 Gradio 화면이 같은 분석 엔진을 사용합니다.

## 파일 구성

| 경로 | 역할 |
|---|---|
| `server.py` | 웹 화면과 분석 API를 제공하는 FastAPI 서버 |
| `web/` | 업로드, 진단 결과, 팔레트, 가상 드레이핑 화면 |
| `app.py` | 개발용 Gradio 화면 |
| `toneai/` | 얼굴 검출, 부위 분리, 화이트밸런스, 색 추출, 판정, 팔레트, 해설 |
| `toneai/calibration.json` | 12톤 판정 기준값 |
| `scripts/`, `tests/` | 보정·실험 도구와 테스트 |
| `docs/`, `trouble/` | 실행 가이드, 명세, 문제 해결 기록 |
| `requirements.txt`, `.env.example` | Python 의존성과 선택적 HF 설정 예시 |

## 설치

Python 3.11과 conda를 사용합니다. 저장소 루트에서 실행합니다.

```powershell
conda create -n toneai python=3.11 -y
conda activate toneai
python -m pip install -r requirements.txt
```

로컬 분석은 CPU에서 동작합니다. 모델 캐시가 비어 있으면 첫 실제 분석에 모델을 내려받을 인터넷 연결이 필요합니다.

## HF 토큰 설정 (HF_TOKEN)

기본 한국어 해설은 API 토큰 없이 로컬에서 생성됩니다. Hugging Face 해설을 쓰려면 Inference Providers 권한이 있는 HF 토큰을 프로젝트 루트 `.env`의 `TONEAI_HF_TOKEN`에 넣습니다.

```powershell
if (!(Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

```dotenv
TONEAI_HF_TOKEN=
TONEAI_HF_MODEL=Qwen/Qwen3.5-9B
TONEAI_HF_TIMEOUT=5.0
```

토큰은 `.env`에만 보관합니다. HF 해설에는 진단 결과만 전달하며 원본 사진은 로컬에서 분석합니다. [해설 설정 가이드](docs/EXPLANATION.md) · [HF 토큰 권한](https://huggingface.co/docs/inference-providers/tasks/chat-completion#api-specification)

## 실행

프로젝트 루트에서 FastAPI를 실행한 뒤 [로컬 웹 화면](http://127.0.0.1:8000/)을 엽니다. 같은 서버가 웹 화면과 분석 API를 제공합니다.

```powershell
conda run -n toneai --no-capture-output python -m uvicorn server:app --host 127.0.0.1 --port 8000
```

서버 실행과 브라우저 열기를 한 번에 하려면 `python scripts/run_local.py`를 씁니다 (`--port 8001`, `--no-browser` 선택). ([trouble/007](trouble/007-run-local.md))

Gradio 실행, 모델 없이 화면 확인, 사진 촬영 요령과 테스트 명령은 [로컬 사용 가이드](docs/USAGE.md)에 정리했습니다.

## 동작 흐름도 (Flowchart)

```mermaid
flowchart TD
    A["사진 업로드 · 흰 종이 여부 선택"] --> B["FastAPI /api/analyze"]
    B --> C["MediaPipe 얼굴 검출"]
    C --> D["SegFormer 부위 분리"]
    D --> E["화이트밸런스 보정 또는 조명 경고"]
    E --> F["부위별 Lab 대표색 추출"]
    F --> G["12톤 · 4계절 점수 계산과 톤 팔레트"]
    G --> H["로컬 한국어 해설 또는 선택적 HF 해설"]
    H --> I["분석 결과 · 팔레트 표시"]
    I --> J["FastAPI /api/cloth-mask 옷 영역 분할"]
    J --> K["팔레트 색으로 상의 다시 칠하기 · 원본 비교"]
```

## 실행 화면

### 사진 선택과 촬영 가이드

![데스크톱의 색상 견본과 사진 업로드 화면](docs/screenshots/toneai-upload.png)

### 분석 결과와 가상 드레이핑

진단 톤과 계절, 계절별 점수와 진단 계절의 3톤 점수, 얼굴에서 추출한 색, 톤을 고른 근거를 확인하고, 톤 팔레트의 색을 선택해 사진 아래에 대볼 수 있습니다.

![봄 웜 트루 분석 결과와 진단 해설, 가상 드레이핑](docs/screenshots/toneai-result.png)

<details>
<summary>모바일에서 사진을 선택한 화면 보기</summary>

<img src="docs/screenshots/toneai-mobile.png" width="345" alt="모바일 사진 미리보기와 흰 종이 보정 옵션">

</details>

실제 로컬 분석을 실행해 캡처했습니다. 예시 사진은 NASA의 Eileen Collins 공개 샘플입니다. [scikit-image 샘플 출처](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut)

## 사용 모델

| 모델 | 용도와 실행 위치 |
|---|---|
| [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) | 로컬 CPU에서 얼굴과 랜드마크 검출 |
| [SegFormer `jonathandinu/face-parsing`](https://huggingface.co/jonathandinu/face-parsing) | 로컬 CPU에서 피부·머리카락 등 부위 분리. 모델 사용 조건은 비상업적 연구·교육 목적 |
| [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) | 선택적 한국어 해설에 사용하는 예시 모델. 서버에서 HF Chat Completion 호출 |

4계절 · 12톤 판정은 Lab 색상 특징과 `toneai/calibration.json`의 기준값에 기반한 규칙으로 계산합니다.

## 문서

[문서 안내](docs/README.md)에서 로컬 사용법, HF 해설 설정, 기준값 보정, 개발 명세를 찾을 수 있습니다.

## 트러블슈팅

| 번호 | 기록 | 분류 | 상태 |
|---|---|---|---|
| 001 | [색상각 358도를 아주 노란 피부로 판정한 문제](trouble/001-hue-wraparound.md) | 판정 로직 | 해결 |
| 002 | [K-Means 최대 군집으로 대표색을 고를 때 판정이 달라지는 문제](trouble/002-kmeans-unstable-color.md) | 색 추출 | 해결 |
| 003 | [흰 종이가 있을 때만 화이트밸런스를 적용하는 기준](trouble/003-white-balance-policy.md) | 설계 결정 | 결정 |
| 004 | [GPU, MediaPipe, PowerShell 인코딩 등 개발 환경 설정 문제](trouble/004-environment-setup.md) | 환경 | 해결 |
| 005 | [판정 기준값 보정 도구의 설계 결정](trouble/005-calibration-tool.md) | 설계 결정 | 결정 |
| 006 | [진단 해설에 로컬 템플릿을 기본으로 사용하는 이유](trouble/006-explanation.md) | 설계 결정 | 결정 |
| 007 | [로컬 실행기의 포트 선확인과 자식 프로세스 정리](trouble/007-run-local.md) | 설계 결정 | 결정 |
| 008 | [12톤 계층 판정과 기준점 평균 보존](trouble/008-12-tone-classification.md) | 설계 결정 | 결정 |
| 009 | [12톤 팔레트를 Lab 통계로 구별되게 정한 기준](trouble/009-palette-12-tone.md) | 설계 결정 | 결정 |
| 010 | [톤 판정 근거는 형제 톤 비교와 경계 기준값으로 만든다](trouble/010-tone-explanation-rationale.md) | 설계 결정 | 결정 |
| 011 | [옷 마스크가 크롭 경계에서 잘린 문제와 옷 분할을 별도 요청으로 분리한 이유](trouble/011-cloth-mask-crop.md) | 옷 영역 | 해결 |

[트러블슈팅 기록 작성 규칙과 전체 목록](trouble/README.md)

## 추후 업데이트

- 정답 라벨과 독립적인 검증 표본을 추가해 12톤 기준값을 보정하고 계절 · 톤 정확도를 다시 평가합니다. 현재 12톤 기준점은 v1 계절 기준점에서 나눈 추정치입니다.
- 상의 색 미리보기에서 사각형 영역이 아니라 옷 전체의 색이 바뀌도록 옷 영역 추출을 다듬습니다. 여러 사진에서 소매 · 어깨 · 크롭 경계 · 마스크 구멍을 확인합니다.
- 상의 색 변경은 베스트와 워스트 색에만 적용합니다. 립과 헤어 색은 아직 미리보기 기능을 붙이지 않습니다.
- 외부 배포는 로컬 프로토타입 검증 이후에 검토합니다.

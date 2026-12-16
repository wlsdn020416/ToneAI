# ToneAI

ToneAI는 얼굴 사진에서 부위별 색을 측정해 4계절 퍼스널 컬러를 추정하는 로컬 웹 프로토타입입니다.

## 기능

- JPG·PNG 얼굴 사진에서 피부, 머리카락, 눈동자, 입술의 대표색을 추출합니다.
- 언더톤, 명도, 채도, 대비를 계산해 봄 웜·여름 쿨·가을 웜·겨울 쿨의 점수를 보여줍니다.
- 흰 종이를 함께 찍었다고 표시하면 화이트밸런스를 보정합니다. 보정하지 않은 사진에서 조명 치우침이 감지되면 재촬영을 안내합니다.
- 추천 팔레트, 가상 드레이핑, 한국어 진단 해설을 제공합니다. 웹 화면과 개발용 Gradio 화면에서 같은 분석 엔진을 사용합니다.

## 파일 구성

| 경로 | 역할 |
|---|---|
| `server.py` | 웹 화면과 분석 API를 제공하는 FastAPI 서버 |
| `web/` | 업로드, 진단 결과, 팔레트, 가상 드레이핑 화면 |
| `app.py` | 개발용 Gradio 화면 |
| `toneai/` | 얼굴 검출, 부위 분리, 화이트밸런스, 색 추출, 판정, 팔레트, 해설 |
| `toneai/calibration.json` | 4계절 판정 기준값 |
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

Gradio 실행, 모델 없이 화면 확인, 사진 촬영 요령과 테스트 명령은 [로컬 사용 가이드](docs/USAGE.md)에 정리했습니다.

## 동작 흐름도 (Flowchart)

```mermaid
flowchart TD
    A["사진 업로드 · 흰 종이 여부 선택"] --> B["FastAPI /api/analyze"]
    B --> C["MediaPipe 얼굴 검출"]
    C --> D["SegFormer 부위 분리"]
    D --> E["화이트밸런스 보정 또는 조명 경고"]
    E --> F["부위별 Lab 대표색 추출"]
    F --> G["4계절 점수 계산과 추천 팔레트"]
    G --> H["로컬 한국어 해설 또는 선택적 HF 해설"]
    H --> I["분석 결과 · 팔레트 · 가상 드레이핑 표시"]
```

## 실행 화면

### 사진 선택과 촬영 가이드

![데스크톱의 색상 견본과 사진 업로드 화면](docs/screenshots/toneai-upload.png)

### 분석 결과와 가상 드레이핑

계절별 점수와 얼굴에서 추출한 색을 확인하고, 팔레트의 색을 선택해 사진 아래에 대볼 수 있습니다.

![봄 웜 분석 결과와 진단 해설, 가상 드레이핑](docs/screenshots/toneai-result.png)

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

4계절 판정은 Lab 색상 특징과 `toneai/calibration.json`의 기준값에 기반한 규칙으로 계산합니다.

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

[트러블슈팅 기록 작성 규칙과 전체 목록](trouble/README.md)

## 추후 업데이트

- 정답 라벨과 독립적인 검증 표본을 추가해 4계절 기준값을 보정하고 정확도를 다시 평가합니다.
- 백엔드와 웹 화면을 띄우고 브라우저를 여는 로컬 실행 명령을 추가합니다.
- `feat/v2-color-preview`에서 추천색을 상의 영역에 입혀 원본과 비교하는 기능을 실험합니다.
- `feat/v2-12-tone`에서 계절별 하위 톤 판정 기준과 팔레트를 설계합니다.
- 외부 배포는 로컬 프로토타입 검증 이후에 검토합니다.

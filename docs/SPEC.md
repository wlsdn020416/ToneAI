# ToneAI 개발 명세서

병렬 작업을 위한 모듈 경계, 인터페이스, 데이터 형식 정의.
**이 문서에 정의된 형식이 기준이다.** 형식을 바꿔야 하면 이 문서를 먼저 수정하고 공유한다.

---

## 1. 작업 분담

| 트랙 | 담당 | 브랜치 / 작업 폴더 | 소유 파일 |
|---|---|---|---|
| 총괄 (오케스트레이션) | Codex (총괄 세션) | `main` / `ToneAI/` | `docs/SPEC.md`, `docs/HANDOFF.md`, `README.md`, `AGENTS.md`, `trouble/README.md`, 브랜치 병합 |
| A. 분석 엔진 + API 서버 | OpenCode | `feat/core` / `ToneAI-core/` | `toneai/face.py`, `toneai/color.py`, `toneai/classifier.py`, `toneai/calibration.json`, `toneai/pipeline.py`, `toneai/whitebalance.py`, `server.py`, `scripts/`, `tests/test_server.py`, `requirements.txt`, `docs/CALIBRATION.md` |
| B. 팔레트 + Gradio + 테스트 | OpenCode | `feat/palette-ui` / `ToneAI-ui/` | `toneai/palette.py`, `app.py`, `tests/` (test_server.py 제외), `docs/result.schema.json` |
| C. 웹 프론트엔드 | Codex (Astra) | `feat/web` / `ToneAI-web/` | `web/` 폴더 전체 |

규칙
- 자기 소유 파일만 수정한다. 다른 트랙 파일이 필요하면 이 문서의 인터페이스를 보고 가짜(mock) 구현으로 대신하고, 수정이 필요하면 보고에 적어 총괄에게 요청한다.
- `toneai/__init__.py`는 빈 파일로 둔다.
- 이모티콘은 코드, 문서, UI 어디에도 쓰지 않는다.
- 작업 시작 전 `git merge main`으로 최신 상태를 받는다.
- 작업이 끝나면 자기 브랜치에 커밋하고, 커밋 해시 · 바꾼 파일 · 확인한 내용을 보고한다. `main`에 직접 커밋하거나 병합하지 않는다 (병합은 총괄이 한다).
- 데이터 형식(4장)이나 API(5장)를 바꿔야 하면 직접 바꾸지 말고 총괄에게 요청한다.
- 해결에 시간이 걸린 문제, 예상과 다르게 동작한 것, 설계를 바꾼 결정은 `trouble/`에 문서로 남긴다 (9장).

작업 폴더 (모두 만들어져 있음)
```
ToneAI/       main             총괄
ToneAI-core/  feat/core        트랙 A
ToneAI-ui/    feat/palette-ui  트랙 B
ToneAI-web/   feat/web         트랙 C
```

---

## 2. 전체 흐름

```
[web/index.html]  ──POST /api/analyze (이미지)──▶  [server.py]  ──▶  pipeline.analyze()
[app.py (Gradio)] ─────────────── 직접 호출 ──────────────────────▶  pipeline.analyze()

pipeline.analyze(image)
  ├─ face.parse_face(image)            -> masks
  ├─ color.extract_colors(image, masks) -> colors
  ├─ classifier.classify(colors)       -> scores, features
  └─ palette.get_palette(season)       -> palette
  => AnalysisResult (JSON, 아래 4장)
```

- Gradio(`app.py`)는 개발 · 테스트용 화면, `web/`은 사용자용 최종 화면이다.

---

## 3. Python 인터페이스

### 3.1 `toneai/face.py` (트랙 A)
```python
class FaceNotFoundError(Exception): ...

def parse_face(image_rgb: np.ndarray) -> dict[str, np.ndarray]:
    """image_rgb: (H, W, 3) uint8 RGB
    반환: {"skin", "hair", "eyes", "lips"} -> (H, W) bool 마스크
    얼굴이 없으면 FaceNotFoundError"""
```

### 3.2 `toneai/color.py` (트랙 A)
```python
def extract_colors(image_rgb: np.ndarray, masks: dict[str, np.ndarray]) -> dict[str, ColorInfo | None]:
    """픽셀이 부족한 부위는 None"""
```
`ColorInfo`
```python
{
  "hex": "#E3B9A0",
  "rgb": [227, 185, 160],
  "lab": [78.4, 10.2, 17.9],
  "lightness": 78.4,   # L*  (0~100)
  "chroma": 20.6,      # C*  (0~)
  "hue": 60.3          # h   (0~360, 도)
}
```

### 3.3 `toneai/classifier.py` (트랙 A)
```python
def classify(colors: dict[str, ColorInfo | None]) -> dict:
    """반환: {"season": SeasonId, "scores": {SeasonId: float}, "features": Features}
    scores 합계 = 1.0"""
```

### 3.4 `toneai/palette.py` (트랙 B)
```python
SEASONS = ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]

def get_palette(season: str) -> Palette:
    """알 수 없는 season이면 ValueError"""
```
`Palette`
```python
{
  "id": "spring_warm",
  "name": "봄 웜",
  "description": "밝고 생기 있는 ...",   # 2~3문장
  "best":  ["#hex", ...],   # 12개
  "worst": ["#hex", ...],   # 6개
  "lip":   ["#hex", ...],   # 4개
  "hair":  ["#hex", ...]    # 4개
}
```

### 3.5 `toneai/pipeline.py` (트랙 A)
```python
def analyze(image_rgb: np.ndarray, white_paper: bool = False) -> AnalysisResult: ...
```

### 3.6 `toneai/whitebalance.py` (트랙 A)
```python
def correct_white_balance(image_rgb, face_mask=None) -> tuple[np.ndarray, dict]:
    """반환: (보정 이미지, {"method", "gain", "applied"}). pipeline이 white_paper 여부에 따라 적용 여부를 정한다."""
```

---

## 4. 분석 결과 JSON (`AnalysisResult`)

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

---

## 5. HTTP API (`server.py`, 트랙 A)

FastAPI, 기본 주소 `http://127.0.0.1:8000` (fastapi, uvicorn은 gradio 설치 시 함께 설치되어 있음)

- `toneai.pipeline.analyze`가 아직 없을 수 있으므로, import에 실패하면 `web/mock/result.json`과 같은 형식의 고정 결과를 반환하는 mock으로 대체한다. 환경 변수 `TONEAI_MOCK=1`이면 항상 mock을 쓴다.
- `FaceNotFoundError`는 `face_not_found`, 이미지 디코딩 실패는 `invalid_image`, 그 외 예외는 `internal_error`로 4장의 실패 응답을 만든다. HTTP 상태 코드는 성공 200, `face_not_found` · `invalid_image` 422, `internal_error` 500.
- 실행: `uvicorn server:app --reload`

| 메서드 | 경로 | 요청 | 응답 |
|---|---|---|---|
| POST | `/api/analyze` | `multipart/form-data`, 필드 `image` (jpg/png, 최대 10MB), 선택 필드 `white_paper` (`true`/`false`, 기본 `false`: 흰 종이를 함께 촬영했는지) | `AnalysisResult` JSON |
| GET | `/api/palettes/{season}` | - | `Palette` JSON |
| GET | `/api/health` | - | `{"ok": true}` |
| GET | `/` | - | `web/index.html` 정적 제공 |

- 분석은 CPU에서 수 초 걸린다. 화면은 로딩 상태를 보여줘야 한다.
- 업로드 이미지는 저장하지 않는다.

---

## 6. 웹 프론트엔드 (`web/`, 트랙 C)

구성
```
web/
├── index.html      # 단일 페이지
├── style.css
├── app.js
└── mock/
    └── result.json # 4장 예시 JSON 그대로
```

요구사항
- 순수 HTML/CSS/JS (빌드 도구, 프레임워크 없음). 모바일 우선 반응형.
- 화면 흐름: **업로드 → 로딩 → 결과**
  1. 업로드: 사진 선택 / 드래그 앤 드롭, 미리보기, 촬영 가이드(README의 촬영 가이드 4항목)
     - 흰 종이 체크박스가 선택되면 분석 요청에 `white_paper=true`를 보낸다.
  2. 로딩: 진행 표시 (수 초)
  3. 결과:
     - 진단 시즌 이름 + 설명
     - `white_balance.cast_warning`이 `true`이면 시즌 이름 아래에 조명 경고 표시
     - 시즌 확률 막대 (4개, 높은 순)
     - 부위별 추출색 스와치 (피부 · 머리 · 눈 · 입술, hex 표시)
     - 특징 요약 (언더톤 / 명도 / 채도 / 대비)
     - `explanation`에 내용이 있으면 진단 해설 표시
     - 베스트 12색, 워스트 6색, 립 4색, 헤어 4색 팔레트
     - 가상 드레이핑 미리보기: 업로드한 사진 아래쪽에 선택한 팔레트 색을 깔아 비교 (색 클릭 시 변경)
     - 다시 하기 버튼
  4. 오류: `ok: false`이면 `message`를 보여주고 업로드 화면으로
- API 호출은 `app.js` 상단 상수로 전환:
  ```js
  // 파일로 직접 열었거나 주소에 ?mock 이 있으면 mock/result.json 사용
  const USE_MOCK = location.protocol === "file:" || new URLSearchParams(location.search).has("mock");
  const API_BASE = "";             // 같은 서버에서 제공될 때는 빈 문자열
  ```
- 시즌 표시 이름: `spring_warm` 봄 웜, `summer_cool` 여름 쿨, `autumn_warm` 가을 웜, `winter_cool` 겨울 쿨
- 특징 표시: warm 웜 / cool 쿨 / neutral 뉴트럴, low 낮음 / medium 중간 / high 높음

---

## 7. 테스트 (`tests/`, 트랙 B · `test_server.py`는 트랙 A)

- pytest 사용. 실행: `pytest -m "not slow"` (빠른 테스트), `pytest -m slow` (모델 사용).
- 트랙은 두 명령을 실행하고, 다른 트랙 변경으로 깨진 테스트는 보고에 적는다. 총괄은 로컬 `main`에 병합한 뒤 두 명령을 실행하며, 모두 통과하면 push한다.
- `docs/result.schema.json`: 4장 `AnalysisResult`와 실패 응답의 JSON Schema.
- 필수 테스트
  - `test_schema.py`: `docs/SPEC.md` 4장 예시 JSON과 `web/mock/result.json`(있으면)이 스키마를 통과
  - `test_palette.py`: `get_palette()`가 4개 시즌 모두 3.4 형식(개수, hex 형식 `^#[0-9A-F]{6}$`)을 지키는지, 잘못된 시즌이면 ValueError (모듈이 없으면 skip)
  - `test_server.py`: FastAPI TestClient로 `TONEAI_MOCK=1`에서 `/api/health`, `/api/analyze`(정상 이미지, 이미지 아닌 파일), `/api/palettes/{season}` 검증
  - `test_pipeline.py`: `skimage.data.astronaut()`로 `analyze()` 결과가 스키마 통과 (모듈이 없으면 skip, 느리므로 `@pytest.mark.slow`)

---

## 8. 완료 기준

- 각 작업 지시에 적힌 완료 기준을 따른다.
- 공통: `pytest -m "not slow"`, `pytest -m slow` 통과, 자기 브랜치에 커밋, 보고 (커밋 해시 · 바꾼 파일 · 확인 내용 · 남은 문제).
- 병합은 총괄이 검토 후 `main`에 한다.

---

## 9. 트러블슈팅 문서 (`trouble/`)

문제를 해결했거나 설계를 바꿨으면 `trouble/`에 문서를 남긴다. 누구나 작성할 수 있다 (자기 브랜치에서).

- 파일 이름: `NNN-짧은-설명.md` (번호는 `trouble/README.md` 목록의 다음 번호. 브랜치끼리 번호가 겹치면 병합 시 총괄이 조정)
- 형식: `trouble/TEMPLATE.md`
- 목록(`trouble/README.md`)은 총괄이 병합 시 갱신한다. 각 트랙은 문서 파일만 추가한다.
- 대상 예: 원인 찾기 어려웠던 버그, 라이브러리 버전 문제, 성능 문제, 실험으로 정한 설계 결정

---

## 10. v2: 12톤 분류 (`feat/v2-12-tone`)

4계절 판정을 유지한 채 계절별 하위 톤 3개, 모두 12톤을 추가한다. **기존 필드는 그대로 두고 새 필드만 더한다**(하위 호환). 이 장이 3 · 4 · 5 · 6장과 다르면 이 장이 우선한다.

진행 방식: 1장 소유 파일 분담을 그대로 따른다. 이 장이 들어 있는 통합 브랜치는 `feat/v2-12-tone`이다. 각 트랙은 작업 시작 전 `git merge main` 대신 `git merge feat/v2-12-tone`을 실행한다. 총괄은 트랙 브랜치를 `feat/v2-12-tone`에 병합하고, 세 트랙이 모두 들어오고 테스트가 통과하면 `main`에 병합한다.
- 트랙 A: `classifier.py`, `calibration.json`, `pipeline.py`, `explanation.py`, `server.py`(mock 포함), `scripts/calibrate.py`, `tests/test_server.py`, `docs/CALIBRATION.md`, 10.2 단조성 테스트용 `tests/test_classifier.py`(새 파일, 이번에 한해 트랙 A 소유)
- 트랙 B: `palette.py`, `app.py`, `docs/result.schema.json`, `tests/` (위 두 파일 제외)
- 트랙 C: `web/` (`web/mock/result.json` 포함)
- 4장 예시 JSON 갱신은 총괄이 한다.

### 10.1 톤 목록

| ToneId | 표시 이름 | season | 특징 방향 |
|---|---|---|---|
| `spring_light` | 봄 웜 라이트 | `spring_warm` | 밝음, 중간 채도, 낮은 대비 |
| `spring_bright` | 봄 웜 브라이트 | `spring_warm` | 높은 채도, 중간 이상 대비 |
| `spring_true` | 봄 웜 트루 | `spring_warm` | 봄의 전형 (밝고 선명) |
| `summer_light` | 여름 쿨 라이트 | `summer_cool` | 아주 밝음, 낮은 대비 |
| `summer_true` | 여름 쿨 트루 | `summer_cool` | 여름의 전형 (밝고 부드러움) |
| `summer_mute` | 여름 쿨 뮤트 | `summer_cool` | 낮은 채도, 중간 명도 |
| `autumn_mute` | 가을 웜 뮤트 | `autumn_warm` | 낮은 채도, 중간 명도 |
| `autumn_true` | 가을 웜 트루 | `autumn_warm` | 가을의 전형 (차분하고 깊음) |
| `autumn_deep` | 가을 웜 딥 | `autumn_warm` | 어두움, 중간 이상 대비 |
| `winter_true` | 겨울 쿨 트루 | `winter_cool` | 겨울의 전형 (선명, 높은 대비) |
| `winter_bright` | 겨울 쿨 브라이트 | `winter_cool` | 아주 선명, 비교적 밝음 |
| `winter_deep` | 겨울 쿨 딥 | `winter_cool` | 어두움, 높은 대비 |

- 목록 순서는 위 표 순서로 고정한다. `classifier.TONES`, `palette.TONES`가 같은 순서를 쓴다.
- `classifier.TONE_SEASON: dict[ToneId, SeasonId]`로 톤의 소속 시즌을 얻는다.

### 10.2 판정 규칙 (`classifier.py`)

- 기준점(`PROTOTYPES`)을 12개 톤에 둔다. 특징 공간(undertone, lightness, chroma, contrast)과 거리 · softmax 계산 방식은 그대로다.
- 계절 확률: 12톤 기준점에 `TEMPERATURE`로 softmax한 뒤 소속 3톤을 합한다 (`scores`, 현재 방식과 같음). `season` = `scores` 1위.
- 톤 조건부 확률: 계절마다 소속 3톤만으로 `TONE_TEMPERATURE`(별도 값, calibration.json)로 softmax한 P(톤 | 계절).
- `tone_scores[톤]` = `scores[계절] × P(톤 | 계절)` (합계 1.0, 계절별 합은 `scores`와 같다).
  하나의 온도로는 계절 구분과 같은 계절 안 톤 구분을 동시에 맞출 수 없어 나눈다 (기준점 입력에서도 같은 계절 안 1위 톤이 0.22~0.30에 그쳤다).
- `tone` = `season`에 속한 3개 톤 중 확률 1위 (계층 판정). 따라서 `tone`은 항상 `season`에 속한다. `tone_scores` 전체 1위와 다를 수 있다.
- `classify()` 반환: `{"season", "scores", "tone", "tone_scores", "features"}`. 반올림 규칙은 기존과 같다 (`scores` · `tone_scores` 각각 합계가 정확히 1.0이 되도록 1위에 오차를 몰아준다).
- `calibration.json`의 `PROTOTYPES` 키는 12개 ToneId다. 4계절 키만 있는 예전 파일을 읽으면 기본 12톤 기준점을 쓰고 경고를 남긴다.
- 기본 기준점은 추정치다. 조건: (1) 각 계절 3톤의 평균이 v1 계절 기준점과 비슷해서, astronaut 사진의 `season` 판정이 v1과 같다. (2) 특징을 한 방향으로 바꾸면 톤이 표의 방향대로 단조롭게 바뀐다 (예: 봄 범위에서 lightness를 올리면 `spring_light` 확률이 증가). (3) 각 톤 기준점을 그대로 입력하면 P(톤 | 계절)이 0.6 이상이다. 이를 위해 `TONE_TEMPERATURE`와 같은 계절 안 기준점 간격(계절 평균은 유지)을 함께 조정하되, 합성 데이터의 톤 정확도와 log-loss로 과도하게 날카롭지 않은지 확인한다.
- (4) 같은 계절 3톤의 기준점은 아래 순서를 지키고, 순서상 이웃한 값끼리 0.15 이상 차이 난다. 순서는 9장 기록 009의 팔레트 평균 L* · C* 순서와 같아서, 판정 톤과 추천 팔레트의 밝기 · 채도 방향이 일치한다.

  | 계절 | lightness | chroma | contrast |
  |---|---|---|---|
  | 봄 | light > true > bright | bright > true > light | light가 가장 낮음 |
  | 여름 | light > true > mute | true > light > mute | light가 가장 낮음 |
  | 가을 | mute > true > deep | true > deep > mute | deep이 가장 높음 |
  | 겨울 | bright > true > deep | bright > true > deep | bright가 가장 낮음 |

  탐색 도구(`calibrate.py --fit`)도 이 순서를 제약으로 지킨다. 합성 데이터는 기준점에서 만들어지므로 합성 정확도는 순서의 타당성을 보여주지 않는다.
- 해설의 톤 경계 판단(1 · 2위 톤 차이)은 P(톤 | 계절) 기준으로 한다.

### 10.3 팔레트 (`palette.py`)

- `TONES`(10.1 순서)를 추가하고, `get_palette(id)`는 ToneId 12개와 SeasonId 4개를 모두 받는다. 그 밖의 값은 `ValueError`.
  - ToneId: 톤 전용 팔레트. SeasonId: v1의 4계절 팔레트를 그대로 돌려준다.
- `Palette`에 `season` 필드(SeasonId)를 추가한다. 4계절 팔레트는 `season == id`이다. 색 개수(best 12, worst 6, lip 4, hair 4)와 hex 형식은 3.4와 같다.
- 같은 시즌 3톤의 팔레트는 서로 구별되어야 한다 (라이트는 밝은 색, 뮤트는 회색 기가 섞인 색, 딥은 어두운 색 위주).

### 10.4 결과 JSON 추가 필드

```json
{
  "season": "spring_warm",
  "scores": {"spring_warm": 0.58, "autumn_warm": 0.27, "summer_cool": 0.10, "winter_cool": 0.05},
  "tone": "spring_light",
  "tone_scores": {"spring_light": 0.31, "spring_true": 0.17, "autumn_mute": 0.12, "spring_bright": 0.10, "...": "12개 모두"},
  "palette": {"id": "spring_light", "season": "spring_warm", "name": "봄 웜 라이트", "...": "3.4 형식"}
}
```

- `tone`: ToneId, 항상 `season`에 속한다. `tone_scores`: 12톤 모두 포함, 합계 1.0, 키 순서는 확률 높은 순.
- `palette`는 `tone`의 팔레트다 (`palette.id == tone`, `palette.season == season`).
- 분석 결과(`ok: true`)에서 `tone`, `tone_scores`는 필수다. 스키마와 `web/mock/result.json`, 4장 예시를 함께 갱신한다.
- `explanation` 로컬 문장은 톤 이름과 그 톤을 고른 근거(명도 · 채도 · 대비 중 두드러진 특징)를 포함한다.

### 10.5 API

- `GET /api/palettes/{id}`: ToneId 또는 SeasonId. 알 수 없으면 404.
- `POST /api/analyze`는 요청 형식이 같고, 응답에 10.4 필드가 추가된다. mock 응답도 10.4 형식을 따른다.

### 10.6 화면 (web, Gradio)

- 결과 제목은 톤 이름 (예: "봄 웜 라이트"), 그 아래에 계절 이름을 작게 표시한다.
- 시즌 확률 막대 4개는 그대로 두고, 그 아래에 진단 시즌에 속한 3개 톤의 확률 막대를 추가한다 (`tone_scores`에서 해당 3개를 높은 순으로).
- 팔레트는 톤 팔레트를 표시한다.
- `tone`이 없는 예전 응답이 와도 v1처럼 동작해야 한다 (톤 영역 숨김, 제목은 시즌 이름).

### 10.7 보정 도구 (`scripts/calibrate.py`)

- `data/labeled/<id>/`의 `<id>`로 SeasonId와 ToneId를 모두 받는다. 정확도는 계절 단위(모든 사진)와 톤 단위(ToneId 라벨 사진만)로 나눠 출력한다.
- `--synthetic`은 12톤 가짜 데이터를 만든다. `--fit`은 12톤 기준점을 탐색한다.

### 10.8 테스트

- 기존 테스트는 모두 통과해야 한다 (필요한 만큼만 갱신).
- 추가: 12톤 팔레트 형식, `classify()`의 `tone ∈ season`, 두 점수 합계 1.0, 계절 점수 = 톤 점수 합(반올림 오차 이내), 10.2 단조성, `/api/palettes/{tone}`, 스키마 필수 필드.

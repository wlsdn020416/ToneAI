# ToneAI 개발 명세서

병렬 작업을 위한 모듈 경계, 인터페이스, 데이터 형식 정의.
**이 문서에 정의된 형식이 기준이다.** 형식을 바꿔야 하면 이 문서를 먼저 수정하고 공유한다.

---

## 1. 작업 분담

| 트랙 | 담당 | 브랜치 / 작업 폴더 | 소유 파일 |
|---|---|---|---|
| A. 분석 엔진 | Claude Code | `main` / `ToneAI/` | `toneai/face.py`, `toneai/color.py`, `toneai/classifier.py`, `toneai/pipeline.py`, `scripts/` |
| B. 팔레트 + Gradio | OpenCode | `feat/palette-ui` / `ToneAI-ui/` | `toneai/palette.py`, `app.py` |
| C. 웹 프론트엔드 | Codex (Astra) | `feat/web` / `ToneAI-web/` | `web/` 폴더 전체 |
| D. API 서버 + 테스트 | Claude Code | `main` / `ToneAI/` | `server.py`, `tests/`, `docs/result.schema.json` |

규칙
- 자기 소유 파일만 수정한다. 다른 트랙 파일이 필요하면 이 문서의 인터페이스를 보고 가짜(mock) 구현으로 대신한다.
- `toneai/__init__.py`는 빈 파일로 둔다.
- 이모티콘은 코드, 문서, UI 어디에도 쓰지 않는다.
- 통합(브랜치 병합, mock 교체)은 트랙 A가 맡는다.

작업 폴더 만들기 (ToneAI 폴더에서 한 번만)
```bash
git worktree add ../ToneAI-ui  -b feat/palette-ui
git worktree add ../ToneAI-web -b feat/web
```
(이미 `feat/palette-ui`를 만들었다면 그 줄은 건너뛰고, 그 폴더에서 `git merge main`으로 이 문서를 받는다.)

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
def analyze(image_rgb: np.ndarray) -> AnalysisResult: ...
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
    "id": "spring_warm",
    "name": "봄 웜",
    "description": "밝고 생기 있는 색이 잘 어울립니다. 노란 기가 도는 따뜻한 색으로 얼굴이 화사해 보입니다.",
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
- `explanation`: LLM 해설 문자열. 4단계 전까지는 `null`.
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

## 5. HTTP API (`server.py`, 트랙 D)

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
  2. 로딩: 진행 표시 (수 초)
  3. 결과:
     - 진단 시즌 이름 + 설명
     - 시즌 확률 막대 (4개, 높은 순)
     - 부위별 추출색 스와치 (피부 · 머리 · 눈 · 입술, hex 표시)
     - 특징 요약 (언더톤 / 명도 / 채도 / 대비)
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

## 7. 테스트 (`tests/`, 트랙 D)

- pytest 사용 (`pip install pytest`, `requirements.txt`에는 트랙 A가 추가).
- `docs/result.schema.json`: 4장 `AnalysisResult`와 실패 응답의 JSON Schema.
- 필수 테스트
  - `test_schema.py`: `docs/SPEC.md` 4장 예시 JSON과 `web/mock/result.json`(있으면)이 스키마를 통과
  - `test_palette.py`: `get_palette()`가 4개 시즌 모두 3.4 형식(개수, hex 형식 `^#[0-9A-F]{6}$`)을 지키는지, 잘못된 시즌이면 ValueError (모듈이 없으면 skip)
  - `test_server.py`: FastAPI TestClient로 `TONEAI_MOCK=1`에서 `/api/health`, `/api/analyze`(정상 이미지, 이미지 아닌 파일), `/api/palettes/{season}` 검증
  - `test_pipeline.py`: `skimage.data.astronaut()`로 `analyze()` 결과가 스키마 통과 (모듈이 없으면 skip, 느리므로 `@pytest.mark.slow`)

---

## 8. 완료 기준

| 트랙 | 완료 기준 |
|---|---|
| A | 샘플 이미지로 `pipeline.analyze()`가 4장 형식의 JSON을 반환 |
| B | `get_palette()` 4개 시즌 모두 3.4 형식 충족, `app.py`가 mock 결과로 화면 표시 |
| C | `USE_MOCK = true`로 `web/index.html`을 브라우저에서 열어 전체 흐름(업로드 → 로딩 → 결과 → 다시 하기) 동작 |
| D | `TONEAI_MOCK=1 uvicorn server:app`으로 `/`에서 웹 화면, `/api/analyze`에서 mock 결과 반환, `pytest -m "not slow"` 통과 |

작업이 끝나면 각자 브랜치에 커밋하고 알린다. 트랙 A가 `main`에 병합하고 mock을 실제 연결로 바꾼다.

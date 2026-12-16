# 11. v2.1: 해설 색 이름 표시와 상의 색 미리보기 (`feat/v2-color-preview`)

결과 JSON([4장](04-result-json.md) · [10.4](10-v2-12-tone.md)) 형식은 바꾸지 않는다. API를 하나 추가한다(11.3). 통합 브랜치는 `feat/v2-color-preview`이다. 각 트랙은 작업 시작 전 `git merge feat/v2-color-preview`를 실행하고, 총괄은 트랙 브랜치를 이 브랜치에 병합한 뒤 테스트가 통과하면 `main`에 병합한다. 소유 파일은 [1장](01-tracks.md)을 따르되, 이번 회차는 다음 예외를 둔다.
- 트랙 A: 11.1, 11.3 (`toneai/explanation.py`, `toneai/face.py`의 `parse_cloth`, `server.py`의 `/api/cloth-mask`, `tests/test_server.py`, 이번에 한해 `tests/test_cloth.py`). `parse_face` 변경 금지.
- 트랙 C: 11.2, 11.4 (`web/`).
- (11.3을 트랙 C에 넘기려 했으나 트랙 A가 먼저 구현해 `774ce73`으로 병합했다.)
- 후속 수정(옷 크롭, 해설 조사, 색 이름 보강)은 트랙 C가 한다. 이번에 한해 트랙 C는 `toneai/face.py`(`parse_cloth`와 그 보조 함수만), `toneai/explanation.py`(색 이름 표와 조사 처리만), `tests/test_cloth.py`, 해설 테스트 파일을 수정할 수 있다. 트랙 A는 이 회차 동안 이 파일들을 수정하지 않는다.

## 11.1 해설의 색 표기 (`explanation.py`, 트랙 A)

- 로컬 해설에서 추천색을 hex만으로 나열하지 않고 `한국어 색 이름(#RRGGBB)` 형식으로 쓴다. 예: "베스트 컬러인 코랄(#FF7F6E), 살구(#FFB5A0), 골든 옐로(#FFD166)와 코랄 핑크(#FF7A6B) 립, 브라운(#8B5A3C) 헤어를 활용해 보세요."
- hex는 대문자 6자리, 괄호 안에 공백 없이 쓴다. 정규식 `\((#[0-9A-F]{6})\)`로 찾을 수 있어야 한다.
- 색 이름은 `explanation.py` 안의 색 이름 표(30개 이상, 한국어 이름과 대표 RGB)에서 CIE Lab 거리(ΔE76)가 가장 가까운 이름을 고른다. 같은 문장 안에서 서로 다른 hex에 같은 이름이 겹치면 두 번째부터 "밝은", "진한", "연한", "짙은" 같은 수식어를 붙이거나 다음으로 가까운 이름을 써서 구별한다.
- 이모티콘, 영어 색 이름 단독 표기(예: "Coral")는 쓰지 않는다. 외래어 색 이름(코랄, 베이지 등)은 한글로 쓴다.
- HF 해설 경로: 추천색을 이름과 hex로 함께 전달하고, 같은 `이름(#RRGGBB)` 표기를 쓰도록 지시한다. 실패하면 로컬 해설로 돌아가는 동작은 유지한다.

## 11.2 해설 색 칩 (`web/`, 트랙 C)

- `explanation`의 `(#RRGGBB)`를 작은 원형 색 칩과 hex 텍스트로 바꿔 표시한다. 문자열은 `textContent`/DOM으로 조립한다 (`innerHTML`에 해설 문자열을 넣지 않는다).
- 칩에는 `title`과 `aria-label`로 hex를 넣는다. 형식에 맞지 않는 표기는 텍스트 그대로 둔다.
- Gradio는 텍스트를 그대로 표시한다.

## 11.3 옷 영역 API (`face.py` · `server.py`, 트랙 A)

`POST /api/cloth-mask`
- 요청: `/api/analyze`와 같은 `multipart/form-data`, 필드 `image` (jpg/png, 최대 10MB). `white_paper`는 받지 않는다.
- 성공 응답(200):
  ```json
  {"ok": true, "width": 512, "height": 512, "coverage": 0.31, "mask": "data:image/png;base64,..."}
  ```
  - `mask`: 업로드 이미지와 같은 가로세로 비율의 8비트 흑백 PNG data URL. 255 = 옷, 0 = 그 외. 긴 변이 1024px을 넘으면 1024px로 줄인다. `width` · `height`는 마스크 크기다.
  - `coverage`: 이미지 전체 대비 옷 픽셀 비율 (0~1, 소수 셋째 자리).
  - 옷이 거의 없으면(`coverage` < 0.02) `mask: null`, `coverage`는 실제 값.
- 실패 응답: 4장 실패 형식과 같다 (`face_not_found` · `invalid_image` 422, `internal_error` 500).
- mock(`TONEAI_MOCK=1` 또는 모델 import 실패): 업로드 이미지 크기에 맞춘, 아래쪽 40%를 옷으로 칠한 직사각형 마스크를 반환한다.
- 업로드 이미지와 마스크는 저장하지 않는다.

`face.parse_cloth(image_rgb) -> np.ndarray` ((H, W) bool)
- 얼굴 랜드마크 기준으로 아래쪽을 넓힌 별도 크롭(위는 얼굴 위쪽, 아래는 이미지 끝까지, 좌우는 얼굴 중심에서 얼굴 폭의 2.5배 또는 이미지 끝)에 기존 SegFormer(`jonathandinu/face-parsing`)를 한 번 더 돌려 라벨 18(cloth)을 쓴다. 새 모델을 추가하지 않는다.
- `parse_face()`의 기존 크롭과 마스크는 바꾸지 않는다 (판정 결과가 변하면 안 된다).
- 크롭 경계에서 옷이 직선으로 잘리면 안 된다. 상의가 사진 아래 끝까지 이어지면 마스크도 아래 끝까지 이어져야 한다 (총괄 확인: 첫 구현은 좌우 얼굴 폭 1.2배, 턱 아래 2배 크롭이라 astronaut 우주복이 x 118 · 332, y 388에서 직사각형으로 잘렸다).
- 작은 구멍과 잡음은 형태학 연산으로 정리한다. 얼굴이 없으면 `FaceNotFoundError`.
- CPU에서 장당 약 5초 걸린다 (총괄 측정: astronaut 크롭 5.3~5.5초). 그래서 분석 요청과 분리한다.

## 11.4 상의 색 미리보기 (`web/`, 트랙 C)

- 결과를 표시한 직후 같은 사진으로 `/api/cloth-mask`를 호출한다. 분석 결과 표시를 기다리게 하지 않는다. 로딩 중에는 드레이핑 영역에 작은 "옷 영역을 찾는 중" 표시를 둔다.
- 마스크가 오면 canvas에서 옷 픽셀만 선택한 팔레트 색으로 다시 칠한다.
  - 픽셀 Lab에서 a* · b*는 목표색 값으로, L*은 `목표 L* + (픽셀 L* - 옷 평균 L*)`로 바꿔 주름과 그림자를 유지한다. 범위를 벗어나면 자른다.
  - 마스크 경계는 몇 px 부드럽게 섞는다.
  - 색 선택은 서버를 다시 부르지 않는다.
- "원본 보기" 토글로 원본 사진과 비교할 수 있다.
- 마스크 요청 실패, `mask: null`, mock 화면(`USE_MOCK`)에서는 지금의 사진 아래 색 띠 드레이핑을 그대로 쓴다. mock 화면에서도 확인할 수 있도록 `?mock`일 때는 아래쪽 40% 직사각형 마스크를 브라우저에서 만들어 쓴다.
- 다시 하기를 누르면 진행 중인 마스크 요청 결과를 버린다 (예전 사진 마스크가 새 결과에 칠해지면 안 된다).

## 11.5 테스트

- 트랙 A: `test_server.py`에 `/api/cloth-mask` mock 응답 형식(크기, data URL, coverage), 이미지가 아닌 파일 422. 해설 테스트에 `이름(#RRGGBB)` 형식, 이름 중복 구별, 12톤 팔레트 전체에서 이름 선택 동작. slow 테스트로 astronaut `parse_cloth()` coverage > 0.1, 그리고 `analyze()` 결과가 이번 변경 전과 같은지.
- 트랙 C: 브라우저에서 ?mock과 실제 서버로 확인. 칩 표시, 다시 칠하기, 원본 보기, 다시 하기 중 경쟁 상태.

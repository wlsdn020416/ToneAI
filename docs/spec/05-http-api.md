# 5. HTTP API (`server.py`, 트랙 A)

FastAPI, 기본 주소 `http://127.0.0.1:8000` (fastapi, uvicorn은 gradio 설치 시 함께 설치되어 있음)

- `toneai.pipeline.analyze`가 아직 없을 수 있으므로, import에 실패하면 `web/mock/result.json`과 같은 형식의 고정 결과를 반환하는 mock으로 대체한다. 환경 변수 `TONEAI_MOCK=1`이면 항상 mock을 쓴다.
- `FaceNotFoundError`는 `face_not_found`, 이미지 디코딩 실패는 `invalid_image`, 그 외 예외는 `internal_error`로 4장의 실패 응답을 만든다. HTTP 상태 코드는 성공 200, `face_not_found` · `invalid_image` 422, `internal_error` 500.
- 실행: `uvicorn server:app --reload`

| 메서드 | 경로 | 요청 | 응답 |
|---|---|---|---|
| POST | `/api/analyze` | `multipart/form-data`, 필드 `image` (jpg/png, 최대 10MB), 선택 필드 `white_paper` (`true`/`false`, 기본 `false`: 흰 종이를 함께 촬영했는지) | `AnalysisResult` JSON |
| POST | `/api/cloth-mask` | `multipart/form-data`, 필드 `image` (v2.1, [11.3](11-v2-1-color-preview.md)) | 옷 마스크 JSON |
| GET | `/api/palettes/{id}` | - (SeasonId 또는 ToneId, v2, [10.5](10-v2-12-tone.md)) | `Palette` JSON |
| GET | `/api/health` | - | `{"ok": true}` |
| GET | `/` | - | `web/index.html` 정적 제공 |

- 분석은 CPU에서 수 초 걸린다. 화면은 로딩 상태를 보여줘야 한다.
- 업로드 이미지는 저장하지 않는다.


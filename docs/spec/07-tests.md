# 7. 테스트 (`tests/`, 트랙 B · `test_server.py`는 트랙 A)

- pytest 사용. 실행: `pytest -m "not slow"` (빠른 테스트), `pytest -m slow` (모델 사용).
- 트랙은 두 명령을 실행하고, 다른 트랙 변경으로 깨진 테스트는 보고에 적는다. 총괄은 로컬 `main`에 병합한 뒤 두 명령을 실행하며, 모두 통과하면 push한다.
- `docs/result.schema.json`: 4장 `AnalysisResult`와 실패 응답의 JSON Schema.
- 필수 테스트
  - `test_schema.py`: `docs/spec/04-result-json.md`의 예시 JSON과 `web/mock/result.json`(있으면)이 스키마를 통과
  - `test_palette.py`: `get_palette()`가 4개 시즌 모두 3.4 형식(개수, hex 형식 `^#[0-9A-F]{6}$`)을 지키는지, 잘못된 시즌이면 ValueError (모듈이 없으면 skip)
  - `test_server.py`: FastAPI TestClient로 `TONEAI_MOCK=1`에서 `/api/health`, `/api/analyze`(정상 이미지, 이미지 아닌 파일), `/api/palettes/{season}` 검증
  - `test_pipeline.py`: `skimage.data.astronaut()`로 `analyze()` 결과가 스키마 통과 (모듈이 없으면 skip, 느리므로 `@pytest.mark.slow`)


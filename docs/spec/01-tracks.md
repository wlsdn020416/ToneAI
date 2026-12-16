# 1. 작업 분담

| 트랙 | 담당 | 브랜치 / 작업 폴더 | 소유 파일 |
|---|---|---|---|
| 총괄 (오케스트레이션) | Codex (총괄 세션) | `main` / `ToneAI/` | `docs/spec/`, `docs/HANDOFF.md`, `README.md`, `AGENTS.md`, `trouble/README.md`, 브랜치 병합 |
| A. 분석 엔진 + API 서버 | OpenCode | `feat/core` / `ToneAI-core/` | `toneai/face.py`, `toneai/color.py`, `toneai/classifier.py`, `toneai/calibration.json`, `toneai/pipeline.py`, `toneai/whitebalance.py`, `server.py`, `scripts/`, `tests/test_server.py`, `requirements.txt`, `docs/CALIBRATION.md` |
| B. 팔레트 + Gradio + 테스트 | OpenCode | `feat/palette-ui` / `ToneAI-ui/` | `toneai/palette.py`, `app.py`, `tests/` (test_server.py 제외), `docs/result.schema.json` |
| C. 웹 프론트엔드 | Codex (Astra) | `feat/web` / `ToneAI-web/` | `web/` 폴더 전체 |

규칙
- 자기 소유 파일만 수정한다. 다른 트랙 파일이 필요하면 명세의 인터페이스([3장](03-python-interface.md), [4장](04-result-json.md), [5장](05-http-api.md))를 보고 가짜(mock) 구현으로 대신하고, 수정이 필요하면 보고에 적어 총괄에게 요청한다.
- `toneai/__init__.py`는 빈 파일로 둔다.
- 이모티콘은 코드, 문서, UI 어디에도 쓰지 않는다.
- 작업 시작 전 `git merge main`으로 최신 상태를 받는다.
- 작업이 끝나면 자기 브랜치에 커밋하고, 커밋 해시 · 바꾼 파일 · 확인한 내용을 보고한다. `main`에 직접 커밋하거나 병합하지 않는다 (병합은 총괄이 한다).
- 데이터 형식([4장](04-result-json.md))이나 API([5장](05-http-api.md))를 바꿔야 하면 직접 바꾸지 말고 총괄에게 요청한다.
- 해결에 시간이 걸린 문제, 예상과 다르게 동작한 것, 설계를 바꾼 결정은 `trouble/`에 문서로 남긴다 ([9장](09-trouble.md)).

작업 폴더 (모두 만들어져 있음)
```
ToneAI/       main             총괄
ToneAI-core/  feat/core        트랙 A
ToneAI-ui/    feat/palette-ui  트랙 B
ToneAI-web/   feat/web         트랙 C
```


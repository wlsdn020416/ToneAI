# 작업 규칙 (모든 AI 코딩 도구 공통)

이 저장소는 여러 AI 도구가 트랙을 나눠 병렬로 개발한다. 작업 전에 반드시 읽는다.

1. `docs/spec/README.md`(명세 목차)를 먼저 읽는다. `docs/spec/01-tracks.md`에서 자기 트랙과 소유 파일을 확인하고, 작업 지시에 적힌 장을 읽는다.
2. 작업 시작 전 `git merge main`으로 최신 상태를 받는다.
3. 자기 소유 파일만 수정한다. 다른 파일 수정이 필요하면 보고에 적어 총괄에게 요청한다.
4. 데이터 형식(SPEC 4장)과 API(SPEC 5장)는 직접 바꾸지 않는다.
5. 자기 브랜치에만 커밋한다. `main`에 커밋 · 병합하지 않는다.
6. 끝나기 전에 `pytest -m "not slow"`와 `pytest -m slow`를 실행한다.
7. 보고 형식: 커밋 해시 / 바꾼 파일 / 확인한 내용(명령과 결과) / 남은 문제.
8. 해결에 시간이 걸린 문제나 설계 결정은 `trouble/`에 문서로 남긴다 (`trouble/TEMPLATE.md` 형식, 번호는 `trouble/README.md`의 다음 번호). `trouble/README.md` 목록은 수정하지 않는다.
9. Python 환경: conda `toneai` (Python 3.11). 개발 PC는 GPU를 쓸 수 없어 CPU로 동작한다.
10. 이모티콘은 코드, 문서, UI 어디에도 쓰지 않는다.
11. 사용자 사진 등 개인 데이터(`data/`, `uploads/`, `outputs/`)는 커밋하지 않는다.

# ToneAI 개발 명세

병렬 작업을 위한 모듈 경계, 인터페이스, 데이터 형식 정의.
**이 폴더에 정의된 형식이 기준이다.** 형식을 바꿔야 하면 해당 장의 문서를 먼저 수정하고 공유한다.

장 번호는 파일 이름의 앞 두 자리와 같다. 다른 문서와 코드에서는 "SPEC 10.2"처럼 장 · 절 번호로 참조한다.

## 기본 명세 (v1)

| 장 | 문서 | 내용 |
|---|---|---|
| 1 | [작업 분담](01-tracks.md) | 트랙별 담당, 브랜치, 소유 파일, 공통 규칙 |
| 2 | [전체 흐름](02-flow.md) | 화면, 서버, 분석 파이프라인의 호출 관계 |
| 3 | [Python 인터페이스](03-python-interface.md) | `face`, `color`, `classifier`, `palette`, `pipeline`, `whitebalance` 함수 형식 |
| 4 | [분석 결과 JSON](04-result-json.md) | `AnalysisResult`와 실패 응답 형식, 필드 규칙 |
| 5 | [HTTP API](05-http-api.md) | FastAPI 경로, 요청 · 응답, 상태 코드, mock |
| 6 | [웹 프론트엔드](06-web.md) | 화면 흐름, 표시 항목, mock 전환 |
| 7 | [테스트](07-tests.md) | pytest 명령과 필수 테스트 |
| 8 | [완료 기준](08-done-criteria.md) | 작업 완료와 보고 기준 |
| 9 | [트러블슈팅 문서](09-trouble.md) | `trouble/` 작성 규칙 |

## 확장 명세

| 장 | 문서 | 통합 브랜치 | 상태 |
|---|---|---|---|
| 10 | [v2: 12톤 분류](10-v2-12-tone.md) | `feat/v2-12-tone` | `main` 병합 |
| 11 | [v2.1: 해설 색 이름 표시와 상의 색 미리보기](11-v2-1-color-preview.md) | `feat/v2-color-preview` | `main` 병합 |

확장 명세가 기본 명세와 다르면 확장 명세가 우선한다.

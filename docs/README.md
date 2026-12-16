# ToneAI 문서 안내

처음 실행할 때는 로컬 사용 가이드를, 기능을 수정할 때는 개발 명세와 응답 JSON 스키마를 참고합니다.

| 문서 | 내용 |
|---|---|
| [로컬 사용 가이드](USAGE.md) | 촬영 요령, 웹·Gradio 실행, 모의 모드, 테스트 명령 |
| [해설 설정 가이드](EXPLANATION.md) | `.env` 설정, HF Chat Completion, 로컬 해설과 실패 시 대체 동작 |
| [판정 기준값 보정 가이드](CALIBRATION.md) | 시즌별 사진 폴더, 사람 ID, CSV 분석, 기준값 탐색과 교차 검증 |
| [개발 명세](spec/README.md) | 장별 문서: 트랙별 담당 범위, Python 인터페이스, 결과 JSON, HTTP API, 확장 명세 |
| [응답 JSON 스키마](result.schema.json) | 분석 API의 성공·실패 응답을 검증하는 JSON Schema |
| [총괄 인수인계](HANDOFF.md) | 트랙 진행 상황과 변경 검토·병합 절차 |

`screenshots/`에는 루트 README에서 사용하는 데스크톱 업로드 화면, 모바일 사진 미리보기와 실제 분석 결과 화면이 있습니다.

[프로젝트 README로 돌아가기](../README.md) · [트러블슈팅 전체 목록](../trouble/README.md)

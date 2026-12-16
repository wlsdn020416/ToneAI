# 트러블슈팅 기록

개발 중 만난 문제, 원인, 해결 방법, 설계 결정을 기록한다. 작성 규칙은 [`docs/spec/09-trouble.md`](../docs/spec/09-trouble.md), 형식은 `TEMPLATE.md`.

| 번호 | 제목 | 분류 | 상태 |
|---|---|---|---|
| [001](001-hue-wraparound.md) | 색상각 358도를 '아주 노란 피부'로 판정함 | 판정 로직 | 해결 |
| [002](002-kmeans-unstable-color.md) | K-Means 최대 군집으로 대표색을 고르면 판정이 튐 | 색 추출 | 해결 |
| [003](003-white-balance-policy.md) | 화이트밸런스는 흰 종이가 있을 때만 적용한다 | 설계 결정 | 결정 |
| [004](004-environment-setup.md) | 개발 환경 설정 중 만난 문제들 (GPU, MediaPipe, 인코딩 등) | 환경 | 해결 |
| [005](005-calibration-tool.md) | 판정 기준값 보정 도구의 설계 결정 | 설계 결정 | 결정 |
| [006](006-explanation.md) | 진단 해설은 로컬 템플릿을 기본으로 제공 | 설계 결정 | 결정 |
| [007](007-run-local.md) | 로컬 실행기는 포트 선확인과 자식 프로세스 정리를 한다 | 설계 결정 | 결정 |
| [008](008-12-tone-classification.md) | 12톤 판정은 계층 판정과 기준점 평균 보존으로 설계했다 | 설계 결정 | 결정 |
| [009](009-palette-12-tone.md) | 12톤 팔레트 색을 Lab 통계로 구별되게 정한 기준 | 설계 결정 | 결정 |
| [010](010-tone-explanation-rationale.md) | 톤 판정 근거는 형제 톤 비교와 경계 기준값으로 만든다 | 설계 결정 | 결정 |

다음 번호: **011**

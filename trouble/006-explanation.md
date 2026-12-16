# 006. 해설 생성은 로컬 템플릿을 기본으로 하고 HF는 설정 시에만 사용한다

- 날짜: 2026-12-16
- 작성: OpenCode
- 관련 파일: `toneai/explanation.py`, `toneai/pipeline.py`, `tests/test_server.py`
- 관련 커밋: 이번 feat/core 커밋
- 상태: 결정

## 증상

`AnalysisResult.explanation` 필드가 계속 `null`이었다.
키와 네트워크 없이도 동작해야 하고, Hugging Face를 쓸 때도 개인 사진이 외부로 나가면 안 된다.

## 원인

해설 문장을 만들 규칙과 외부 생성 모델의 호출 · 실패 처리 방식이 정해지지 않았다.

## 해결

- 로컬 템플릿을 기본으로 사용한다. 판정 시즌, 점수, 측정된 특징(언더톤 · 명도 · 채도 · 대비), 추천 팔레트의 대표 색으로 3문장을 만든다.
- 측정되지 않은 특징(`null`)은 문장에서 생략한다.
- 1~2위 시즌 점수 차이가 0.12 이하이거나 `cast_warning`이 `true`이면 "단정하기 어렵", "가장 높지만" 같은 표현을 쓰고 조명 안내 문구를 넣는다. `0.55 - 0.43`처럼 부동소수점 오차로 0.12를 넘는 경우도 근접으로 처리하도록 epsilon을 둔다.
- `TONEAI_HF_TOKEN`과 `TONEAI_HF_MODEL`이 모두 비어 있지 않을 때만 `huggingface_hub.InferenceClient`의 `chat_completion`으로 생성한다. Inference API의 `text_generation`은 이 작업을 지원하는 provider가 없어 chat completion을 쓴다. 타임아웃 기본값은 5초이며 `TONEAI_HF_TIMEOUT`으로 바꿀 수 있다.
- 서버 시작 시 `server.py`가 `python-dotenv`로 프로젝트 루트 `.env`를 읽는다. `.env.example`을 제공하고 `.env`는 커밋하지 않는다.
- HF에는 시즌, 점수, 특징, 팔레트 이름과 대표 색, `cast_warning`만 보낸다. 원본 이미지, 파일명, 픽셀 색, 경로는 보내지 않는다.
- 타임아웃 · 인증 실패 · 호출 예외 · 빈 응답이면 로컬 해설을 반환한다. 로그에는 예외 클래스 이름만 남기고 토큰이나 응답 원문은 기록하지 않는다.
- 실제 유료 HF 호출 없이 SDK 클라이언트 `InferenceClient`를 모의 처리해 `chat_completion` 호출 인자, 요청 메시지, 응답 메시지 추출, 실패 시 폴백을 검증했다.

## 확인

- 토큰 · 모델이 없거나 비어 있을 때 HF 클라이언트를 만들지 않고 로컬 해설을 반환함을 확인 (`tests/test_server.py`).
- SDK 클라이언트를 모의 처리해 `chat_completion`이 호출되고, 응답의 `choices[0].message.content`에서 해설을 꺼내며, 요청 메시지에 사진 · 파일명 관련 정보가 없음을 확인.
- 타임아웃, 인증 오류, 빈 응답, `None` 응답 모두 로컬 해설로 대체되고 토큰이 응답 · 로그에 남지 않음을 확인.
- 1~2위 점수 차이가 정확히 0.12인 경우(0.55와 0.43) 근접 판정, 0.13인 경우 일반 판정임을 확인.
- `server.load_env()`가 `.env` 값을 읽고 기존 환경 변수를 덮어쓰지 않음을 확인.
- `skimage.data.astronaut()` 분석에서 시즌 · 점수는 그대로이고 `explanation`에 한국어 3문장이 채워짐을 확인.

## 교훈 / 이후 주의할 점

- 외부 생성 모델 도입 시에도 사진 · 파일명 같은 개인 데이터를 프롬프트에 넣지 않는다.
- HF 환경 변수를 설정하지 않은 기본 상태가 항상 오프라인으로 동작해야 한다.
- 해설 생성 실패가 분석 API 실패로 이어지지 않도록 예외를 모두 로컬 대체로 처리한다.

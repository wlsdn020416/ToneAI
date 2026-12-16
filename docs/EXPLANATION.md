# 해설 생성 설정과 실행 방법

`AnalysisResult.explanation`은 기본적으로 키와 네트워크 없이 동작하는 로컬 문장 템플릿으로 채워집니다.
Hugging Face Chat Completion을 사용하려면 서버 환경 변수를 설정합니다.

## 1. 필요한 의존성

`requirements.txt`에 포함된 `python-dotenv==1.2.4`가 프로젝트 루트 `.env`를 서버 시작 시 읽는 데 필요합니다.
Hugging Face 호출은 `huggingface_hub`의 `InferenceClient.chat_completion`을 사용하며, 이 패키지는 `transformers` 설치 시 함께 설치됩니다.

```powershell
conda activate toneai
pip install -r requirements.txt
```

## 2. .env 파일 준비

프로젝트 루트에 `.env`가 없으면 `.env.example`을 복사해 만들고 값을 채웁니다.
`.env`는 `.gitignore`에 있어 저장소에 커밋되지 않습니다. 토큰을 커밋하거나 로그에 남기지 마세요.

```powershell
copy .env.example .env
```

```dotenv
TONEAI_HF_TOKEN=hf_...
TONEAI_HF_MODEL=Qwen/Qwen3.5-9B
TONEAI_HF_TIMEOUT=5.0
```

- `TONEAI_HF_TOKEN`: Hugging Face 토큰
- `TONEAI_HF_MODEL`: Chat Completion을 지원하는 모델 ID
- `TONEAI_HF_TIMEOUT`: 선택 항목, 기본값 5.0초. 0 이하이거나 숫자가 아니면 기본값 사용

두 값 `TONEAI_HF_TOKEN`, `TONEAI_HF_MODEL` 중 하나라도 비어 있거나 공백뿐이면 Hugging Face 클라이언트를 만들지 않고 로컬 해설을 사용합니다.

## 3. 서버 실행

```powershell
conda activate toneai
uvicorn server:app --reload
```

`server.py`는 import(서버 시작) 시 프로젝트 루트의 `.env`를 읽습니다.
이미 셸 환경 변수가 설정되어 있으면 `.env` 값보다 기존 환경 변수를 우선합니다.

모델 없이 화면만 확인하려면:

```powershell
$env:TONEAI_MOCK='1'; uvicorn server:app --reload
```

## 4. Hugging Face 호출 범위와 실패 처리

- Hugging Face에는 해설에 필요한 진단 결과만 보냅니다: 시즌, 시즌 점수, 측정 특징, 팔레트 이름과 대표 색, `cast_warning`.
- 원본 사진, 파일명, 경로, 픽셀 색 정보는 보내지 않습니다.
- 타임아웃, 인증·호출 실패, 빈 응답이면 로컬 해설을 반환합니다.
- 토큰은 응답과 로그에 기록하지 않습니다.
- 자동화 테스트는 SDK 클라이언트 `InferenceClient`를 모의 처리해 `chat_completion` 요청 형식과 응답 메시지 추출을 검증하며 실제 유료 호출을 하지 않습니다.

## 5. 해설 문장 규칙

- 로컬 해설은 판정 시즌, 측정된 언더톤·명도·채도·대비, 추천 팔레트를 근거로 3문장을 만듭니다.
- 측정되지 않은 특징(`null`)은 문장에서 생략합니다.
- 로컬 해설은 1위와 2위 시즌 점수 차이가 0.12 이하이면 단정적인 표현을 피합니다. `cast_warning`이 `true`이면 조명과 재촬영 안내를 포함합니다.
- 부동소수점 오차를 고려해 정확히 0.12 차이(예: 0.55와 0.43)도 근접한 결과로 처리합니다.

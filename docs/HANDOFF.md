# 총괄 인수인계 문서

2026-12-16, Claude Code(Opus) → Codex 총괄 세션. 총괄이 바뀌면 이 문서를 갱신한다.

## 1. 총괄의 역할

- 각 트랙 도구에 보낼 **작업 프롬프트를 작성**해 사용자에게 준다 (사용자가 복사해 전달).
- 트랙의 작업 보고를 받으면 **검토 → 테스트 → `main`에 병합 → push** 한다.
- `docs/SPEC.md`(명세), `README.md`, `AGENTS.md`, `trouble/README.md`(목록)를 관리한다.
- 트랙 코드를 직접 구현하지 않는다. 병합 중 생기는 아주 작은 연결 수정(한두 줄)만 예외.

## 2. 현재 구성

| 트랙 | 담당 | 작업 폴더 (데스크톱) | 브랜치 | 소유 파일 |
|---|---|---|---|---|
| 총괄 | Codex 총괄 세션 | `ToneAI` | `main` | SPEC, HANDOFF, README, AGENTS, trouble/README.md |
| A. 분석 엔진 + 서버 | OpenCode | `ToneAI-core` | `feat/core` | `toneai/` (palette.py 제외), `server.py`, `scripts/`, `tests/test_server.py`, `requirements.txt` |
| B. 팔레트 + Gradio + 테스트 | OpenCode | `ToneAI-ui` | `feat/palette-ui` | `toneai/palette.py`, `app.py`, `tests/` (test_server.py 제외), `docs/result.schema.json` |
| C. 웹 프론트엔드 | Codex (작업 세션) | `ToneAI-web` | `feat/web` | `web/` |

- 저장소: https://github.com/wlsdn020416/ToneAI (비공개)
- Python: conda 환경 `toneai` (3.11). GPU 사용 불가(GT 620), CPU로 동작. 분석은 장당 약 5초.
- 공통 규칙은 `AGENTS.md` (모든 도구가 자동으로 읽음).

## 3. 검토 · 병합 절차 (트랙 보고를 받을 때마다)

`ToneAI` 폴더에서:

```powershell
# 1) 브랜치에 무엇이 들어왔는지
git log --oneline main..feat/core            # 브랜치 이름은 트랙에 맞게
git diff --stat main...feat/core             # 소유 파일만 바꿨는지 확인
git diff main...feat/core -- <파일>           # 내용 검토

# 2) 병합 후 테스트
git merge --no-ff feat/core -m "Merge track A: <요약>"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING='1'
conda run -n toneai --no-capture-output python -m pytest -m "not slow" -q
conda run -n toneai --no-capture-output python -m pytest -m slow -q

# 3) 문제 없으면
git push
# 문제가 있으면: git merge --abort (병합 커밋 전) 또는 git reset --hard ORIG_HEAD (push 전), 트랙에 수정 지시
```

검토 포인트
- 소유 파일 밖을 건드렸는지 (`git diff --stat`)
- SPEC 4장(결과 JSON) · 5장(API) 형식을 임의로 바꿨는지
- 보고에 적힌 테스트 결과를 직접 재현
- `trouble/`에 새 문서가 있으면 `trouble/README.md` 목록에 추가하고 "다음 번호" 갱신. 브랜치끼리 번호가 겹치면 파일 이름을 바꿔 조정
- 형식이 바뀌면 SPEC 먼저 고치고, 영향받는 트랙에 알릴 프롬프트를 쓴다

서버 실행 확인 (필요할 때): `conda run -n toneai python -m uvicorn server:app --port 8000` → http://127.0.0.1:8000 (모델 없이: `$env:TONEAI_MOCK='1'`)

## 4. 진행 상황 (인수인계 시점)

`main` = `428ca57` 이후 이 문서 커밋.

완료
- 1단계 색 추출 (MediaPipe + SegFormer face-parsing, 중앙값 대표색)
- 2단계 판정 (규칙 기반, 4계절 확률), 화이트밸런스 (흰 종이 표시 시만 적용 + 조명 경고)
- FastAPI 서버, 웹 화면, Gradio 화면, 스키마 · 테스트

**알려진 문제**: `main`에서 테스트 2개 실패 (`test_pipeline_analyze_passes_schema`, `test_spec_section_4_examples_pass_schema`). 스키마가 `white_balance` 필드를 허용하지 않음 → 트랙 B 작업 1번으로 지시됨.

전달된(또는 전달할) 작업 — 결과 보고를 기다리는 중
| 트랙 | 작업 | 상태 |
|---|---|---|
| A (OpenCode) | 판정 기준값 보정 도구: `calibration.json` 분리, `scripts/calibrate.py` (`--synthetic`, `--fit`, 교차 검증), 단계별 시간 로그, `docs/CALIBRATION.md` | 프롬프트 아래 5장. 원래 Sonnet용으로 썼던 것을 OpenCode에 보냄 |
| B (OpenCode) | 스키마에 `white_balance` 추가(깨진 테스트 수정), Gradio에 흰 종이 체크박스 · 조명 경고 | 전달됨 |
| C (Codex) | 웹에 흰 종이 체크박스(`white_paper=true` 전송) · `cast_warning` 안내 박스 · mock에 white_balance 추가 | 전달됨 |

남은 로드맵 (README 참고)
1. **실제 사진으로 기준값 보정** — 가장 중요. 진단 결과를 아는 사진이 시즌당 5~10장 필요 (사용자가 준비, `data/labeled/<season>/`, 커밋 금지)
2. LLM 자연어 해설 (`explanation` 필드)
3. 12톤 세분화
4. Hugging Face Spaces 배포

## 5. 트랙 A(OpenCode) 작업 프롬프트

`ToneAI-core` 폴더에서 OpenCode를 실행해 전달한다.

```
ToneAI 프로젝트의 트랙 A(분석 엔진 + API 서버)를 맡아줘. 작업 폴더는 ToneAI-core, 브랜치는 feat/core야.
AGENTS.md, docs/SPEC.md, trouble/ 문서들을 먼저 읽어줘. trouble/001~003은 이 트랙 코드에서 있었던 버그와 결정이야.
먼저 `git merge main`으로 최신 상태를 받아.

이번 작업: 판정 기준값 보정 도구
toneai/classifier.py의 기준값(SKIN_HUE, SKIN_B 등 CENTER/SCALE)은 추정치라서, 진단 결과를 아는 실제 사진으로 맞춰야 해.

1. 기준값을 코드에서 분리
   - toneai/calibration.json 에 기준값(CENTER/SCALE, PROTOTYPES, WEIGHTS, TEMPERATURE)을 옮기고 classifier가 읽게 해.
   - 파일이 없으면 현재 코드 값을 기본값으로. 결과가 지금과 똑같아야 해 (전후 비교로 확인).
2. scripts/calibrate.py
   - 입력: data/labeled/<season>/*.jpg|png (season은 4개). 파일명에 "_paper"가 있으면 white_paper=True로 분석.
   - 사진마다 pipeline.analyze 결과를 outputs/calibration.csv 로 저장
     (파일, 정답, 예측, 시즌 확률 4개, 부위별 Lab, 특징 점수 4개, 화이트밸런스 정보, 처리 시간)
   - 정확도, 혼동 행렬, 시즌별 특징 점수 평균/표준편차 출력
   - --fit: 저장된 색 데이터로(모델 재실행 없이) 정확도를 높이는 기준값 탐색 → outputs/calibration.suggested.json.
     calibration.json은 자동으로 덮어쓰지 마. 과적합 확인용 교차 검증(leave-one-out 등) 정확도도 출력.
   - --synthetic: 시즌별 전형적 Lab 값에 잡음을 섞은 가짜 데이터로 도구 동작 확인.
3. pipeline 단계별(얼굴 인식 / 부위 분리 / 보정 / 색 추출 / 판정) 처리 시간을 logging(debug)으로 남겨. SPEC 4장 형식은 바꾸지 마.

완료 기준
- `python scripts/calibrate.py --synthetic`, `--synthetic --fit` 동작
- calibration.json 분리 전후 astronaut 결과 동일
- pytest -m "not slow", pytest -m slow 결과 보고 (스키마 관련 2개 실패는 트랙 B가 고치는 중이면 제외하고 판단)
- 실제 사진 폴더 준비 방법을 docs/CALIBRATION.md 에 사용자용으로 정리
feat/core 브랜치에 커밋하고 보고해줘.
```

## 6. 이전 총괄이 남기는 주의점

- 판정은 조명에 매우 민감하다 (파란 쪽 8% 보정만으로 웜 → 쿨). 색 처리 변경은 반드시 숫자로 전후 비교시킨다.
- 측정 로직 변경을 검토할 때는 "입력을 조금씩 바꿔 출력이 단조롭게 변하는지" 실험을 요구하면 버그를 잘 잡는다 (trouble/001, 002).
- 트랙 보고를 그대로 믿지 말고 병합 후 테스트를 직접 돌린다. 트랙끼리 작업 시점이 달라 서로의 변경으로 테스트가 깨지는 일이 있었다.
- PowerShell 5.1에서 `Get-Content`/`Set-Content`로 한글 파일을 고치면 깨진다 (trouble/004). `-Encoding utf8`을 쓰거나 편집 도구를 쓴다.
- 사용자는 이모티콘 없는 코드 · 문서 · UI를 원한다.

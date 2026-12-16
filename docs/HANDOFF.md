# 총괄 인수인계 문서

2026-12-16, Claude Code(Opus) → Codex 총괄 세션. 총괄이 바뀌면 이 문서를 갱신한다.

## 1. 총괄의 역할

- 각 트랙 도구에 보낼 **작업 프롬프트를 작성**해 사용자에게 준다 (사용자가 복사해 전달).
- 트랙의 작업 보고를 받으면 **검토 → `main`에 병합 → 테스트 → push** 한다.
- `docs/spec/`(명세, 장별 파일), `README.md`, `AGENTS.md`, `trouble/README.md`(목록)를 관리한다.
- 트랙 코드를 직접 구현하지 않는다. 병합 중 생기는 아주 작은 연결 수정(한두 줄)만 예외.

## 2. 현재 구성

| 트랙 | 담당 | 작업 폴더 (데스크톱) | 브랜치 | 소유 파일 |
|---|---|---|---|---|
| 총괄 | Codex 총괄 세션 | `ToneAI` | `main` | SPEC, HANDOFF, README, AGENTS, trouble/README.md |
| A. 분석 엔진 + 서버 | OpenCode | `ToneAI-core` | `feat/core` | `toneai/` (palette.py 제외), `server.py`, `scripts/`, `tests/test_server.py`, `requirements.txt`, `docs/CALIBRATION.md` |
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
- 명세는 `docs/spec/NN-slug.md` 장별 파일이다. 새 확장은 다음 번호 파일을 만들고 `docs/spec/README.md` 확장 명세 표에 추가한다. 장 · 절 번호(예: SPEC 10.2)는 바꾸지 않는다

서버 실행 확인 (필요할 때): `conda run -n toneai python -m uvicorn server:app --port 8000` → http://127.0.0.1:8000 (모델 없이: `$env:TONEAI_MOCK='1'`)

## 4. 진행 상황

트랙 병합 커밋은 A `2fc2372`, B `a692de1`, C `bd445be`다.
진단 해설은 A `da4f2d9`, B `dbfbbd5`, C `3f53529`로 병합했다. 웹과 Gradio에서 로컬 한국어 해설을 표시하며, 서버의 [선택적 Hugging Face 설정](EXPLANATION.md)을 사용할 수 있다.

완료
- 1단계 색 추출 (MediaPipe + SegFormer face-parsing, 중앙값 대표색)
- 2단계 판정 (규칙 기반, 4계절 확률), 화이트밸런스 (흰 종이 표시 시만 적용 + 조명 경고)
- FastAPI 서버, 웹 화면, Gradio 화면, 스키마 · 테스트
- 판정 기준값 파일 분리, 보정 도구와 단계별 시간 로그. 사진 준비와 실행 방법은 [보정 가이드](CALIBRATION.md)에 정리했다.

트랙 B에서 스키마에 선택 필드 `white_balance`를 추가해 SPEC 예시와 분석 결과 검증에서 발생하던 실패 2건을 해결했다. Gradio와 웹 화면에서 흰 종이 여부를 입력하고 조명 경고를 확인할 수 있다.

트랙 작업 상태
| 트랙 | 작업 | 상태 |
|---|---|---|
| A (OpenCode) | 판정 기준값 보정 도구, 사람 단위 교차 검증, 단계별 시간 로그 | `60a6ed8`, `a22af80` 검토 및 병합 완료 |
| B (OpenCode) | 스키마에 `white_balance` 추가, Gradio에 흰 종이 체크박스 · 조명 경고 | `5243576`, `210b10c` 검토 및 병합 완료 |
| C (Codex) | 웹에 흰 종이 체크박스(`white_paper=true` 전송) · `cast_warning` 안내 박스 · mock에 `white_balance` 추가 | `08c70f2` 검토 및 병합 완료 |

v2 12톤 분류 (SPEC 10장, 통합 브랜치 `feat/v2-12-tone`)
| 트랙 | 작업 | 상태 |
|---|---|---|
| A (OpenCode) | 12톤 기준점 · 계층 판정, pipeline · 해설 · 서버 · 보정 도구, `tests/test_classifier.py` | `ac5034d` 병합 (`7ca0756`) |
| A 후속 1 | 형제 톤 비교 해설, mock 보완 코드 제거 | `aa83cbd` 병합 (`d1a66ec`) |
| A 후속 2 | 톤 조건부 온도 분리 (`TONE_TEMPERATURE` 0.05) | `8d5ea01` 반려 (기준점 순서가 팔레트와 반대), 후속 3에 포함 |
| A 후속 3 | 팔레트와 같은 순서의 기준점, `--fit` 순서 제약 | `1181511` 병합 (`4694788`), 총괄이 삭제된 중간점 테스트 3개 복원 (`8b89741`) |
| B (OpenCode) | 12톤 팔레트, 스키마 `tone` · `tone_scores`, Gradio 톤 표시 | `35321c5`, `8512d59` 병합 (`27928be`) |
| C (Codex) | 웹 톤 제목 · 진단 계절 3톤 막대, v1 응답 호환, mock 갱신 | `9f1f63f` 병합 (`8467b61`) |
| C 후속 | README 결과 스크린샷 갱신 (실제 분석) | `1d86f35` 병합 (`a9ef927`) |

- 같은 브랜치로 트랙 A의 로컬 실행기(`scripts/run_local.py`, `533b9f5`)도 함께 들어왔다.
- astronaut: v1과 같은 `spring_warm`(0.607 → 0.599), 톤은 `spring_true` (진단 계절 3톤 0.432 / 라이트 0.127 / 브라이트 0.040).
- 판정: 계절은 12톤 softmax(`TEMPERATURE` 0.6) 합, 톤은 계절 안 조건부 softmax(`TONE_TEMPERATURE` 0.05). 기준점은 SPEC 10.2 조건 (1)~(4)를 테스트로 강제한다.
- 합성 데이터 보정 도구: 계절 79.2%, 톤 64.6%. 합성 데이터는 기준점에서 만들어지므로 실제 정확도나 기준점 타당성의 근거가 아니다.
- 트랙 보고의 표에서 열이 빠지는 일이 반복됐다. 기준점은 보고 대신 `calibration.json`을 직접 읽어 확인한다.
- trouble 번호는 007 run-local, 008 판정 설계, 009 팔레트, 010 톤 해설 근거다 (팔레트 문서는 007에서 009로 이름을 바꿈).
- `outputs/` 안의 접근 불가 임시 폴더를 pytest가 수집하다 멈추던 문제는 루트 `pytest.ini`(`testpaths = tests`)로 막았다.

v2.1 해설 색 이름 · 상의 색 미리보기 (SPEC 11장, 통합 브랜치 `feat/v2-color-preview`)
| 트랙 | 작업 | 상태 |
|---|---|---|
| C (Codex) | 해설 색 칩 | `a823dd4` 병합 (`4860e29`) |
| A (OpenCode) | 해설 색 이름 표기, 옷 마스크 API (11.3은 원래 C에 넘겼으나 A가 먼저 구현) | `d1deaaf`, `774ce73` 병합 (`6a23e36`) |
| C (Codex) | 웹 상의 색 미리보기 (A의 API가 생길 때까지 보류) | `5058b3c` 병합 (`59d2ca5`) |
| C (Codex) | 옷 크롭을 이미지 아래 끝까지 확장, 조사 처리, 색 이름 보강 | `3b92c2e` 병합 (`3b73d6b`) |

- 명세는 이 회차부터 `docs/spec/` 장별 파일이다.
- 옷 분할은 SegFormer를 별도 크롭으로 한 번 더 돌린다 (CPU 약 5~6초). 판정용 `parse_face` 크롭은 그대로라 판정 결과는 변하지 않는다.
- 첫 옷 크롭(얼굴 폭 1.2배, 턱 아래 2배)은 상의를 직사각형으로 잘랐다. coverage 기준 테스트로는 잡히지 않아 마스크 PNG를 직접 열어 발견했다. 마스크 · 화면 변경은 이미지를 직접 확인한다.
- 해설에 나오는 80개 추천색의 색 이름 ΔE76은 모두 15 미만이다.
- 트랙이 범위 변경 메시지보다 먼저 다음 단계를 커밋하는 일이 두 번 있었다. 범위를 바꾸면 커밋 단위로 골라 병합한다.

남은 로드맵 (README 참고)
1. **실제 사진으로 기준값 보정** — 가장 중요. 12톤 기준점은 v1 계절 기준점을 나눈 추정치다. 진단 결과를 아는 사진이 필요하다 (사용자가 준비, `data/labeled/<season 또는 tone>/`, 커밋 금지). 톤 단위 평가는 톤 라벨 사진이 있어야 한다.
2. **상의 색 미리보기: 옷 전체 색 변경** — 사각형 영역이 아니라 옷 전체의 색이 바뀌어야 한다. `3b92c2e`에서 크롭을 이미지 아래 끝까지 넓혀 astronaut의 직사각형 자국은 없앴다. 남은 일은 여러 사진(셀카, 상반신, 소매가 크롭 밖으로 나가는 사진, 무늬 옷)에서 옷 마스크가 끊기거나 구멍이 남지 않는지 확인하고 고치는 것이다. 마스크 PNG와 화면을 직접 열어 확인한다. 담당: `parse_cloth`는 트랙 A 소유(이번 회차 예외로 C가 수정함).
3. **상의 색 변경은 베스트 · 워스트 색만** — 지금은 `web/app.js`에서 베스트 · 워스트 · 립 · 헤어 버튼이 모두 `selectColor`를 불러 립 · 헤어 색도 옷에 칠해진다. 베스트와 워스트만 옷 색을 바꾸게 하고, 립 · 헤어 색은 아직 미리보기 기능을 붙이지 않는다 (표시만 하거나 선택해도 옷 색은 그대로). 담당: 트랙 C (`web/`).

외부 배포는 현재 작업 범위에서 제외한다. 웹 검증은 로컬 FastAPI에서 진행한다.

## 5. 트랙 A(OpenCode) 최초 작업 프롬프트

`ToneAI-core` 폴더에서 OpenCode를 실행해 전달한다.

```
ToneAI 프로젝트의 트랙 A(분석 엔진 + API 서버)를 맡아줘. 작업 폴더는 ToneAI-core, 브랜치는 feat/core야.
AGENTS.md, docs/spec/, trouble/ 문서들을 먼저 읽어줘. trouble/001~003은 이 트랙 코드에서 있었던 버그와 결정이야.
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

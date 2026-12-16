# 007. 로컬 실행기는 포트 선확인과 자식 프로세스 정리를 한다

- 날짜: 2026-12-16
- 작성: OpenCode
- 관련 파일: `scripts/run_local.py`
- 관련 커밋: 이번 feat/core 커밋
- 상태: 결정

## 증상

Windows PowerShell에서 서버와 브라우저를 한 번에 실행할 방법이 없었다.
포트가 이미 사용 중이면 Uvicorn이 뒤늦게 실패하고, Ctrl+C 이후 자식 서버가 남을 위험이 있었다.

## 원인

실행기가 없어 사용자가 직접 `uvicorn server:app`을 실행하고 브라우저를 열어야 했다.
또한 Windows에서 부모 Python과 Uvicorn 자식이 같은 콘솔 제어 그룹에 있으면 Ctrl+C가 양쪽에 전달된다.

## 해결

- `scripts/run_local.py`가 현재 Python 인터프리터로 `python -m uvicorn server:app`을 실행한다.
- 시작 전에 소켓 바인딩으로 포트 사용 여부를 확인한다. 사용 중이면 기존 프로세스를 건드리지 않고 이유와 `--port 8001` 사용법을 출력하고 끝낸다.
- `/api/health`가 200을 반환하면 접속 주소를 출력하고 `webbrowser.open()`을 한 번 호출한다. 브라우저 실행이 실패해도 서버는 계속 실행한다.
- `--no-browser`로 브라우저 자동 열기를 끌 수 있다. 기본 실행은 `TONEAI_MOCK`을 설정하지 않은 실제 분석 모드이며 기존 `TONEAI_MOCK=1`도 그대로 쓸 수 있다.
- 서버가 시작 전에 종료되거나 대기 시간 안에 응답하지 않으면 브라우저를 열지 않고 종료 코드와 오류 로그 안내를 출력한다.
- Windows에서는 자식을 `CREATE_NEW_PROCESS_GROUP`으로 실행하고, 부모가 Ctrl+C/SIGBREAK를 받으면 `terminate()` 후 필요하면 `kill()`로 자식을 정리한다. POSIX에서는 `terminate()`가 SIGTERM을 보낸다.

## 확인

- 기본 `python scripts/run_local.py`: 이 PC에서 8000 포트를 이미 쓰는 프로세스가 있어 기존 프로세스는 유지한 채 포트 사용 중 안내와 `--port 8001`을 출력하고 종료 코드 1로 끝남.
- `--port 8001 --no-browser`(mock)로 기동 후 `/api/health` 확인, Ctrl+C(SIGBREAK) 종료 시 종료 코드 0, 자식 PID 종료 및 포트 닫힘 확인.
- 존재하지 않는 로컬 주소로 바인딩 실패를 만들었을 때 브라우저를 열지 않고 Uvicorn 오류 로그와 종료 안내 출력.
- `TONEAI_MOCK` 없이 실제 분석 모드로 기동해 `skimage.data.astronaut()` PNG를 `/api/analyze`에 전송: 200 응답, `season`, `scores`, `palette`, 한국어 `explanation` 반환 확인.
- 브라우저 열기 예외를 모의로 발생시켰을 때 안내 출력 후 서버가 계속 응답하고, Ctrl+C로 자식이 정리됨을 확인.

## 교훈 / 이후 주의할 점

- Windows에서 자식 프로세스를 실행하는 스크립트는 Ctrl+C 이후 자식 PID와 포트가 실제로 닫혔는지 확인한다.
- 로컬 서버 자동 실행기는 기존 프로세스를 죽이지 말고 포트 충돌을 먼저 안내한다.

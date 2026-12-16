# ToneAI 로컬 사용 가이드

ToneAI는 얼굴 사진에서 측정한 색을 바탕으로 계절별 점수와 어울리는 색을 제안합니다. 촬영 조명과 카메라 보정에 따라 결과가 달라질 수 있으므로 참고용으로 활용합니다.

## 사진 준비

- 자연광에서 정면을 보고 촬영합니다. 피부, 머리카락, 눈동자, 입술이 잘 보이는 사진을 사용합니다.
- 메이크업과 컬러 렌즈, 필터와 자동 보정 적용을 피합니다.
- 흰 종이를 얼굴 옆에 두고 함께 찍었다면 업로드 화면에서 해당 항목을 체크합니다.
- 웹 화면은 JPG·PNG를 최대 10MB까지 받습니다. 서버는 일반 진단에 사용한 업로드 사진을 저장하지 않습니다.

## 실행 방식

프로젝트 루트에서 conda 환경 `toneai`를 사용합니다. 설치 명령은 [README](../README.md#설치)를 참고합니다.

| 방식 | 명령과 접속 |
|---|---|
| 사용자용 웹 | `conda run -n toneai --no-capture-output python -m uvicorn server:app` 후 [로컬 웹 화면](http://127.0.0.1:8000/) 접속 |
| 개발용 Gradio | `conda run -n toneai --no-capture-output python app.py` 후 터미널에 출력된 주소 접속 |
| 모델 없이 화면 확인 | 실행한 웹 주소 뒤에 `?mock`을 붙여 웹의 고정 예시 결과 표시 |

서버 API도 고정 응답으로 테스트하려면 별도 PowerShell에서 다음과 같이 실행합니다.

```powershell
$env:TONEAI_MOCK = '1'
conda run -n toneai --no-capture-output python -m uvicorn server:app
```

실제 분석으로 돌아갈 때는 서버를 종료한 뒤 `Remove-Item Env:TONEAI_MOCK -ErrorAction SilentlyContinue`를 실행하고 서버를 다시 시작합니다. 서버 상태는 [상태 API](http://127.0.0.1:8000/api/health)의 `mock` 값으로 확인할 수 있습니다.

## 개발 검증

```powershell
conda run -n toneai --no-capture-output python -m pytest -m "not slow"
conda run -n toneai --no-capture-output python -m pytest -m slow
```

느린 테스트는 실제 얼굴 분석 모델을 사용합니다. 부위 마스크와 대표색을 이미지로 확인하려면 `python scripts/demo_step1.py <이미지 경로>`를 실행합니다. 출력은 `outputs/step1.png`입니다.

## 환경과 개발 문서

- Python 3.11과 conda 환경 `toneai`를 사용합니다. Windows 개발 PC에서는 CPU로 실행합니다.
- 영상 처리는 MediaPipe, OpenCV, NumPy, scikit-image와 PyTorch·Transformers를 사용합니다.
- 얼굴 검출과 색 추출의 인터페이스, 예시 JSON, HTTP API, 트랙 담당자와 파일 범위는 [개발 명세](spec/README.md)에 있습니다.
- 실제 사진을 이용한 판정 기준 보정은 [보정 가이드](CALIBRATION.md), HF 토큰과 해설 설정은 [해설 가이드](EXPLANATION.md)에 있습니다.
- 모델 캐시, Windows 경로, PowerShell 인코딩 등 환경 문제는 [개발 환경 설정 기록](../trouble/004-environment-setup.md)을 참고합니다.

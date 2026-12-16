# 004. 개발 환경 설정 중 만난 문제들

- 날짜: 2026-12-16
- 작성: Claude Code
- 관련 파일: `requirements.txt`, `toneai/face.py`
- 상태: 해결

## 1) GPU(GeForce GT 620)를 쓸 수 없음

- 증상: 개발 PC의 GPU는 GT 620 (2GB, 2012년)이다.
- 원인: 최신 PyTorch · CUDA가 지원하지 않는 세대.
- 해결: PyTorch CPU 빌드 사용 (`--extra-index-url https://download.pytorch.org/whl/cpu`). 분석은 장당 약 5초 (모델이 올라간 뒤 기준).
- 참고: CPU가 i7-3770이라 AVX2가 없다. AVX2가 필요한 도구(일부 LM Studio 빌드 등)는 실행되지 않을 수 있다.

## 2) MediaPipe 1.4에서 `mp.solutions`가 없음

- 증상: 예전 예제의 `mp.solutions.face_mesh`를 쓸 수 없다. `dir(mediapipe)` 결과는 `Image`, `ImageFormat`, `tasks`뿐.
- 해결: Tasks API(`mediapipe.tasks.python.vision.FaceLandmarker`)를 쓰고, 모델 파일 `models/face_landmarker.task`를 내려받는다 (`face.py`가 없으면 자동 다운로드).
- 이후 주의: 인터넷 예제 대부분이 예전 API다. 함수 시그니처는 `inspect.signature`로 직접 확인한다.

## 3) Python 3.14 대신 3.11 사용

- 시스템 Python은 3.14지만, 일부 라이브러리(MediaPipe 등)의 지원이 늦어 conda 환경 `toneai`(Python 3.11)를 쓴다.

## 4) PowerShell로 파일을 고치면 한글이 깨짐

- 증상: `Get-Content` → `-replace` → `Set-Content`로 `requirements.txt`를 수정했더니 한글 주석이 깨졌다.
- 원인: Windows PowerShell 5.1의 `Get-Content`는 BOM 없는 UTF-8 파일을 시스템 코드페이지(CP949)로 읽는다.
- 해결: 파일 수정은 편집 도구를 쓰거나, PowerShell에서는 `-Encoding utf8`을 읽기와 쓰기 양쪽에 지정한다.

## 5) Hugging Face 캐시 심볼릭 링크 경고

- 증상: 모델을 내려받을 때 "cache-system uses symlinks ... your machine does not support them" 경고.
- 영향: 기능에는 문제가 없고 디스크를 조금 더 쓴다.
- 해결: 경고만 끄려면 `HF_HUB_DISABLE_SYMLINKS_WARNING=1`. 근본적으로는 Windows 개발자 모드를 켠다.

## 6) torchvision 없음 경고

- 증상: `SegformerImageProcessor requires torchvision ... falling back to SegformerImageProcessorPil`
- 영향: PIL 기반 전처리로 동작하며 결과는 정상.
- 필요하면 CPU용 torchvision을 설치한다.

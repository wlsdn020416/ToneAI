# 3. Python 인터페이스

## 3.1 `toneai/face.py` (트랙 A)
```python
class FaceNotFoundError(Exception): ...

def parse_face(image_rgb: np.ndarray) -> dict[str, np.ndarray]:
    """image_rgb: (H, W, 3) uint8 RGB
    반환: {"skin", "hair", "eyes", "lips"} -> (H, W) bool 마스크
    얼굴이 없으면 FaceNotFoundError"""
```

## 3.2 `toneai/color.py` (트랙 A)
```python
def extract_colors(image_rgb: np.ndarray, masks: dict[str, np.ndarray]) -> dict[str, ColorInfo | None]:
    """픽셀이 부족한 부위는 None"""
```
`ColorInfo`
```python
{
  "hex": "#E3B9A0",
  "rgb": [227, 185, 160],
  "lab": [78.4, 10.2, 17.9],
  "lightness": 78.4,   # L*  (0~100)
  "chroma": 20.6,      # C*  (0~)
  "hue": 60.3          # h   (0~360, 도)
}
```

## 3.3 `toneai/classifier.py` (트랙 A)
```python
def classify(colors: dict[str, ColorInfo | None]) -> dict:
    """반환: {"season": SeasonId, "scores": {SeasonId: float}, "features": Features}
    scores 합계 = 1.0"""
```

## 3.4 `toneai/palette.py` (트랙 B)
```python
SEASONS = ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]

def get_palette(season: str) -> Palette:
    """알 수 없는 season이면 ValueError"""
```
`Palette`
```python
{
  "id": "spring_warm",
  "name": "봄 웜",
  "description": "밝고 생기 있는 ...",   # 2~3문장
  "best":  ["#hex", ...],   # 12개
  "worst": ["#hex", ...],   # 6개
  "lip":   ["#hex", ...],   # 4개
  "hair":  ["#hex", ...]    # 4개
}
```

## 3.5 `toneai/pipeline.py` (트랙 A)
```python
def analyze(image_rgb: np.ndarray, white_paper: bool = False) -> AnalysisResult: ...
```

## 3.6 `toneai/whitebalance.py` (트랙 A)
```python
def correct_white_balance(image_rgb, face_mask=None) -> tuple[np.ndarray, dict]:
    """반환: (보정 이미지, {"method", "gain", "applied"}). pipeline이 white_paper 여부에 따라 적용 여부를 정한다."""
```


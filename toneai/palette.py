"""시즌별 퍼스널 컬러 팔레트."""

from __future__ import annotations

from copy import deepcopy

SEASONS = ["spring_warm", "summer_cool", "autumn_warm", "winter_cool"]

_PALETTES = {
    "spring_warm": {
        "id": "spring_warm",
        "name": "봄 웜",
        "description": "따뜻한 언더톤에 밝고 선명한 컬러가 잘 어울립니다. 코랄, 피치, 골든 옐로, 맑은 그린과 아쿠아가 대표적입니다.",
        "best": [
            "#FF7F6E",
            "#FFB5A0",
            "#FFD166",
            "#FFE9A8",
            "#FFF4E0",
            "#B8E986",
            "#7FD8A4",
            "#5FD3C4",
            "#6FC3DF",
            "#FF8FA3",
            "#FF5A5F",
            "#F6C28B",
        ],
        "worst": [
            "#4A4E69",
            "#5C6B73",
            "#8E8E93",
            "#A68A9B",
            "#6D6875",
            "#2F3E46",
        ],
        "lip": [
            "#FF7A6B",
            "#FF9A8A",
            "#E85D5D",
            "#FF8FA3",
        ],
        "hair": [
            "#8B5A3C",
            "#A0522D",
            "#C68642",
            "#B5651D",
        ],
    },
    "summer_cool": {
        "id": "summer_cool",
        "name": "여름 쿨",
        "description": "차가운 언더톤에 부드럽고 명도가 높은 컬러가 잘 어울립니다. 더스티 로즈, 라벤더, 파우더 블루, 민트가 대표적입니다.",
        "best": [
            "#D8A7B1",
            "#E8B4C8",
            "#B784A7",
            "#C3B1E1",
            "#D9C7E8",
            "#A7B4E0",
            "#A9CCE3",
            "#B3D9E8",
            "#7FB7BE",
            "#A8E6CF",
            "#6D8EA0",
            "#C4A7C7",
        ],
        "worst": [
            "#E67E22",
            "#D4A017",
            "#B5651D",
            "#8B5E3C",
            "#D2B48C",
            "#C0392B",
        ],
        "lip": [
            "#D98695",
            "#C96A83",
            "#E8A0B4",
            "#B85C7A",
        ],
        "hair": [
            "#3E3A4A",
            "#5A4F57",
            "#7B6B6B",
            "#8E7C7C",
        ],
    },
    "autumn_warm": {
        "id": "autumn_warm",
        "name": "가을 웜",
        "description": "따뜻한 언더톤에 깊고 차분한 컬러가 잘 어울립니다. 테라코타, 러스트, 머스터드, 올리브, 카멜이 대표적입니다.",
        "best": [
            "#C0654A",
            "#B7410E",
            "#A0522D",
            "#9E3E3E",
            "#D2691E",
            "#D4A017",
            "#C19A6B",
            "#A9744F",
            "#7B4B2A",
            "#6B7043",
            "#7D8C5C",
            "#3F5B3A",
        ],
        "worst": [
            "#FF69B4",
            "#7FE7EC",
            "#E6E6FA",
            "#C0C0C0",
            "#00FF7F",
            "#4169E1",
        ],
        "lip": [
            "#A63A2B",
            "#B4533C",
            "#8C2F39",
            "#C26A4A",
        ],
        "hair": [
            "#3B2A1E",
            "#5C3A21",
            "#7B4B2A",
            "#4A3728",
        ],
    },
    "winter_cool": {
        "id": "winter_cool",
        "name": "겨울 쿨",
        "description": "차가운 언더톤에 선명하고 대비가 강한 컬러가 잘 어울립니다. 트루 레드, 버건디, 로열 블루, 에메랄드가 대표적입니다.",
        "best": [
            "#C8102E",
            "#800020",
            "#1F3A93",
            "#0F4C81",
            "#0047AB",
            "#0B6E4F",
            "#1B4332",
            "#4B2E83",
            "#C2185B",
            "#B3E5FC",
            "#FFFFFF",
            "#000000",
        ],
        "worst": [
            "#D2B48C",
            "#C19A6B",
            "#E6C7A3",
            "#D4A017",
            "#B5651D",
            "#C0654A",
        ],
        "lip": [
            "#B00020",
            "#7B0F2B",
            "#C2185B",
            "#5B1A3A",
        ],
        "hair": [
            "#0F0F14",
            "#1C1C24",
            "#2B2230",
            "#25262B",
        ],
    },
}


def get_palette(season: str) -> dict:
    """시즌 코드에 해당하는 팔레트를 반환한다."""
    if season not in _PALETTES:
        raise ValueError(f"알 수 없는 시즌입니다: {season!r} (가능한 값: {', '.join(SEASONS)})")
    return deepcopy(_PALETTES[season])

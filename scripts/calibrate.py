"""판정 기준값 보정 도구.

사용법:
    python scripts/calibrate.py
    python scripts/calibrate.py --fit
    python scripts/calibrate.py --synthetic
    python scripts/calibrate.py --synthetic --fit

입력 사진 폴더: data/labeled/<id>/<파일>
  id: SeasonId 4개 또는 ToneId 12개
  파일명에 "_paper"가 있으면 white_paper=True로 분석한다.
"""

from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from toneai import classifier  # noqa: E402
from toneai.classifier import FEATURES, SEASONS, TONES, TONE_SEASON  # noqa: E402
from toneai.color import describe_lab  # noqa: E402

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
PARTS = ("skin", "hair", "eyes", "lips")
PROB_COLUMNS = [f"prob_{s}" for s in SEASONS]
TONE_PROB_COLUMNS = [f"prob_{t}" for t in TONES]
MIN_CV_PEOPLE = 2
ORDER_GAP = 0.16

V1_SEASON_PROTOTYPES = {
    "spring_warm": {"undertone": 1.0, "lightness": 0.6, "chroma": 0.6, "contrast": 0.0},
    "summer_cool": {"undertone": -1.0, "lightness": 0.6, "chroma": -0.6, "contrast": -0.6},
    "autumn_warm": {"undertone": 1.0, "lightness": -0.6, "chroma": -0.6, "contrast": 0.0},
    "winter_cool": {"undertone": -1.0, "lightness": -0.2, "chroma": 0.8, "contrast": 0.8},
}

ORDER_RULES = {
    "spring_warm": {
        "lightness": ("chain", ["spring_light", "spring_true", "spring_bright"]),
        "chroma": ("chain", ["spring_bright", "spring_true", "spring_light"]),
        "contrast": ("min", "spring_light", ["spring_true", "spring_bright"]),
    },
    "summer_cool": {
        "lightness": ("chain", ["summer_light", "summer_true", "summer_mute"]),
        "chroma": ("chain", ["summer_true", "summer_light", "summer_mute"]),
        "contrast": ("min", "summer_light", ["summer_true", "summer_mute"]),
    },
    "autumn_warm": {
        "lightness": ("chain", ["autumn_mute", "autumn_true", "autumn_deep"]),
        "chroma": ("chain", ["autumn_true", "autumn_deep", "autumn_mute"]),
        "contrast": ("max", "autumn_deep", ["autumn_true", "autumn_mute"]),
    },
    "winter_cool": {
        "lightness": ("chain", ["winter_bright", "winter_true", "winter_deep"]),
        "chroma": ("chain", ["winter_bright", "winter_true", "winter_deep"]),
        "contrast": ("min", "winter_bright", ["winter_true", "winter_deep"]),
    },
}

CSV_COLUMNS = (
    ["file", "person", "label", "label_type", "season_label", "pred", "tone_pred"]
    + PROB_COLUMNS
    + TONE_PROB_COLUMNS
    + [f"{part}_{ch}" for part in PARTS for ch in ("L", "a", "b")]
    + [f"feat_{f}" for f in FEATURES]
    + [
        "white_paper",
        "wb_method",
        "wb_applied",
        "wb_strength",
        "wb_gain_r",
        "wb_gain_g",
        "wb_gain_b",
        "wb_estimated_r",
        "wb_estimated_g",
        "wb_estimated_b",
        "wb_cast_warning",
        "elapsed_sec",
    ]
)

# 시즌별 전형적인 Lab (L, a, b) 추정값. 합성 데이터 확인용.
TYPICAL_LAB = {
    "spring_warm": {
        "skin": (72.0, 9.0, 24.0),
        "hair": (35.0, 8.0, 24.0),
        "eyes": (28.0, 6.0, 15.0),
        "lips": (58.0, 30.0, 20.0),
    },
    "summer_cool": {
        "skin": (73.0, 12.0, 9.0),
        "hair": (32.0, 3.0, 5.0),
        "eyes": (30.0, 2.0, 4.0),
        "lips": (61.0, 22.0, 3.0),
    },
    "autumn_warm": {
        "skin": (62.0, 9.0, 16.0),
        "hair": (28.0, 6.0, 13.0),
        "eyes": (22.0, 5.0, 10.0),
        "lips": (52.0, 22.0, 14.0),
    },
    "winter_cool": {
        "skin": (66.0, 16.0, 11.0),
        "hair": (16.0, 2.0, 3.0),
        "eyes": (18.0, 1.0, 2.0),
        "lips": (46.0, 30.0, 5.0),
    },
}


def _build_typical_tone_lab() -> dict:
    """시즌 전형 Lab을 기본 톤 기준점의 차이만큼 밝기 · 채도 · 대비로 옮긴다."""
    prototypes = classifier.default_calibration()["PROTOTYPES"]
    result = {}
    for tone in TONES:
        season = TONE_SEASON[tone]
        season_tones = [t for t in TONES if TONE_SEASON[t] == season]
        base_proto = {
            feature: sum(prototypes[t][feature] for t in season_tones) / len(season_tones)
            for feature in FEATURES
        }
        dl = prototypes[tone]["lightness"] - base_proto["lightness"]
        dc = prototypes[tone]["chroma"] - base_proto["chroma"]
        dct = prototypes[tone]["contrast"] - base_proto["contrast"]
        chroma_scale = max(0.35, 1.0 + dc * 1.2)
        base = TYPICAL_LAB[season]
        skin_l, skin_a, skin_b = base["skin"]
        lips_l, lips_a, lips_b = base["lips"]
        hair_l, hair_a, hair_b = base["hair"]
        eyes_l, eyes_a, eyes_b = base["eyes"]
        result[tone] = {
            "skin": (skin_l + dl * 15.0, skin_a * chroma_scale, skin_b * chroma_scale),
            "hair": (hair_l - dct * 25.0, hair_a, hair_b),
            "eyes": (eyes_l - dct * 25.0, eyes_a, eyes_b),
            "lips": (lips_l + dl * 5.0, lips_a * chroma_scale, lips_b * chroma_scale),
        }
    return result


TYPICAL_TONE_LAB = _build_typical_tone_lab()

REF_BOUNDS = {
    "SKIN_HUE": ((-60.0, 120.0), (1.0, 40.0)),
    "SKIN_B": ((-20.0, 50.0), (0.5, 20.0)),
    "LIP_HUE": ((-60.0, 120.0), (1.0, 40.0)),
    "HAIR_HUE": ((-60.0, 150.0), (1.0, 60.0)),
    "SKIN_L": ((20.0, 95.0), (1.0, 30.0)),
    "SKIN_C": ((2.0, 60.0), (0.5, 25.0)),
    "LIP_C": ((5.0, 70.0), (0.5, 25.0)),
    "CONTRAST": ((0.0, 90.0), (1.0, 35.0)),
}


def _fmt(value: float | None, digits: int = 4) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and math.isnan(value):
        return ""
    return f"{value:.{digits}f}" if isinstance(value, float) else str(value)


def _parse_float(value: str | None) -> float | None:
    if value is None:
        return None
    value = str(value).strip()
    if not value:
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return None if math.isnan(number) else number


def person_from_filename(name: str) -> str:
    """파일명의 첫 '_' 앞부분을 사람 ID로 사용한다.

    예: kim_01.jpg, kim_02_paper.png -> kim
    """
    stem = Path(name).stem
    if stem.lower() == "_paper":
        return ""
    if "_" in stem:
        return stem.split("_", 1)[0]
    return stem


def load_image(path: Path) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("이미지를 읽을 수 없습니다.")
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def label_type_of(label: str) -> str:
    return "tone" if label in TONES else "season"


def season_label_of(label: str) -> str:
    return TONE_SEASON.get(label, label)


def discover_images(data_dir: Path) -> list[tuple[Path, str]]:
    images: list[tuple[Path, str]] = []
    for label in SEASONS + TONES:
        label_dir = data_dir / label
        if not label_dir.is_dir():
            continue
        for path in sorted(label_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                images.append((path, label))
    return images


def row_from_analysis(
    name: str,
    person: str,
    label: str,
    result: dict,
    elapsed: float,
    white_paper: bool,
) -> dict:
    colors = result["colors"]
    feats = classifier.compute_features(colors)
    wb = result.get("white_balance") or {}
    gain = wb.get("gain", [1.0, 1.0, 1.0])
    estimated = wb.get("estimated_gain", [1.0, 1.0, 1.0])

    row = {
        "file": name,
        "person": person,
        "label": label,
        "label_type": label_type_of(label),
        "season_label": season_label_of(label),
        "pred": result["season"],
        "tone_pred": result.get("tone", ""),
    }
    for season in SEASONS:
        row[f"prob_{season}"] = _fmt(float(result["scores"].get(season, 0.0)))
    tone_scores = result.get("tone_scores") or {}
    for tone in TONES:
        row[f"prob_{tone}"] = _fmt(float(tone_scores.get(tone, 0.0)))
    for part in PARTS:
        info = colors.get(part)
        lab = info["lab"] if info else [None, None, None]
        row[f"{part}_L"] = _fmt(lab[0], 1)
        row[f"{part}_a"] = _fmt(lab[1], 1)
        row[f"{part}_b"] = _fmt(lab[2], 1)
    for feature in FEATURES:
        row[f"feat_{feature}"] = _fmt(feats.get(feature))

    row.update(
        {
            "white_paper": str(bool(white_paper)),
            "wb_method": wb.get("method", ""),
            "wb_applied": str(bool(wb.get("applied", False))),
            "wb_strength": _fmt(float(wb.get("strength", 0.0)), 2),
            "wb_gain_r": _fmt(float(gain[0]), 3),
            "wb_gain_g": _fmt(float(gain[1]), 3),
            "wb_gain_b": _fmt(float(gain[2]), 3),
            "wb_estimated_r": _fmt(float(estimated[0]), 3),
            "wb_estimated_g": _fmt(float(estimated[1]), 3),
            "wb_estimated_b": _fmt(float(estimated[2]), 3),
            "wb_cast_warning": str(bool(wb.get("cast_warning", False))),
            "elapsed_sec": _fmt(float(elapsed), 3),
        }
    )
    return row


def analyze_images(images: list[tuple[Path, str]], data_dir: Path) -> list[dict]:
    from toneai.face import FaceNotFoundError
    from toneai.pipeline import analyze

    rows: list[dict] = []
    for index, (path, label) in enumerate(images, 1):
        white_paper = "_paper" in path.name.lower()
        try:
            image = load_image(path)
            started = time.perf_counter()
            result = analyze(image, white_paper=white_paper)
            elapsed = time.perf_counter() - started
        except FaceNotFoundError:
            print(f"[{index}/{len(images)}] 건너뜀 (얼굴 없음): {path}")
            continue
        except Exception as exc:  # noqa: BLE001 - 한 장 실패가 전체를 멈추지 않게
            print(f"[{index}/{len(images)}] 건너뜀 (오류: {exc}): {path}")
            continue
        person = person_from_filename(path.name)
        try:
            name = str(path.relative_to(data_dir))
        except ValueError:
            name = str(path)
        rows.append(row_from_analysis(name, person, label, result, elapsed, white_paper))
        print(
            f"[{index}/{len(images)}] {name}  정답={label}"
            f"  예측={result['season']}/{result.get('tone', '')}  ({elapsed:.2f}s)"
        )
    return rows


def make_synthetic_rows(per_season: int, noise: float, seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    per_tone = max(1, (per_season + 2) // 3)
    rows: list[dict] = []
    for tone in TONES:
        base = TYPICAL_TONE_LAB[tone]
        for i in range(per_tone):
            colors = {}
            for part in PARTS:
                L, a, b = base[part]
                lab = np.array(
                    [
                        L + rng.normal(0, noise),
                        a + rng.normal(0, noise),
                        b + rng.normal(0, noise),
                    ]
                )
                colors[part] = describe_lab(lab)
            started = time.perf_counter()
            result = classifier.classify(colors)
            elapsed = time.perf_counter() - started
            result = {
                "season": result["season"],
                "scores": result["scores"],
                "tone": result["tone"],
                "tone_scores": result["tone_scores"],
                "colors": colors,
                "white_balance": {
                    "method": "synthetic",
                    "gain": [1.0, 1.0, 1.0],
                    "applied": False,
                    "strength": 0.0,
                    "estimated_gain": [1.0, 1.0, 1.0],
                    "cast_warning": False,
                },
            }
            person = f"synthetic_{tone}_{i + 1:02d}"
            name = f"{person}.jpg"
            rows.append(row_from_analysis(name, person, tone, result, elapsed, False))
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _row_label_type(row: dict) -> str:
    value = row.get("label_type")
    if value in ("season", "tone"):
        return value
    return label_type_of(str(row.get("label", "")))


def _row_season_label(row: dict) -> str:
    value = row.get("season_label")
    if value in SEASONS:
        return value
    return season_label_of(str(row.get("label", "")))


def print_summary(rows: list[dict], title: str = "") -> None:
    total = len(rows)
    if total == 0:
        print("데이터가 없습니다.")
        return
    season_correct = sum(
        1 for r in rows if r.get("pred") == _row_season_label(r)
    )
    season_counts = {true: {pred: 0 for pred in SEASONS} for true in SEASONS}
    for row in rows:
        true = _row_season_label(row)
        pred = row.get("pred")
        if true in season_counts and pred in season_counts[true]:
            season_counts[true][pred] += 1

    tone_rows = [r for r in rows if _row_label_type(r) == "tone" and r.get("label") in TONES]
    tone_correct = sum(
        1 for r in tone_rows if r.get("tone_pred") == r.get("label")
    )
    tone_counts = {true: {pred: 0 for pred in TONES} for true in TONES}
    for row in tone_rows:
        true = row.get("label")
        pred = row.get("tone_pred")
        if true in tone_counts and pred in tone_counts[true]:
            tone_counts[true][pred] += 1

    print()
    if title:
        print(title)
    print(f"계절 정확도 (전체 {total}장): {season_correct}/{total} = {season_correct / total * 100:.1f}%")
    if tone_rows:
        print(
            f"톤 정확도 (톤 라벨 {len(tone_rows)}장): "
            f"{tone_correct}/{len(tone_rows)} = {tone_correct / len(tone_rows) * 100:.1f}%"
        )
    else:
        print("톤 정확도: 톤 라벨 사진이 없어 산출하지 않습니다.")

    print("\n계절 혼동 행렬 (행=정답, 열=예측)")
    header = " " * 14 + "".join(f"{s:>14}" for s in SEASONS)
    print(header)
    for true in SEASONS:
        line = f"{true:<14}" + "".join(f"{season_counts[true][pred]:>14}" for pred in SEASONS)
        print(line)

    if tone_rows:
        print("\n톤 혼동 행렬 (행=정답, 열=예측)")
        print(" " * 14 + "".join(f"{t:>13}" for t in TONES))
        for true in TONES:
            line = f"{true:<14}" + "".join(f"{tone_counts[true][pred]:>13}" for pred in TONES)
            print(line)

    print("\n시즌별 특징 점수 평균 ± 표준편차")
    print(f"{'season':<14}" + "".join(f"{f:>16}" for f in FEATURES))
    for season in SEASONS:
        season_rows = [r for r in rows if _row_season_label(r) == season]
        cells = []
        for feature in FEATURES:
            values = [
                v
                for v in (_parse_float(r.get(f"feat_{feature}")) for r in season_rows)
                if v is not None
            ]
            if values:
                arr = np.asarray(values, dtype=float)
                cells.append(f"{arr.mean():+.2f} ± {arr.std(ddof=0):.2f}")
            else:
                cells.append("-")
        print(f"{season:<14}" + "".join(f"{cell:>16}" for cell in cells))
    print()


def samples_from_rows(rows: list[dict]) -> list[dict]:
    samples: list[dict] = []
    for row in rows:
        label = str(row.get("label", "") or "").strip()
        if label in TONES:
            ltype = "tone"
        elif label in SEASONS:
            ltype = "season"
        else:
            continue
        person = str(row.get("person", "") or "").strip()
        colors = {}
        for part in PARTS:
            values = [
                _parse_float(row.get(f"{part}_{ch}")) for ch in ("L", "a", "b")
            ]
            if any(v is None for v in values):
                colors[part] = None
            else:
                colors[part] = describe_lab(np.asarray(values, dtype=float))
        samples.append(
            {
                "label": label,
                "label_type": ltype,
                "season_label": season_label_of(label),
                "colors": colors,
                "person": person,
            }
        )
    return samples


def _predict(colors: dict, calibration: dict) -> tuple[str, str, dict, dict]:
    feats = classifier.compute_features(colors, calibration)
    t_scores = classifier.tone_scores(feats, calibration)
    s_scores = classifier.season_scores(feats, calibration)
    season = max(s_scores, key=s_scores.get)
    season_tones = [tone for tone in TONES if TONE_SEASON[tone] == season]
    tone = max(season_tones, key=lambda candidate: t_scores[candidate])
    return season, tone, s_scores, t_scores


def evaluate(calibration: dict, samples: list[dict]) -> dict:
    """계절 정확도(전체), 톤 정확도(톤 라벨만), 평균 로그확률을 계산한다."""
    if not samples:
        return {
            "season_accuracy": 0.0,
            "tone_accuracy": None,
            "mean_log_prob": -math.inf,
            "season_preds": [],
            "tone_preds": [],
        }
    season_correct = 0
    tone_correct = 0
    tone_total = 0
    log_prob = 0.0
    season_preds: list[str] = []
    tone_preds: list[str] = []
    for sample in samples:
        pred_season, pred_tone, s_scores, t_scores = _predict(
            sample["colors"], calibration
        )
        season_preds.append(pred_season)
        tone_preds.append(pred_tone)
        if pred_season == sample["season_label"]:
            season_correct += 1
        if sample["label_type"] == "tone":
            tone_total += 1
            if pred_tone == sample["label"]:
                tone_correct += 1
            log_prob += math.log(max(t_scores.get(sample["label"], 0.0), 1e-12))
        else:
            log_prob += math.log(
                max(s_scores.get(sample["season_label"], 0.0), 1e-12)
            )
    return {
        "season_accuracy": season_correct / len(samples),
        "tone_accuracy": tone_correct / tone_total if tone_total else None,
        "mean_log_prob": log_prob / len(samples),
        "season_preds": season_preds,
        "tone_preds": tone_preds,
    }


def _fmt_accuracy(value: float | None) -> str:
    return "-" if value is None else f"{value * 100:.1f}%"


def _objective(calibration: dict, samples: list[dict]) -> float:
    metrics = evaluate(calibration, samples)
    tone_acc = (
        metrics["tone_accuracy"]
        if metrics["tone_accuracy"] is not None
        else metrics["season_accuracy"]
    )
    return (
        (metrics["season_accuracy"] + tone_acc) / 2
        + 0.02 * metrics["mean_log_prob"]
    )


def _clamp(value: float, bounds: tuple[float, float]) -> float:
    return min(max(value, bounds[0]), bounds[1])


def _repair_prototypes(calibration: dict) -> dict:
    """순서 제약(이웃 0.16 이상)과 계절별 3톤 평균(v1)을 맞추도록 기준점을 보정한다."""
    prototypes = calibration["PROTOTYPES"]
    for season in SEASONS:
        tones = [tone for tone in TONES if TONE_SEASON[tone] == season]
        for feature in FEATURES:
            mean = V1_SEASON_PROTOTYPES[season][feature]
            values = {tone: float(prototypes[tone][feature]) for tone in tones}
            offset = sum(values.values()) / len(tones) - mean
            for tone in tones:
                values[tone] -= offset

            rule = ORDER_RULES.get(season, {}).get(feature)
            if rule is not None:
                kind = rule[0]
                if kind == "chain":
                    high, mid, low = rule[1]
                    gap_high = max(ORDER_GAP, values[high] - values[mid])
                    gap_low = max(ORDER_GAP, values[mid] - values[low])
                    values[high] = mean + (2 * gap_high + gap_low) / 3
                    values[mid] = mean + (-gap_high + gap_low) / 3
                    values[low] = mean + (-gap_high - 2 * gap_low) / 3
                elif kind == "min":
                    low, others = rule[1], rule[2]
                    min_gap = min(values[other] - values[low] for other in others)
                    if min_gap < ORDER_GAP:
                        delta = (ORDER_GAP - min_gap) / 1.5
                        values[low] -= delta
                        for other in others:
                            values[other] += delta / 2
                elif kind == "max":
                    high, others = rule[1], rule[2]
                    min_gap = min(values[high] - values[other] for other in others)
                    if min_gap < ORDER_GAP:
                        delta = (ORDER_GAP - min_gap) / 1.5
                        values[high] += delta
                        for other in others:
                            values[other] -= delta / 2

            for tone in tones:
                prototypes[tone][feature] = values[tone]
    return calibration


def _perturb(calibration: dict, rng: random.Random, scale_factor: float) -> dict:
    candidate = copy.deepcopy(calibration)
    _repair_prototypes(candidate)
    for key in classifier.REF_KEYS:
        center, scale = candidate[key]
        center_bounds, scale_bounds = REF_BOUNDS[key]
        if rng.random() < 0.7:
            center += rng.uniform(-1.0, 1.0) * max(scale, 2.0) * 0.4 * scale_factor
        if rng.random() < 0.7:
            scale *= math.exp(rng.uniform(-0.35, 0.35) * scale_factor)
        candidate[key] = (_clamp(center, center_bounds), _clamp(scale, scale_bounds))

    for tone in TONES:
        for feature in FEATURES:
            if rng.random() < 0.35:
                value = candidate["PROTOTYPES"][tone][feature]
                value += rng.uniform(-0.3, 0.3) * scale_factor
                candidate["PROTOTYPES"][tone][feature] = _clamp(value, (-1.5, 1.5))

    for feature in FEATURES:
        if rng.random() < 0.35:
            weight = candidate["WEIGHTS"][feature]
            weight *= math.exp(rng.uniform(-0.35, 0.35) * scale_factor)
            candidate["WEIGHTS"][feature] = _clamp(weight, (0.05, 10.0))

    if rng.random() < 0.5:
        temp = candidate["TEMPERATURE"] * math.exp(rng.uniform(-0.4, 0.4) * scale_factor)
        candidate["TEMPERATURE"] = _clamp(temp, (0.05, 3.0))

    if rng.random() < 0.5:
        tone_temp = candidate["TONE_TEMPERATURE"] * math.exp(
            rng.uniform(-0.4, 0.4) * scale_factor
        )
        candidate["TONE_TEMPERATURE"] = _clamp(tone_temp, (0.02, 1.0))
    _repair_prototypes(candidate)
    return candidate


def _coordinate_search(calibration: dict, samples: list[dict]) -> dict:
    best = copy.deepcopy(calibration)
    best_score = _objective(best, samples)

    def param_specs(cal: dict):
        specs = []
        for key in classifier.REF_KEYS:
            _, scale = cal[key]
            center_bounds, scale_bounds = REF_BOUNDS[key]
            specs.append(("ref", (key, 0), max(abs(scale), 2.0) * 0.4, center_bounds))
            specs.append(("ref", (key, 1), scale * 0.35, scale_bounds))
        for tone in TONES:
            for feature in FEATURES:
                specs.append(("proto", (tone, feature), 0.25, (-1.5, 1.5)))
        for feature in FEATURES:
            specs.append(
                (
                    "weight",
                    feature,
                    max(cal["WEIGHTS"][feature] * 0.3, 0.05),
                    (0.05, 10.0),
                )
            )
        specs.append(("temp", None, max(cal["TEMPERATURE"] * 0.3, 0.02), (0.05, 3.0)))
        specs.append(
            (
                "tone_temp",
                None,
                max(cal["TONE_TEMPERATURE"] * 0.3, 0.01),
                (0.02, 1.0),
            )
        )
        return specs

    def apply_step(candidate: dict, spec, delta: float) -> None:
        kind, target, _, bounds = spec
        if kind == "ref":
            key, index = target
            center, scale = candidate[key]
            if index == 0:
                candidate[key] = (_clamp(center + delta, bounds), scale)
            else:
                candidate[key] = (center, _clamp(scale + delta, bounds))
        elif kind == "proto":
            tone, feature = target
            value = candidate["PROTOTYPES"][tone][feature] + delta
            candidate["PROTOTYPES"][tone][feature] = _clamp(value, bounds)
        elif kind == "weight":
            value = candidate["WEIGHTS"][target] + delta
            candidate["WEIGHTS"][target] = _clamp(value, bounds)
        elif kind == "temp":
            candidate["TEMPERATURE"] = _clamp(candidate["TEMPERATURE"] + delta, bounds)
        elif kind == "tone_temp":
            candidate["TONE_TEMPERATURE"] = _clamp(
                candidate["TONE_TEMPERATURE"] + delta, bounds
            )
        _repair_prototypes(candidate)

    for _ in range(3):
        improved = False
        for spec in param_specs(best):
            step = spec[2]
            for sign in (1.0, -1.0):
                candidate = copy.deepcopy(best)
                apply_step(candidate, spec, sign * step)
                score = _objective(candidate, samples)
                if score > best_score + 1e-9:
                    best, best_score = candidate, score
                    improved = True
                    break
        if not improved:
            break
    return best


def fit_calibration(
    samples: list[dict],
    seed: int = 0,
    random_candidates: int = 350,
    refine: bool = True,
    base_calibration: dict | None = None,
) -> dict:
    rng = random.Random(seed)
    base = (
        copy.deepcopy(base_calibration)
        if base_calibration is not None
        else classifier.current_calibration()
    )
    _repair_prototypes(base)
    best = copy.deepcopy(base)
    best_score = _objective(best, samples)

    for i in range(random_candidates):
        scale_factor = 1.0 if i % 2 == 0 else 0.5
        candidate = _perturb(base, rng, scale_factor)
        score = _objective(candidate, samples)
        if score > best_score + 1e-9:
            best, best_score = candidate, score

    if refine:
        best = _coordinate_search(best, samples)
    return _repair_prototypes(best)


def _person_folds(persons: list[str], folds: int) -> list[list[str]]:
    counts: dict[str, int] = {}
    for person in persons:
        counts[person] = counts.get(person, 0) + 1
    ordered = sorted(counts, key=lambda p: (-counts[p], p))
    fold_people: list[list[str]] = [[] for _ in range(folds)]
    fold_counts = [0] * folds
    for person in ordered:
        slot = min(range(folds), key=lambda i: (fold_counts[i], len(fold_people[i]), i))
        fold_people[slot].append(person)
        fold_counts[slot] += counts[person]
    return [fold for fold in fold_people if fold]


def cross_validate(
    samples: list[dict],
    folds: int = 5,
    seed: int = 0,
    base_calibration: dict | None = None,
) -> tuple[dict | None, str | None]:
    """사람 단위 교차 검증. 같은 사람의 사진은 학습 · 검증에 동시에 들어가지 않는다."""
    persons = [sample["person"] for sample in samples]
    if any(not person for person in persons):
        return None, (
            "사람 ID가 없는 데이터가 있어 사람 단위 교차 검증 정확도를 산출할 수 없습니다. "
            "파일명을 '<사람ID>_<번호>.jpg' 형식으로 바꾸거나 CSV의 person 열을 채워 주세요."
        )
    unique_people = sorted(set(persons))
    if len(unique_people) < MIN_CV_PEOPLE:
        return None, (
            f"독립적인 사람이 {len(unique_people)}명뿐이라 사람 단위 교차 검증 정확도를 "
            f"산출할 수 없습니다. 최소 {MIN_CV_PEOPLE}명 이상의 서로 다른 사람 사진이 필요합니다."
        )

    folds = max(2, min(folds, len(unique_people)))
    fold_people = _person_folds(persons, folds)
    base = (
        copy.deepcopy(base_calibration)
        if base_calibration is not None
        else classifier.current_calibration()
    )

    season_correct = 0
    season_total = 0
    tone_correct = 0
    tone_total = 0
    details: list[tuple[int, int, int, int]] = []
    for fold_no, test_people in enumerate(fold_people):
        test_people_set = set(test_people)
        train = [sample for sample in samples if sample["person"] not in test_people_set]
        test = [sample for sample in samples if sample["person"] in test_people_set]
        if not train or not test:
            continue
        model = fit_calibration(
            train,
            seed=seed + fold_no + 1,
            random_candidates=120,
            refine=True,
            base_calibration=base,
        )
        fold_season_correct = 0
        fold_season_total = 0
        fold_tone_correct = 0
        fold_tone_total = 0
        for sample in test:
            pred_season, pred_tone, _, _ = _predict(sample["colors"], model)
            fold_season_total += 1
            if pred_season == sample["season_label"]:
                fold_season_correct += 1
            if sample["label_type"] == "tone":
                fold_tone_total += 1
                if pred_tone == sample["label"]:
                    fold_tone_correct += 1
        season_correct += fold_season_correct
        season_total += fold_season_total
        tone_correct += fold_tone_correct
        tone_total += fold_tone_total
        details.append(
            (fold_season_correct, fold_season_total, fold_tone_correct, fold_tone_total)
        )

    if season_total == 0:
        return None, "사람 단위 교차 검증에 사용할 수 있는 폴드가 없습니다."
    kind = (
        "leave-one-person-out"
        if folds == len(unique_people)
        else f"사람 단위 {folds}-fold"
    )
    return {
        "season_accuracy": season_correct / season_total,
        "tone_accuracy": tone_correct / tone_total if tone_total else None,
        "details": details,
        "kind": kind,
        "people": len(unique_people),
        "folds": folds,
    }, None


def _serialize_calibration(calibration: dict) -> dict:
    calibration = _repair_prototypes(copy.deepcopy(calibration))
    output: dict = {}
    for key in classifier.REF_KEYS:
        center, scale = calibration[key]
        output[key] = [round(float(center), 4), round(float(scale), 4)]
    output["PROTOTYPES"] = {
        tone: {
            feature: round(float(calibration["PROTOTYPES"][tone][feature]), 4)
            for feature in FEATURES
        }
        for tone in TONES
    }
    output["WEIGHTS"] = {
        feature: round(float(calibration["WEIGHTS"][feature]), 4) for feature in FEATURES
    }
    output["TEMPERATURE"] = round(float(calibration["TEMPERATURE"]), 4)
    output["TONE_TEMPERATURE"] = round(
        float(calibration["TONE_TEMPERATURE"]), 4
    )
    return output


def run_fit(rows: list[dict], suggested_path: Path, cv_folds: int, seed: int) -> None:
    samples = samples_from_rows(rows)
    if len(samples) < 2:
        print("보정할 데이터가 부족합니다 (최소 2장 필요).")
        return

    base_cal = classifier.current_calibration()
    source = (
        str(classifier.CALIBRATION_PATH)
        if classifier.CALIBRATION_PATH.exists()
        else "코드 기본값 (calibration.json 없음)"
    )
    print(f"[fit] 기준 출발점: {source}")
    base_eval = evaluate(base_cal, samples)
    print(
        f"[fit] 현재 기준값 계절 정확도: {base_eval['season_accuracy'] * 100:.1f}%  "
        f"톤 정확도: {_fmt_accuracy(base_eval['tone_accuracy'])}  "
        f"(평균 로그확률 {base_eval['mean_log_prob']:.3f})"
    )

    fitted = fit_calibration(samples, seed=seed, base_calibration=base_cal)
    fit_eval = evaluate(fitted, samples)
    print(
        f"[fit] 탐색한 기준값 계절 정확도: {fit_eval['season_accuracy'] * 100:.1f}%  "
        f"톤 정확도: {_fmt_accuracy(fit_eval['tone_accuracy'])}  "
        f"(평균 로그확률 {fit_eval['mean_log_prob']:.3f})"
    )

    cv, cv_message = cross_validate(
        samples, folds=cv_folds, seed=seed, base_calibration=base_cal
    )
    if cv is not None:
        fold_text = ", ".join(
            f"{sc}/{st}" if tt == 0 else f"{sc}/{st}(톤 {tc}/{tt})"
            for sc, st, tc, tt in cv["details"]
        )
        print(
            f"[fit] 교차 검증({cv['kind']}, 사람 {cv['people']}명) "
            f"계절 정확도: {cv['season_accuracy'] * 100:.1f}%  "
            f"톤 정확도: {_fmt_accuracy(cv['tone_accuracy'])}  [{fold_text}]"
        )
        print("[fit] 같은 사람의 사진은 학습과 검증에 동시에 들어가지 않습니다.")
    else:
        print(f"[fit] {cv_message}")
    print("[fit] 학습 데이터 정확도는 과적합으로 높게 보일 수 있으니 교차 검증 값을 함께 보세요.")

    suggested = _serialize_calibration(fitted)
    suggested_path.parent.mkdir(parents=True, exist_ok=True)
    with suggested_path.open("w", encoding="utf-8") as f:
        json.dump(suggested, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"[fit] 제안 저장: {suggested_path}")
    print("[fit] toneai/calibration.json은 자동으로 덮어쓰지 않았습니다. 검토 후 직접 복사하세요.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ToneAI 판정 기준값 보정 도구")
    parser.add_argument(
        "--data-dir",
        default=str(ROOT / "data" / "labeled"),
        help="입력 사진 폴더 (기본: data/labeled, 하위 폴더는 SeasonId 또는 ToneId)",
    )
    parser.add_argument(
        "--csv",
        default=None,
        help="분석 결과 CSV 경로 (기본: outputs/calibration.csv, --synthetic은 outputs/calibration.synthetic.csv)",
    )
    parser.add_argument(
        "--suggested",
        default=None,
        help=(
            "제안 기준값 JSON 경로 (기본: outputs/calibration.suggested.json, "
            "--synthetic은 outputs/calibration.synthetic.suggested.json)"
        ),
    )
    parser.add_argument(
        "--fit",
        action="store_true",
        help="저장된 색 데이터로 12톤 기준점을 탐색한다 (calibration.json은 덮어쓰지 않음)",
    )
    parser.add_argument(
        "--reanalyze",
        action="store_true",
        help="--fit과 함께 써서 저장된 CSV 대신 사진을 다시 분석한다",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="사진 대신 12톤 합성 Lab 데이터로 도구 동작을 확인한다",
    )
    parser.add_argument(
        "--synthetic-per-season",
        type=int,
        default=12,
        help="합성 데이터의 시즌별 샘플 수 (기본: 12, 톤당 ceil(값/3)장)",
    )
    parser.add_argument(
        "--noise",
        type=float,
        default=2.5,
        help="합성 Lab 데이터의 잡음 표준편차 (기본: 2.5)",
    )
    parser.add_argument("--seed", type=int, default=42, help="난수 시드")
    parser.add_argument(
        "--cv-folds",
        type=int,
        default=5,
        help="사람 단위 교차 검증 폴드 수 (사람 수 이상이면 leave-one-person-out, 기본: 5)",
    )
    args = parser.parse_args(argv)

    data_dir = Path(args.data_dir)
    default_csv = (
        ROOT / "outputs" / "calibration.synthetic.csv"
        if args.synthetic
        else ROOT / "outputs" / "calibration.csv"
    )
    default_suggested = (
        ROOT / "outputs" / "calibration.synthetic.suggested.json"
        if args.synthetic
        else ROOT / "outputs" / "calibration.suggested.json"
    )
    csv_path = Path(args.csv) if args.csv else default_csv
    suggested_path = Path(args.suggested) if args.suggested else default_suggested
    rows: list[dict] = []

    if args.synthetic:
        per_tone = max(1, (args.synthetic_per_season + 2) // 3)
        print(
            f"합성 데이터 생성: 12톤, 시즌당 {args.synthetic_per_season}장 기준"
            f"(톤당 {per_tone}장, 총 {per_tone * len(TONES)}장), "
            f"잡음 {args.noise}, 시드 {args.seed}"
        )
        rows = make_synthetic_rows(args.synthetic_per_season, args.noise, args.seed)
        write_csv(csv_path, rows)
        print(f"저장: {csv_path}")
        print_summary(rows, "합성 데이터 결과")
    elif args.fit and csv_path.exists() and not args.reanalyze:
        print(f"저장된 CSV 사용 (모델 재실행 없음): {csv_path}")
        rows = read_csv(csv_path)
        print_summary(rows, "저장된 데이터 결과")
    else:
        images = discover_images(data_dir)
        if not images:
            if args.fit:
                print(f"일반 --fit은 실제 보정 CSV만 읽습니다: {csv_path}")
                print("합성 데이터로 탐색하려면 --synthetic --fit을 사용하세요.")
            print(
                f"사진이 없습니다: {data_dir}/<season 또는 tone>/ 에 jpg 또는 png를 넣어 주세요."
            )
            print("사진 없이 도구를 확인하려면 --synthetic을 사용하세요.")
            print("자세한 준비 방법은 docs/CALIBRATION.md를 참고하세요.")
            return 1
        print(f"사진 {len(images)}장 분석 시작")
        rows = analyze_images(images, data_dir)
        if not rows:
            print("분석에 성공한 사진이 없습니다.")
            return 1
        write_csv(csv_path, rows)
        print(f"저장: {csv_path}")
        print_summary(rows, "분석 결과")

    if args.fit:
        run_fit(rows, suggested_path, args.cv_folds, args.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

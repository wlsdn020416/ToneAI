"""판정 기준값 보정 도구.

사용법:
    python scripts/calibrate.py
    python scripts/calibrate.py --fit
    python scripts/calibrate.py --synthetic
    python scripts/calibrate.py --synthetic --fit

입력 사진 폴더: data/labeled/<season>/<파일>
  season: spring_warm, summer_cool, autumn_warm, winter_cool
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
from toneai.classifier import FEATURES, SEASONS  # noqa: E402
from toneai.color import describe_lab  # noqa: E402

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}
PARTS = ("skin", "hair", "eyes", "lips")
PROB_COLUMNS = [f"prob_{s}" for s in SEASONS]
MIN_CV_PEOPLE = 2

CSV_COLUMNS = (
    ["file", "person", "label", "pred"]
    + PROB_COLUMNS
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


def discover_images(data_dir: Path) -> list[tuple[Path, str]]:
    images: list[tuple[Path, str]] = []
    for season in SEASONS:
        season_dir = data_dir / season
        if not season_dir.is_dir():
            continue
        for path in sorted(season_dir.iterdir()):
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES:
                images.append((path, season))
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
        "pred": result["season"],
    }
    for season in SEASONS:
        row[f"prob_{season}"] = _fmt(float(result["scores"].get(season, 0.0)))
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
            f"[{index}/{len(images)}] {name}  정답={label}  예측={result['season']}"
            f"  ({elapsed:.2f}s)"
        )
    return rows


def make_synthetic_rows(per_season: int, noise: float, seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    rows: list[dict] = []
    for season in SEASONS:
        base = TYPICAL_LAB[season]
        for i in range(per_season):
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
            person = f"synthetic_{season}_{i + 1:02d}"
            name = f"{person}.jpg"
            rows.append(row_from_analysis(name, person, season, result, elapsed, False))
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


def print_summary(rows: list[dict], title: str = "") -> None:
    total = len(rows)
    if total == 0:
        print("데이터가 없습니다.")
        return
    correct = sum(1 for r in rows if r["pred"] == r["label"])
    print()
    if title:
        print(title)
    print(f"정확도: {correct}/{total} = {correct / total * 100:.1f}%")

    counts = {true: {pred: 0 for pred in SEASONS} for true in SEASONS}
    for row in rows:
        if row["label"] in counts and row["pred"] in counts[row["label"]]:
            counts[row["label"]][row["pred"]] += 1
    print("\n혼동 행렬 (행=정답, 열=예측)")
    header = " " * 14 + "".join(f"{s:>14}" for s in SEASONS)
    print(header)
    for true in SEASONS:
        line = f"{true:<14}" + "".join(f"{counts[true][pred]:>14}" for pred in SEASONS)
        print(line)

    print("\n시즌별 특징 점수 평균 ± 표준편차")
    print(f"{'season':<14}" + "".join(f"{f:>16}" for f in FEATURES))
    for season in SEASONS:
        season_rows = [r for r in rows if r["label"] == season]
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


def samples_from_rows(rows: list[dict]) -> list[tuple[str, dict, str]]:
    samples: list[tuple[str, dict, str]] = []
    for row in rows:
        label = row.get("label", "")
        if label not in SEASONS:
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
        samples.append((label, colors, person))
    return samples


def evaluate(
    calibration: dict, samples: list[tuple[str, dict, str]]
) -> tuple[float, float, list[str]]:
    """(정확도, 평균 로그확률, 예측 목록)"""
    if not samples:
        return 0.0, -math.inf, []
    correct = 0
    log_prob = 0.0
    preds: list[str] = []
    for label, colors, *_ in samples:
        scores = classifier.season_scores(
            classifier.compute_features(colors, calibration), calibration
        )
        pred = max(scores, key=scores.get)
        preds.append(pred)
        if pred == label:
            correct += 1
        log_prob += math.log(max(scores.get(label, 0.0), 1e-12))
    return correct / len(samples), log_prob / len(samples), preds


def _objective(calibration: dict, samples: list[tuple[str, dict, str]]) -> float:
    accuracy, mean_log_prob, _ = evaluate(calibration, samples)
    return accuracy + 0.02 * mean_log_prob


def _clamp(value: float, bounds: tuple[float, float]) -> float:
    return min(max(value, bounds[0]), bounds[1])


def _perturb(calibration: dict, rng: random.Random, scale_factor: float) -> dict:
    candidate = copy.deepcopy(calibration)
    for key in classifier.REF_KEYS:
        center, scale = candidate[key]
        center_bounds, scale_bounds = REF_BOUNDS[key]
        if rng.random() < 0.7:
            center += rng.uniform(-1.0, 1.0) * max(scale, 2.0) * 0.4 * scale_factor
        if rng.random() < 0.7:
            scale *= math.exp(rng.uniform(-0.35, 0.35) * scale_factor)
        candidate[key] = (_clamp(center, center_bounds), _clamp(scale, scale_bounds))

    for season in SEASONS:
        for feature in FEATURES:
            if rng.random() < 0.35:
                value = candidate["PROTOTYPES"][season][feature]
                value += rng.uniform(-0.3, 0.3) * scale_factor
                candidate["PROTOTYPES"][season][feature] = _clamp(value, (-1.5, 1.5))

    for feature in FEATURES:
        if rng.random() < 0.35:
            weight = candidate["WEIGHTS"][feature]
            weight *= math.exp(rng.uniform(-0.35, 0.35) * scale_factor)
            candidate["WEIGHTS"][feature] = _clamp(weight, (0.05, 10.0))

    if rng.random() < 0.5:
        temp = candidate["TEMPERATURE"] * math.exp(rng.uniform(-0.4, 0.4) * scale_factor)
        candidate["TEMPERATURE"] = _clamp(temp, (0.05, 3.0))
    return candidate


def _coordinate_search(
    calibration: dict, samples: list[tuple[str, dict, str]]
) -> dict:
    best = copy.deepcopy(calibration)
    best_score = _objective(best, samples)

    def param_specs(cal: dict):
        specs = []
        for key in classifier.REF_KEYS:
            _, scale = cal[key]
            center_bounds, scale_bounds = REF_BOUNDS[key]
            specs.append(("ref", (key, 0), max(abs(scale), 2.0) * 0.4, center_bounds))
            specs.append(("ref", (key, 1), scale * 0.35, scale_bounds))
        for season in SEASONS:
            for feature in FEATURES:
                specs.append(("proto", (season, feature), 0.25, (-1.5, 1.5)))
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
            season, feature = target
            value = candidate["PROTOTYPES"][season][feature] + delta
            candidate["PROTOTYPES"][season][feature] = _clamp(value, bounds)
        elif kind == "weight":
            value = candidate["WEIGHTS"][target] + delta
            candidate["WEIGHTS"][target] = _clamp(value, bounds)
        elif kind == "temp":
            candidate["TEMPERATURE"] = _clamp(candidate["TEMPERATURE"] + delta, bounds)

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
    samples: list[tuple[str, dict, str]],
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
    return best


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
    samples: list[tuple[str, dict, str]],
    folds: int = 5,
    seed: int = 0,
    base_calibration: dict | None = None,
) -> tuple[dict | None, str | None]:
    """사람 단위 교차 검증. 같은 사람의 사진은 학습 · 검증에 동시에 들어가지 않는다."""
    persons = [person for _, _, person in samples]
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

    correct = 0
    total = 0
    details: list[tuple[int, int]] = []
    for fold_no, test_people in enumerate(fold_people):
        test_people_set = set(test_people)
        train = [sample for sample in samples if sample[2] not in test_people_set]
        test = [sample for sample in samples if sample[2] in test_people_set]
        if not train or not test:
            continue
        model = fit_calibration(
            train,
            seed=seed + fold_no + 1,
            random_candidates=120,
            refine=True,
            base_calibration=base,
        )
        fold_correct = 0
        for label, colors, _ in test:
            scores = classifier.season_scores(
                classifier.compute_features(colors, model), model
            )
            pred = max(scores, key=scores.get)
            if pred == label:
                fold_correct += 1
        correct += fold_correct
        total += len(test)
        details.append((fold_correct, len(test)))

    if total == 0:
        return None, "사람 단위 교차 검증에 사용할 수 있는 폴드가 없습니다."
    kind = (
        "leave-one-person-out"
        if folds == len(unique_people)
        else f"사람 단위 {folds}-fold"
    )
    return {
        "accuracy": correct / total,
        "details": details,
        "kind": kind,
        "people": len(unique_people),
        "folds": folds,
    }, None


def _serialize_calibration(calibration: dict) -> dict:
    output: dict = {}
    for key in classifier.REF_KEYS:
        center, scale = calibration[key]
        output[key] = [round(float(center), 4), round(float(scale), 4)]
    output["PROTOTYPES"] = {
        season: {
            feature: round(float(calibration["PROTOTYPES"][season][feature]), 4)
            for feature in FEATURES
        }
        for season in SEASONS
    }
    output["WEIGHTS"] = {
        feature: round(float(calibration["WEIGHTS"][feature]), 4) for feature in FEATURES
    }
    output["TEMPERATURE"] = round(float(calibration["TEMPERATURE"]), 4)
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
    base_acc, base_ll, _ = evaluate(base_cal, samples)
    print(f"[fit] 현재 기준값 정확도: {base_acc * 100:.1f}%  (평균 로그확률 {base_ll:.3f})")

    fitted = fit_calibration(samples, seed=seed, base_calibration=base_cal)
    fit_acc, fit_ll, _ = evaluate(fitted, samples)
    print(f"[fit] 탐색한 기준값 정확도: {fit_acc * 100:.1f}%  (평균 로그확률 {fit_ll:.3f})")

    cv, cv_message = cross_validate(
        samples, folds=cv_folds, seed=seed, base_calibration=base_cal
    )
    if cv is not None:
        fold_text = ", ".join(f"{c}/{t}" for c, t in cv["details"])
        print(
            f"[fit] 교차 검증({cv['kind']}, 사람 {cv['people']}명) 정확도: "
            f"{cv['accuracy'] * 100:.1f}%  [{fold_text}]"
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
        help="입력 사진 폴더 (기본: data/labeled)",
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
        help="저장된 색 데이터로 기준값을 탐색한다 (calibration.json은 덮어쓰지 않음)",
    )
    parser.add_argument(
        "--reanalyze",
        action="store_true",
        help="--fit과 함께 써서 저장된 CSV 대신 사진을 다시 분석한다",
    )
    parser.add_argument(
        "--synthetic",
        action="store_true",
        help="사진 대신 시즌별 합성 Lab 데이터로 도구 동작을 확인한다",
    )
    parser.add_argument(
        "--synthetic-per-season",
        type=int,
        default=12,
        help="합성 데이터의 시즌별 샘플 수 (기본: 12)",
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
        print(f"합성 데이터 생성: 시즌당 {args.synthetic_per_season}장, 잡음 {args.noise}, 시드 {args.seed}")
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
            print(f"사진이 없습니다: {data_dir}/<season>/ 에 jpg 또는 png를 넣어 주세요.")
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

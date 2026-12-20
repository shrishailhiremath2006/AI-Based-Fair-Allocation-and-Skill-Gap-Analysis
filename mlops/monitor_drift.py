"""Population Stability Index (PSI) drift monitor for incoming job descriptions."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from lib.engine import extract_skills  # noqa: E402
from lib.skills import CATEGORY_WEIGHTS, SKILLS  # noqa: E402


def category_distribution(jds: list[str]) -> dict[str, float]:
    counts: Counter[str] = Counter()
    for text in jds:
        for key in extract_skills(text):
            counts[SKILLS[key]["category"]] += 1
    total = sum(counts.values()) or 1
    eps = 1e-4  # avoid log(0) for empty categories
    return {c: max(counts.get(c, 0) / total, eps) for c in CATEGORY_WEIGHTS}


def psi(reference: dict[str, float], current: dict[str, float]) -> float:
    return sum(
        (current[c] - reference[c]) * math.log(current[c] / reference[c])
        for c in reference
    )


def _load_jd_texts(path: Path) -> list[str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [item["jd_text"] if isinstance(item, dict) else str(item) for item in raw]


def main() -> None:
    parser = argparse.ArgumentParser(description="Check JD skill-category drift via PSI.")
    parser.add_argument(
        "--reference",
        type=Path,
        default=DATA_DIR / "job_descriptions.json",
        help="Path to reference job descriptions JSON.",
    )
    parser.add_argument(
        "--current",
        type=Path,
        default=DATA_DIR / "job_descriptions.json",
        help="Path to current batch of job descriptions JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPORTS_DIR / "drift_report.json",
        help="Path to write JSON drift report.",
    )
    args = parser.parse_args()

    params = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))
    threshold = float(params["drift"]["psi_threshold"])

    ref_texts = _load_jd_texts(args.reference)
    cur_texts = _load_jd_texts(args.current)

    ref_dist = category_distribution(ref_texts)
    cur_dist = category_distribution(cur_texts)
    score = round(psi(ref_dist, cur_dist), 4)
    drift_detected = score > threshold

    report = {
        "reference_file": str(args.reference),
        "current_file": str(args.current),
        "reference_count": len(ref_texts),
        "current_count": len(cur_texts),
        "psi": score,
        "psi_threshold": threshold,
        "drift_detected": drift_detected,
        "reference_distribution": {k: round(v, 4) for k, v in ref_dist.items()},
        "current_distribution": {k: round(v, 4) for k, v in cur_dist.items()},
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    status = "DRIFT DETECTED" if drift_detected else "OK (no drift)"
    print(f"PSI={score} (threshold={threshold}) -> {status}")


if __name__ == "__main__":
    main()

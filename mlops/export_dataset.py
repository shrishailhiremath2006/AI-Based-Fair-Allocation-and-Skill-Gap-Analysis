"""Export demonstration dataset from backend/seed.py and backend/lib/allocation.py to data/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
DATA_DIR = ROOT / "data"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from lib.allocation import SAMPLE_ALLOCATION_INPUT  # noqa: E402
from seed import JOBS, RESUME  # noqa: E402


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    (DATA_DIR / "resume.txt").write_text(RESUME, encoding="utf-8")

    jds = [
        {"title": title, "company": company, "jd_text": jd_text}
        for title, company, jd_text in JOBS
    ]
    (DATA_DIR / "job_descriptions.json").write_text(
        json.dumps(jds, indent=2), encoding="utf-8"
    )

    (DATA_DIR / "allocation_sample.json").write_text(
        json.dumps(SAMPLE_ALLOCATION_INPUT, indent=2), encoding="utf-8"
    )
    print(f"Exported dataset to {DATA_DIR}")


if __name__ == "__main__":
    main()

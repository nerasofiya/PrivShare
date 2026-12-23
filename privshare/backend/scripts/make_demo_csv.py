from __future__ import annotations

import csv
import random
from pathlib import Path

OUT_PATH = Path(__file__).resolve().parent / "demo_psych_200.csv"

POSTCODES = ["40000", "40100", "40200", "40300", "50000", "50450", "53100"]
DIAGNOSES = ["F32", "F33", "F41", "OTHER"]


def main(rows: int = 200, seed: int = 42) -> None:
    rng = random.Random(seed)
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["patient_id", "nric", "age", "postcode", "diagnosis_code"])
        for i in range(1, rows + 1):
            age = rng.randint(20, 49)
            year = (2026 - age) % 100
            month = rng.randint(1, 12)
            day = rng.randint(1, 28)
            pb = rng.choice(["10", "14", "01", "05"])
            seq = rng.randint(1000, 9999)
            nric = f"{year:02d}{month:02d}{day:02d}-{pb}-{seq}"
            postcode = rng.choice(POSTCODES)
            diag = rng.choices(DIAGNOSES, weights=[0.35, 0.25, 0.25, 0.15], k=1)[0]
            writer.writerow([f"PT{i:04d}", nric, age, postcode, diag])
    print(f"Wrote {rows} rows to {OUT_PATH}")


if __name__ == "__main__":
    main()

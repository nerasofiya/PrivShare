from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python verify_zip_receipt.py <path-to-package.zip>")
        return 2

    zip_path = Path(sys.argv[1])
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        csv_names = [n for n in names if n.endswith(".csv")]
        if not csv_names or "receipt.json" not in names:
            print("FAIL: Missing CSV or receipt.json in ZIP:", names)
            return 1

        csv_bytes = zf.read(csv_names[0])
        actual_sha = hashlib.sha256(csv_bytes).hexdigest()
        receipt = json.loads(zf.read("receipt.json").decode("utf-8"))

    expected_sha = receipt.get("sha256_csv", "")
    dp = receipt.get("dp_summary") or {}
    print("Receipt ID:", receipt.get("receipt_id"))
    print("SHA-256 match:", actual_sha == expected_sha)
    print("Traffic light:", receipt.get("traffic_light"))
    print("DP engine:", dp.get("engine"), "| fallback_reason:", dp.get("fallback_reason"))
    return 0 if actual_sha == expected_sha else 1


if __name__ == "__main__":
    raise SystemExit(main())

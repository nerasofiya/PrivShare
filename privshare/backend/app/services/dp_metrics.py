from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, request

import numpy as np
import pandas as pd


def _call_ibm_diffprivlib_service(
    payload: dict[str, Any],
    service_url: str,
    timeout_sec: float = 5.0,
) -> dict[str, Any] | None:
    """Call an external Python 3.12 / Docker IBM diffprivlib DP service if configured."""
    endpoint = service_url.rstrip("/") + "/dp/histogram"
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout_sec) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8"))
            if (
                isinstance(data, dict)
                and data.get("engine") == "ibm_diffprivlib"
                and isinstance(data.get("counts"), dict)
            ):
                return data
    except (error.URLError, TimeoutError, ValueError, json.JSONDecodeError):
        return None
    return None


def dp_diagnosis_counts_laplace(
    records: list[dict[str, Any]],
    sensitive_column: str,
    allowed_categories: list[str],
    epsilon: float = 1.0,
    sensitivity: float = 1.0,
    seed: int | None = None,
) -> dict[str, Any]:
    """Compute bounded-sensitivity Laplace DP histogram counts for aggregate reporting."""
    if not records:
        raise ValueError("Dataset is empty.")
    if not allowed_categories:
        raise ValueError("allowed_categories must be non-empty.")
    if epsilon <= 0:
        raise ValueError("epsilon must be > 0.")
    if sensitivity <= 0:
        raise ValueError("sensitivity must be > 0.")

    df = pd.DataFrame(records)
    if sensitive_column not in df.columns:
        raise ValueError(f"Missing sensitive column: {sensitive_column}")

    series = df[sensitive_column].dropna().astype(str)
    allowed_set = set(allowed_categories)
    has_other_bucket = "OTHER" in allowed_set

    exact_counts: dict[str, int] = {cat: 0 for cat in allowed_categories}
    for value in series:
        if value in allowed_set:
            exact_counts[value] += 1
        elif has_other_bucket:
            exact_counts["OTHER"] += 1

    service_url = os.getenv("IBM_DP_SERVICE_URL", "").strip()
    if service_url:
        remote = _call_ibm_diffprivlib_service(
            payload={
                "exact_counts": exact_counts,
                "allowed_categories": list(allowed_categories),
                "epsilon": float(epsilon),
                "sensitivity": float(sensitivity),
                "seed": seed,
            },
            service_url=service_url,
        )
        if remote is not None:
            sanitized_counts = {
                cat: max(0, int(round(float(remote["counts"].get(cat, 0)))))
                for cat in allowed_categories
            }
            return {
                "engine": "ibm_diffprivlib",
                "mechanism": "laplace_histogram",
                "epsilon": float(epsilon),
                "sensitivity": float(sensitivity),
                "scope": "aggregate_summary_only",
                "records_evaluated": int(len(series)),
                "fallback_reason": None,
                "counts": sanitized_counts,
            }

    rng = np.random.default_rng(seed)
    scale = float(sensitivity) / float(epsilon)

    noisy_counts: dict[str, int] = {}
    for cat in allowed_categories:
        noise = float(rng.laplace(loc=0.0, scale=scale))
        noisy_counts[cat] = max(0, int(round(exact_counts[cat] + noise)))

    return {
        "engine": "custom_laplace_dp",
        "mechanism": "laplace_histogram",
        "epsilon": float(epsilon),
        "sensitivity": float(sensitivity),
        "scope": "aggregate_summary_only",
        "records_evaluated": int(len(series)),
        "fallback_reason": (
            "ibm_dp_service_unreachable_or_unavailable"
            if service_url
            else "sklearn_incompatible_with_diffprivlib"
        ),
        "counts": noisy_counts,
    }

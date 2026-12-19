import json
import os
from typing import Any
import urllib.error
import urllib.request
import numpy as np
import pandas as pd


def _call_diffprivlib_sidecar(
    service_url: str,
    values: np.ndarray,
    low: float,
    high: float,
    eps_mean: float,
    eps_hist: float,
    bins: int,
    timeout_sec: float = 1.5,
) -> tuple[float, np.ndarray, np.ndarray, str] | None:
    payload = json.dumps(
        {
            "values": values.tolist(),
            "lower_bound": low,
            "upper_bound": high,
            "epsilon_mean": eps_mean,
            "epsilon_hist": eps_hist,
            "bins": bins,
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        f"{service_url.rstrip('/')}/dp-summary",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout_sec) as response:
            data = json.loads(response.read().decode("utf-8"))

        return (
            float(data["dp_mean"]),
            np.asarray(data["counts"], dtype=float),
            np.asarray(data["bin_edges"], dtype=float),
            str(data.get("dp_engine", "diffprivlib_sidecar")),
        )
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
        return None


def _dp_mean_and_hist(
    values: np.ndarray,
    low: float,
    high: float,
    eps_mean: float,
    eps_hist: float,
    bins: int,
) -> tuple[float, np.ndarray, np.ndarray, str]:
    sidecar_url = os.getenv("IBM_DP_SERVICE_URL", "").strip()
    if sidecar_url:
        sidecar_result = _call_diffprivlib_sidecar(
            service_url=sidecar_url,
            values=values,
            low=low,
            high=high,
            eps_mean=eps_mean,
            eps_hist=eps_hist,
            bins=bins,
        )
        if sidecar_result is not None:
            return sidecar_result

    try:
        from diffprivlib import tools as dp_tools  # type: ignore

        dp_mean_val = float(dp_tools.mean(values, epsilon=eps_mean, bounds=(low, high)))
        counts, bin_edges = dp_tools.histogram(
            values,
            epsilon=eps_hist,
            bins=bins,
            range=(low, high),
        )
        return (
            dp_mean_val,
            np.asarray(counts, dtype=float),
            np.asarray(bin_edges, dtype=float),
            "diffprivlib",
        )
    except ImportError:
        rng = np.random.default_rng()
        clipped = np.clip(values, low, high)
        n = max(len(clipped), 1)

        # Bounded sensitivity for mean over [low, high] is (high - low) / n
        mean_sensitivity = (high - low) / n
        noisy_mean = float(np.mean(clipped) + rng.laplace(0.0, mean_sensitivity / eps_mean))
        dp_mean_val = float(np.clip(noisy_mean, low, high))

        raw_counts, bin_edges = np.histogram(clipped, bins=bins, range=(low, high))
        # Histogram query sensitivity is 1 per bin (or 2 with parallel composition; use 1/eps_hist for demo)
        noisy_counts = raw_counts.astype(float) + rng.laplace(
            0.0, 1.0 / eps_hist, size=len(raw_counts)
        )
        return (
            dp_mean_val,
            noisy_counts,
            np.asarray(bin_edges, dtype=float),
            "laplace_fallback_sklearn_compat",
        )


def compute_dp_summary(
    records: list[dict[str, Any]],
    numeric_column: str,
    epsilon: float = 1.0,
    lower_bound: float | None = None,
    upper_bound: float | None = None,
    bins: int = 5,
) -> dict[str, Any]:
    if not records:
        raise ValueError("Dataset is empty.")

    df = pd.DataFrame(records)
    if numeric_column not in df.columns:
        raise ValueError(f"Column '{numeric_column}' not found in dataset.")

    series = pd.to_numeric(df[numeric_column], errors="coerce").dropna()
    if series.empty:
        raise ValueError(f"Column '{numeric_column}' has no valid numeric values.")

    values = series.to_numpy(dtype=float)

    low = float(lower_bound) if lower_bound is not None else float(np.min(values))
    high = float(upper_bound) if upper_bound is not None else float(np.max(values))
    if low >= high:
        raise ValueError("lower_bound must be strictly less than upper_bound.")

    eps_mean = epsilon * 0.5
    eps_hist = epsilon * 0.5

    dp_mean_val, counts, bin_edges, engine = _dp_mean_and_hist(
        values=values,
        low=low,
        high=high,
        eps_mean=eps_mean,
        eps_hist=eps_hist,
        bins=bins,
    )

    histogram_output = [
        {
            "range": f"{round(float(bin_edges[i]), 2)} - {round(float(bin_edges[i + 1]), 2)}",
            "dp_count": max(0, int(round(float(counts[i])))),
        }
        for i in range(len(counts))
    ]

    return {
        "column": numeric_column,
        "dp_engine": engine,
        "epsilon_spent": epsilon,
        "epsilon_split": {"mean": eps_mean, "histogram": eps_hist},
        "bounds_used": {"lower": low, "upper": high},
        "record_count": int(len(values)),
        "dp_mean": round(dp_mean_val, 2),
        "dp_histogram": histogram_output,
    }

from __future__ import annotations

import json
import os
from typing import Any
from urllib import error, request

DEFAULT_SIDECAR_URL = "http://127.0.0.1:8001"


def fetch_dp_summary(
    values: list[float],
    *,
    lower_bound: float,
    upper_bound: float,
    epsilon_mean: float = 0.5,
    epsilon_hist: float = 0.5,
    bins: int = 5,
    service_url: str | None = None,
    timeout_sec: float = 5.0,
) -> dict[str, Any]:
    base_url = (
        service_url if service_url is not None else os.getenv("IBM_DP_SERVICE_URL", DEFAULT_SIDECAR_URL)
    ).strip().rstrip("/")

    if not values:
        raise ValueError("values must be non-empty")

    payload = {
        "values": [float(v) for v in values],
        "lower_bound": float(lower_bound),
        "upper_bound": float(upper_bound),
        "epsilon_mean": float(epsilon_mean),
        "epsilon_hist": float(epsilon_hist),
        "bins": max(1, min(100, int(bins))),
    }
    req = request.Request(
        f"{base_url}/dp-summary",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "reachable": True,
                "endpoint": f"{base_url}/dp-summary",
                "response": data,
                "error": None,
            }
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        return {"reachable": False, "endpoint": f"{base_url}/dp-summary

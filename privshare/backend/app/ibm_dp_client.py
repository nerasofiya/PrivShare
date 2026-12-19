from __future__ import annotations

import json
import math
import os
import secrets
from typing import Any
from urllib import error, request

DEFAULT_SIDECAR_URL = "http://127.0.0.1:8001"


def _laplace_noise(scale: float) -> float:
    # Fallback Laplace sampler when sidecar is unavailable
    u = secrets.SystemRandom().random() - 0.5
    sign = -1.0 if u < 0 else 1.0
    return -scale * sign * math.log(max(1e-12, 1.0 - 2.0 * abs(u)))


def sidecar_health(timeout: float = 1.5) -> dict[str, Any]:
    base_url = os.getenv("IBM_DP_SERVICE_URL", DEFAULT_SIDECAR_URL).strip().rstrip("/")
    if not base_url:
        return {"reachable": False, "reason": "IBM_DP_SERVICE_URL is empty"}

    url = f"{base_url}/health"
    req = request.Request(url, method="GET")
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            return {
                "reachable": resp.status == 200,
                "url": base_url,
                "diffprivlib_available": bool(payload.get("diffprivlib_available", False)),
                "raw": payload,
            }
    except (error.URLError, TimeoutError, ValueError) as exc:
        return {"reachable": False, "url": base_url, "reason": str(exc)}


def compute_dp_counts(
    counts: dict[str, int],
    epsilon: float = 1.0,
    sensitivity: float = 1.0,
    timeout: float = 3.0,
) -> dict[str, Any]:
    base_url = os.getenv("IBM_DP_SERVICE_URL", DEFAULT_SIDECAR_URL).strip().rstrip("/")
    safe_eps = max(float(epsilon), 1e-3)

    if base_url:
        url = f"{base_url}/dp/counts"
        body = json.dumps(
            {
                "counts": counts,
                "epsilon": safe_eps,
                "sensitivity": float(sensitivity),
            }
        ).encode("utf-8")
        req = request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                noisy = data.get("noisy_counts")
                if isinstance(noisy, dict):
                    return {
                        "engine": data.get("engine", "ibm_diffprivlib_sidecar"),
                        "epsilon": safe_eps,
                        "noisy_counts": noisy,
                        "fallback_reason": data.get("fallback_reason"),
                    }
        except (error.URLError, TimeoutError, ValueError) as exc:
            fallback_reason = f"sidecar_unreachable: {exc}"
        else:
            fallback_reason = "sidecar_invalid_payload"
    else:
        fallback_reason = "IBM_DP_SERVICE_URL_not_set"

    scale = float(

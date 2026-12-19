from __future__ import annotations

import json
import logging
import os
from typing import Any
from urllib import error, request

logger = logging.getLogger("privshare.ibm_dp")


def call_ibm_diffprivlib_histogram(
    *,
    exact_counts: dict[str, int],
    allowed_categories: list[str],
    epsilon: float,
    sensitivity: float = 1.0,
    seed: int | None = None,
    service_url: str | None = None,
    timeout_sec: float = 5.0,
) -> tuple[dict[str, Any] | None, str | None]:
    base_url = (service_url if service_url is not None else os.getenv("IBM_DP_SERVICE_URL", "")).strip()
    if not base_url:
        return None, "IBM_DP_SERVICE_URL_not_set"

    endpoint = base_url.rstrip("/") + "/dp/histogram"
    payload = {
        "exact_counts": exact_counts,
        "allowed_categories": list(allowed_categories),
        "epsilon": float(epsilon),
        "sensitivity": float(sensitivity),
        "seed": seed,
    }
    body = json.dumps(payload).encode("utf-8")
    req = request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with request.urlopen(req, timeout=timeout_sec) as resp:
            raw_text = resp.read().decode("utf-8")
            if resp.status != 200:
                reason = f"http_{resp.status}: {raw_text[:200]}"
                logger.warning("IBM DP sidecar non-200: %s", reason)
                return None, reason

            data = json.loads(raw_text)
            if not isinstance(data, dict):
                return None, "invalid_json_object"
            if data.get("engine") != "ibm_diffprivlib":
                return None, f"unexpected_engine:{data.get('engine')}"
            if not isinstance(data.get("counts"), dict):
                return None, "missing_counts_dict"
            return data, None

    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:200]
        reason = f"http_{exc.code}: {detail}"
        logger.warning("IBM DP sidecar HTTPError: %s", reason)
        return None, reason
    except (error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        reason = f"sidecar_error:{type(exc).__name__}:{exc}"
        logger.warning("IBM DP sidecar failed: %s", reason)
        return None, reason

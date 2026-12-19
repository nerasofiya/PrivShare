from __future__ import annotations

from typing import Any
from urllib import error, request
import json


def fetch_dp_with_fallback(
    sidecar_url: str,
    payload: dict[str, Any],
    local_fallback_fn,
    timeout_sec: float = 2.5,
) -> dict[str, Any]:
    for path in ("/dp-summary", "/dp/histogram"):
        url = f"{sidecar_url.rstrip('/')}{path}"
        req = request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                data.setdefault("dp_engine", f"sidecar:{path}")
                data["fallback_used"] = False
                data["fallback_reason"] = None
                return data
        except (error.URLError, error.HTTPError, TimeoutError, ValueError) as exc:
            last_reason = f"{path}: {exc.__class__.__name__}"

    fallback_data = dict(local_fallback_fn(payload))
    fallback_data["dp_engine"] = "local_laplace_fallback"
    fallback_data["fallback_used"] = True
    fallback_data["fallback_reason"] = last_reason if "last_reason" in locals() else "sidecar_unavailable"
    return fallback_data

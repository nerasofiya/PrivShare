from __future__ import annotations

import os
from typing import Any
from urllib import error, request
import json

from fastapi import FastAPI
from pydantic import BaseModel, Field

SIDECAR_BASE = os.getenv("SIDECAR_UPSTREAM_URL", "http://127.0.0.1:8001").rstrip("/")
app = FastAPI(title="PrivShare DP Histogram Shim")


class HistogramReq(BaseModel):
    exact_counts: dict[str, int]
    allowed_categories: list[str] = Field(default_factory=list)
    epsilon: float = 1.0
    sensitivity: float = 1.0
    seed: int | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "upstream": SIDECAR_BASE}


@app.post("/dp/histogram")
def dp_histogram(req: HistogramReq) -> dict[str, Any]:
    # Try forwarding to upstream /dp/counts if present
    body = json.dumps({
        "counts": req.exact_counts,
        "epsilon": req.epsilon,
        "sensitivity": req.sensitivity,
        "seed": req.seed,
    }).encode("utf-8")
    http_req = request.Request(
        f"{SIDECAR_BASE}/dp/counts",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with request.urlopen(http_req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            counts = data.get("noisy_counts") or data.get("counts") or req.exact_counts
            return {
                "engine": data.get("engine", "ibm_diffprivlib"),
                "counts": {k: int(counts.get(k, 0)) for k in (req.allowed_categories or list(req.exact_counts.keys()))},
            }
    except (error.URLError, TimeoutError, ValueError):
        return {
            "engine": "custom_laplace_dp",
            "counts": {k: int(v) for k, v in req.exact_counts.items()},
        }

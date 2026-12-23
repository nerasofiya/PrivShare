from __future__ import annotations

import os
from typing import Any

import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel, Field

try:
    from diffprivlib.mechanisms import Laplace as DiffprivLaplace

    DIFFPRIVLIB_AVAILABLE = True
except Exception:
    DiffprivLaplace = None
    DIFFPRIVLIB_AVAILABLE = False

app = FastAPI(title="PrivShare IBM diffprivlib Sidecar", version="0.1.0")


class HistogramRequest(BaseModel):
    exact_counts: dict[str, int] = Field(default_factory=dict)
    allowed_categories: list[str] = Field(
        default_factory=lambda: ["F32", "F33", "F41", "OTHER"]
    )
    epsilon: float = Field(default=1.0, gt=0.0)
    sensitivity: float = Field(default=1.0, gt=0.0)
    seed: int | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "engine": "ibm_diffprivlib" if DIFFPRIVLIB_AVAILABLE else "unavailable",
        "diffprivlib_available": DIFFPRIVLIB_AVAILABLE,
    }


@app.post("/dp/histogram")
def dp_histogram(payload: HistogramRequest) -> dict[str, Any]:
    categories = payload.allowed_categories or list(payload.exact_counts.keys()) or [
        "F32",
        "F33",
        "F41",
        "OTHER",
    ]
    exact = {cat: int(payload.exact_counts.get(cat, 0)) for cat in categories}

    if not DIFFPRIVLIB_AVAILABLE or DiffprivLaplace is None:
        return {
            "status": "unavailable",
            "engine": "sidecar_unavailable",
            "epsilon": float(payload.epsilon),
            "sensitivity": float(payload.sensitivity),
            "counts": exact,
        }

    rng = np.random.default_rng(payload.seed) if payload.seed is not None else None
    noisy_counts: dict[str, int] = {}

    for cat, count in exact.items():
        mech = DiffprivLaplace(
            epsilon=float(payload.epsilon),
            sensitivity=float(payload.sensitivity),
        )
        if rng is not None:
            # Deterministic seeding if requested for repeatable tests
            mech.random_state = int(rng.integers(0, 2**31 - 1))
        noised = mech.randomise(float(count))
        noisy_counts[cat] = max(0, int(round(float(noised))))

    return {
        "engine": "ibm_diffprivlib",
        "mechanism": "laplace_histogram",
        "epsilon": float(payload.epsilon),
        "sensitivity": float(payload.sensitivity),
        "counts": noisy_counts,
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("DP_SIDECAR_PORT", "8001"))
    uvicorn.run("diffprivlib_sidecar:app", host="127.0.0.1", port=port, reload=False)

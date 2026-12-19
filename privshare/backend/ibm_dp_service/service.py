from __future__ import annotations

from typing import Any

from diffprivlib.mechanisms import Laplace
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="IBM diffprivlib DP Service")


class HistogramRequest(BaseModel):
    exact_counts: dict[str, int]
    allowed_categories: list[str]
    epsilon: float = 1.0
    sensitivity: float = 1.0
    seed: int | None = None


@app.post("/dp/histogram")
def dp_histogram(req: HistogramRequest) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for index, cat in enumerate(req.allowed_categories):
        exact = int(req.exact_counts.get(cat, 0))
        mech = Laplace(epsilon=float(req.epsilon), sensitivity=float(req.sensitivity))
        if req.seed is not None:
            mech.random_state(int(req.seed) + index)
        noisy = mech.randomise(float(exact))
        counts[cat] = max(0, int(round(float(noisy))))

    return {
        "engine": "ibm_diffprivlib",
        "mechanism": "laplace_histogram",
        "counts": counts,
    }

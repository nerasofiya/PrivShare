import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
import numpy as np

app = FastAPI(title="PrivShare diffprivlib Sidecar")


class SidecarDPRequest(BaseModel):
    values: list[float] = Field(..., min_length=1)
    lower_bound: float
    upper_bound: float
    epsilon_mean: float = Field(..., gt=0)
    epsilon_hist: float = Field(..., gt=0)
    bins: int = Field(5, ge=1, le=100)


@app.get("/health")
def health() -> dict[str, object]:
    try:
        import diffprivlib  # type: ignore  # noqa: F401
        available = True
    except ImportError:
        available = False
    return {"status": "ok", "diffprivlib_available": available}


@app.post("/dp-summary")
def dp_summary(req: SidecarDPRequest) -> dict[str, object]:
    if req.lower_bound >= req.upper_bound:
        raise HTTPException(status_code=400, detail="lower_bound must be less than upper_bound")

    values = np.asarray(req.values, dtype=float)

    try:
        from diffprivlib import tools as dp_tools  # type: ignore

        dp_mean_val = float(
            dp_tools.mean(
                values,
                epsilon=req.epsilon_mean,
                bounds=(req.lower_bound, req.upper_bound),
            )
        )
        counts, bin_edges = dp_tools.histogram(
            values,
            epsilon=req.epsilon_hist,
            bins=req.bins,
            range=(req.lower_bound, req.upper_bound),
        )
        engine = "diffprivlib_sidecar"
    except ImportError:
        # Keeps the sidecar runnable in a fallback/test venv until diffprivlib is installed
        rng = np.random.default_rng()
        clipped = np.clip(values, req.lower_bound, req.upper_bound)
        n = max(len(clipped), 1)
        sensitivity = (req.upper_bound - req.lower_bound) / n
        dp_mean_val = float(
            np.clip(
                np.mean(clipped) + rng.laplace(0.0, sensitivity / req.epsilon_mean),
                req.lower_bound,
                req.upper_bound,
            )
        )
        counts, bin_edges = np.histogram(
            clipped,
            bins=req.bins,
            range=(req.lower_bound, req.upper_bound),
        )
        counts = np.maximum(0.0, counts.astype(float) + rng.laplace(0.0, 1.0 / req.epsilon_hist, size=len(counts)))
        engine = "sidecar_laplace_fallback"

    return {
        "dp_mean": dp_mean_val,
        "counts": np.asarray(counts, dtype=float).tolist(),
        "bin_edges": np.asarray(bin_edges, dtype=float).tolist(),
        "dp_engine": engine,
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("SIDECAR_PORT", "8001"))
    uvicorn.run(app, host="127.0.0.1", port=port)

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.routers.auth import require_role
from app.routers.upload import IN_MEMORY_DATASETS
from app.services.risk_metrics import evaluate_kl_metrics

router = APIRouter(prefix="/dataset", tags=["Risk Metrics (k / l)"])


class KLRequest(BaseModel):
    quasi_identifiers: list[str] = Field(default=["age", "postcode"])
    sensitive_column: str = Field(default="diagnosis_code")
    k_threshold: int = Field(default=2, ge=1)
    l_threshold: int = Field(default=2, ge=1)
    age_band_size: int | None = Field(default=None, ge=1, le=50)
    postcode_prefix_len: int | None = Field(default=None, ge=1, le=5)


@router.post("/{dataset_label}/kl-metrics")
def kl_metrics(
    dataset_label: str,
    payload: KLRequest,
    current_user: dict = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR")),
):
    if dataset_label not in IN_MEMORY_DATASETS:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset '{dataset_label}' not found in memory.",
        )

    try:
        result = evaluate_kl_metrics(
            records=IN_MEMORY_DATASETS[dataset_label],
            quasi_identifiers=payload.quasi_identifiers,
            sensitive_column=payload.sensitive_column,
            k_threshold=payload.k_threshold,
            l_threshold=payload.l_threshold,
            age_band_size=payload.age_band_size,
            postcode_prefix_len=payload.postcode_prefix_len,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "dataset_label": dataset_label,
        "evaluated_by": current_user["username"],
        **result,
    }

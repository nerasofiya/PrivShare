from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from app.routers.auth import require_role
from app.routers.upload import IN_MEMORY_DATASETS
from app.services.dp_summary import compute_dp_summary

router = APIRouter(prefix="/dataset", tags=["Differential Privacy"])


class DPSummaryRequest(BaseModel):
    numeric_column: str = Field(..., example="age")
    epsilon: float = Field(1.0, gt=0.0, le=10.0, description="Privacy budget (lower = more private, more noise)")
    lower_bound: float | None = Field(None, example=18)
    upper_bound: float | None = Field(None, example=80)
    bins: int = Field(5, ge=2, le=20)


@router.post("/{dataset_label}/dp-summary")
def get_dp_summary(
    dataset_label: str,
    payload: DPSummaryRequest,
    current_user: dict = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR")),
):
    if dataset_label not in IN_MEMORY_DATASETS:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset '{dataset_label}' not found in memory. Upload it first via /dataset/upload-memory.",
        )

    try:
        summary = compute_dp_summary(
            records=IN_MEMORY_DATASETS[dataset_label],
            numeric_column=payload.numeric_column,
            epsilon=payload.epsilon,
            lower_bound=payload.lower_bound,
            upper_bound=payload.upper_bound,
            bins=payload.bins,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "dataset_label": dataset_label,
        "requested_by": current_user["username"],
        **summary,
    }

from fastapi import APIRouter, Depends, HTTPException
from app.routers.auth import require_role
from app.routers.upload import IN_MEMORY_DATASETS
from app.services.profiler import profile_records

router = APIRouter(prefix="/dataset", tags=["Auto-Profiler"])


@router.post("/{dataset_label}/profile")
def auto_profile_dataset(
    dataset_label: str,
    current_user: dict = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR")),
):
    if dataset_label not in IN_MEMORY_DATASETS:
        raise HTTPException(
            status_code=404,
            detail=f"Dataset '{dataset_label}' not found in memory. Upload it first via /dataset/upload-memory.",
        )

    records = IN_MEMORY_DATASETS[dataset_label]
    result = profile_records(records)

    return {
        "dataset_label": dataset_label,
        "profiled_by": current_user["username"],
        "role": current_user["role"],
        **result,
    }

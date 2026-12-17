# app/routers/upload.py
import io
import json
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from app.routers.auth import require_role

router = APIRouter(prefix="/dataset", tags=["In-Memory Upload"])

# Kept strictly in memory for B1-1
IN_MEMORY_DATASETS: dict[str, list[dict]] = {}


@router.post("/upload-memory")
async def upload_dataset_in_memory(
    dataset_label: str,
    file: UploadFile = File(...),
    current_user: dict = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR")),
):
    raw_bytes = await file.read()
    filename = (file.filename or "").lower()

    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(raw_bytes))
            records = df.to_dict(orient="records")
            fmt = "CSV"
        elif filename.endswith(".json"):
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(parsed, list):
                raise ValueError("JSON root must be a list of record objects")
            records = parsed
            fmt = "JSON"
        else:
            raise HTTPException(status_code=400, detail="Only .csv or .json files are supported")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse file: {exc}") from exc

    IN_MEMORY_DATASETS[dataset_label] = records
    columns = list(records[0].keys()) if records else []

    return {
        "status": "uploaded_in_memory",
        "dataset_label": dataset_label,
        "format": fmt,
        "uploaded_by": current_user["username"],
        "role": current_user["role"],
        "row_count": len(records),
        "columns": columns,
    }

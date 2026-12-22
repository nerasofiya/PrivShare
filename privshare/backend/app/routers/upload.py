from __future__ import annotations

import hashlib
import io
import json
import re
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig
from pydantic import BaseModel, Field

from app.routers.auth import require_role

router = APIRouter(prefix="/dataset", tags=["dataset"])
UploadAuthDep = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR"))

IN_MEMORY_DATASETS: dict[str, list[dict[str, Any]]] = {}

NRIC_RE = re.compile(r"\b\d{6}-\d{2}-\d{4}\b")
PHONE_RE = re.compile(r"\b(?:\+?6?01\d[-.\s]?\d{7,8})\b")

# Initialize Presidio once at module load
_presidio_analyzer = AnalyzerEngine()
_presidio_anonymizer = AnonymizerEngine()

PRESIDIO_ENTITIES = ["PERSON", "EMAIL_ADDRESS", "LOCATION", "DATE_TIME"]
PRESIDIO_OPERATORS = {
    "PERSON": OperatorConfig("replace", {"new_value": "[NAME_MASKED]"}),
    "EMAIL_ADDRESS": OperatorConfig("replace", {"new_value": "[EMAIL_MASKED]"}),
    "LOCATION": OperatorConfig("replace", {"new_value": "[LOCATION_MASKED]"}),
    "DATE_TIME": OperatorConfig("replace", {"new_value": "[DATE_MASKED]"}),
}


class MaskRequest(BaseModel):
    action_overrides: dict[str, str] = Field(default_factory=dict)


class KLMetricsRequest(BaseModel):
    quasi_identifiers: list[str] = Field(default_factory=lambda: ["age", "postcode"])
    sensitive_column: str = "diagnosis_code"
    k_threshold: int = Field(default=5, ge=1)
    l_threshold: int = Field(default=2, ge=1)
    age_band_size: int = Field(default=10, ge=1, le=50)
    postcode_prefix_len: int = Field(default=2, ge=1, le=10)


def _guess_role(col: str) -> str:
    low = col.lower()
    if any(
        k in low
        for k in ("nric", "mykad", "ic_no", "name", "patient_id", "email", "phone")
    ):
        return "direct_identifier"
    if any(
        k in low
        for k in ("age", "postcode", "zip", "gender", "sex", "state", "district")
    ):
        return "quasi_identifier"
    return "sensitive_or_safe"


def _redact_freetext_with_presidio(text: str) -> str:
    # Skip short structured values (codes, ages, postcodes, gender)
    if not text or len(text.split()) < 3:
        return text

    results = _presidio_analyzer.analyze(
        text=text,
        entities=PRESIDIO_ENTITIES,
        language="en",
    )
    if not results:
        return text

    anonymized = _presidio_anonymizer.anonymize(
        text=text,
        analyzer_results=results,
        operators=PRESIDIO_OPERATORS,
    )
    return anonymized.text


def _mask_cell(value: Any, action: str) -> Any:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value)
    if action == "drop":
        return "[REDACTED]"
    if action == "hash":
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    text = NRIC_RE.sub("[NRIC_MASKED]", text)
    text = PHONE_RE.sub("[PHONE_MASKED]", text)
    text = _redact_freetext_with_presidio(text)
    return text


@router.post("/upload-memory")
async def upload_memory(
    file: UploadFile = File(...),
    dataset_label: str = Query(default="psych_demo"),
    _user: dict = UploadAuthDep,
) -> dict[str, Any]:
    raw = await file.read()
    name = (file.filename or "").lower()
    try:
        if name.endswith(".json"):
            data = json.loads(raw.decode("utf-8"))
            df = pd.DataFrame(data if isinstance(data, list) else [data])
        else:
            df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Failed to parse file: {exc}"
        ) from exc

    records = df.fillna("").to_dict(orient="records")
    IN_MEMORY_DATASETS[dataset_label] = records
    return {
        "dataset_label": dataset_label,
        "rows": len(records),
        "columns": list(df.columns),
    }


@router.post("/{dataset_label}/profile")
def profile_dataset(dataset_label: str, _user: dict = UploadAuthDep) -> dict[str, Any]:
    records = IN_MEMORY_DATASETS.get(dataset_label)
    if records is None:
        raise HTTPException(
            status_code=404, detail=f"Dataset '{dataset_label}' not found."
        )
    df = pd.DataFrame(records)
    columns = [
        {"column": col, "suggested_role": _guess_role(col)} for col in df.columns
    ]
    return {"dataset_label": dataset_label, "columns": columns}


@router.post("/{dataset_label}/mask")
def mask_dataset(
    dataset_label: str,
    payload: MaskRequest,
    _user: dict = UploadAuthDep,
) -> dict[str, Any]:
    records = IN_MEMORY_DATASETS.get(dataset_label)
    if records is None:
        raise HTTPException(
            status_code=404, detail=f"Dataset '{dataset_label}' not found."
        )

    df = pd.DataFrame(records).copy()
    overrides = payload.action_overrides or {}

    for col in list(df.columns):
        role = _guess_role(col)
        action = overrides.get(col)
        if action == "drop":
            df = df.drop(columns=[col])
        elif action == "hash":
            df[col] = [_mask_cell(v, "hash") for v in df[col]]
        elif role == "direct_identifier":
            df = df.drop(columns=[col])
        else:
            df[col] = [_mask_cell(v, "text") for v in df[col]]

    masked_label = f"{dataset_label}_masked"
    IN_MEMORY_DATASETS[masked_label] = df.fillna("").to_dict(orient="records")
    return {
        "dataset_label": dataset_label,
        "masked_dataset_label": masked_label,
        "rows": len(df),
        "columns": list(df.columns),
    }


@router.post("/{dataset_label}/kl-metrics")
def kl_metrics(
    dataset_label: str,
    payload: KLMetricsRequest,
    _user: dict = UploadAuthDep,
) -> dict[str, Any]:
    records = IN_MEMORY_DATASETS.get(dataset_label)
    if records is None:
        raise HTTPException(
            status_code=404, detail=f"Dataset '{dataset_label}' not found."
        )

    df = pd.DataFrame(records)
    if df.empty:
        return {
            "min_k": 0,
            "min_l": 0,
            "passes_k_anonymity": False,
            "passes_l_diversity": False,
        }

    work = df.copy()
    qis = [c for c in payload.quasi_identifiers if c in work.columns]
    if "age" in qis:
        ages = pd.to_numeric(work["age"], errors="coerce")
        low = (ages // payload.age_band_size) * payload.age_band_size
        high = low + payload.age_band_size - 1
        work["age"] = [
            f"{int(a)} to {int(b)}" if pd.notna(a) and pd.notna(b) else "UNKNOWN"
            for a, b in zip(low, high)
        ]
    if "postcode" in qis:
        work["postcode"] = [
            (
                str(v).strip()[: payload.postcode_prefix_len]
                if pd.notna(v) and str(v).strip() != ""
                else "UNKNOWN"
            )
            for v in work["postcode"]
        ]

    if not qis:
        min_k = len(work)
        min_l = (
            int(work[payload.sensitive_column].nunique(dropna=True))
            if payload.sensitive_column in work.columns
            else 1
        )
    else:
        grouped = work.groupby(qis, dropna=False)
        min_k = int(grouped.size().min())
        if payload.sensitive_column in work.columns:
            min_l = int(
                grouped[payload.sensitive_column]
                .apply(lambda s: s.nunique(dropna=True))
                .min()
            )
        else:
            min_l = 1

    return {
        "min_k": min_k,
        "min_l": min_l,
        "passes_k_anonymity": min_k >= payload.k_threshold,
        "passes_l_diversity": min_l >= payload.l_threshold,
    }

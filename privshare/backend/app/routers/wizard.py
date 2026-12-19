from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from datetime import datetime, timezone
from typing import Any, Literal

import mysql.connector
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from app.routers.auth import require_role
from app.routers.upload import IN_MEMORY_DATASETS
from app.services.dp_metrics import dp_diagnosis_counts_laplace

router = APIRouter(prefix="/wizard", tags=["wizard"])

PurposeKey = Literal["university_research", "public_report", "internal_audit"]
WizardAuthDep = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR"))

ALLOWED_DIAGNOSES = ["F32", "F33", "F41", "OTHER"]
DP_SENSITIVE_COLUMN = "diagnosis_code"


class PresetRequest(BaseModel):
    purpose: PurposeKey = "university_research"
    strictness: float = Field(default=0.5, ge=0.0, le=1.0)


class PresetResponse(BaseModel):
    purpose: PurposeKey
    strictness: float
    label: str
    k_threshold: int
    l_threshold: int
    epsilon: float
    age_band_size: int
    postcode_prefix_len: int
    summary_text: str


class PreviewRequest(BaseModel):
    raw_dataset_label: str
    masked_dataset_label: str
    quasi_identifiers: list[str] = Field(default_factory=lambda: ["age", "postcode"])
    limit: int = Field(default=10, ge=1, le=50)
    age_band_size: int | None = Field(default=10, ge=1, le=50)
    postcode_prefix_len: int | None = Field(default=2, ge=1, le=10)


class ExportRequest(BaseModel):
    dataset_label: str
    purpose: PurposeKey = "university_research"
    k_passed: bool
    l_passed: bool
    risk_score_pct: float
    traffic_light: Literal["GREEN", "YELLOW", "RED"]
    epsilon: float = Field(default=1.0, gt=0.0)


PRESET_BASE: dict[PurposeKey, dict[str, Any]] = {
    "university_research": {
        "label": "University Research Partner",
        "k": 5,
        "l": 2,
        "epsilon": 1.0,
        "age_band": 5,
        "postcode_prefix": 3,
    },
    "public_report": {
        "label": "Public / External Report",
        "k": 10,
        "l": 3,
        "epsilon": 0.5,
        "age_band": 10,
        "postcode_prefix": 2,
    },
    "internal_audit": {
        "label": "Internal Quality / Audit",
        "k": 3,
        "l": 1,
        "epsilon": 2.0,
        "age_band": 5,
        "postcode_prefix": 4,
    },
}


def _records_to_df(dataset_label: str) -> pd.DataFrame:
    if dataset_label not in IN_MEMORY_DATASETS:
        raise HTTPException(status_code=404, detail=f"Dataset '{dataset_label}' not found in memory.")
    records = IN_MEMORY_DATASETS[dataset_label]
    if not isinstance(records, list):
        raise HTTPException(status_code=500, detail="Dataset store format mismatch.")
    return pd.DataFrame(records)


def _linkage_stats(
    df: pd.DataFrame,
    qis: list[str],
    age_band_size: int | None = None,
    postcode_prefix_len: int | None = None,
) -> dict[str, Any]:
    valid_qis = [c for c in qis if c in df.columns]
    total_rows = len(df)
    if not valid_qis or total_rows == 0:
        return {
            "total_rows": total_rows,
            "unique_matches": 0,
            "linkage_rate_pct": 0.0,
            "plain_text": "No quasi-identifiers available to simulate linkage.",
        }

    work = df[valid_qis].copy()
    if age_band_size and "age" in work.columns:
        ages = pd.to_numeric(work["age"], errors="coerce")
        low = (ages // age_band_size) * age_band_size
        high = low + age_band_size - 1
        work["age"] = [
            f"{int(a)}-{int(b)}" if pd.notna(a) and pd.notna(b) else "UNKNOWN"
            for a, b in zip(low, high)
        ]
    if postcode_prefix_len and "postcode" in work.columns:
        work["postcode"] = [
            str(v).strip()[:postcode_prefix_len]
            if pd.notna(v) and str(v).strip() != ""
            else "UNKNOWN"
            for v in work["postcode"]
        ]

    grouped = work.groupby(valid_qis, dropna=False).size()
    unique_matches = int((grouped == 1).sum())
    rate = round((unique_matches / total_rows) * 100, 1)
    return {
        "total_rows": total_rows,
        "unique_matches": unique_matches,
        "linkage_rate_pct": rate,
        "plain_text": (
            "0 unique patients matched — Safe for external release."
            if unique_matches == 0
            else f"{unique_matches} out of {total_rows} patients could be uniquely traced."
        ),
    }


def _build_simple_pdf(lines: list[str]) -> bytes:
    escaped = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines[:40]
    ]
    stream_parts = ["BT", "/F1 11 Tf", "50 740 Td", "16 TL"]
    for idx, text in enumerate(escaped):
        stream_parts.append(f"({text}) Tj" if idx == 0 else f"T* ({text}) Tj")
    stream_parts.append("ET")
    stream_bytes = "\n".join(stream_parts).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.write(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def _record_audit_log(
    dataset_label: str,
    recipient: str,
    k_value: int,
    sha256_hash: str,
) -> None:
    host = os.getenv("MYSQL_HOST", "127.0.0.1")
    port = int(os.getenv("MYSQL_PORT", "3306"))
    user = os.getenv("MYSQL_USER", "root")
    password = os.getenv("MYSQL_PASSWORD", "")
    database = os.getenv("MYSQL_DATABASE", "privshare")
    try:
        conn = mysql.connector.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database,
            connection_timeout=3,
        )
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO audit_logs (dataset_id, recipient, k_value, sha256_hash)
            VALUES (%s, %s, %s, %s)
            """,
            (dataset_label, recipient, k_value, sha256_hash),
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception:
        # Keep export non-blocking if DB is offline during quick local demos
        pass


@router.post("/presets", response_model=PresetResponse)
def resolve_preset(payload: PresetRequest, _user: dict = WizardAuthDep) -> PresetResponse:
    base = PRESET_BASE[payload.purpose]
    k_val = max(2, round(base["k"] * (0.7 + 0.6 * payload.strictness)))
    l_val = max(1, round(base["l"] * (0.75 + 0.5 * payload.strictness)))
    epsilon_val = round(max(0.1, base["epsilon"] * (1.6 - 1.1 * payload.strictness)), 2)
    age_band = 10 if payload.strictness >= 0.75 else base["age_band"]
    postcode_prefix = 2 if payload.strictness >= 0.75 else base["postcode_prefix"]

    return PresetResponse(
        purpose=payload.purpose,
        strictness=payload.strictness,
        label=base["label"],
        k_threshold=k_val,
        l_threshold=l_val,
        epsilon=epsilon_val,
        age_band_size=age_band,
        postcode_prefix_len=postcode_prefix,
        summary_text=(
            f"Preset for {base['label']}: groups of at least {k_val} similar patients, "
            f"age bands of {age_band} years, and noise budget eps={epsilon_val}."
        ),
    )


@router.post("/preview-and-linkage")
def preview_and_linkage(payload: PreviewRequest, _user: dict = WizardAuthDep) -> dict[str, Any]:
    raw_df = _records_to_df(payload.raw_dataset_label)
    masked_df = _records_to_df(payload.masked_dataset_label)

    return {
        "before_linkage": _linkage_stats(raw_df, payload.quasi_identifiers),
        "after_linkage": _linkage_stats(
            masked_df,
            payload.quasi_identifiers,
            age_band_size=payload.age_band_size,
            postcode_prefix_len=payload.postcode_prefix_len,
        ),
        "preview": {
            "row_limit": payload.limit,
            "before": raw_df.head(payload.limit).fillna("").to_dict(orient="records"),
            "after": masked_df.head(payload.limit).fillna("").to_dict(orient="records"),
        },
    }


@router.post("/export-package")
def export_package(payload: ExportRequest, current_user: dict = WizardAuthDep) -> Response:
    if payload.traffic_light == "RED":
        raise HTTPException(
            status_code=409,
            detail="Export locked: dataset is flagged RED (High Re-identification Risk).",
        )

    df = _records_to_df(payload.dataset_label)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    csv_sha256 = hashlib.sha256(csv_bytes).hexdigest()
    exported_at = datetime.now(timezone.utc).isoformat()
    exported_by = current_user["username"]

    dp_summary: dict[str, Any] | None = None
    if DP_SENSITIVE_COLUMN in df.columns:
        dp_summary = dp_diagnosis_counts_laplace(
            records=df.to_dict(orient="records"),
            sensitive_column=DP_SENSITIVE_COLUMN,
            allowed_categories=ALLOWED_DIAGNOSES,
            epsilon=float(payload.epsilon),
            sensitivity=1.0,
        )

    receipt = {
        "receipt_id": f"PS-{csv_sha256[:12].upper()}",
        "sha256_csv": csv_sha256,
        "dataset_label": payload.dataset_label,
        "purpose": payload.purpose,
        "exported_by": exported_by,
        "exported_role": current_user["role"],
        "exported_at_utc": exported_at,
        "k_passed": payload.k_passed,
        "l_passed": payload.l_passed,
        "risk_score_pct": payload.risk_score_pct,
        "traffic_light": payload.traffic_light,
        "storage_mode": "in_memory_only",
        "dp_summary": dp_summary,
    }

    pdf_lines = [
        "PrivShare - 1-Page Compliance Safety Summary",
        f"Receipt ID: {receipt['receipt_id']}",
        f"Dataset: {payload.dataset_label}",
        f"Recipient Purpose: {payload.purpose}",
        f"Exported By: {exported_by} ({current_user['role']})",
        f"Timestamp (UTC): {exported_at}",
        f"Traffic-Light Status: {payload.traffic_light} ({payload.risk_score_pct}% risk)",
        f"Checks Passed: k-anonymity={payload.k_passed}, l-diversity={payload.l_passed}",
        f"SHA-256 Digest: {csv_sha256}",
    ]
    if dp_summary is not None:
        pdf_lines.append(
            f"DP Summary ({dp_summary['engine']}, eps={dp_summary['epsilon']}): {dp_summary['counts']}"
        )

    pdf_bytes = _build_simple_pdf(pdf_lines)

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{payload.dataset_label}_anonymized.csv", csv_bytes)
        zf.writestr("compliance_summary.pdf", pdf_bytes)
        zf.writestr("receipt.json", json.dumps(receipt, indent=2))

    _record_audit_log(
        dataset_label=payload.dataset_label,
        recipient=f"{payload.purpose}:{exported_by}",
        k_value=1 if payload.k_passed else 0,
        sha256_hash=csv_sha256,
    )

    return Response(
        content=zip_buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{payload.dataset_label}_package.zip"',
            "X-PrivShare-Receipt-SHA256": csv_sha256,
        },
    )

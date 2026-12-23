from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Any, Literal

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from app.core.db import get_db_connection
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
    recipient_name: str = "External Recipient"
    quasi_identifiers: list[str] = Field(default_factory=lambda: ["age", "postcode"])
    sensitive_column: str = DP_SENSITIVE_COLUMN
    k_value: int = Field(default=5, ge=1)
    l_value: int = Field(default=2, ge=1)
    age_band_size: int = Field(default=10, ge=1, le=50)
    postcode_prefix_len: int = Field(default=2, ge=1, le=10)
    epsilon: float = Field(default=1.0, gt=0.0)
    override_reason: str | None = None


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
        raise HTTPException(
            status_code=404, detail=f"Dataset '{dataset_label}' not found in memory."
        )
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
            f"{int(a)} to {int(b)}" if pd.notna(a) and pd.notna(b) else "UNKNOWN"
            for a, b in zip(low, high)
        ]
    if postcode_prefix_len and "postcode" in work.columns:
        work["postcode"] = [
            (
                str(v).strip()[:postcode_prefix_len]
                if pd.notna(v) and str(v).strip() != ""
                else "UNKNOWN"
            )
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
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def _record_audit_chain(
    dataset_label: str,
    file_type: str,
    record_count: int,
    k_value: int,
    l_value: int,
    epsilon_value: float,
    generalization_rules: dict[str, Any],
    reid_risk_pctg: float,
    linkage_match_rate: float,
    dp_utility_note: str | None,
    status: str,
    recipient_name: str,
    sha256_checksum: str,
    override_reason: str | None = None,
    user_id: int | None = None,
) -> dict[str, Any] | None:
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)

        # 1. Insert dataset metadata only (zero raw patient PII)
        cur.execute(
            """
            INSERT INTO Datasets (file_name, file_type, record_count, uploaded_by)
            VALUES (%s, %s, %s, %s)
            """,
            (dataset_label, file_type, record_count, user_id),
        )
        dataset_id = cur.lastrowid

        # 2. Insert anonymization policy
        cur.execute(
            """
            INSERT INTO Anonymization_Policies
                (dataset_id, k_value, l_value, epsilon_value, generalization_rules)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                dataset_id,
                k_value,
                l_value,
                epsilon_value,
                json.dumps(generalization_rules),
            ),
        )
        policy_id = cur.lastrowid

        # 3. Insert risk assessment
        cur.execute(
            """
            INSERT INTO Risk_Assessments
                (policy_id, reid_risk_pctg, linkage_match_rate, dp_utility_note, status)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                policy_id,
                reid_risk_pctg,
                linkage_match_rate,
                dp_utility_note,
                status.lower(),
            ),
        )
        assessment_id = cur.lastrowid

        # 4. Fetch previous log's entry_sha256 for hash chaining
        cur.execute("SELECT entry_sha256 FROM Audit_Logs ORDER BY log_id DESC LIMIT 1")
        last_row = cur.fetchone()
        prev_log_sha256 = last_row["entry_sha256"] if last_row else None

        # 5. Compute tamper-evident entry_sha256
        chain_payload = "|".join(
            [
                str(prev_log_sha256 or "GENESIS"),
                str(user_id or ""),
                str(dataset_id),
                str(assessment_id),
                recipient_name,
                sha256_checksum,
                override_reason or "",
            ]
        )
        entry_sha256 = hashlib.sha256(chain_payload.encode("utf-8")).hexdigest()

        # 6. Insert Audit_Logs row
        cur.execute(
            """
            INSERT INTO Audit_Logs
                (user_id, dataset_id, assessment_id, recipient_name,
                 sha256_checksum, override_reason, prev_log_sha256, entry_sha256)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                dataset_id,
                assessment_id,
                recipient_name,
                sha256_checksum,
                override_reason,
                prev_log_sha256,
                entry_sha256,
            ),
        )
        log_id = cur.lastrowid
        conn.commit()
        return {
            "log_id": log_id,
            "dataset_id": dataset_id,
            "policy_id": policy_id,
            "assessment_id": assessment_id,
            "prev_log_sha256": prev_log_sha256,
            "entry_sha256": entry_sha256,
        }
    except Exception as exc:
        if conn:
            conn.rollback()
        raise HTTPException(
            status_code=500, detail=f"Failed to record audit log: {exc}"
        ) from exc
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@router.post("/presets", response_model=PresetResponse)
def resolve_preset(
    payload: PresetRequest, _user: dict = WizardAuthDep
) -> PresetResponse:
    base = PRESET_BASE[payload.purpose]
    k_val = max(2, round(base["k"] * (0.7 + 0.6 * payload.strictness)))
    l_val = max(1, round(base["l"] * (0.75 + 0.5 * payload.strictness)))
    epsilon_val = round(max(0.1, base["epsilon"] * (1.6 - 1.1 * payload.strictness)), 2)

    if payload.strictness >= 0.9:
        age_band = 20
        postcode_prefix = 1
    elif payload.strictness >= 0.75:
        age_band = 10
        postcode_prefix = 2
    else:
        age_band = base["age_band"]
        postcode_prefix = base["postcode_prefix"]
    # age_band = 10 if payload.strictness >= 0.75 else base["age_band"]
    # postcode_prefix = 2 if payload.strictness >= 0.75 else base["postcode_prefix"]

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
def preview_and_linkage(
    payload: PreviewRequest, _user: dict = WizardAuthDep
) -> dict[str, Any]:
    raw_df = _records_to_df(payload.raw_dataset_label)
    masked_df = _records_to_df(payload.masked_dataset_label)

    after_preview_df = masked_df.head(payload.limit).copy()
    if payload.age_band_size and "age" in after_preview_df.columns:
        ages = pd.to_numeric(after_preview_df["age"], errors="coerce")
        low = (ages // payload.age_band_size) * payload.age_band_size
        high = low + payload.age_band_size - 1
        after_preview_df["age"] = [
            f"{int(a)} to {int(b)}" if pd.notna(a) and pd.notna(b) else "UNKNOWN"
            for a, b in zip(low, high)
        ]
    if payload.postcode_prefix_len and "postcode" in after_preview_df.columns:
        after_preview_df["postcode"] = [
            (
                str(v).strip()[: payload.postcode_prefix_len]
                if pd.notna(v) and str(v).strip() != ""
                else "UNKNOWN"
            )
            for v in after_preview_df["postcode"]
        ]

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
            "after": after_preview_df.fillna("").to_dict(orient="records"),
        },
    }


@router.post("/export-package")
def export_package(
    payload: ExportRequest, current_user: dict = WizardAuthDep
) -> Response:
    df = _records_to_df(payload.dataset_label)

    # 1. Server-side k-anonymity & l-diversity evaluation
    work = df.copy()
    valid_qis = [c for c in payload.quasi_identifiers if c in work.columns]
    if "age" in valid_qis:
        ages = pd.to_numeric(work["age"], errors="coerce")
        low = (ages // payload.age_band_size) * payload.age_band_size
        high = low + payload.age_band_size - 1
        work["age"] = [
            f"{int(a)} to {int(b)}" if pd.notna(a) and pd.notna(b) else "UNKNOWN"
            for a, b in zip(low, high)
        ]
    if "postcode" in valid_qis:
        work["postcode"] = [
            (
                str(v).strip()[: payload.postcode_prefix_len]
                if pd.notna(v) and str(v).strip() != ""
                else "UNKNOWN"
            )
            for v in work["postcode"]
        ]

    # --- Suppress outlier rows where group size < k_value ---
    if valid_qis and not work.empty:
        group_sizes = work.groupby(valid_qis, dropna=False)[valid_qis[0]].transform(
            "size"
        )
        work = work[group_sizes >= payload.k_value].copy()

    if not valid_qis or work.empty:
        min_k = len(work)
        min_l = (
            int(work[payload.sensitive_column].nunique(dropna=True))
            if payload.sensitive_column in work.columns and not work.empty
            else 0
        )
    else:
        grouped = work.groupby(valid_qis, dropna=False)
        min_k = int(grouped.size().min())
        min_l = (
            int(
                grouped[payload.sensitive_column]
                .apply(lambda s: s.nunique(dropna=True))
                .min()
            )
            if payload.sensitive_column in work.columns
            else 1
        )

    k_passed = min_k >= payload.k_value
    l_passed = min_l >= payload.l_value

    # 2. Server-side linkage risk
    linkage = _linkage_stats(
        work,
        payload.quasi_identifiers,
        age_band_size=None,
        postcode_prefix_len=None,
    )
    linkage_match_rate = float(linkage["linkage_rate_pct"])
    risk_score_pct = linkage_match_rate

    # 3. Server-decided traffic light
    if linkage_match_rate > 25.0:
        traffic_light = "RED"
    elif not k_passed or not l_passed or linkage_match_rate > 0.0:
        traffic_light = "YELLOW"
    else:
        traffic_light = "GREEN"

    # if not k_passed or not l_passed or linkage_match_rate > 25.0:
    #     traffic_light = "RED"
    # elif linkage_match_rate > 0.0:
    #     traffic_light = "YELLOW"
    # else:
    #     traffic_light = "GREEN"

    if traffic_light == "RED":
        raise HTTPException(
            status_code=409,
            detail=(
                f"Export locked: dataset is flagged RED "
                f"(min_k={min_k}/{payload.k_value}, min_l={min_l}/{payload.l_value}, "
                f"linkage_rate={linkage_match_rate}%)."
            ),
        )

    if traffic_light == "YELLOW" and not (payload.override_reason or "").strip():
        raise HTTPException(
            status_code=400,
            detail=(
                f"Dataset is flagged YELLOW ({linkage_match_rate}% linkage risk). "
                "Provide a non-empty override_reason to export."
            ),
        )

    csv_bytes = work.to_csv(index=False).encode("utf-8")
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
        "min_k": min_k,
        "min_l": min_l,
        "k_passed": k_passed,
        "l_passed": l_passed,
        "risk_score_pct": risk_score_pct,
        "linkage_match_rate": linkage_match_rate,
        "traffic_light": traffic_light,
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
        f"Traffic-Light Status: {traffic_light} ({risk_score_pct}% risk)",
        f"Checks Passed: k-anonymity={k_passed} (min_k={min_k}), l-diversity={l_passed} (min_l={min_l})",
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

    _record_audit_chain(
        dataset_label=payload.dataset_label,
        file_type="csv",
        record_count=len(df),
        k_value=payload.k_value,
        l_value=payload.l_value,
        epsilon_value=float(payload.epsilon),
        generalization_rules={
            "purpose": payload.purpose,
            "quasi_identifiers": payload.quasi_identifiers,
            "age_band_size": payload.age_band_size,
            "postcode_prefix_len": payload.postcode_prefix_len,
            "k_passed": k_passed,
            "l_passed": l_passed,
        },
        reid_risk_pctg=risk_score_pct,
        linkage_match_rate=linkage_match_rate,
        dp_utility_note=dp_summary["engine"] if dp_summary else None,
        status=traffic_light.lower(),
        recipient_name=payload.recipient_name,
        sha256_checksum=csv_sha256,
        override_reason=payload.override_reason,
        user_id=current_user.get("user_id"),  # stays None until auth.py queries MySQL
    )

    return Response(
        content=zip_buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{payload.dataset_label}_package.zip"',
            "X-PrivShare-Receipt-SHA256": csv_sha256,
        },
    )

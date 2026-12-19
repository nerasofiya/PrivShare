from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.routers.auth import require_role

router = APIRouter(prefix="/privacy", tags=["privacy-malaysia"])
AuthDep = Depends(require_role("DATA_CUSTODIAN", "SYSTEM_ADMINISTRATOR"))

MYKAD_RE = re.compile(r"\b(\d{2})(\d{2})(\d{2})-(\d{2})-(\d{4})\b")
PHONE_MY_RE = re.compile(r"\b(?:\+?6?01\d[-.\s]?\d{7,8})\b")
POSTCODE_MY_RE = re.compile(r"\b\d{5}\b")

STATE_MAP = {
    "01": "Johor", "02": "Kedah", "03": "Kelantan", "04": "Melaka",
    "05": "Negeri Sembilan", "06": "Pahang", "07": "Pulau Pinang", "08": "Perak",
    "09": "Perlis", "10": "Selangor", "11": "Terengganu", "12": "Sabah",
    "13": "Sarawak", "14": "KL", "15": "Labuan", "16": "Putrajaya",
}


class NotesScanRequest(BaseModel):
    notes: list[str] = Field(default_factory=list)
    token_prefix: str = "ANON"


def parse_mykad(value: str) -> dict[str, Any] | None:
    m = MYKAD_RE.search(value.strip())
    if not m:
        return None
    yy, mm, dd, pb, seq = m.groups()
    gender = "Female" if int(seq[-1]) % 2 == 0 else "Male"
    return {
        "birth_yy_mm_dd": f"{yy}-{mm}-{dd}",
        "birth_state": STATE_MAP.get(pb, "Unknown"),
        "inferred_gender": gender,
    }


@router.post("/scan-notes")
def scan_clinical_notes(payload: NotesScanRequest, _user: dict = AuthDep) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    redacted: list[str] = []

    for idx, text in enumerate(payload.notes):
        work = text
        row_entities: list[str] = []

        for m in MYKAD_RE.finditer(text):
            parsed = parse_mykad(m.group(0))
            row_entities.append("MYKAD_NRIC")
            findings.append({"row": idx, "entity": "MYKAD_NRIC", "embedded_qi": parsed})
        work = MYKAD_RE.sub(f"[{payload.token_prefix}_NRIC]", work)

        if PHONE_MY_RE.search(work):
            row_entities.append("MY_PHONE")
            work = PHONE_MY_RE.sub(f"[{payload.token_prefix}_PHONE]", work)

        if POSTCODE_MY_RE.search(work):
            row_entities.append("MY_POSTCODE_QI")

        findings.append({"row": idx, "entities": sorted(set(row_entities))})
        redacted.append(work)

    return {"scanned_rows": len(payload.notes), "redacted_notes": redacted, "findings": findings}

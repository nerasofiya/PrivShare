import hashlib
import os
import re
from typing import Any

from app.services.profiler import profile_records

# Malaysian-focused regex patterns for free-text redaction
MY_NRIC_RE = re.compile(r"\b\d{6}-\d{2}-\d{4}\b")
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
MY_PHONE_RE = re.compile(r"\b(?:\+?6?01\d[\s-]?\d{7,8}|0[3-9][\s-]?\d{7,8})\b")
MRN_RE = re.compile(r"\b(?:MRN|RN|PAT)[\s:-]*\d{4,10}\b", re.IGNORECASE)

# Optional Presidio/spaCy loader (falls back cleanly if not installed)
_PRESIDIO_ANALYZER = None
_PRESIDIO_ANONYMIZER = None
try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine

    _PRESIDIO_ANALYZER = AnalyzerEngine()
    _PRESIDIO_ANONYMIZER = AnonymizerEngine()
except Exception:
    pass


def _hash_value(value: Any, salt: str) -> str:
    if value is None or str(value).strip() == "":
        return ""
    digest = hashlib.sha256(f"{salt}:{value}".encode("utf-8")).hexdigest()[:12]
    return f"HASH_{digest}"


def _mask_value(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if len(text) <= 4:
        return "****"
    return f"{text[:2]}{'*' * (len(text) - 4)}{text[-2:]}"


def redact_free_text(text: Any, known_names: set[str] | None = None) -> tuple[str, int]:
    """Scrubs Malaysian direct identifiers, known patient names, and NLP entities."""
    if text is None or str(text).strip() == "":
        return "", 0

    redacted = str(text)
    redaction_count = 0

    # 1. Regex redaction (Malaysian NRIC, email, phone, MRN)
    for pattern, tag in (
        (MY_NRIC_RE, "[NRIC_REDACTED]"),
        (EMAIL_RE, "[EMAIL_REDACTED]"),
        (MY_PHONE_RE, "[PHONE_REDACTED]"),
        (MRN_RE, "[MRN_REDACTED]"),
    ):
        redacted, hits = pattern.subn(tag, redacted)
        redaction_count += hits

    # 2. Cross-column name redaction (catches "Client Aiman" in psych_sample.csv even without spaCy)
    if known_names:
        for name in sorted(known_names, key=len, reverse=True):
            if len(name) >= 3:
                name_re = re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)
                redacted, hits = name_re.subn("[PERSON_REDACTED]", redacted)
                redaction_count += hits

    # 3. Optional Presidio/spaCy NER pass (if installed)
    if _PRESIDIO_ANALYZER and _PRESIDIO_ANONYMIZER:
        results = _PRESIDIO_ANALYZER.analyze(
            text=redacted,
            entities=["PERSON", "LOCATION", "ORGANIZATION", "PHONE_NUMBER", "EMAIL_ADDRESS"],
            language="en",
        )
        if results:
            anonymized = _PRESIDIO_ANONYMIZER.anonymize(text=redacted, analyzer_results=results)
            redacted = anonymized.text
            redaction_count += len(results)

    return redacted, redaction_count


def mask_records(
    records: list[dict[str, Any]],
    action_overrides: dict[str, str] | None = None,
    salt: str | None = None,
) -> dict[str, Any]:
    if not records:
        return {"row_count": 0, "columns_processed": [], "redaction_summary": {}, "records": []}

    effective_salt = salt or os.getenv("PRIVSHARE_HASH_SALT", "privshare-dev-salt-2026")
    overrides = action_overrides or {}

    # Run B1-2 profiler to get default column roles
    profile = profile_records(records)
    role_map = {col["column"]: col["suggested_role"] for col in profile["columns"]}

    # Collect tokens from direct-identifier name columns to scrub from clinical_notes
    known_names: set[str] = set()
    for row in records:
        for col, role in role_map.items():
            if role == "direct_identifier" and "name" in col.lower():
                val = str(row.get(col, "")).strip()
                if val:
                    known_names.add(val)
                    for part in val.split():
                        if len(part) >= 3:
                            known_names.add(part)

    # Determine action per column
    actions: dict[str, str] = {}
    for col, role in role_map.items():
        if col in overrides:
            actions[col] = overrides[col]
        elif role == "direct_identifier":
            actions[col] = "drop"
        elif role == "free_text":
            actions[col] = "redact_text"
        else:
            # quasi_identifier & sensitive_attribute pass through cleanly for k-anon / l-div
            actions[col] = "keep"

    masked_rows: list[dict[str, Any]] = []
    total_text_redactions = 0

    for row in records:
        new_row: dict[str, Any] = {}
        for col, value in row.items():
            action = actions.get(col, "keep")
            if action == "drop":
                continue
            elif action == "hash":
                new_row[col] = _hash_value(value, effective_salt)
            elif action == "mask":
                new_row[col] = _mask_value(value)
            elif action == "redact_text":
                redacted_text, count = redact_free_text(value, known_names=known_names)
                new_row[col] = redacted_text
                total_text_redactions += count
            else:
                new_row[col] = value
        masked_rows.append(new_row)

    return {
        "row_count": len(masked_rows),
        "nlp_engine_active": bool(_PRESIDIO_ANALYZER and _PRESIDIO_ANONYMIZER),
        "actions_applied": actions,
        "redaction_summary": {
            "total_free_text_redactions": total_text_redactions,
            "dropped_columns": [c for c, a in actions.items() if a == "drop"],
            "hashed_columns": [c for c, a in actions.items() if a == "hash"],
            "masked_columns": [c for c, a in actions.items() if a == "mask"],
            "redacted_text_columns": [c for c, a in actions.items() if a == "redact_text"],
        },
        "records": masked_rows,
    }

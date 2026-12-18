import re
from typing import Any
import pandas as pd

NRIC_RE = re.compile(r"^\d{6}-\d{2}-\d{4}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^(\+?6?01\d[\s-]?\d{7,8}|\d{7,11})$")
POSTCODE_RE = re.compile(r"^\d{5}$")

DIRECT_KEYWORDS = (
    "name", "nric", "ic_no", "passport", "phone", "mobile", "tel",
    "email", "address", "mrn", "patient_id", "emergency_contact", "dob",
)
QUASI_KEYWORDS = (
    "age", "gender", "sex", "postcode", "zip", "district", "state",
    "marital", "education", "occupation", "employment", "referral", "school", "workplace",
)
SENSITIVE_KEYWORDS = (
    "diagnosis", "icd", "dsm", "medication", "drug", "prescription",
    "therapy", "modality", "risk_level", "severity", "phq", "gad", "dass", "outcome",
)
TEXT_KEYWORDS = (
    "notes", "note", "summary", "transcript", "remarks", "narrative", "history",
)


def _match_rate(values: list[str], pattern: re.Pattern) -> float:
    if not values:
        return 0.0
    hits = sum(1 for v in values if pattern.match(v.strip()))
    return hits / len(values)


def profile_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {"row_count": 0, "columns": []}

    df = pd.DataFrame(records)
    total_rows = len(df)
    profiles: list[dict[str, Any]] = []

    for col in df.columns:
        col_lower = str(col).strip().lower()
        series = df[col].dropna()
        non_null = len(series)
        sample_strs = [str(v) for v in series.head(200).tolist()]

        unique_count = int(series.nunique(dropna=True)) if non_null else 0
        uniqueness_ratio = round(unique_count / non_null, 3) if non_null else 0.0
        avg_len = round(sum(len(s) for s in sample_strs) / len(sample_strs), 1) if sample_strs else 0.0

        nric_rate = _match_rate(sample_strs, NRIC_RE)
        email_rate = _match_rate(sample_strs, EMAIL_RE)
        phone_rate = _match_rate(sample_strs, PHONE_RE)
        postcode_rate = _match_rate(sample_strs, POSTCODE_RE)

        reasons: list[str] = []
        role = "unknown"
        confidence = 0.5
        recommended_action = "review_manually"

        # 1. Strong value-pattern signals (Direct Identifiers)
        if nric_rate >= 0.5:
            role, confidence, recommended_action = "direct_identifier", 0.98, "redact_or_hash"
            reasons.append(f"Malaysian NRIC pattern matched {nric_rate:.0%} of sample values")
        elif email_rate >= 0.5:
            role, confidence, recommended_action = "direct_identifier", 0.96, "redact_or_hash"
            reasons.append(f"Email pattern matched {email_rate:.0%} of sample values")
        elif phone_rate >= 0.5:
            role, confidence, recommended_action = "direct_identifier", 0.92, "mask_or_redact"
            reasons.append(f"Phone pattern matched {phone_rate:.0%} of sample values")
        elif any(k in col_lower for k in DIRECT_KEYWORDS):
            role, confidence, recommended_action = "direct_identifier", 0.88, "redact_or_hash"
            reasons.append("Column name matches direct-identifier keywords")

        # 2. Free-text / clinical notes
        elif avg_len >= 80 or any(k in col_lower for k in TEXT_KEYWORDS):
            role, confidence, recommended_action = "free_text", 0.90, "nlp_and_regex_redact"
            reasons.append(f"Free-text signal (avg length {avg_len} chars or notes keyword)")

        # 3. Sensitive clinical attributes
        elif any(k in col_lower for k in SENSITIVE_KEYWORDS):
            role, confidence, recommended_action = "sensitive_attribute", 0.86, "keep_and_check_l_diversity"
            reasons.append("Column name matches clinical/sensitive attribute keywords")

        # 4. Quasi-identifiers (including 5-digit postcodes)
        elif postcode_rate >= 0.5 or any(k in col_lower for k in QUASI_KEYWORDS):
            role, confidence, recommended_action = "quasi_identifier", 0.85, "generalize_and_check_k_anonymity"
            if postcode_rate >= 0.5:
                reasons.append(f"Postcode pattern matched {postcode_rate:.0%} of sample values")
            else:
                reasons.append("Column name matches quasi-identifier keywords")

        # 5. Fallback cardinality check
        else:
            if uniqueness_ratio >= 0.9 and total_rows >= 5:
                role, confidence, recommended_action = "direct_identifier", 0.62, "review_unique_identifier"
                reasons.append(f"High uniqueness ratio ({uniqueness_ratio})")
            else:
                role, confidence, recommended_action = "quasi_identifier", 0.58, "review_for_generalization"
                reasons.append(f"Moderate/low cardinality ({unique_count}/{non_null} unique)")

        profiles.append(
            {
                "column": str(col),
                "suggested_role": role,
                "recommended_action": recommended_action,
                "confidence": confidence,
                "editable": True,
                "stats": {
                    "non_null_count": non_null,
                    "unique_count": unique_count,
                    "uniqueness_ratio": uniqueness_ratio,
                    "avg_length": avg_len,
                },
                "reasons": reasons,
            }
        )

    return {
        "row_count": total_rows,
        "column_count": len(profiles),
        "columns": profiles,
    }

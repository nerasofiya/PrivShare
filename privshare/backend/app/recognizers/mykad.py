from __future__ import annotations

import re
from typing import Any

import pandas as pd

MYKAD_RE = re.compile(r"^\d{6}-?\d{2}-?\d{4}$")
PHONE_RE = re.compile(r"^(\+?60|0)[1-9]\d?-?\d{7,8}$")
POSTCODE_RE = re.compile(r"^\d{5}$")

DIRECT_KEYWORDS = {"mykad", "nric", "ic", "name", "full_name", "email", "phone", "tel", "mrn", "passport"}
QUASI_KEYWORDS = {"dob", "birth", "gender", "sex", "postcode", "poskod", "state", "address", "age", "race", "ethnicity"}


def detect_column_kind(series: pd.Series) -> str:
    non_null = series.dropna().astype(str)
    if non_null.empty:
        return "categorical"
    if pd.api.types.is_numeric_dtype(series):
        return "number"
    avg_len = non_null.str.len().mean()
    if avg_len > 80 and non_null.str.contains(r"\s+", regex=True).mean() > 0.7:
        return "text"
    parsed_dates = pd.to_datetime(non_null.head(50), errors="coerce")
    if parsed_dates.notna().mean() > 0.8:
        return "date"
    return "categorical"


def profile_dataframe(df: pd.DataFrame) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for col in df.columns:
        col_l = str(col).lower()
        kind = detect_column_kind(df[col])
        sample = df[col].dropna().astype(str).head(50)

        pattern_hits = 0
        if not sample.empty:
            pattern_hits = max(
                sample.str.match(MYKAD_RE).sum(),
                sample.str.match(PHONE_RE).sum(),
                sample.str.match(POSTCODE_RE).sum(),
            )

        if any(k in col_l for k in DIRECT_KEYWORDS) or pattern_hits / max(len(sample), 1) > 0.4:
            risk_class, confidence = "red", 0.92
        elif any(k in col_l for k in QUASI_KEYWORDS):
            risk_class, confidence = "yellow", 0.82
        else:
            risk_class, confidence = "green", 0.75

        results.append({
            "column": col,
            "data_type": kind,
            "suggested_class": risk_class,
            "confidence": confidence,
            "is_free_text": kind == "text",
        })
    return results

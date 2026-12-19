from typing import Any
import pandas as pd


def evaluate_kl_metrics(
    records: list[dict[str, Any]],
    quasi_identifiers: list[str],
    sensitive_column: str,
    k_threshold: int = 2,
    l_threshold: int = 2,
    age_band_size: int | None = None,
    postcode_prefix_len: int | None = None,
) -> dict[str, Any]:
    if not records:
        raise ValueError("Dataset is empty.")

    df = pd.DataFrame(records).copy()

    missing = [c for c in [*quasi_identifiers, sensitive_column] if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns in dataset: {missing}")

    # Optional lightweight generalization for testing k/l sensitivity
    if age_band_size and "age" in df.columns:
        ages = pd.to_numeric(df["age"], errors="coerce")
        low = (ages // age_band_size) * age_band_size
        high = low + age_band_size - 1
        df["age"] = [
            f"{int(a)}-{int(b)}" if pd.notna(a) and pd.notna(b) else "UNKNOWN"
            for a, b in zip(low, high)
        ]

    if postcode_prefix_len and "postcode" in df.columns:
        df["postcode"] = [
            str(v).strip()[:postcode_prefix_len] + "*" * max(0, len(str(v).strip()) - postcode_prefix_len)
            if pd.notna(v) and str(v).strip() != ""
            else "UNKNOWN"
            for v in df["postcode"]
        ]

    grouped = df.groupby(quasi_identifiers, dropna=False)

    equivalence_classes: list[dict[str, Any]] = []
    min_k = None
    min_l = None
    suppressed_rows_k = 0
    failing_groups_k = 0
    failing_groups_l = 0

    for keys, group in grouped:
        if not isinstance(keys, tuple):
            keys = (keys,)
        group_size = int(len(group))
        distinct_sensitive = int(group[sensitive_column].nunique(dropna=True))

        min_k = group_size if min_k is None else min(min_k, group_size)
        min_l = distinct_sensitive if min_l is None else min(min_l, distinct_sensitive)

        passes_k = group_size >= k_threshold
        passes_l = distinct_sensitive >= l_threshold

        if not passes_k:
            failing_groups_k += 1
            suppressed_rows_k += group_size
        if not passes_l:
            failing_groups_l += 1

        equivalence_classes.append({
            "quasi_id": dict(zip(quasi_identifiers, [str(k) for k in keys])),
            "row_count": group_size,
            "distinct_sensitive": distinct_sensitive,
            "passes_k": passes_k,
            "passes_l": passes_l,
        })

    total_rows = int(len(df))
    suppression_rate = round(suppressed_rows_k / total_rows, 4) if total_rows else 0.0

    return {
        "row_count": total_rows,
        "quasi_identifiers": quasi_identifiers,
        "sensitive_column": sensitive_column,
        "thresholds": {"k": k_threshold, "l": l_threshold},
        "observed_min": {"k": min_k or 0, "l": min_l or 0},
        "passes_k_anonymity": failing_groups_k == 0,
        "passes_l_diversity": failing_groups_l == 0,
        "failing_groups": {"k": failing_groups_k, "l": failing_groups_l},
        "suppressed_rows_if_k_enforced": suppressed_rows_k,
        "suppression_rate": suppression_rate,
        "equivalence_classes": equivalence_classes,
    }


def evaluate_dp_diagnosis_histogram(
    records: list[dict[str, Any]],
    sensitive_column: str,
    epsilon: float = 1.0,
) -> dict[str, Any]:
    """Compute a DP-noised diagnosis count summary using IBM diffprivlib."""
    if not records:
        raise ValueError("Dataset is empty.")

    try:
        from diffprivlib import tools as dp_tools
    except ImportError as exc:
        raise RuntimeError(
            "IBM diffprivlib is not installed. Run: pip install diffprivlib"
        ) from exc

    df = pd.DataFrame(records)
    if sensitive_column not in df.columns:
        raise ValueError(f"Missing sensitive column: {sensitive_column}")

    series = df[sensitive_column].dropna().astype(str)
    categories = sorted(series.unique().tolist())
    if not categories:
        return {"epsilon": epsilon, "counts": {}}

    codes = [categories.index(v) for v in series]
    hist, edges = dp_tools.histogram(
        codes,
        bins=len(categories),
        range=(0, len(categories)),
        epsilon=epsilon,
    )

    noisy_counts = {
        categories[i]: max(0, int(round(float(hist[i]))))
        for i in range(len(categories))
    }
    return {
        "library": "IBM diffprivlib",
        "epsilon": epsilon,
        "bins_edges": [float(x) for x in edges],
        "noisy_counts": noisy_counts,
    }

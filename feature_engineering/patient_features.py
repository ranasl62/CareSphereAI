import pandas as pd

_EXCLUDE = {
    "patient_id",
    "chronic_disease",
    "label",
    "timestamp",
    "index_time",
    "icd_code",
}


def create_features(df: pd.DataFrame) -> pd.DataFrame:
    work = df.copy()
    agg_map: dict[str, str] = {}
    for col in work.columns:
        if col in _EXCLUDE:
            continue
        coerced = pd.to_numeric(work[col], errors="coerce")
        if coerced.notna().any():
            work[col] = coerced
            agg_map[col] = "mean"
    if not agg_map:
        raise ValueError("Expected numeric EHR columns for aggregation.")
    features = work.groupby("patient_id", as_index=False).agg(agg_map)
    return features

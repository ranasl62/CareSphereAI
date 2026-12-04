"""Load, validate, and ingest user-provided clinical CSVs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from preprocessing.canonical_schema import (
    assert_longitudinal_minimum,
    assert_tabular_minimum,
    rename_to_canonical_longitudinal,
    rename_to_canonical_tabular,
)
from preprocessing.cleaning import basic_clean, clean_longitudinal_ehr
from preprocessing.data_quality import assert_no_blocking_errors, check_longitudinal, check_tabular
from preprocessing.data_source import DataSourceError
from preprocessing.ehr_loader import load_data
from utils.config import DATA_PROCESSED, PROJECT_ROOT


def missingness_report(df: pd.DataFrame) -> dict[str, float]:
    n = max(len(df), 1)
    return {str(c): float(df[c].isna().mean()) for c in df.columns if float(df[c].isna().mean()) > 0}


def load_clinical_frame(
    path: str | Path,
    *,
    data_format: str,
    source_type: str = "byo",
) -> tuple[pd.DataFrame, dict[str, Any]]:
    p = Path(path)
    if not p.is_file():
        raise DataSourceError(f"CSV not found: {p}")
    df = load_data(p)
    if data_format == "longitudinal":
        df = rename_to_canonical_longitudinal(df)
        assert_longitudinal_minimum(df, need_label=True)
        df = clean_longitudinal_ehr(df)
        issues = check_longitudinal(df)
    elif data_format == "tabular":
        df = rename_to_canonical_tabular(df)
        if "chronic_disease" not in df.columns and "label" in df.columns:
            df = df.rename(columns={"label": "chronic_disease"})
        assert_tabular_minimum(df)
        df = basic_clean(df)
        issues = check_tabular(df)
    else:
        raise DataSourceError(f"Unknown data format {data_format!r}.")
    assert_no_blocking_errors(issues)
    if "patient_id" not in df.columns:
        raise DataSourceError("patient_id is required after schema mapping.")
    meta = {
        "source_type": source_type,
        "data_format": data_format,
        "n_rows": int(len(df)),
        "n_patients": int(df["patient_id"].nunique()),
        "issues": issues,
        "missingness": missingness_report(df),
        "columns": [str(c) for c in df.columns],
    }
    return df, meta


def ingest_clinical_csv(
    input_path: str | Path,
    output_path: str | Path | None = None,
    *,
    data_format: str = "longitudinal",
    source_type: str = "byo",
) -> dict[str, Any]:
    """Normalize aliases, validate schema, write a processed CSV (no PHI checks beyond schema)."""
    df, meta = load_clinical_frame(input_path, data_format=data_format, source_type=source_type)
    dest = Path(output_path) if output_path else (DATA_PROCESSED / "cohort.csv")
    if not dest.is_absolute():
        dest = PROJECT_ROOT / dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)
    try:
        rel = str(dest.relative_to(PROJECT_ROOT))
    except ValueError:
        rel = str(dest)
    meta["path"] = rel
    meta["n_rows"] = int(len(df))
    meta["n_patients"] = int(df["patient_id"].nunique())
    return meta


def load_mimic_extract(path: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Load a credentialed MIMIC-style extract already exported to CSV.

    Accepts either the repo longitudinal contract or MIMIC names
    (subject_id, charttime). Does not download MIMIC.
    """
    p = Path(path)
    if not p.is_file():
        raise DataSourceError(
            f"MIMIC extract not found: {p}. "
            "Complete PhysioNet credentialing and export a CSV "
            "(docs/mimic_extract_splits_runbook.md)."
        )
    df = load_data(p)
    rename = {}
    if "subject_id" in df.columns and "patient_id" not in df.columns:
        rename["subject_id"] = "patient_id"
    if "charttime" in df.columns and "timestamp" not in df.columns:
        rename["charttime"] = "timestamp"
    if "hadm_id" in df.columns and "patient_id" not in df.columns and "subject_id" not in df.columns:
        rename["hadm_id"] = "patient_id"
    if rename:
        df = df.rename(columns=rename)
    df = rename_to_canonical_longitudinal(df)
    assert_longitudinal_minimum(df, need_label=True)
    df = clean_longitudinal_ehr(df)
    issues = check_longitudinal(df)
    assert_no_blocking_errors(issues)
    meta = {
        "source_type": "mimic",
        "data_format": "longitudinal",
        "n_rows": int(len(df)),
        "n_patients": int(df["patient_id"].nunique()),
        "issues": issues,
        "missingness": missingness_report(df),
        "columns": [str(c) for c in df.columns],
    }
    return df, meta

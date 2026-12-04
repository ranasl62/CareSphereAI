"""Public tabular clinical datasets (UCI Heart, Pima diabetes) — not hospital EHR."""

from __future__ import annotations

import io
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

from preprocessing.data_source import DataSourceError
from utils.config import DATA_PROCESSED

PUBLIC_CACHE = DATA_PROCESSED / "public"

UCI_HEART_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases/heart-disease/processed.cleveland.data"
)
PIMA_URL = (
    "https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv"
)

UCI_HEART_COLUMNS = [
    "age",
    "sex",
    "cp",
    "trestbps",
    "chol",
    "fbs",
    "restecg",
    "thalach",
    "exang",
    "oldpeak",
    "slope",
    "ca",
    "thal",
    "num",
]
PIMA_COLUMNS = [
    "pregnancies",
    "glucose",
    "blood_pressure",
    "skin_thickness",
    "insulin",
    "bmi",
    "diabetes_pedigree",
    "age",
    "chronic_disease",
]
_PIMA_ZERO_AS_MISSING = ("glucose", "blood_pressure", "skin_thickness", "insulin", "bmi")


def _download_bytes(url: str, *, timeout: float = 30.0) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise DataSourceError(
            f"Failed to download {url}: {exc}. "
            f"Save the file under {PUBLIC_CACHE} and re-run."
        ) from exc


def cleveland_to_tabular(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    if list(df.columns) != UCI_HEART_COLUMNS:
        if df.shape[1] != len(UCI_HEART_COLUMNS):
            raise ValueError(
                f"UCI Heart table must have {len(UCI_HEART_COLUMNS)} columns, got {df.shape[1]}."
            )
        df.columns = UCI_HEART_COLUMNS
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    out = pd.DataFrame(
        {
            "patient_id": range(1, len(df) + 1),
            "age": df["age"],
            "sex": df["sex"],
            "cp": df["cp"],
            "blood_pressure": df["trestbps"],
            "cholesterol": df["chol"],
            "fbs": df["fbs"],
            "restecg": df["restecg"],
            "thalach": df["thalach"],
            "exang": df["exang"],
            "oldpeak": df["oldpeak"],
            "slope": df["slope"],
            "ca": df["ca"],
            "thal": df["thal"],
            "chronic_disease": (df["num"].fillna(0) > 0).astype(int),
        }
    )
    return out


def pima_to_tabular(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    if df.shape[1] != len(PIMA_COLUMNS):
        raise ValueError(f"Pima table must have {len(PIMA_COLUMNS)} columns, got {df.shape[1]}.")
    df.columns = PIMA_COLUMNS
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in _PIMA_ZERO_AS_MISSING:
        df.loc[df[col] == 0, col] = pd.NA
    df["patient_id"] = range(1, len(df) + 1)
    df["chronic_disease"] = df["chronic_disease"].fillna(0).astype(int)
    return df


def _write_cache(df: pd.DataFrame, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(dest, index=False)
    return dest


def load_uci_heart(*, cache_dir: Path | None = None, download: bool = True) -> tuple[Path, dict[str, Any]]:
    cache = (cache_dir or PUBLIC_CACHE) / "uci_heart.csv"
    notes = [
        "UCI Heart Disease (Cleveland). Public research table, not EHR.",
        "Label is disease present (num>0). Missing ca/thal coded as NA.",
    ]
    if cache.is_file():
        with cache.open(encoding="utf-8") as fh:
            n_rows = max(sum(1 for _ in fh) - 1, 0)
        return cache, {
            "source_type": "uci_heart",
            "data_format": "tabular",
            "notes": notes + ["loaded from cache"],
            "n_rows": n_rows,
        }
    if not download:
        raise DataSourceError(
            f"UCI Heart cache missing at {cache}. Re-run with download enabled "
            "or place processed.cleveland.data converted CSV there."
        )
    text = _download_bytes(UCI_HEART_URL).decode("utf-8", errors="replace")
    raw = pd.read_csv(io.StringIO(text), header=None, na_values="?")
    df = cleveland_to_tabular(raw)
    _write_cache(df, cache)
    return cache, {
        "source_type": "uci_heart",
        "data_format": "tabular",
        "notes": notes + [f"downloaded from {UCI_HEART_URL}"],
        "n_rows": int(len(df)),
        "n_patients": int(df["patient_id"].nunique()),
        "prevalence": float(df["chronic_disease"].mean()),
    }


def load_pima_diabetes(*, cache_dir: Path | None = None, download: bool = True) -> tuple[Path, dict[str, Any]]:
    cache = (cache_dir or PUBLIC_CACHE) / "pima_diabetes.csv"
    notes = [
        "Pima Indians Diabetes (UCI / public CSV). Public research table, not EHR.",
        "Zeros in glucose/blood_pressure/skin_thickness/insulin/bmi treated as missing.",
    ]
    if cache.is_file():
        with cache.open(encoding="utf-8") as fh:
            n_rows = max(sum(1 for _ in fh) - 1, 0)
        return cache, {
            "source_type": "pima_diabetes",
            "data_format": "tabular",
            "notes": notes + ["loaded from cache"],
            "n_rows": n_rows,
        }
    if not download:
        raise DataSourceError(
            f"Pima diabetes cache missing at {cache}. Re-run with download enabled "
            "or place the 9-column CSV there."
        )
    text = _download_bytes(PIMA_URL).decode("utf-8", errors="replace")
    raw = pd.read_csv(io.StringIO(text), header=None)
    df = pima_to_tabular(raw)
    _write_cache(df, cache)
    return cache, {
        "source_type": "pima_diabetes",
        "data_format": "tabular",
        "notes": notes + [f"downloaded from {PIMA_URL}"],
        "n_rows": int(len(df)),
        "n_patients": int(df["patient_id"].nunique()),
        "prevalence": float(df["chronic_disease"].mean()),
    }


def load_public_dataset(
    name: str,
    *,
    cache_dir: Path | None = None,
    download: bool = True,
) -> tuple[Path, dict[str, Any]]:
    key = name.strip().lower().replace("-", "_")
    if key in ("uci_heart", "heart", "cleveland"):
        return load_uci_heart(cache_dir=cache_dir, download=download)
    if key in ("pima_diabetes", "pima", "diabetes"):
        return load_pima_diabetes(cache_dir=cache_dir, download=download)
    raise DataSourceError(
        f"Unknown public dataset {name!r}. Use uci_heart or pima_diabetes."
    )

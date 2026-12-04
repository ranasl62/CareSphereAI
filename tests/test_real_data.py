"""Real/public data adapters, schema validation, and honest source modes."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from preprocessing.canonical_schema import assert_tabular_minimum, rename_to_canonical_tabular
from preprocessing.data_source import (
    DataSource,
    DataSourceError,
    data_mode_banner,
    is_bundled_synthetic_path,
    require_source_honesty,
    resolve_data_source,
)
from preprocessing.public_datasets import cleveland_to_tabular, load_public_dataset, pima_to_tabular
from preprocessing.real_data import ingest_clinical_csv, load_clinical_frame, load_mimic_extract
from utils.config import PROJECT_ROOT


def test_bundled_demo_is_synthetic():
    assert is_bundled_synthetic_path(PROJECT_ROOT / "data" / "demo" / "ehr_data.csv")
    src = resolve_data_source(mode="synthetic", path="data/demo/ehr_data.csv")
    assert src.mode == "synthetic"
    assert src.is_synthetic if hasattr(src, "is_synthetic") else src.public_dict()["is_synthetic"]
    assert "synthetic" in data_mode_banner(src).lower() or "demo" in data_mode_banner(src).lower()


def test_real_mode_missing_path_fails_closed():
    with pytest.raises(DataSourceError, match="Real EHR data"):
        resolve_data_source(mode="real", path=None)


def test_real_mode_rejects_demo_path():
    with pytest.raises(DataSourceError, match="Refusing"):
        resolve_data_source(mode="real", path="data/demo/ehr_data.csv")


def test_real_mode_rejects_synthetic_source_type(tmp_path: Path):
    p = tmp_path / "hospital.csv"
    pd.DataFrame(
        {
            "patient_id": [1, 1],
            "timestamp": ["2020-01-01", "2020-02-01"],
            "label": [0, 0],
            "glucose": [100, 110],
        }
    ).to_csv(p, index=False)
    with pytest.raises(DataSourceError, match="source_type"):
        resolve_data_source(mode="real", path=p, source_type="synthetic")


def test_real_mode_accepts_user_csv(tmp_path: Path):
    p = tmp_path / "hospital.csv"
    pd.DataFrame(
        {
            "patient_id": [1, 2],
            "timestamp": ["2020-01-01", "2020-02-01"],
            "label": [0, 1],
            "glucose": [100, 140],
        }
    ).to_csv(p, index=False)
    src = resolve_data_source(mode="real", path=p, data_format="longitudinal", source_type="byo")
    assert src.mode == "real"
    assert src.public_dict()["is_real"] is True
    require_source_honesty(src)


def test_unknown_mode_and_format():
    with pytest.raises(DataSourceError, match="Unknown data mode"):
        resolve_data_source(mode="imaginary")
    with pytest.raises(DataSourceError, match="Unknown data format"):
        resolve_data_source(mode="synthetic", data_format="wide")


def test_ingest_alias_csv(tmp_path: Path):
    src = tmp_path / "messy.csv"
    pd.DataFrame(
        {
            "member_id": [1, 1, 2],
            "service_date": ["2023-01-01", "2023-06-01", "2023-01-01"],
            "blood_glucose": [110, 118, 150],
            "outcome": [0, 0, 1],
            "age_years": [45, 45, 62],
        }
    ).to_csv(src, index=False)
    out = tmp_path / "norm.csv"
    meta = ingest_clinical_csv(src, out, data_format="longitudinal", source_type="byo")
    assert out.is_file()
    assert meta["n_patients"] == 2
    df, _ = load_clinical_frame(out, data_format="longitudinal")
    assert "patient_id" in df.columns
    assert "timestamp" in df.columns


def test_tabular_schema_and_ingest(tmp_path: Path):
    src = tmp_path / "tab.csv"
    pd.DataFrame(
        {
            "pat_id": [1, 2, 3],
            "age": [40, 50, 60],
            "glucose": [100, 120, 140],
            "outcome": [0, 0, 1],
        }
    ).to_csv(src, index=False)
    renamed = rename_to_canonical_tabular(pd.read_csv(src))
    assert_tabular_minimum(renamed)
    meta = ingest_clinical_csv(src, tmp_path / "out.csv", data_format="tabular")
    assert meta["n_patients"] == 3


def test_mimic_extract_column_map(tmp_path: Path):
    p = tmp_path / "mimic.csv"
    pd.DataFrame(
        {
            "subject_id": [10, 10, 11],
            "charttime": ["2020-01-01", "2020-02-01", "2020-01-01"],
            "glucose": [90, 95, 160],
            "label": [0, 0, 1],
        }
    ).to_csv(p, index=False)
    df, meta = load_mimic_extract(p)
    assert "patient_id" in df.columns
    assert "timestamp" in df.columns
    assert meta["source_type"] == "mimic"
    assert meta["n_patients"] == 2


def test_mimic_extract_missing():
    with pytest.raises(DataSourceError, match="MIMIC extract not found"):
        load_mimic_extract("/no/such/mimic.csv")


def test_public_converters_and_offline_cache(tmp_path: Path):
    heart_raw = pd.DataFrame(np.arange(28, dtype=float).reshape(2, 14))
    heart_raw.iloc[:, -1] = [0, 3]
    heart = cleveland_to_tabular(heart_raw)
    assert list(heart["chronic_disease"]) == [0, 1]
    assert "blood_pressure" in heart.columns

    pima_raw = pd.DataFrame(
        [
            [0, 0, 0, 0, 0, 0, 0.1, 30, 0],
            [2, 140, 80, 20, 80, 32.0, 0.5, 50, 1],
        ]
    )
    pima = pima_to_tabular(pima_raw)
    assert pd.isna(pima.loc[0, "glucose"])
    assert int(pima.loc[1, "chronic_disease"]) == 1

    cached = tmp_path / "uci_heart.csv"
    heart.to_csv(cached, index=False)
    path, meta = load_public_dataset("uci_heart", cache_dir=tmp_path, download=False)
    assert path == cached
    assert meta["source_type"] == "uci_heart"

    with pytest.raises(DataSourceError, match="Unknown public dataset"):
        load_public_dataset("not-a-dataset", cache_dir=tmp_path, download=False)
    with pytest.raises(DataSourceError, match="cache missing"):
        load_public_dataset("pima_diabetes", cache_dir=tmp_path / "empty", download=False)


def test_require_honesty_synthetic_mismatch():
    src = DataSource(
        mode="synthetic",
        source_type="byo",
        path=PROJECT_ROOT / "data" / "demo" / "ehr_data.csv",
        data_format="longitudinal",
        label="x",
    )
    with pytest.raises(DataSourceError):
        require_source_honesty(src)


def test_real_unknown_source_type_becomes_byo(tmp_path: Path):
    p = tmp_path / "h.csv"
    pd.DataFrame(
        {
            "patient_id": [1],
            "timestamp": ["2020-01-01"],
            "label": [1],
            "glucose": [120],
        }
    ).to_csv(p, index=False)
    src = resolve_data_source(mode="real", path=p, source_type="custom-hospital")
    assert src.source_type == "byo"


def test_public_mode_uses_adapter(monkeypatch, tmp_path: Path):
    cached = tmp_path / "uci_heart.csv"
    cached.write_text("patient_id,age,chronic_disease\n1,55,1\n", encoding="utf-8")

    def fake_load(name, download=True, cache_dir=None):
        return cached, {"source_type": "uci_heart", "data_format": "tabular", "notes": ["unit"]}

    monkeypatch.setattr("preprocessing.public_datasets.load_public_dataset", fake_load)
    src = resolve_data_source(mode="public", public_dataset="uci_heart", download=False)
    assert src.mode == "public"
    assert src.data_format == "tabular"
    assert "public" in data_mode_banner(src).lower()


def test_converter_shape_errors():
    with pytest.raises(ValueError, match="14 columns"):
        cleveland_to_tabular(pd.DataFrame([[1, 2, 3]]))
    with pytest.raises(ValueError, match="9 columns"):
        pima_to_tabular(pd.DataFrame([[1, 2]]))

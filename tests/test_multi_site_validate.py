"""G15: multi-site external validation protocol helper."""

from __future__ import annotations

import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression

from utils.config import PROJECT_ROOT


def _build_demo_artifact(tmp_path: Path):
    from inference.from_events import build_features_from_events
    from preprocessing.ehr_loader import load_ehr_data

    demo = PROJECT_ROOT / "data" / "demo" / "ehr_data.csv"
    df = load_ehr_data(demo)
    # Train a tiny model on longitudinal features matching demo windows
    from training.train import build_xy_longitudinal

    X, y, cols, _ = build_xy_longitudinal(df, windows_days=(7, 30, 180))
    model = LogisticRegression(max_iter=300).fit(X.fillna(0), y)
    art = {
        "model": model,
        "feature_columns": list(cols),
        "model_kind": "logreg",
        "feature_engineering": {
            "windows_days": [7, 30, 180],
            "index_strategy": "last_event",
            "feature_inclusive": True,
            "format": "longitudinal",
            "label_col": "label",
        },
    }
    path = tmp_path / "multi_site_model.pkl"
    joblib.dump(art, path)
    return path


def test_schema_hash_stable(tmp_path):
    from training.external_validate import schema_hash_from_artifact

    art = tmp_path / "a.pkl"
    joblib.dump(
        {"feature_columns": ["x"], "feature_engineering": {"windows_days": [7]}, "model": None},
        art,
    )
    h1 = schema_hash_from_artifact(art)
    h2 = schema_hash_from_artifact(art)
    assert h1 == h2
    assert len(h1) == 64


def test_multi_site_validate_two_sites(tmp_path, monkeypatch):
    from training.multi_site_validate import multi_site_validate, write_multi_site_report

    model_path = _build_demo_artifact(tmp_path)
    monkeypatch.setattr("utils.config.MODEL_PATH", model_path)

    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    demo = (PROJECT_ROOT / "data" / "demo" / "ehr_data.csv").read_text(encoding="utf-8")
    site_a = uploads / "site_a_unit.csv"
    site_b = uploads / "site_b_unit.csv"
    site_a.write_text(demo, encoding="utf-8")
    site_b.write_text(demo, encoding="utf-8")

    report = multi_site_validate(
        artifact_path=model_path,
        sites=[
            {"site_id": "site_a", "path": str(site_a)},
            {"site_id": "site_b", "path": str(site_b)},
        ],
        data_format="longitudinal",
    )
    assert report["n_sites_ok"] == 2
    assert report["frozen_schema_hash"]
    assert len(report["summary_table"]) == 2
    out = write_multi_site_report(report)
    assert out.is_file()

    site_a.unlink(missing_ok=True)
    site_b.unlink(missing_ok=True)


def test_multi_site_api_job(tmp_path, monkeypatch, client: TestClient):
    from api.main import app, artifact_dep, get_artifact

    model_path = _build_demo_artifact(tmp_path)
    monkeypatch.setattr("api.jobs.MODEL_PATH", model_path)
    monkeypatch.setattr("utils.config.MODEL_PATH", model_path)

    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    demo = (PROJECT_ROOT / "data" / "demo" / "ehr_data.csv").read_text(encoding="utf-8")
    site_a = uploads / "site_api_a.csv"
    site_b = uploads / "site_api_b.csv"
    site_a.write_text(demo, encoding="utf-8")
    site_b.write_text(demo, encoding="utf-8")

    get_artifact.cache_clear()
    r = client.post(
        "/v1/jobs/external-validate-multi",
        json={
            "sites": [
                {"site_id": "A", "path": "data/uploads/site_api_a.csv"},
                {"site_id": "B", "path": "data/uploads/site_api_b.csv"},
            ],
            "data_format": "longitudinal",
        },
    )
    if r.status_code == 409:
        pytest.skip("queue full")
    assert r.status_code == 200, r.text
    job_id = r.json()["id"]
    deadline = time.time() + 60
    status = None
    while time.time() < deadline:
        jr = client.get(f"/v1/jobs/{job_id}")
        status = jr.json()
        if status["status"] in {"succeeded", "failed"}:
            break
        time.sleep(0.2)
    assert status is not None
    assert status["status"] == "succeeded", status
    gr = client.get("/v1/reports/multi-site-validation")
    assert gr.status_code == 200
    assert gr.json().get("present") is True

    site_a.unlink(missing_ok=True)
    site_b.unlink(missing_ok=True)
    get_artifact.cache_clear()

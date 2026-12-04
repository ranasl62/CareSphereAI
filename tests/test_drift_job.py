"""G5: drift / PSI job — reference vs current cohort."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.dummy import DummyClassifier

from utils.config import PROJECT_ROOT, REPORTS_DIR


def _install_tiny_model(tmp_path: Path, monkeypatch):
    cols = ["a", "b"]
    X = np.array([[0.0, 0.0], [1.0, 1.0], [0.0, 1.0], [1.0, 0.0]])
    y = np.array([0, 1, 0, 1])
    art = {
        "model": DummyClassifier(strategy="prior").fit(X, y),
        "feature_columns": cols,
        "model_kind": "dummy",
        "calibrated": False,
        "feature_engineering": {},
    }
    path = tmp_path / "drift_model.pkl"
    import joblib

    joblib.dump(art, path)
    monkeypatch.setattr("utils.config.MODEL_PATH", path)
    monkeypatch.setattr("api.jobs.MODEL_PATH", path)
    monkeypatch.setattr("inference.predict.MODEL_PATH", path)
    return path, cols


def test_build_drift_report_identical_stable():
    from monitoring.drift import build_drift_report

    scores = np.linspace(0.1, 0.9, 40)
    report = build_drift_report(reference_scores=scores, current_scores=scores.copy())
    assert report["score_psi_band"] == "stable"
    assert report["score_psi"] < 0.1


def test_feature_psi_table_ranks_shifted_column():
    from monitoring.drift import feature_psi_table

    rng = np.random.default_rng(0)
    ref = pd.DataFrame({"a": rng.normal(0, 1, 200), "b": rng.normal(0, 1, 200)})
    cur = pd.DataFrame({"a": rng.normal(3, 1, 200), "b": rng.normal(0, 1, 200)})
    rows = feature_psi_table(ref, cur, ["a", "b"])
    assert rows[0]["feature"] == "a"
    assert rows[0]["psi"] > rows[1]["psi"]


def test_drift_job_api_end_to_end(tmp_path, monkeypatch):
    from api.main import app, get_artifact

    _install_tiny_model(tmp_path, monkeypatch)
    get_artifact.cache_clear()

    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    ref = uploads / "drift_ref_unit.csv"
    cur = uploads / "drift_cur_unit.csv"
    pd.DataFrame(
        {
            "patient_id": [f"r{i}" for i in range(30)],
            "a": np.linspace(0, 1, 30),
            "b": np.linspace(1, 0, 30),
            "risk_probability": np.linspace(0.2, 0.8, 30),
        }
    ).to_csv(ref, index=False)
    pd.DataFrame(
        {
            "patient_id": [f"c{i}" for i in range(30)],
            "a": np.linspace(0, 1, 30) + 2.0,
            "b": np.linspace(1, 0, 30),
            "risk_probability": np.linspace(0.05, 0.95, 30),
        }
    ).to_csv(cur, index=False)

    client = TestClient(app)
    # Clear any busy job state by waiting briefly if needed
    r = client.post(
        "/v1/jobs/drift",
        json={
            "reference_path": "data/uploads/drift_ref_unit.csv",
            "current_path": "data/uploads/drift_cur_unit.csv",
            "include_feature_psi": True,
        },
    )
    if r.status_code == 409:
        pytest.skip("another researcher job is running")
    assert r.status_code == 200, r.text
    job_id = r.json()["id"]

    deadline = time.time() + 15
    status = None
    while time.time() < deadline:
        jr = client.get(f"/v1/jobs/{job_id}")
        assert jr.status_code == 200
        status = jr.json()
        if status["status"] in {"succeeded", "failed"}:
            break
        time.sleep(0.1)

    assert status is not None
    assert status["status"] == "succeeded", status
    assert "score_psi" in status["result"]

    gr = client.get("/v1/reports/drift")
    assert gr.status_code == 200
    body = gr.json()
    assert body["present"] is True
    assert "score_psi_band" in body

    ref.unlink(missing_ok=True)
    cur.unlink(missing_ok=True)
    get_artifact.cache_clear()


def test_reports_drift_absent():
    from api.main import app

    path = REPORTS_DIR / "drift_report.json"
    backup = None
    if path.is_file():
        backup = path.read_text(encoding="utf-8")
        path.unlink()
    try:
        r = TestClient(app).get("/v1/reports/drift")
        assert r.status_code == 200
        assert r.json()["present"] is False
    finally:
        if backup is not None:
            path.write_text(backup, encoding="utf-8")

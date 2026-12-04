"""G4: cohort / batch predict — CSV-in → scored rows + optional scored CSV."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.dummy import DummyClassifier

from utils.config import PROJECT_ROOT


def _fake_artifact(cols: list[str] | None = None):
    cols = cols or ["a", "b"]
    X = np.zeros((8, len(cols)))
    y = np.array([0, 1, 0, 1, 0, 1, 0, 1])
    m = DummyClassifier(strategy="prior").fit(X, y)
    return {
        "model": m,
        "feature_columns": cols,
        "model_kind": "dummy",
        "calibrated": False,
        "feature_engineering": {},
        "feature_importance": {c: 1.0 for c in cols},
        "shap_background": None,
    }


@pytest.fixture()
def client_with_artifact():
    from api.main import app, artifact_dep, get_artifact

    get_artifact.cache_clear()
    app.dependency_overrides[artifact_dep] = lambda: _fake_artifact()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        get_artifact.cache_clear()


def test_predict_dataframe_scores_and_summarizes():
    from inference.predict import predict_dataframe

    df = pd.DataFrame(
        {
            "patient_id": ["p1", "p2", "p3"],
            "a": [0.0, 1.0, 0.5],
            "b": [1.0, 0.0, 0.5],
            "extra": [9, 9, 9],
        }
    )
    out = predict_dataframe(df, _fake_artifact())
    assert out["n_rows"] == 3
    assert len(out["rows"]) == 3
    assert out["rows"][0]["patient_id"] == "p1"
    assert "risk_probability" in out["rows"][0]
    assert out["summary"]["low_risk_n"] + out["summary"]["medium_risk_n"] + out[
        "summary"
    ]["high_risk_n"] == 3


def test_predict_dataframe_missing_column_raises():
    from inference.predict import predict_dataframe

    df = pd.DataFrame({"a": [1.0], "patient_id": ["x"]})
    with pytest.raises(ValueError, match="Missing required"):
        predict_dataframe(df, _fake_artifact(["a", "b"]))


def test_predict_dataframe_empty_and_max_rows():
    from inference.predict import predict_dataframe

    with pytest.raises(ValueError, match="empty"):
        predict_dataframe(pd.DataFrame(columns=["a", "b"]), _fake_artifact())

    df = pd.DataFrame({"a": [0.0, 1.0], "b": [0.0, 1.0]})
    with pytest.raises(ValueError, match="Refusing"):
        predict_dataframe(df, _fake_artifact(), max_rows=1)


def test_predict_batch_api_writes_scored_csv(client_with_artifact, tmp_path):
    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    src = uploads / "batch_predict_unit.csv"
    pd.DataFrame(
        {
            "patient_id": ["u1", "u2"],
            "a": [0.1, 0.9],
            "b": [0.2, 0.8],
        }
    ).to_csv(src, index=False)

    r = client_with_artifact.post(
        "/v1/predict/batch",
        json={"path": "data/uploads/batch_predict_unit.csv", "write_csv": True},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["n_rows"] == 2
    assert body["summary"]["mean_risk"] is not None
    assert body["scored_csv"].endswith("_scored.csv")
    scored = PROJECT_ROOT / body["scored_csv"]
    assert scored.is_file()
    scored.unlink(missing_ok=True)
    src.unlink(missing_ok=True)


def test_predict_batch_rejects_outside_project(client_with_artifact):
    r = client_with_artifact.post(
        "/v1/predict/batch",
        json={"path": "/etc/passwd", "write_csv": False},
    )
    assert r.status_code == 400


def test_predict_batch_missing_file(client_with_artifact):
    r = client_with_artifact.post(
        "/v1/predict/batch",
        json={"path": "data/uploads/no_such_batch_zzz.csv", "write_csv": False},
    )
    assert r.status_code == 404

"""G6: longitudinal events → feature build → score."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression

from utils.config import PROJECT_ROOT


def _events_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "patient_id": [1, 1, 2, 2, 3],
            "timestamp": [
                "2023-01-01",
                "2023-02-01",
                "2023-01-15",
                "2023-03-01",
                "2023-01-10",
            ],
            "glucose": [100.0, 110.0, 120.0, 130.0, 140.0],
            "blood_pressure": [120.0, 122.0, 130.0, 132.0, 140.0],
            "cholesterol": [180.0, 182.0, 200.0, 205.0, 220.0],
            "age": [40, 40, 55, 55, 70],
            "lab_value": [1.0, 1.1, 2.0, 2.1, 3.0],
            "vital_signs": [70.0, 72.0, 80.0, 81.0, 90.0],
            "icd_code": ["E11.9", "E11.9", "I10", "I10", "E78.5"],
            "label": [0, 0, 1, 1, 1],
        }
    )


def _artifact_from_events(events: pd.DataFrame):
    from inference.from_events import align_features_to_artifact, build_features_from_events

    feat = build_features_from_events(
        events,
        windows_days=(7, 30, 180),
        index_strategy="last_event",
    )
    cols = [c for c in feat.columns if c != "patient_id"]
    X = feat[cols].fillna(0.0)
    y = np.array([0 if pid in (1,) else 1 for pid in feat["patient_id"]])
    model = LogisticRegression(max_iter=200).fit(X.to_numpy(), y)
    art = {
        "model": model,
        "feature_columns": cols,
        "model_kind": "logreg",
        "calibrated": False,
        "feature_engineering": {
            "windows_days": [7, 30, 180],
            "index_strategy": "last_event",
            "feature_inclusive": True,
            "data_format": "longitudinal",
        },
        "input_stats": {
            c: {"median": float(X[c].median()), "mean": float(X[c].mean()), "p05": 0.0, "p95": 1.0}
            for c in cols
        },
    }
    # Sanity: align round-trip
    aligned = align_features_to_artifact(feat, art)
    assert list(aligned.columns) == ["patient_id"] + cols
    return art


def test_build_and_predict_from_events_unit():
    from inference.from_events import predict_from_events

    events = _events_df()
    art = _artifact_from_events(events)
    out = predict_from_events(events, art)
    assert out["n_patients"] == 3
    assert out["n_event_rows"] == 5
    assert len(out["rows"]) == 3
    assert out["feature_engineering_used"]["windows_days"] == [7, 30, 180]
    assert "patient_id" in out["rows"][0]
    assert "risk_probability" in out["rows"][0]


def test_build_features_requires_timestamp():
    from inference.from_events import build_features_from_events

    with pytest.raises(ValueError, match="patient_id and timestamp"):
        build_features_from_events(pd.DataFrame({"patient_id": [1], "glucose": [1.0]}))


def test_predict_from_events_api(tmp_path):
    from api.main import app, artifact_dep, get_artifact

    events = _events_df()
    art = _artifact_from_events(events)

    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    src = uploads / "from_events_unit.csv"
    events.to_csv(src, index=False)

    get_artifact.cache_clear()
    app.dependency_overrides[artifact_dep] = lambda: art
    try:
        client = TestClient(app)
        r = client.post(
            "/v1/predict/from-events",
            json={"path": "data/uploads/from_events_unit.csv", "write_csv": True},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert body["n_patients"] == 3
        assert body["scored_csv"].endswith("_from_events_scored.csv")
        assert (PROJECT_ROOT / body["scored_csv"]).is_file()
        (PROJECT_ROOT / body["scored_csv"]).unlink(missing_ok=True)
    finally:
        app.dependency_overrides.clear()
        get_artifact.cache_clear()
        src.unlink(missing_ok=True)

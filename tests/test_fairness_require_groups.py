"""G14: fairness job can hard-fail when groups are missing."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier

from api.jobs import JobRecord, run_fairness_job


def test_fairness_require_groups_raises(tmp_path, monkeypatch):
    cols = ["glucose", "bp"]  # no age-like column → skip unless groups_path
    X = pd.DataFrame(np.zeros((8, 2)), columns=cols)
    y = pd.Series([0, 1, 0, 1, 0, 1, 0, 1])
    model = DummyClassifier(strategy="prior").fit(X, y)
    art = {
        "model": model,
        "feature_columns": cols,
        "feature_engineering": {"data_format": "tabular"},
    }
    model_path = tmp_path / "fair_model.pkl"
    import joblib

    joblib.dump(art, model_path)
    monkeypatch.setattr("api.jobs.MODEL_PATH", model_path)
    monkeypatch.setattr(
        "training.reproduce_split.split_train_test_from_artifact",
        lambda _art: (X.copy(), X.copy(), y.copy(), y.copy(), None, None),
    )

    rec = JobRecord(id="t", kind="fairness")
    with pytest.raises(ValueError, match="require_groups"):
        run_fairness_job(rec, {"require_groups": True})


def test_fairness_skip_allowed_without_require(tmp_path, monkeypatch):
    cols = ["glucose", "bp"]
    X = pd.DataFrame(np.zeros((8, 2)), columns=cols)
    y = pd.Series([0, 1, 0, 1, 0, 1, 0, 1])
    model = DummyClassifier(strategy="prior").fit(X, y)
    art = {"model": model, "feature_columns": cols, "feature_engineering": {}}
    model_path = tmp_path / "fair_model2.pkl"
    import joblib

    joblib.dump(art, model_path)
    monkeypatch.setattr("api.jobs.MODEL_PATH", model_path)
    monkeypatch.setattr(
        "training.reproduce_split.split_train_test_from_artifact",
        lambda _art: (X.copy(), X.copy(), y.copy(), y.copy(), None, None),
    )
    reports = tmp_path / "reports"
    reports.mkdir()
    monkeypatch.setattr("api.jobs.REPORTS_DIR", reports)

    rec = JobRecord(id="t2", kind="fairness")
    run_fairness_job(rec, {"require_groups": False})
    assert rec.result.get("skipped") is True

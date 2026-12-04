"""G10: operator vs read-only API keys for shared lab servers."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client_roles(monkeypatch):
    monkeypatch.setenv("API_KEY", "op-secret")
    monkeypatch.setenv("API_KEY_READONLY", "view-secret")
    monkeypatch.delenv("EHR_REQUIRE_API_KEY", raising=False)
    from api.main import app, get_artifact
    from sklearn.dummy import DummyClassifier
    import numpy as np

    get_artifact.cache_clear()
    art = {
        "model": DummyClassifier(strategy="prior").fit(
            np.zeros((4, 1)), np.array([0, 1, 0, 1])
        ),
        "feature_columns": ["a"],
        "model_kind": "dummy",
        "calibrated": False,
        "feature_engineering": {},
        "feature_importance": {"a": 1.0},
        "shap_background": None,
    }
    from api.main import artifact_dep

    app.dependency_overrides[artifact_dep] = lambda: art
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        get_artifact.cache_clear()


def test_operator_can_mutate(client_roles: TestClient):
    r = client_roles.get("/v1/datasets", headers={"X-API-Key": "op-secret"})
    assert r.status_code == 200
    # mutation with operator key (idempotent delete missing)
    d = client_roles.delete(
        "/v1/datasets",
        params={"path": "data/uploads/no_such_lab_auth.csv"},
        headers={"X-API-Key": "op-secret"},
    )
    assert d.status_code == 200


def test_viewer_can_read_not_mutate(client_roles: TestClient):
    r = client_roles.get("/v1/datasets", headers={"X-API-Key": "view-secret"})
    assert r.status_code == 200
    d = client_roles.delete(
        "/v1/datasets",
        params={"path": "data/uploads/no_such_lab_auth.csv"},
        headers={"X-API-Key": "view-secret"},
    )
    assert d.status_code == 403


def test_missing_key_rejected_when_configured(client_roles: TestClient):
    r = client_roles.get("/v1/datasets")
    assert r.status_code == 401


def test_require_api_key_without_keys_configured(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("API_KEY_READONLY", raising=False)
    monkeypatch.setenv("EHR_REQUIRE_API_KEY", "1")
    from api.main import app, get_artifact

    get_artifact.cache_clear()
    try:
        r = TestClient(app).get("/v1/datasets")
        assert r.status_code == 503
        assert "not configured" in r.json()["detail"]
    finally:
        monkeypatch.delenv("EHR_REQUIRE_API_KEY", raising=False)
        get_artifact.cache_clear()

"""G12 job queue + G13 registry checksum / rollback."""

from __future__ import annotations

import time
from pathlib import Path

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.dummy import DummyClassifier

from utils.config import MODEL_PATH, PROJECT_ROOT, REPORTS_DIR


def _tiny_model(path: Path, label: float = 0.0):
    m = DummyClassifier(strategy="constant", constant=int(label)).fit(
        np.zeros((4, 1)), np.array([0, 1, 0, 1])
    )
    art = {
        "model": m,
        "feature_columns": ["a"],
        "model_kind": "dummy",
        "feature_engineering": {"windows_days": [30]},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(art, path)
    return art


def test_queue_two_light_jobs(monkeypatch):
    from api import jobs as jobs_mod

    monkeypatch.setenv("JOB_QUEUE_LIMIT", "10")
    done = []

    def work(rec):
        time.sleep(0.15)
        done.append(rec.id)

    a = jobs_mod.submit_job("drift", work)
    b = jobs_mod.submit_job("fairness", work)
    assert a.id != b.id
    deadline = time.time() + 5
    while time.time() < deadline and len(done) < 2:
        time.sleep(0.05)
    assert set(done) == {a.id, b.id}


def test_registry_promote_rollback(tmp_path, monkeypatch):
    from openhealth.registry import record_promotion, registry_status, rollback_active
    from training.manifest import sha256_file

    # Isolate registry + model path
    model_a = tmp_path / "model_a.pkl"
    model_b = tmp_path / "model_b.pkl"
    active = tmp_path / "active_model.pkl"
    _tiny_model(model_a, 0)
    _tiny_model(model_b, 1)
    joblib.dump(joblib.load(model_a), active)

    reg = tmp_path / "registry"
    monkeypatch.setattr("openhealth.registry.REGISTRY_DIR", reg)
    monkeypatch.setattr("openhealth.registry.REGISTRY_INDEX", reg / "registry.json")
    monkeypatch.setattr("openhealth.registry.ACTIVE_BACKUP", reg / "active_backup")
    monkeypatch.setattr("openhealth.registry.MODEL_PATH", active)
    monkeypatch.setattr("utils.config.MODEL_PATH", active)

    sha_b = sha256_file(model_b)
    entry = record_promotion(run_id="run_b", model_path=model_b, expected_sha256=sha_b)
    assert entry["sha256"] == sha_b
    # Simulate promote copy
    import shutil

    shutil.copy2(model_b, active)
    st = registry_status()
    assert st["can_rollback"] is True
    assert st["active_run_id"] == "run_b"

    out = rollback_active()
    assert Path(active).is_file()
    assert out["sha256"] == sha256_file(active)


def test_registry_checksum_mismatch(tmp_path, monkeypatch):
    from openhealth.registry import record_promotion

    model = tmp_path / "m.pkl"
    _tiny_model(model)
    reg = tmp_path / "registry"
    monkeypatch.setattr("openhealth.registry.REGISTRY_DIR", reg)
    monkeypatch.setattr("openhealth.registry.REGISTRY_INDEX", reg / "registry.json")
    monkeypatch.setattr("openhealth.registry.ACTIVE_BACKUP", reg / "active_backup")
    monkeypatch.setattr("openhealth.registry.MODEL_PATH", tmp_path / "missing.pkl")

    with pytest.raises(ValueError, match="Checksum mismatch"):
        record_promotion(run_id="x", model_path=model, expected_sha256="deadbeef" * 8)


def test_registry_api(client: TestClient):
    r = client.get("/v1/registry")
    assert r.status_code == 200
    assert "live_sha256" in r.json() or "model_file_present" in r.json()

"""G8: large extracts via server-side from-path + configurable upload ceiling."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from utils.config import PROJECT_ROOT


def test_max_upload_bytes_env(monkeypatch):
    from api.data_io import max_upload_bytes

    monkeypatch.setenv("MAX_UPLOAD_BYTES", "1048576")
    assert max_upload_bytes() == 1_048_576
    monkeypatch.delenv("MAX_UPLOAD_BYTES", raising=False)
    monkeypatch.setenv("MAX_BODY_BYTES", "2048")
    assert max_upload_bytes() == 2048


def test_register_local_dataset_copy(tmp_path):
    from api.data_io import register_local_dataset

    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    src = uploads / "from_path_src_unit.csv"
    src.write_text(
        "patient_id,timestamp,label\n1,2020-01-01,0\n2,2020-01-02,1\n",
        encoding="utf-8",
    )
    meta = register_local_dataset(
        "data/uploads/from_path_src_unit.csv",
        copy_to_uploads=True,
        name="from_path_copied_unit.csv",
    )
    assert meta["source_type"] == "local_copy"
    dest = PROJECT_ROOT / meta["path"]
    assert dest.is_file()
    assert dest.name == "from_path_copied_unit.csv"
    src.unlink(missing_ok=True)
    dest.unlink(missing_ok=True)


def test_from_path_api_inplace(client: TestClient):
    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    src = uploads / "from_path_inplace_unit.csv"
    src.write_text(
        "patient_id,timestamp,label,glucose\n1,2020-01-01,0,100\n",
        encoding="utf-8",
    )
    r = client.post(
        "/v1/datasets/from-path",
        json={
            "path": "data/uploads/from_path_inplace_unit.csv",
            "copy_to_uploads": False,
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source_type"] == "local_inplace"
    assert body["path"] == "data/uploads/from_path_inplace_unit.csv"
    src.unlink(missing_ok=True)


def test_from_path_rejects_outside(client: TestClient):
    r = client.post(
        "/v1/datasets/from-path",
        json={"path": "/etc/passwd", "copy_to_uploads": False},
    )
    assert r.status_code == 400


def test_upload_limit_message(monkeypatch, client: TestClient):
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "10")
    # Tiny limit — even a small CSV should fail with from-path guidance.
    files = {
        "file": ("tiny.csv", b"patient_id,label\n1,0\n", "text/csv"),
    }
    r = client.post("/v1/datasets/upload", files=files)
    assert r.status_code == 400
    assert "from-path" in r.json()["detail"]

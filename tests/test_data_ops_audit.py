"""G11: reviewable data-ops audit trail."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from utils.config import PROJECT_ROOT, REPORTS_DIR


def test_delete_and_register_appear_in_audit(client: TestClient):
    from openhealth.data_audit import AUDIT_PATH, recent_data_audit

    uploads = PROJECT_ROOT / "data" / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    src = uploads / "audit_trail_unit.csv"
    src.write_text(
        "patient_id,timestamp,label\n1,2020-01-01,0\n",
        encoding="utf-8",
    )

    r = client.post(
        "/v1/datasets/from-path",
        json={"path": "data/uploads/audit_trail_unit.csv", "copy_to_uploads": True, "name": "audit_copied.csv"},
    )
    assert r.status_code == 200, r.text

    copied = PROJECT_ROOT / "data" / "uploads" / "audit_copied.csv"
    assert copied.is_file()

    d = client.delete("/v1/datasets", params={"path": "data/uploads/audit_copied.csv"})
    assert d.status_code == 200, d.text

    entries = recent_data_audit(limit=50)
    kinds = {e["kind"] for e in entries[-10:]}
    assert "dataset_registered" in kinds
    assert "dataset_deleted" in kinds

    api = client.get("/v1/audit/data-ops", params={"limit": 20})
    assert api.status_code == 200
    body = api.json()
    assert body["path"] == "reports/data_ops_audit.jsonl"
    assert any(e["kind"] == "dataset_deleted" for e in body["entries"])

    src.unlink(missing_ok=True)
    assert AUDIT_PATH.is_file() or (REPORTS_DIR / "data_ops_audit.jsonl").is_file()


def test_actor_from_api_key_stable():
    from openhealth.data_audit import actor_from_api_key

    assert actor_from_api_key(None) == "anonymous"
    a = actor_from_api_key("secret-one")
    b = actor_from_api_key("secret-one")
    assert a == b
    assert a.startswith("key:")
    assert actor_from_api_key("other") != a

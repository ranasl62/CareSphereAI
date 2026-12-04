"""G7: adapter validation reports, fixtures, strict mode."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from openhealth.adapters import (
    fhir_bundle_to_longitudinal,
    import_fhir_payload,
    import_omop_payload,
    omop_tables_to_longitudinal,
)
from utils.config import PROJECT_ROOT

FIXTURES = PROJECT_ROOT / "data" / "demo" / "fixtures"


def test_omop_fixture_file_imports_with_validation():
    payload = json.loads((FIXTURES / "omop_minimal.json").read_text(encoding="utf-8"))
    meta = import_omop_payload(payload, name="omop_fixture_unit.csv")
    assert meta["source_type"] == "omop"
    assert meta["n_rows"] == 3
    assert meta["validation"]["n_output_rows"] == 3
    assert meta["validation"]["dropped_rows"] == 0
    Path(PROJECT_ROOT / meta["path"]).unlink(missing_ok=True)


def test_fhir_fixture_reports_skipped_encounter():
    bundle = json.loads((FIXTURES / "fhir_minimal_bundle.json").read_text(encoding="utf-8"))
    df = fhir_bundle_to_longitudinal(bundle)
    val = df.attrs["validation"]
    assert val["n_output_rows"] == 2
    assert val["skipped_resource_types"].get("Encounter") == 1
    assert any("Encounter" in w for w in val["warnings"])
    assert int(df.loc[df["patient_id"] == "p102", "label"].iloc[0]) == 1


def test_omop_drops_unknown_person_with_warning():
    person = pd.DataFrame([{"person_id": 1, "year_of_birth": 1980}])
    meas = pd.DataFrame(
        [
            {"person_id": 1, "measurement_date": "2020-01-01", "value_as_number": 100},
            {"person_id": 99, "measurement_date": "2020-01-01", "value_as_number": 200},
        ]
    )
    df = omop_tables_to_longitudinal(person, meas)
    assert len(df) == 1
    assert df.attrs["validation"]["dropped_rows"] == 1


def test_omop_strict_fails_on_dropped_rows():
    person = pd.DataFrame([{"person_id": 1}])
    meas = pd.DataFrame(
        [
            {"person_id": 1, "measurement_date": "2020-01-01", "value_as_number": 100},
            {"person_id": 99, "measurement_date": "2020-01-01", "value_as_number": 200},
        ]
    )
    with pytest.raises(ValueError, match="strict"):
        omop_tables_to_longitudinal(person, meas, strict=True)


def test_fhir_strict_missing_value():
    bundle = {
        "resourceType": "Bundle",
        "entry": [
            {
                "resource": {
                    "resourceType": "Observation",
                    "subject": {"reference": "Patient/x"},
                    "effectiveDateTime": "2021-01-01",
                }
            }
        ],
    }
    with pytest.raises(ValueError, match="strict"):
        fhir_bundle_to_longitudinal(bundle, strict=True)


def test_fhir_api_returns_validation(client: TestClient):
    bundle = json.loads((FIXTURES / "fhir_minimal_bundle.json").read_text(encoding="utf-8"))
    r = client.post(
        "/v1/datasets/from-fhir",
        json={"bundle": bundle, "name": "fhir_val_api.csv"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["validation"]["skipped_resource_types"]["Encounter"] == 1
    Path(PROJECT_ROOT / body["path"]).unlink(missing_ok=True)

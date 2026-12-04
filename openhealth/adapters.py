"""OMOP + FHIR adapters → canonical longitudinal CSV (with validation reports)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from api.data_io import _save_dataframe


def _empty_validation() -> dict[str, Any]:
    return {
        "errors": [],
        "warnings": [],
        "dropped_rows": 0,
        "skipped_resource_types": {},
        "n_input_rows": 0,
        "n_output_rows": 0,
    }


def omop_tables_to_longitudinal(
    person: pd.DataFrame,
    measurement: pd.DataFrame | None = None,
    condition: pd.DataFrame | None = None,
    *,
    strict: bool = False,
) -> pd.DataFrame:
    """
    Minimal OMOP subset → longitudinal frame.

    Validation detail is attached at ``df.attrs['validation']``.

    person: person_id [, year_of_birth]
    measurement: person_id, measurement_datetime|measurement_date, value_as_number
    condition: person_id, condition_start_date [, condition_concept_id]
    """
    report = _empty_validation()
    if person is None or len(person) == 0:
        raise ValueError("OMOP person table is required and must be non-empty")
    if "person_id" not in person.columns:
        raise ValueError(
            "OMOP person table requires person_id "
            f"(got columns: {list(person.columns)[:12]})"
        )

    known_pids = set(person["person_id"].tolist())
    ages: dict[Any, Any] = {}
    if "year_of_birth" in person.columns:
        ages = dict(zip(person["person_id"], person["year_of_birth"]))
    else:
        report["warnings"].append("person.year_of_birth missing — age will be null")

    rows: list[dict[str, Any]] = []

    if measurement is not None and len(measurement):
        report["n_input_rows"] += int(len(measurement))
        if "person_id" not in measurement.columns:
            raise ValueError(
                "OMOP measurement requires person_id "
                f"(got columns: {list(measurement.columns)[:12]})"
            )
        ts_col = (
            "measurement_datetime"
            if "measurement_datetime" in measurement.columns
            else "measurement_date"
        )
        if ts_col not in measurement.columns:
            raise ValueError(
                "measurement needs measurement_datetime or measurement_date "
                f"(got columns: {list(measurement.columns)[:12]})"
            )
        if "value_as_number" not in measurement.columns:
            msg = "measurement.value_as_number missing — lab_value/glucose will be null"
            report["warnings"].append(msg)
            if strict:
                raise ValueError(msg)

        for _, r in measurement.iterrows():
            pid = r["person_id"]
            if pid not in known_pids:
                report["dropped_rows"] += 1
                report["warnings"].append(
                    f"dropped measurement for unknown person_id={pid!r}"
                )
                continue
            if pd.isna(r[ts_col]):
                report["dropped_rows"] += 1
                report["warnings"].append(
                    f"dropped measurement with null timestamp for person_id={pid!r}"
                )
                continue
            yob = ages.get(pid)
            age = None
            if yob is not None and pd.notna(r[ts_col]):
                try:
                    age = int(str(r[ts_col])[:4]) - int(yob)
                except Exception:
                    age = None
            val = r.get("value_as_number") if "value_as_number" in measurement.columns else None
            rows.append(
                {
                    "patient_id": pid,
                    "timestamp": r[ts_col],
                    "lab_value": val,
                    "glucose": val,
                    "age": age,
                    "label": 0,
                }
            )

    if condition is not None and len(condition):
        report["n_input_rows"] += int(len(condition))
        if "person_id" not in condition.columns:
            raise ValueError(
                "OMOP condition requires person_id "
                f"(got columns: {list(condition.columns)[:12]})"
            )
        if "condition_start_date" not in condition.columns:
            raise ValueError(
                "OMOP condition requires condition_start_date "
                f"(got columns: {list(condition.columns)[:12]})"
            )
        if not rows:
            for _, r in condition.iterrows():
                pid = r["person_id"]
                if pid not in known_pids:
                    report["dropped_rows"] += 1
                    report["warnings"].append(
                        f"dropped condition for unknown person_id={pid!r}"
                    )
                    continue
                if pd.isna(r["condition_start_date"]):
                    report["dropped_rows"] += 1
                    continue
                rows.append(
                    {
                        "patient_id": pid,
                        "timestamp": r["condition_start_date"],
                        "icd_code": r.get("condition_concept_id"),
                        "label": 1,
                        "age": None,
                    }
                )
        else:
            cond_pids = set(condition["person_id"].tolist())
            unknown = cond_pids - known_pids
            for pid in sorted(unknown, key=lambda x: str(x)):
                report["warnings"].append(
                    f"condition references unknown person_id={pid!r} (ignored for labels)"
                )
            for row in rows:
                if row["patient_id"] in cond_pids:
                    row["label"] = 1

    if not rows:
        raise ValueError(
            "OMOP import produced no rows — provide measurement and/or condition "
            "with valid person_id + timestamps"
        )
    report["n_output_rows"] = len(rows)
    if report["dropped_rows"] and strict:
        raise ValueError(
            f"OMOP strict mode: dropped {report['dropped_rows']} rows — "
            + "; ".join(report["warnings"][:3])
        )
    # Cap warning list for API payloads
    if len(report["warnings"]) > 50:
        extra = len(report["warnings"]) - 50
        report["warnings"] = report["warnings"][:50] + [f"...and {extra} more warnings"]
    out = pd.DataFrame(rows)
    out.attrs["validation"] = report
    return out


def fhir_bundle_to_longitudinal(
    bundle: dict[str, Any] | list[Any],
    *,
    strict: bool = False,
) -> pd.DataFrame:
    """Patient + Observation (+ Condition) → longitudinal CSV schema.

    Validation detail is attached at ``df.attrs['validation']``.
    """
    report = _empty_validation()
    if isinstance(bundle, list):
        resources = bundle
    elif isinstance(bundle, dict) and bundle.get("resourceType") == "Bundle":
        resources = [
            (e.get("resource") or e) if isinstance(e, dict) else e
            for e in bundle.get("entry") or []
        ]
    elif isinstance(bundle, dict) and "resourceType" in bundle:
        resources = [bundle]
    else:
        raise ValueError(
            "Expected FHIR Bundle, resource, or list of resources "
            f"(got keys={list(bundle)[:8] if isinstance(bundle, dict) else type(bundle).__name__})"
        )

    patients: dict[str, dict] = {}
    observations: list[dict] = []
    conditions: list[dict] = []
    for res in resources:
        if not isinstance(res, dict):
            report["dropped_rows"] += 1
            report["warnings"].append("skipped non-object bundle entry")
            continue
        rt = res.get("resourceType")
        if rt == "Patient":
            pid = res.get("id") or "unknown"
            patients[str(pid)] = res
        elif rt == "Observation":
            observations.append(res)
        elif rt == "Condition":
            conditions.append(res)
        elif rt:
            skipped = report["skipped_resource_types"]
            skipped[rt] = int(skipped.get(rt, 0)) + 1
        else:
            report["warnings"].append("skipped resource without resourceType")

    if report["skipped_resource_types"]:
        kinds = ", ".join(
            f"{k}×{v}" for k, v in sorted(report["skipped_resource_types"].items())
        )
        report["warnings"].append(
            f"ignored unsupported FHIR resource types: {kinds} "
            "(adapter maps Patient/Observation/Condition only)"
        )

    report["n_input_rows"] = len(observations) + len(conditions) + len(patients)

    cond_subjects: set[str] = set()
    for c in conditions:
        sub = (c.get("subject") or {}).get("reference", "")
        if "/" in sub:
            cond_subjects.add(sub.split("/")[-1])
        elif sub:
            cond_subjects.add(sub)
        else:
            report["warnings"].append("Condition missing subject.reference")

    rows: list[dict[str, Any]] = []
    for obs in observations:
        sub = (obs.get("subject") or {}).get("reference", "")
        if not sub:
            report["dropped_rows"] += 1
            report["warnings"].append("dropped Observation without subject.reference")
            continue
        pid = sub.split("/")[-1] if "/" in sub else sub
        ts = obs.get("effectiveDateTime") or obs.get("issued")
        if not ts:
            report["dropped_rows"] += 1
            report["warnings"].append(
                f"dropped Observation for patient_id={pid!r} without effectiveDateTime/issued"
            )
            continue
        val = None
        vq = obs.get("valueQuantity") or {}
        if "value" in vq:
            val = vq["value"]
        else:
            report["warnings"].append(
                f"Observation for patient_id={pid!r} has no valueQuantity.value"
            )
            if strict:
                raise ValueError(
                    f"Observation for patient_id={pid!r} missing valueQuantity.value (strict)"
                )
        rows.append(
            {
                "patient_id": pid,
                "timestamp": ts,
                "lab_value": val,
                "glucose": val,
                "age": None,
                "label": 1 if pid in cond_subjects else 0,
            }
        )

    if not rows and patients:
        report["warnings"].append(
            "no Observation resources — emitting Patient stubs with placeholder timestamp"
        )
        for pid in patients:
            rows.append(
                {
                    "patient_id": pid,
                    "timestamp": "1970-01-01",
                    "label": 1 if pid in cond_subjects else 0,
                }
            )
    if not rows:
        raise ValueError(
            "FHIR import produced no Observation/Patient rows — need Observation "
            "(with subject + time) and/or Patient resources"
        )
    report["n_output_rows"] = len(rows)
    if len(report["warnings"]) > 50:
        extra = len(report["warnings"]) - 50
        report["warnings"] = report["warnings"][:50] + [f"...and {extra} more warnings"]
    out = pd.DataFrame(rows)
    out.attrs["validation"] = report
    return out


def import_omop_payload(
    payload: dict[str, Any],
    name: str = "omop_import.csv",
    *,
    strict: bool = False,
) -> dict[str, Any]:
    person = pd.DataFrame(payload.get("person") or [])
    measurement = (
        pd.DataFrame(payload.get("measurement") or [])
        if payload.get("measurement")
        else None
    )
    condition = pd.DataFrame(
        payload.get("condition_occurrence") or payload.get("condition") or []
    )
    if condition is not None and len(condition) == 0:
        condition = None
    df = omop_tables_to_longitudinal(person, measurement, condition, strict=strict)
    meta = _save_dataframe(df, name)
    meta["source_type"] = "omop"
    meta["validation"] = dict(df.attrs.get("validation") or {})
    return meta


def import_fhir_payload(
    payload: dict[str, Any] | list[Any],
    name: str = "fhir_import.csv",
    *,
    strict: bool = False,
) -> dict[str, Any]:
    # Accept either raw bundle or {"bundle": ...} wrappers from older clients.
    if (
        isinstance(payload, dict)
        and "bundle" in payload
        and "resourceType" not in payload
    ):
        payload = payload["bundle"]
    df = fhir_bundle_to_longitudinal(payload, strict=strict)
    meta = _save_dataframe(df, name)
    meta["source_type"] = "fhir"
    meta["validation"] = dict(df.attrs.get("validation") or {})
    return meta


def load_fhir_file(path: Path) -> dict[str, Any] | list[Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".ndjson":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)

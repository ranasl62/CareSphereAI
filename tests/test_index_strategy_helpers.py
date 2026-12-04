"""Cover researcher_routes index-strategy helpers (CSV header edge paths)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import HTTPException


def test_csv_header_columns_success_and_error(tmp_path: Path):
    from api.researcher_routes import _csv_header_columns

    csv = tmp_path / "ok.csv"
    csv.write_text("patient_id,index_time,label\n1,2020-01-01,0\n", encoding="utf-8")
    cols = _csv_header_columns(csv)
    assert cols is not None
    assert "index_time" in cols

    with patch("pandas.read_csv", side_effect=OSError("boom")):
        assert _csv_header_columns(csv) is None


def test_reconcile_and_validate_index_helpers(tmp_path: Path):
    from api.researcher_routes import (
        _reconcile_merged_column_strategy,
        _validate_index_column_or_clear,
    )

    csv = tmp_path / "demo.csv"
    csv.write_text("patient_id,timestamp,label\n1,2020-01-01,0\n", encoding="utf-8")

    params = {"index_strategy": "column", "index_time_col": "index_time"}
    _reconcile_merged_column_strategy(params, csv, explicit_column=False)
    assert params["index_strategy"] == "last_event"
    assert params["index_time_col"] is None

    params2 = {"index_strategy": "last_event"}
    _reconcile_merged_column_strategy(params2, csv, explicit_column=False)
    assert params2["index_strategy"] == "last_event"

    params3 = {"index_strategy": "column", "index_time_col": "index_time"}
    _reconcile_merged_column_strategy(params3, csv, explicit_column=True)
    assert params3["index_strategy"] == "column"

    with patch("api.researcher_routes._csv_header_columns", return_value=None):
        params4 = {"index_strategy": "column", "index_time_col": "index_time"}
        _reconcile_merged_column_strategy(params4, csv, explicit_column=False)
        assert params4["index_strategy"] == "column"
        _validate_index_column_or_clear(params4, csv)

    good = tmp_path / "with_index.csv"
    good.write_text("patient_id,index_time,label\n1,2020-01-01,0\n", encoding="utf-8")
    params5 = {"index_strategy": "column", "index_time_col": None}
    _validate_index_column_or_clear(params5, good)
    assert params5["index_time_col"] == "index_time"

    params6 = {"index_strategy": "last_event", "index_time_col": "missing_col"}
    _validate_index_column_or_clear(params6, good)
    assert params6["index_time_col"] is None

    with pytest.raises(HTTPException):
        _validate_index_column_or_clear(
            {"index_strategy": "column", "index_time_col": "nope"},
            good,
        )


def test_hpo_route_temporal_split_clears_patient_split():
    """POST /v1/jobs/hpo with temporal_split forces split_by_patient=False."""
    from fastapi.testclient import TestClient

    from api.jobs import JobRecord
    from api.main import app

    captured: dict = {}

    with patch("api.researcher_routes.run_hpo_job") as rh:

        def _submit(kind, fn):
            rec = JobRecord(id="hpo_tmp", kind=kind, status="queued")
            fn(rec)
            captured["kind"] = kind
            captured["params"] = rh.call_args.args[1]
            return rec

        with patch("api.researcher_routes.submit_job", side_effect=_submit):
            r = TestClient(app).post(
                "/v1/jobs/hpo",
                json={
                    "data_path": "data/demo/ehr_data.csv",
                    "data_format": "longitudinal",
                    "model_kind": "logreg",
                    "temporal_split": True,
                    "split_by_patient": True,
                    "force": True,
                    "max_trials": 1,
                },
            )
    assert r.status_code == 200
    assert captured["kind"] == "hpo"
    assert captured["params"]["temporal_split"] is True
    assert captured["params"]["split_by_patient"] is False

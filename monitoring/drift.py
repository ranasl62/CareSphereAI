"""Train-vs-new cohort drift report (PSI on scores + optional feature PSI)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from monitoring.psi import psi


def _band(value: float) -> str:
    if np.isnan(value):
        return "unknown"
    if value < 0.1:
        return "stable"
    if value < 0.25:
        return "watch"
    return "investigate"


def score_column_or_predict(
    df: pd.DataFrame,
    artifact: dict[str, Any],
    *,
    score_column: str | None = "risk_probability",
) -> np.ndarray:
    """Use an existing score column when present; otherwise score feature columns."""
    if score_column and score_column in df.columns:
        s = pd.to_numeric(df[score_column], errors="coerce")
        if s.isna().any():
            raise ValueError(f"Non-numeric values in score column {score_column!r}")
        return s.to_numpy(dtype=float)

    from inference.predict import predict_dataframe

    out = predict_dataframe(df, artifact, id_column=None)
    return np.asarray([row["risk_probability"] for row in out["rows"]], dtype=float)


def feature_psi_table(
    ref: pd.DataFrame,
    cur: pd.DataFrame,
    columns: list[str],
    *,
    n_bins: int = 10,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for col in columns:
        if col not in ref.columns or col not in cur.columns:
            continue
        r = pd.to_numeric(ref[col], errors="coerce").dropna().to_numpy(dtype=float)
        c = pd.to_numeric(cur[col], errors="coerce").dropna().to_numpy(dtype=float)
        if len(r) < 2 or len(c) < 2:
            continue
        val = float(psi(r, c, n_bins=n_bins))
        rows.append({"feature": col, "psi": val, "band": _band(val)})
    rows.sort(key=lambda x: (-(x["psi"] if not np.isnan(x["psi"]) else -1), x["feature"]))
    return rows


def build_drift_report(
    *,
    reference_scores: np.ndarray,
    current_scores: np.ndarray,
    feature_psi: list[dict[str, Any]] | None = None,
    meta: dict[str, Any] | None = None,
    n_bins: int = 10,
) -> dict[str, Any]:
    score_psi = float(psi(reference_scores, current_scores, n_bins=n_bins))
    return {
        "present": True,
        "score_psi": score_psi,
        "score_psi_band": _band(score_psi),
        "n_reference": int(len(reference_scores)),
        "n_current": int(len(current_scores)),
        "reference_mean_score": float(np.mean(reference_scores)),
        "current_mean_score": float(np.mean(current_scores)),
        "feature_psi": feature_psi or [],
        "rule_of_thumb": {
            "stable": "<0.1",
            "watch": "0.1–0.25",
            "investigate": ">0.25",
        },
        "note": (
            "Research monitoring only — not a clinical alert. "
            "Compare training/reference scores to a new cohort extract."
        ),
        "meta": meta or {},
    }


def write_drift_report(report: dict[str, Any], path: Path) -> Path:
    import json

    from utils.json_safe import json_safe

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(json_safe(report), indent=2), encoding="utf-8")
    return path

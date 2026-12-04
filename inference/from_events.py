"""Build model features from longitudinal event CSVs (label-free scoring path)."""

from __future__ import annotations

from typing import Any

import pandas as pd

from feature_engineering.cohort_integrity import coerce_index_params, resolve_index_times
from feature_engineering.multi_window import merge_multi_window_features
from feature_engineering.time_window_features import create_time_window_features
from inference.predict import predict_dataframe
from preprocessing.cleaning import clean_longitudinal_ehr


def _fe_params_from_artifact(artifact: dict[str, Any]) -> dict[str, Any]:
    fe = artifact.get("feature_engineering") or {}
    windows = fe.get("windows_days")
    if windows:
        windows_days = tuple(int(x) for x in windows)
        window_days = int(windows_days[-1])
    else:
        windows_days = None
        window_days = int(fe.get("window_days") or 180)
    return {
        "windows_days": windows_days,
        "window_days": window_days,
        "index_strategy": str(fe.get("index_strategy") or "last_event"),
        "index_time_col": fe.get("index_time_col"),
        "feature_inclusive": bool(fe.get("feature_inclusive", True)),
        "horizon_days": fe.get("horizon_days"),
    }


def build_features_from_events(
    df: pd.DataFrame,
    *,
    windows_days: tuple[int, ...] | None = None,
    window_days: int = 180,
    index_strategy: str = "last_event",
    index_time_col: str | None = None,
    feature_inclusive: bool = True,
    horizon_days: int | None = None,
) -> pd.DataFrame:
    """Patient-level feature frame from event rows (no label required)."""
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a pandas DataFrame")
    if df.empty:
        raise ValueError("events dataframe is empty")
    if "patient_id" not in df.columns or "timestamp" not in df.columns:
        raise ValueError("longitudinal events require patient_id and timestamp columns")

    cleaned = clean_longitudinal_ehr(df)
    strategy, index_time_col = coerce_index_params(
        cleaned,
        index_strategy=index_strategy,
        index_time_col=index_time_col,
        horizon_days=horizon_days,
    )
    index_times = resolve_index_times(
        cleaned,
        patient_col="patient_id",
        time_col="timestamp",
        index_time_col=index_time_col,
        index_strategy=strategy,
    )

    feat_df = cleaned
    if horizon_days is not None:
        from feature_engineering.cohort_integrity import truncate_events_to_index

        feat_df = truncate_events_to_index(
            cleaned,
            index_times,
            patient_col="patient_id",
            time_col="timestamp",
            inclusive=feature_inclusive,
        )

    if windows_days:
        feat = merge_multi_window_features(
            feat_df,
            windows_days=windows_days,
            patient_col="patient_id",
            time_col="timestamp",
            index_times=index_times,
            inclusive=feature_inclusive,
        )
    else:
        feat = create_time_window_features(
            feat_df,
            window_days=window_days,
            index_times=index_times,
            inclusive=feature_inclusive,
        )

    if feat.empty:
        raise ValueError("No patient features could be built from the event table")
    return feat


def align_features_to_artifact(
    feat: pd.DataFrame,
    artifact: dict[str, Any],
) -> pd.DataFrame:
    """Ensure columns match ``artifact['feature_columns']``; fill missing from train stats."""
    cols = [str(c) for c in artifact["feature_columns"]]
    stats = artifact.get("input_stats") or {}
    out = feat.copy()
    for c in cols:
        if c not in out.columns:
            fill = 0.0
            if isinstance(stats.get(c), dict) and "median" in stats[c]:
                fill = float(stats[c]["median"])
            out[c] = fill
    keep = ["patient_id"] + cols if "patient_id" in out.columns else cols
    aligned = out[keep].copy()
    for c in cols:
        aligned[c] = pd.to_numeric(aligned[c], errors="coerce")
        if aligned[c].isna().any():
            fill = 0.0
            if isinstance(stats.get(c), dict) and "median" in stats[c]:
                fill = float(stats[c]["median"])
            aligned[c] = aligned[c].fillna(fill)
    return aligned


def predict_from_events(
    df: pd.DataFrame,
    artifact: dict[str, Any],
    *,
    max_rows: int = 50_000,
    fe_overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Events → features (artifact FE meta) → scores."""
    params = _fe_params_from_artifact(artifact)
    if fe_overrides:
        for k, v in fe_overrides.items():
            if v is not None:
                params[k] = v
    if params.get("windows_days") is not None and not isinstance(
        params["windows_days"], tuple
    ):
        params["windows_days"] = tuple(int(x) for x in params["windows_days"])

    feat = build_features_from_events(
        df,
        windows_days=params.get("windows_days"),
        window_days=int(params.get("window_days") or 180),
        index_strategy=str(params.get("index_strategy") or "last_event"),
        index_time_col=params.get("index_time_col"),
        feature_inclusive=bool(params.get("feature_inclusive", True)),
        horizon_days=params.get("horizon_days"),
    )
    aligned = align_features_to_artifact(feat, artifact)
    scored = predict_dataframe(
        aligned,
        artifact,
        id_column="patient_id" if "patient_id" in aligned.columns else None,
        max_rows=max_rows,
    )
    scored["feature_engineering_used"] = {
        "windows_days": list(params["windows_days"]) if params.get("windows_days") else None,
        "window_days": params.get("window_days"),
        "index_strategy": params.get("index_strategy"),
        "index_time_col": params.get("index_time_col"),
        "feature_inclusive": params.get("feature_inclusive"),
        "horizon_days": params.get("horizon_days"),
    }
    scored["n_event_rows"] = int(len(df))
    scored["n_patients"] = int(scored["n_rows"])
    return scored

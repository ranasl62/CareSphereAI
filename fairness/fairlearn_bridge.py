"""Optional Fairlearn bridge for richer group fairness reporting.

Falls back to built-in metrics when fairlearn is not installed.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from fairness.bias_metrics import (
    binary_rates_by_group,
    demographic_parity_difference,
    subgroup_metrics_table,
)


def fairlearn_available() -> bool:
    try:
        import fairlearn.metrics  # noqa: F401

        return True
    except Exception:
        return False


def build_fairness_report(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray,
    group: np.ndarray,
    *,
    group_column: str = "group",
) -> dict[str, Any]:
    """Unified fairness report with optional Fairlearn MetricFrame summary."""
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    group = np.asarray(group)

    table = subgroup_metrics_table(y_true, y_pred, y_prob, group)
    rates = binary_rates_by_group(y_true, y_pred, group)
    dpd = demographic_parity_difference(y_pred, group)
    out: dict[str, Any] = {
        "backend": "builtin",
        "group_column": group_column,
        "demographic_parity_difference": float(dpd) if dpd == dpd else None,
        "subgroup_table": table.to_dict(orient="records"),
        "tpr_fpr_by_group": rates.to_dict(orient="records"),
        "n_scored": int(len(y_true)),
    }

    if not fairlearn_available():
        out["fairlearn"] = None
        out["note"] = "Install optional extra: pip install 'ehr-risk-framework[fairness]'"
        return out

    from fairlearn.metrics import MetricFrame, false_positive_rate, selection_rate, true_positive_rate
    from sklearn.metrics import accuracy_score

    frame = MetricFrame(
        metrics={
            "accuracy": accuracy_score,
            "selection_rate": selection_rate,
            "tpr": true_positive_rate,
            "fpr": false_positive_rate,
        },
        y_true=y_true,
        y_pred=y_pred,
        sensitive_features=group,
    )
    by_group = frame.by_group.reset_index()
    by_group = by_group.rename(columns={"sensitive_feature_0": "group"})
    if "group" not in by_group.columns and len(by_group.columns):
        # fairlearn may name the index column differently across versions
        first = by_group.columns[0]
        by_group = by_group.rename(columns={first: "group"})
    out["backend"] = "fairlearn"
    out["fairlearn"] = {
        "overall": {k: float(v) for k, v in dict(frame.overall).items()},
        "difference": {k: float(v) for k, v in dict(frame.difference()).items()},
        "by_group": by_group.to_dict(orient="records"),
    }
    out["note"] = None
    return out


def group_calibration_table(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    group: np.ndarray,
) -> pd.DataFrame:
    """Per-group mean outcome vs mean predicted probability (calibration gap)."""
    y_true = np.asarray(y_true).astype(float)
    y_prob = np.asarray(y_prob).astype(float)
    group = np.asarray(group)
    rows = []
    for g in np.unique(group):
        m = group == g
        if m.sum() == 0:
            continue
        yt = y_true[m]
        pr = y_prob[m]
        rows.append(
            {
                "group": g,
                "n": int(m.sum()),
                "mean_outcome": float(yt.mean()),
                "mean_predicted": float(pr.mean()),
                "calibration_gap": float(pr.mean() - yt.mean()),
            }
        )
    return pd.DataFrame(rows)

"""Tabular noise stress tests for research models (demo / synthetic features)."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import brier_score_loss, roc_auc_score


def _safe_auc(y_true: np.ndarray, y_prob: np.ndarray) -> float | None:
    y_true = np.asarray(y_true).astype(int)
    if len(np.unique(y_true)) < 2:
        return None
    return float(roc_auc_score(y_true, y_prob))


def tabular_noise_stress_test(
    model: Any,
    X: np.ndarray,
    y: np.ndarray,
    *,
    noise_std: float = 0.1,
    n_repeats: int = 5,
    random_state: int = 0,
    feature_drop_frac: float = 0.1,
) -> dict[str, Any]:
    """
    Measure ROC-AUC / Brier degradation under Gaussian noise and random feature drops.

    Educational robustness check — not adversarial red-teaming.
    """
    X = np.asarray(X, dtype=float)
    y = np.asarray(y).astype(int)
    if X.ndim != 2 or len(X) != len(y):
        raise ValueError("X must be 2D and aligned with y")
    if n_repeats < 1:
        raise ValueError("n_repeats must be >= 1")

    base_prob = model.predict_proba(X)[:, 1]
    base = {
        "roc_auc": _safe_auc(y, base_prob),
        "brier": float(brier_score_loss(y, base_prob)),
    }

    rng = np.random.default_rng(random_state)
    noise_aucs: list[float] = []
    noise_briers: list[float] = []
    drop_aucs: list[float] = []
    drop_briers: list[float] = []
    n_features = X.shape[1]
    n_drop = max(1, int(round(n_features * feature_drop_frac))) if n_features else 0

    for _ in range(n_repeats):
        noisy = X + rng.normal(0.0, noise_std, size=X.shape)
        p_noise = model.predict_proba(noisy)[:, 1]
        auc_n = _safe_auc(y, p_noise)
        if auc_n is not None:
            noise_aucs.append(auc_n)
        noise_briers.append(float(brier_score_loss(y, p_noise)))

        X_drop = X.copy()
        if n_drop and n_features:
            cols = rng.choice(n_features, size=min(n_drop, n_features), replace=False)
            X_drop[:, cols] = 0.0
        p_drop = model.predict_proba(X_drop)[:, 1]
        auc_d = _safe_auc(y, p_drop)
        if auc_d is not None:
            drop_aucs.append(auc_d)
        drop_briers.append(float(brier_score_loss(y, p_drop)))

    def _mean(xs: list[float]) -> float | None:
        return float(np.mean(xs)) if xs else None

    return {
        "baseline": base,
        "gaussian_noise": {
            "noise_std": noise_std,
            "mean_roc_auc": _mean(noise_aucs),
            "mean_brier": _mean(noise_briers),
            "delta_roc_auc": (
                None
                if base["roc_auc"] is None or not noise_aucs
                else float(_mean(noise_aucs) - base["roc_auc"])  # type: ignore[operator]
            ),
        },
        "feature_drop": {
            "frac": feature_drop_frac,
            "n_features_zeroed": n_drop,
            "mean_roc_auc": _mean(drop_aucs),
            "mean_brier": _mean(drop_briers),
            "delta_roc_auc": (
                None
                if base["roc_auc"] is None or not drop_aucs
                else float(_mean(drop_aucs) - base["roc_auc"])  # type: ignore[operator]
            ),
        },
        "n_repeats": n_repeats,
        "n_rows": int(len(y)),
        "disclaimer": "Research stress test on provided matrix only — not a security audit.",
    }

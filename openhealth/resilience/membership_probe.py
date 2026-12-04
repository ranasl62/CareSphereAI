"""Educational membership-inference style score gap (synthetic / demo only)."""

from __future__ import annotations

from typing import Any

import numpy as np


def educational_membership_gap(
    model: Any,
    X_train: np.ndarray,
    X_heldout: np.ndarray,
) -> dict[str, Any]:
    """
    Compare mean predicted probability on train vs held-out rows.

    A large gap can hint at memorization risk in toy settings. This is **not**
    a full membership-inference attack and must not be run on real PHI.
    """
    X_train = np.asarray(X_train, dtype=float)
    X_heldout = np.asarray(X_heldout, dtype=float)
    if X_train.ndim != 2 or X_heldout.ndim != 2:
        raise ValueError("X_train and X_heldout must be 2D")
    if X_train.shape[1] != X_heldout.shape[1]:
        raise ValueError("feature dimension mismatch")
    if len(X_train) == 0 or len(X_heldout) == 0:
        raise ValueError("empty matrix")

    p_tr = model.predict_proba(X_train)[:, 1]
    p_ho = model.predict_proba(X_heldout)[:, 1]
    mean_tr = float(np.mean(p_tr))
    mean_ho = float(np.mean(p_ho))
    return {
        "mean_prob_train": mean_tr,
        "mean_prob_heldout": mean_ho,
        "abs_gap": float(abs(mean_tr - mean_ho)),
        "n_train": int(len(X_train)),
        "n_heldout": int(len(X_heldout)),
        "disclaimer": (
            "Educational score-gap probe only — not a production privacy audit; "
            "synthetic/demo data only."
        ),
    }

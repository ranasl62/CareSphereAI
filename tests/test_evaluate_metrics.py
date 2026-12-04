"""Clinical metric completeness (specificity, confusion matrix)."""

import numpy as np

from training.evaluate import evaluate_binary


class _ProbModel:
    def __init__(self, probs: np.ndarray):
        self._probs = np.asarray(probs, dtype=float)

    def predict_proba(self, X):
        n = len(X)
        p = self._probs[:n]
        return np.column_stack([1.0 - p, p])


def test_evaluate_binary_specificity_and_confusion():
    y = np.array([0, 0, 1, 1, 0, 1, 1, 0])
    p = np.array([0.1, 0.2, 0.8, 0.7, 0.9, 0.6, 0.95, 0.05])
    m = evaluate_binary(_ProbModel(p), np.zeros((len(y), 1)), y, threshold=0.5)
    cm = m["confusion_matrix"]
    assert cm["tp"] + cm["fn"] == 4
    assert cm["tn"] + cm["fp"] == 4
    assert m["specificity"] == cm["tn"] / (cm["tn"] + cm["fp"])
    assert m["auprc"] == m["pr_auc"]
    assert "sensitivity" in m
    assert np.isfinite(m["roc_auc"])

"""
Research-style diagnostic plots (calibration curve, etc.).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve


def save_calibration_curve_plot(
    y_true,
    y_prob,
    out_path: str | Path,
    *,
    n_bins: int = 8,
    title: str = "Calibration curve (reliability)",
) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    if len(np.unique(y_true)) < 2:
        fig, ax = plt.subplots(figsize=(5, 5))
        ax.text(0.1, 0.5, "Single class: calibration curve n/a")
        ax.set_axis_off()
        fig.savefig(out_path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        return out_path
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=n_bins, strategy="uniform")
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot(prob_pred, prob_true, marker="o", label="Model")
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", label="Perfectly calibrated")
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Fraction of positives")
    ax.set_title(title)
    ax.legend(loc="lower right")
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def save_roc_curve_plot(y_true, y_prob, out_path: str | Path, *, title: str = "ROC curve") -> Path:
    from sklearn.metrics import roc_auc_score, roc_curve

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    fig, ax = plt.subplots(figsize=(5, 5))
    if len(np.unique(y_true)) < 2:
        ax.text(0.1, 0.5, "Single class: ROC curve n/a")
        ax.set_axis_off()
    else:
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        auc = roc_auc_score(y_true, y_prob)
        ax.plot(fpr, tpr, label=f"AUROC = {auc:.3f}")
        ax.plot([0, 1], [0, 1], linestyle="--", color="gray")
        ax.set_xlabel("False positive rate")
        ax.set_ylabel("True positive rate")
        ax.set_title(title)
        ax.legend(loc="lower right")
        ax.set_xlim(0.0, 1.0)
        ax.set_ylim(0.0, 1.0)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def save_pr_curve_plot(y_true, y_prob, out_path: str | Path, *, title: str = "Precision-recall curve") -> Path:
    from sklearn.metrics import average_precision_score, precision_recall_curve

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    y_true = np.asarray(y_true).astype(int)
    y_prob = np.asarray(y_prob).astype(float)
    fig, ax = plt.subplots(figsize=(5, 5))
    if len(np.unique(y_true)) < 2:
        ax.text(0.1, 0.5, "Single class: PR curve n/a")
        ax.set_axis_off()
    else:
        prec, rec, _ = precision_recall_curve(y_true, y_prob)
        ap = average_precision_score(y_true, y_prob)
        ax.plot(rec, prec, label=f"AUPRC = {ap:.3f}")
        ax.set_xlabel("Recall")
        ax.set_ylabel("Precision")
        ax.set_title(title)
        ax.legend(loc="lower left")
        ax.set_xlim(0.0, 1.0)
        ax.set_ylim(0.0, 1.0)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def save_confusion_matrix_plot(
    y_true,
    y_pred,
    out_path: str | Path,
    *,
    title: str = "Confusion matrix",
) -> Path:
    from sklearn.metrics import confusion_matrix

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    y_true = np.asarray(y_true).astype(int)
    y_pred = np.asarray(y_pred).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    fig, ax = plt.subplots(figsize=(4.5, 4))
    im = ax.imshow(cm, cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046)
    ax.set_xticks([0, 1], labels=["pred 0", "pred 1"])
    ax.set_yticks([0, 1], labels=["true 0", "true 1"])
    for (i, j), val in np.ndenumerate(cm):
        ax.text(j, i, int(val), ha="center", va="center")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path


def save_leaderboard_plot(
    rows: list[dict],
    out_path: str | Path,
    *,
    metric: str = "roc_auc",
    title: str = "Model leaderboard",
) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    names = [str(r.get("model", "?")) for r in rows]
    vals = []
    for r in rows:
        v = r.get(metric)
        vals.append(float(v) if isinstance(v, (int, float)) and np.isfinite(v) else 0.0)
    fig, ax = plt.subplots(figsize=(6, max(2.5, 0.45 * len(names) + 1.5)))
    y_pos = np.arange(len(names))
    ax.barh(y_pos, vals, color="#2a6b5a")
    ax.set_yticks(y_pos, labels=names)
    ax.invert_yaxis()
    ax.set_xlabel(metric)
    ax.set_title(title)
    ax.set_xlim(0.0, 1.0)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path

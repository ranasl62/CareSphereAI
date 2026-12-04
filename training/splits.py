"""Train/test splitting with optional patient-level (group) isolation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, train_test_split


def train_test_split_safe(
    X: pd.DataFrame,
    y: pd.Series,
    *,
    test_size: float = 0.2,
    random_state: int = 42,
    stratify=None,
):
    try:
        return train_test_split(
            X,
            y,
            test_size=test_size,
            random_state=random_state,
            stratify=stratify,
        )
    except ValueError:
        return train_test_split(
            X,
            y,
            test_size=test_size,
            random_state=random_state,
        )


def assert_no_group_leakage(*group_arrays: np.ndarray) -> None:
    """Raise if any patient/group id appears in more than one split."""
    seen: set[object] = set()
    for arr in group_arrays:
        ids = set(np.asarray(arr).tolist())
        overlap = seen & ids
        if overlap:
            sample = list(overlap)[:8]
            raise ValueError(f"Group leakage across splits: {sample}")
        seen |= ids


def group_train_test_split(
    X: pd.DataFrame,
    y: pd.Series,
    groups: np.ndarray,
    *,
    test_size: float = 0.2,
    random_state: int = 42,
):
    """
    Ensure no patient/group appears in both train and test (reduces leakage for longitudinal data).
    """
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    idx = np.arange(len(X))
    train_idx, test_idx = next(gss.split(idx, y, groups))
    return (
        X.iloc[train_idx],
        X.iloc[test_idx],
        y.iloc[train_idx],
        y.iloc[test_idx],
    )


def group_train_val_test_indices(
    groups: np.ndarray,
    y=None,
    *,
    val_size: float = 0.1,
    test_size: float = 0.2,
    random_state: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Patient-level 3-way split. Groups in train, val, and test are disjoint.
    ``val_size=0`` returns an empty validation index array.
    """
    groups = np.asarray(groups)
    n = len(groups)
    if n == 0:
        empty = np.array([], dtype=int)
        return empty, empty, empty
    y_arr = None if y is None else np.asarray(y)
    idx = np.arange(n)
    gss_te = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_state)
    tv_idx, te_idx = next(gss_te.split(idx, y_arr, groups))
    if val_size <= 0:
        return np.sort(tv_idx), np.array([], dtype=int), np.sort(te_idx)
    remain = 1.0 - float(test_size)
    if remain <= 0:
        raise ValueError("test_size must be < 1 when requesting a validation split.")
    val_frac = float(val_size) / remain
    if val_frac >= 1.0:
        raise ValueError("val_size + test_size must be < 1.")
    if len(tv_idx) < 2 or len(np.unique(groups[tv_idx])) < 2:
        return np.sort(tv_idx), np.array([], dtype=int), np.sort(te_idx)
    gss_va = GroupShuffleSplit(n_splits=1, test_size=val_frac, random_state=random_state + 1)
    y_tv = None if y_arr is None else y_arr[tv_idx]
    tr_rel, va_rel = next(gss_va.split(tv_idx, y_tv, groups[tv_idx]))
    tr_idx = tv_idx[tr_rel]
    va_idx = tv_idx[va_rel]
    assert_no_group_leakage(groups[tr_idx], groups[va_idx], groups[te_idx])
    return np.sort(tr_idx), np.sort(va_idx), np.sort(te_idx)


def group_train_val_test_split(
    X: pd.DataFrame,
    y: pd.Series,
    groups: np.ndarray,
    *,
    val_size: float = 0.1,
    test_size: float = 0.2,
    random_state: int = 42,
):
    """Train/val/test frames with no patient_id shared across splits."""
    tr_i, va_i, te_i = group_train_val_test_indices(
        groups,
        y,
        val_size=val_size,
        test_size=test_size,
        random_state=random_state,
    )
    if len(va_i) == 0:
        X_val = X.iloc[va_i]
        y_val = y.iloc[va_i]
    else:
        X_val = X.iloc[va_i]
        y_val = y.iloc[va_i]
    return (
        X.iloc[tr_i],
        X_val,
        X.iloc[te_i],
        y.iloc[tr_i],
        y_val,
        y.iloc[te_i],
    )


def temporal_patient_train_test_indices(
    groups: np.ndarray,
    last_event_by_patient: pd.Series,
    *,
    test_size: float = 0.2,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Split patients by last event time: earliest (1-test_size) fraction → train,
    latest test_size fraction → test. Stronger temporal generalization story than random group split.
    `last_event_by_patient`: index = patient id (same dtype as `groups`), value = datetime-like.
    """
    ordered = last_event_by_patient.sort_values().index.to_numpy()
    n_pat = len(ordered)
    n_test = max(1, int(round(n_pat * test_size)))
    test_patients = set(ordered[-n_test:])
    is_test = np.array([g in test_patients for g in groups], dtype=bool)
    te_i = np.flatnonzero(is_test)
    tr_i = np.flatnonzero(~is_test)
    return tr_i, te_i


def temporal_patient_train_test_split(
    X: pd.DataFrame,
    y: pd.Series,
    groups: np.ndarray,
    last_event_by_patient: pd.Series,
    *,
    test_size: float = 0.2,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    tr_i, te_i = temporal_patient_train_test_indices(groups, last_event_by_patient, test_size=test_size)
    return (
        X.iloc[tr_i],
        X.iloc[te_i],
        y.iloc[tr_i],
        y.iloc[te_i],
    )


def temporal_patient_train_val_test_indices(
    groups: np.ndarray,
    last_event_by_patient: pd.Series,
    *,
    val_size: float = 0.1,
    test_size: float = 0.2,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Split patients by last event time: earliest → train, middle → val, latest → test.
    """
    ordered = last_event_by_patient.sort_values().index.to_numpy()
    n_pat = len(ordered)
    n_test = max(1, int(round(n_pat * test_size))) if n_pat else 0
    n_val = int(round(n_pat * val_size)) if val_size > 0 else 0
    if n_test + n_val >= n_pat:
        n_val = max(0, n_pat - n_test - 1)
    test_patients = set(ordered[-n_test:]) if n_test else set()
    val_patients = set(ordered[-(n_test + n_val) : -n_test]) if n_val else set()
    is_test = np.array([g in test_patients for g in groups], dtype=bool)
    is_val = np.array([g in val_patients for g in groups], dtype=bool)
    te_i = np.flatnonzero(is_test)
    va_i = np.flatnonzero(is_val)
    tr_i = np.flatnonzero(~is_test & ~is_val)
    if len(tr_i) and len(te_i):
        parts = [groups[tr_i], groups[te_i]]
        if len(va_i):
            parts.append(groups[va_i])
        assert_no_group_leakage(*parts)
    return tr_i, va_i, te_i

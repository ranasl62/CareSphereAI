import numpy as np
import pandas as pd
import pytest

from training.splits import (
    assert_no_group_leakage,
    group_train_test_split,
    group_train_val_test_split,
    temporal_patient_train_val_test_indices,
    train_test_split_safe,
)


def test_group_split_no_overlap():
    X = pd.DataFrame({"a": range(20)})
    y = pd.Series([0, 1] * 10)
    groups = np.array([f"p{i // 2}" for i in range(20)])
    X_tr, X_te, y_tr, y_te = group_train_test_split(
        X, y, groups, test_size=0.3, random_state=0
    )
    g_tr = set(groups[X_tr.index.to_numpy()])
    g_te = set(groups[X_te.index.to_numpy()])
    assert g_tr.isdisjoint(g_te)


def test_train_test_split_safe_runs():
    X = pd.DataFrame({"a": range(10)})
    y = pd.Series([0] * 5 + [1] * 5)
    a, b, c, d = train_test_split_safe(X, y, test_size=0.3, random_state=0, stratify=y)
    assert len(a) + len(b) == 10


def test_group_three_way_no_overlap():
    n = 40
    X = pd.DataFrame({"a": range(n)})
    y = pd.Series([0, 1] * 20)
    groups = np.array([f"p{i // 2}" for i in range(n)])
    X_tr, X_va, X_te, y_tr, y_va, y_te = group_train_val_test_split(
        X, y, groups, val_size=0.2, test_size=0.2, random_state=0
    )
    g_tr = set(groups[X_tr.index.to_numpy()])
    g_va = set(groups[X_va.index.to_numpy()])
    g_te = set(groups[X_te.index.to_numpy()])
    assert g_tr.isdisjoint(g_va)
    assert g_tr.isdisjoint(g_te)
    assert g_va.isdisjoint(g_te)
    assert len(X_tr) + len(X_va) + len(X_te) == n


def test_group_three_way_val_size_zero():
    n = 20
    X = pd.DataFrame({"a": range(n)})
    y = pd.Series([0, 1] * 10)
    groups = np.array([f"p{i}" for i in range(n)])
    X_tr, X_va, X_te, y_tr, y_va, y_te = group_train_val_test_split(
        X, y, groups, val_size=0.0, test_size=0.25, random_state=1
    )
    assert len(X_va) == 0
    assert len(X_tr) + len(X_te) == n


def test_assert_no_group_leakage_raises():
    with pytest.raises(ValueError, match="Group leakage"):
        assert_no_group_leakage(np.array(["a", "b"]), np.array(["b", "c"]))


def test_temporal_three_way_orders_latest_to_test():
    groups = np.array([1, 1, 2, 2, 3, 3, 4, 4])
    last_e = pd.Series(
        {
            1: pd.Timestamp("2020-01-01"),
            2: pd.Timestamp("2020-04-01"),
            3: pd.Timestamp("2020-08-01"),
            4: pd.Timestamp("2020-12-01"),
        }
    )
    tr_i, va_i, te_i = temporal_patient_train_val_test_indices(
        groups, last_e, val_size=0.25, test_size=0.25
    )
    assert set(groups[te_i]) == {4}
    assert set(groups[va_i]).isdisjoint(set(groups[tr_i]))
    assert set(groups[te_i]).isdisjoint(set(groups[tr_i]))

"""Tests for fairness.fairlearn_bridge (optional Fairlearn)."""

from __future__ import annotations

from unittest.mock import patch

import numpy as np
import pytest

from fairness.fairlearn_bridge import (
    build_fairness_report,
    fairlearn_available,
    group_calibration_table,
)


def test_builtin_fairness_report():
    y_true = np.array([0, 1, 0, 1, 0, 1])
    y_pred = np.array([0, 1, 1, 1, 0, 0])
    y_prob = np.array([0.1, 0.9, 0.6, 0.7, 0.2, 0.4])
    g = np.array(["A", "A", "A", "B", "B", "B"])
    with patch("fairness.fairlearn_bridge.fairlearn_available", return_value=False):
        out = build_fairness_report(y_true, y_pred, y_prob, g)
    assert out["backend"] == "builtin"
    assert out["fairlearn"] is None
    assert out["n_scored"] == 6
    assert "subgroup_table" in out


def test_group_calibration_table():
    y_true = np.array([0, 1, 0, 1])
    y_prob = np.array([0.2, 0.8, 0.3, 0.7])
    g = np.array(["A", "A", "B", "B"])
    df = group_calibration_table(y_true, y_prob, g)
    assert len(df) == 2
    assert "calibration_gap" in df.columns


def test_fairlearn_available_smoke():
    assert isinstance(fairlearn_available(), bool)


@pytest.mark.skipif(not fairlearn_available(), reason="fairlearn not installed")
def test_fairlearn_backend_real():
    y_true = np.array([0, 1, 0, 1, 0, 1, 0, 1])
    y_pred = np.array([0, 1, 1, 1, 0, 0, 0, 1])
    y_prob = np.array([0.1, 0.9, 0.6, 0.7, 0.2, 0.4, 0.3, 0.8])
    g = np.array(["A", "A", "A", "A", "B", "B", "B", "B"])
    out = build_fairness_report(y_true, y_pred, y_prob, g)
    assert out["backend"] == "fairlearn"
    assert out["fairlearn"] is not None
    assert "overall" in out["fairlearn"]

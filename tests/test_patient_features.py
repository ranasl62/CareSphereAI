import pandas as pd
import pytest

from feature_engineering.patient_features import create_features
from feature_engineering.time_window_features import create_time_window_features


def test_create_features_includes_extra_numeric():
    df = pd.DataFrame(
        {
            "patient_id": [1, 1, 2],
            "age": [40, 41, 50],
            "glucose": [100, 110, 140],
            "bmi": [22.0, 23.0, 31.0],
            "chronic_disease": [0, 0, 1],
        }
    )
    feat = create_features(df)
    assert "bmi" in feat.columns
    assert "glucose" in feat.columns


def test_create_features_requires_numeric():
    df = pd.DataFrame({"patient_id": [1], "label": [0]})
    with pytest.raises(ValueError, match="numeric EHR"):
        create_features(df)


def test_time_window_includes_extra_numeric():
    df = pd.DataFrame(
        {
            "patient_id": [1, 1],
            "timestamp": pd.to_datetime(["2020-01-01", "2020-02-01"]),
            "glucose": [100.0, 110.0],
            "bmi": [21.0, 22.0],
        }
    )
    out = create_time_window_features(df, window_days=180)
    assert "bmi_mean" in out.columns
    assert out.iloc[0]["bmi_mean"] == 21.5

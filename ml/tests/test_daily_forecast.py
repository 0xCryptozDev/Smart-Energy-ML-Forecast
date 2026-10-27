"""Issuance, units and failure guarantees for daily weather -> predict()."""

from datetime import datetime, timezone
from unittest.mock import Mock

import pandas as pd
import pytest


def payload():
    return {"timezone": "Asia/Bangkok", "hourly_units": {"shortwave_radiation": "W/m²", "temperature_2m": "°C"},
            "hourly": {"time": pd.date_range("2026-10-27", periods=72, freq="h").strftime("%Y-%m-%dT%H:%M").tolist(),
                       "shortwave_radiation": [300] * 72, "temperature_2m": [30] * 72}}


def test_only_full_future_days_go_to_model():
    from predict_daily import predict_from_weather

    from prepare_daily import FEATURES

    model = Mock()
    model.predict.return_value = [1000, 1100]
    artifact = {"model": model, "feature_names": FEATURES, "model_version": "test-daily",
                "model_name": "test", "metadata": {"disclaimer": "experimental"}}
    result = predict_from_weather(payload(), artifact, 4135001, datetime(2026, 10, 27, tzinfo=timezone.utc))
    assert [r["date"] for r in result["daily"]] == ["2026-10-28", "2026-10-29"]
    assert result["daily"][0]["predicted_energy_kwh"] == 1000
    model.predict.assert_called_once()
    assert len(result["input_feature_snapshot"]) == 2


@pytest.mark.parametrize("issue", ["units", "partial", "nan", "negative_prediction"])
def test_invalid_forecast_never_produces_fallback(issue):
    from predict_daily import predict_from_weather

    from prepare_daily import FEATURES

    data = payload()
    model = Mock()
    model.predict.return_value = [1000, 1100]
    if issue == "units":
        data["hourly_units"]["shortwave_radiation"] = "kW/m²"
    elif issue == "partial":
        for key in data["hourly"]:
            data["hourly"][key] = data["hourly"][key][:-1]
    elif issue == "nan":
        data["hourly"]["shortwave_radiation"][-1] = None
    else:
        model.predict.return_value = [-1, 1100]
    with pytest.raises(ValueError):
        predict_from_weather(data, {"model": model, "feature_names": FEATURES}, 4135001,
                             datetime(2026, 10, 27, tzinfo=timezone.utc))
    if issue != "negative_prediction":
        model.predict.assert_not_called()

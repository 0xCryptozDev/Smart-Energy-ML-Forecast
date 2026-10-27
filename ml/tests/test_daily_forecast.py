"""Issuance, units and failure guarantees for daily weather -> predict()."""

import json
import sys
from datetime import UTC, datetime
from unittest.mock import Mock

import joblib
import pandas as pd
import pytest


def payload():
    return {
        "timezone": "Asia/Bangkok",
        "hourly_units": {"shortwave_radiation": "W/m²", "temperature_2m": "°C"},
        "hourly": {
            "time": pd.date_range("2026-10-27", periods=72, freq="h")
            .strftime("%Y-%m-%dT%H:%M")
            .tolist(),
            "shortwave_radiation": [300] * 72,
            "temperature_2m": [30] * 72,
        },
    }


def test_only_full_future_days_go_to_model():
    from predict_daily import predict_from_weather
    from prepare_daily import FEATURES

    model = Mock()
    model.predict.return_value = [1000, 1100]
    artifact = {
        "model": model,
        "feature_names": FEATURES,
        "model_version": "test-daily",
        "model_name": "test",
        "metadata": {"disclaimer": "experimental"},
    }
    result = predict_from_weather(
        payload(), artifact, 4135001, datetime(2026, 10, 27, tzinfo=UTC)
    )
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
        predict_from_weather(
            data,
            {"model": model, "feature_names": FEATURES},
            4135001,
            datetime(2026, 10, 27, tzinfo=UTC),
        )
    if issue != "negative_prediction":
        model.predict.assert_not_called()


def test_fetch_and_cli_record_actual_model_output(tmp_path, monkeypatch):
    import predict_daily
    from prepare_daily import FEATURES
    from sklearn.dummy import DummyRegressor

    data = payload()
    today = pd.Timestamp.now(tz="Asia/Bangkok").normalize().tz_localize(None)
    data["hourly"]["time"] = (
        pd.date_range(today, periods=72, freq="h").strftime("%Y-%m-%dT%H:%M").tolist()
    )
    response = Mock()
    response.read.return_value = json.dumps(data).encode()
    context = Mock()
    context.__enter__ = Mock(return_value=response)
    context.__exit__ = Mock(return_value=False)
    fetch = Mock(return_value=context)
    monkeypatch.setattr(predict_daily.urllib.request, "urlopen", fetch)
    model = DummyRegressor(strategy="constant", constant=1234).fit(
        pd.DataFrame([[1] * len(FEATURES)], columns=FEATURES), [1234]
    )
    artifact = tmp_path / "daily.joblib"
    output = tmp_path / "forecast.json"
    joblib.dump(
        {
            "model": model,
            "feature_names": FEATURES,
            "model_name": "test-only-dummy",
            "model_version": "fixture",
            "metadata": {"disclaimer": "test fixture"},
        },
        artifact,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "predict_daily",
            "--artifact",
            str(artifact),
            "--output",
            str(output),
            "--days",
            "2",
        ],
    )
    predict_daily.main()
    result = json.loads(output.read_text(encoding="utf-8"))
    assert len(result["daily"]) == 2
    assert result["daily"][0]["predicted_energy_kwh"] == 1234
    assert len(result["artifact_sha256"]) == 64
    assert result["weather_snapshot"] == data
    fetch.assert_called_once()
    with pytest.raises(ValueError):
        predict_daily.fetch_weather(100, 100, 3)


@pytest.mark.parametrize("corrupt", [False, True])
def test_missing_corrupt_artifact_fails_before_weather_io(
    tmp_path, monkeypatch, corrupt
):
    import predict_daily

    artifact = tmp_path / "bad.joblib"
    if corrupt:
        artifact.write_bytes(b"")
    fetch = Mock()
    monkeypatch.setattr(predict_daily, "fetch_weather", fetch)
    monkeypatch.setattr(sys, "argv", ["predict_daily", "--artifact", str(artifact)])
    with pytest.raises(EOFError if corrupt else FileNotFoundError):
        predict_daily.main()
    fetch.assert_not_called()

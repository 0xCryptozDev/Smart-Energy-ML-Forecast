"""Daily energy guarantees; synthetic measurements here are test fixtures only."""

import json
from unittest.mock import patch

import joblib
import numpy as np
import pandas as pd
import prepare_daily
import pytest
import train_daily


@pytest.fixture
def raw_data(tmp_path):
    times = pd.date_range("2020-05-15", periods=96 * 12, freq="15min")
    gen = pd.DataFrame(
        [
            {
                "DATE_TIME": t,
                "PLANT_ID": 4135001,
                "SOURCE_KEY": f"inv-{i}",
                "AC_POWER": 2.0,
            }
            for t in times.strftime("%d-%m-%Y %H:%M")
            for i in range(22)
        ]
    )
    wx = pd.DataFrame(
        {
            "DATE_TIME": times.strftime("%d-%m-%Y %H:%M"),
            "PLANT_ID": 4135001,
            "IRRADIATION": 0.5,
            "AMBIENT_TEMPERATURE": 30.0,
        }
    )
    gen.to_csv(tmp_path / "Plant_1_Generation_Data.csv", index=False)
    wx.to_csv(tmp_path / "Plant_1_Weather_Sensor_Data.csv", index=False)
    return tmp_path, gen, wx


def build(raw_data):
    return prepare_daily.build_daily_dataset(raw_data[0])


def test_labels_integrate_measured_power_only(raw_data):
    data, report = build(raw_data)
    assert len(data) == 12
    np.testing.assert_allclose(data.energy_kwh, 22 * 2 * 24)
    assert report["accepted_days"] == 12
    assert set(prepare_daily.FEATURES).isdisjoint(
        {"energy_kwh", "AC_POWER", "DAILY_YIELD", "TOTAL_YIELD"}
    )
    assert data.day_start_utc.iloc[0] == "2020-05-14T18:30:00+00:00"


@pytest.mark.parametrize(
    "problem",
    [
        "missing_inverter",
        "missing_interval",
        "negative",
        "nan",
        "conflict",
        "weather_gap",
        "weather_nan",
    ],
)
def test_incomplete_or_invalid_days_are_excluded(raw_data, problem):
    path, gen, wx = raw_data
    if problem == "missing_inverter":
        gen = gen.drop(index=0)
    elif problem == "missing_interval":
        gen = gen.iloc[22:]
    elif problem in {"negative", "nan"}:
        gen.loc[0, "AC_POWER"] = -1 if problem == "negative" else np.nan
    elif problem == "conflict":
        extra = gen.iloc[[0]].copy()
        extra["AC_POWER"] = 100
        gen = pd.concat([gen, extra])
    elif problem == "weather_gap":
        wx = wx.iloc[1:]
    else:
        wx.loc[0, "IRRADIATION"] = np.nan
    gen.to_csv(path / "Plant_1_Generation_Data.csv", index=False)
    wx.to_csv(path / "Plant_1_Weather_Sensor_Data.csv", index=False)
    data, report = build(raw_data)
    assert len(data) == 11
    assert "2020-05-15" not in set(data.date)
    assert report["rejected_days"] == 1


def test_identical_duplicates_do_not_double_energy(raw_data):
    path, gen, _ = raw_data
    pd.concat([gen, gen.iloc[[0]]]).to_csv(
        path / "Plant_1_Generation_Data.csv", index=False
    )
    data, report = build(raw_data)
    np.testing.assert_allclose(data.energy_kwh, 1056)
    assert report["plants"]["4135001"]["duplicate_generation_rows"] == 1


def test_training_and_inference_weather_features_match(raw_data):
    data, _ = build(raw_data)
    hourly = pd.DataFrame(
        {"shortwave_radiation_wm2": [500.0] * 24, "temperature_2m_c": [30.0] * 24},
        index=pd.date_range("2020-05-15", periods=24, freq="h", tz="Asia/Kolkata"),
    )
    features = prepare_daily.build_daily_features(hourly, 4135001)
    np.testing.assert_allclose(data[prepare_daily.FEATURES].iloc[:1], features)


@pytest.mark.parametrize(
    "problem", ["partial", "duplicate", "naive", "negative", "nan", "unknown_plant"]
)
def test_forecast_features_reject_bad_input(problem):
    hourly = pd.DataFrame(
        {"shortwave_radiation_wm2": [500.0] * 24, "temperature_2m_c": [30.0] * 24},
        index=pd.date_range("2026-10-28", periods=24, freq="h", tz="Asia/Bangkok"),
    )
    plant = 4135001
    if problem == "partial":
        hourly = hourly.iloc[:-1]
    elif problem == "duplicate":
        hourly = pd.concat([hourly, hourly.iloc[[0]]])
    elif problem == "naive":
        hourly.index = hourly.index.tz_localize(None)
    elif problem == "negative":
        hourly.iloc[0, 0] = -1
    elif problem == "nan":
        hourly.iloc[0, 1] = np.nan
    else:
        plant = 42
    with pytest.raises(ValueError):
        prepare_daily.build_daily_features(hourly, plant)


def test_date_split_keeps_all_plants_on_same_side():
    data = pd.DataFrame(
        {
            "date": np.repeat(
                pd.date_range("2020-01-01", periods=15).strftime("%Y-%m-%d"), 2
            )
        }
    )
    train, val, test = train_daily.time_split(data)
    assert train.date.max() < val.date.min() <= val.date.max() < test.date.min()
    assert len(train) + len(val) + len(test) == len(data)
    with pytest.raises(ValueError):
        train_daily.time_split(data.iloc[:4])


def test_training_saves_real_pipeline_loadable_by_backend(raw_data, tmp_path):
    data, _ = build(raw_data)
    # Vary fixture targets/features so validation and test metrics are well defined.
    data["energy_kwh"] = 1000 + np.arange(len(data)) * 5
    data["radiation_mean_wm2"] = 400 + np.arange(len(data)) * 2
    out = tmp_path / "models"
    report = train_daily.train_daily_model(data, out, small_grid=True)
    artifact = joblib.load(out / "daily_model.joblib")
    from app.ml.model_loader import load_artifact_bundle
    from app.services.forecasting import ForecastingService

    service = ForecastingService(str(out))
    service.daily = load_artifact_bundle(out / "daily_model.joblib")
    features = data[artifact["feature_names"]].iloc[-2:]
    with patch.object(
        service.daily.model, "predict", wraps=service.daily.model.predict
    ) as spy:
        result = service.predict_daily(features)
        spy.assert_called_once()
    np.testing.assert_allclose(result, artifact["model"].predict(features))
    assert set(artifact["model"].named_steps) == {"imputer", "regressor"}
    assert report["selected_model"] == min(
        report["validation_mae"], key=report["validation_mae"].get
    )
    assert artifact["metadata"]["target_unit"] == "kWh"
    assert set(json.loads((out / "daily_feature_schema.json").read_text())) == set(
        prepare_daily.FEATURES
    )
    assert (out / "daily_test_predictions.csv").is_file()
    with pytest.raises(ValueError):
        train_daily.train_daily_model(data.assign(energy_kwh=-1), tmp_path / "bad")


def test_missing_data_fails_explicitly(tmp_path):
    with pytest.raises(ValueError):
        prepare_daily.build_daily_dataset(tmp_path)


def test_test_targets_cannot_change_model_selection(raw_data, tmp_path):
    data, _ = build(raw_data)
    first = train_daily.train_daily_model(data, tmp_path / "first", small_grid=True)
    _, _, test = train_daily.time_split(data)
    altered = data.copy()
    altered.loc[test.index, "energy_kwh"] *= 100
    second = train_daily.train_daily_model(
        altered, tmp_path / "second", small_grid=True
    )
    assert first["selected_model"] == second["selected_model"]
    assert first["validation_mae"] == second["validation_mae"]
    one = joblib.load(tmp_path / "first/daily_model.joblib")
    two = joblib.load(tmp_path / "second/daily_model.joblib")
    np.testing.assert_allclose(
        one["model"].predict(test[prepare_daily.FEATURES]),
        two["model"].predict(test[prepare_daily.FEATURES]),
    )

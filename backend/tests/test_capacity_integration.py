"""Capacity artifact contract and province coverage."""

import json
import os
from dataclasses import replace
from pathlib import Path

from app.main import app
from app.services.forecasting import ForecastingService

ARTIFACTS_DIR = Path(os.environ.get("MODEL_ARTIFACTS_DIR", Path(__file__).resolve().parents[2] / "ml" / "artifacts"))


def test_capacity_artifact_is_preferred_and_matches_schema():
    service = ForecastingService(str(ARTIFACTS_DIR))
    service.load_models()
    assert service.hourly.model_name == "random_forest"
    assert service.hourly.model_version == "residential-hourly-random_forest-v2"
    assert service.hourly.metadata["capacity_feature"] is True
    assert service.hourly.metadata["trained_capacity_kwp_range"] == [1.0, 6.0]
    assert service.hourly.metadata["residential_model"] is True
    schema = json.loads((ARTIFACTS_DIR / "feature_schema_capacity.json").read_text())
    assert list(service.hourly.feature_names) == schema


def test_capacity_request_uses_feature_and_rejects_outside_range(api, monkeypatch):
    client = api["client"]
    service = app.state.forecasting
    service.hourly.metadata.update({"capacity_feature": True, "trained_capacity_kwp_range": [29.45, 384.12]})
    service.hourly = replace(service.hourly, feature_names=tuple([*service.hourly.feature_names, "capacity_kwp"]))
    for value in (29.44, 384.13):
        response = client.post("/api/v1/forecasts", json={"province_code": "10", "system_capacity_kwp": value, "forecast_days": 1})
        assert response.status_code == 422
    response = client.post("/api/v1/forecasts", json={"province_code": "10", "system_capacity_kwp": 100.0, "forecast_days": 1})
    assert response.status_code == 200
    assert set(service.hourly.model.predict_calls[-1]["capacity_kwp"]) == {100.0}


def test_real_artifact_predicts_and_records_version_and_capacity(api):
    client = api["client"]
    service = ForecastingService(str(ARTIFACTS_DIR))
    service.load_models()
    app.state.forecasting = service
    capabilities = client.get("/api/v1/models/capabilities")
    assert capabilities.status_code == 200
    assert capabilities.json()["hourly_capacity_kwp_range"] == [1.0, 6.0]
    assert capabilities.json()["residential_model"] is True
    assert capabilities.json()["recommended_capacity_kwp"] == 3.0
    assert capabilities.json()["daily_capacity_feature"] is True
    assert capabilities.json()["daily_model_version"] == "residential-daily-extra_trees-v2"
    assert capabilities.json()["investment_model_available"] is True
    response = client.post("/api/v1/forecasts", json={"province_code": "10", "system_capacity_kwp": 3.0, "forecast_days": 1})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["model_version"] == (
        "residential-hourly-random_forest-v2|residential-daily-extra_trees-v2"
    )
    assert all(0 <= row["energy_kwh"] < 100 for row in body["daily"])
    assert "1–6 kWp" in body["disclaimer"]
    saved = client.get(f"/api/v1/forecasts/{body['forecast_id']}")
    assert saved.status_code == 200
    assert saved.json()["model_version"] == body["model_version"]
    assert saved.json()["hourly"] == body["hourly"]


def test_all_77_provinces_have_valid_coordinates_and_forecast_path(api):
    client = api["client"]
    response = client.get("/api/v1/locations")
    assert response.status_code == 200
    locations = response.json()["locations"]
    assert len(locations) == 77
    assert len({row["province_code"] for row in locations}) == 77
    assert all(-90 <= row["latitude"] <= 90 and -180 <= row["longitude"] <= 180 for row in locations)
    for row in locations:
        forecast = client.post("/api/v1/forecasts", json={"province_code": row["province_code"], "system_capacity_kwp": 3, "forecast_days": 1})
        assert forecast.status_code == 200, row["province_code"]

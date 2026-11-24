"""Investment endpoint must return values from the persisted model only."""

import pytest


VALID_REQUEST = {
    "province_code": "10",
    "system_capacity_kwp": 3.0,
    "installation_cost_thb": 145000,
    "monthly_electricity_bill_thb": 3200,
    "electricity_rate_thb_per_kwh": 4.2,
    "self_consumption_pct": 70,
    "roof_shading_pct": 10,
    "roof_orientation": "south",
}


def test_investment_values_come_from_model(client) -> None:
    response = client.post("/api/v1/investment/estimate", json=VALID_REQUEST)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["province"] == "กรุงเทพมหานคร"
    assert body["annual_generation_kwh"] == pytest.approx(5100.0)
    assert body["annual_savings_thb"] == pytest.approx(16800.0)
    assert body["payback_years"] == pytest.approx(8.4)
    assert body["worthwhile_probability"] == pytest.approx(0.82)
    assert body["is_worthwhile"] is True
    assert body["model_name"] == "hist_gradient_boosting"


def test_investment_rejects_values_outside_training_domain(client) -> None:
    request = {**VALID_REQUEST, "system_capacity_kwp": 9.0}
    response = client.post("/api/v1/investment/estimate", json=request)
    assert response.status_code == 422


def test_investment_artifact_missing_returns_503(client) -> None:
    from app.main import app

    saved = app.state.forecasting.investment
    app.state.forecasting.investment = None
    try:
        response = client.post("/api/v1/investment/estimate", json=VALID_REQUEST)
        assert response.status_code == 503
        assert "will not fall back" in response.json()["detail"]
    finally:
        app.state.forecasting.investment = saved

"""Shared pytest fixtures — เทสต์ทั้งหมดใช้ sqlite (ไม่ใช้ PostgreSQL จริง)

- DB: sqlite ไฟล์ชั่วคราว + Base.metadata.create_all + dependency_overrides[get_db]
- Model artifact: SpyModel stub ตามแนวทาง test_forecasting.py (ค่าที่ predict คืน
  เป็นค่าคงที่ที่รู้ล่วงหน้า เพื่อยืนยันว่า response = ค่าจากโมเดลเท่านั้น)
- Weather: monkeypatch fetch_hourly_forecast เป็น canned payload (ไม่ยิง API จริง)
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.routes import db_session
from app.db.models import Base
from app.db.session import get_db
from app.main import app
from app.services import weather as weather_service
from app.services.forecasting import (
    ForecastingService,
    HOURLY_MODEL_FILENAME,
    INVESTMENT_MODEL_FILENAME,
)

# ค่าที่ SpyModel.predict คืน (ฝั่งเทสต์เป็นผู้กำหนด — response ต้องตรงค่าเหล่านี้เท่านั้น)
PAYLOAD_HOURS = 24
EXPECTED_HOURLY = [0.5 + 0.1 * i for i in range(PAYLOAD_HOURS)]
EXPECTED_DAILY = [10.0, 20.0]

# ✅ feature schema จริงจาก artifact — รายชั่วโมงทีม A ("xgboost-v1") และ
# รายวันทีม B ("daily-xgboost-v1") — stub ใช้ชุดเดียวกันเพื่อจับ drift
# ระหว่าง backend ↔ artifact ในอนาคต
HOURLY_FEATURE_NAMES = [
    "shortwave_radiation_wm2",
    "temperature_2m_c",
    "hour_sin",
    "hour_cos",
    "day_sin",
    "day_cos",
]
DAILY_FEATURE_NAMES = [
    "radiation_mean_wm2",
    "radiation_max_wm2",
    "temperature_mean_c",
    "temperature_min_c",
    "temperature_max_c",
    "day_sin",
    "day_cos",
    "plant_id",
]
# ค่าจริงจาก metadata ของ artifact (origin/rattanapon 5fdf5a4)
REFERENCE_PLANT_IDS = [4135001, 4136001]


class SpyModel:
    """Stub โมเดลที่บันทึกว่าถูกเรียก predict() และคืนค่าคงที่ที่กำหนดไว้"""

    def __init__(self, return_value: list[float]) -> None:
        self.return_value = return_value
        self.predict_calls: list[Any] = []

    def predict(self, features: Any) -> list[float]:
        self.predict_calls.append(features)
        return self.return_value


class SpyInvestmentModel:
    """Stub with the same three direct inference methods as the real artifact."""

    def __init__(self) -> None:
        self.predict_calls: list[Any] = []

    def predict(self, features: Any) -> np.ndarray:
        self.predict_calls.append(features)
        return np.asarray([[5100.0, 16800.0, 8.4]])

    def predict_worthwhile_probability(self, features: Any) -> np.ndarray:
        return np.asarray([0.82])

    def predict_worthwhile(self, features: Any) -> np.ndarray:
        return np.asarray([1])


def make_weather_payload() -> dict[str, Any]:
    """Canned payload แบบเดียวกับที่ Open-Meteo คืน (timezone=UTC, 24 ชั่วโมง)

    วันที่ 2026-10-25 00:00-23:00 UTC → ครอบคลุม 2 วัน Asia/Bangkok:
    17 ชั่วโมงแรก = วันที่ 2026-10-25, 7 ชั่วโมงท้าย = วันที่ 2026-10-26
    """
    return {
        "latitude": 13.7563,
        "longitude": 100.5018,
        "hourly": {
            "time": [f"2026-10-25T{hour:02d}:00" for hour in range(PAYLOAD_HOURS)],
            "temperature_2m": [30.0 + 0.1 * hour for hour in range(PAYLOAD_HOURS)],
            "shortwave_radiation": [
                max(0.0, 1.0 - abs(hour - 12) / 6.0) for hour in range(PAYLOAD_HOURS)
            ],
            "relative_humidity_2m": [60.0] * PAYLOAD_HOURS,
            "wind_speed_10m": [2.0] * PAYLOAD_HOURS,
            "cloud_cover": [20.0] * PAYLOAD_HOURS,
        },
    }


def make_stub_service(artifacts_dir: Path) -> ForecastingService:
    """เขียน stub artifacts (SpyModel) ลง disk แล้วโหลดผ่าน load_models() จริง"""
    joblib.dump(
        {
            "model": SpyModel(return_value=list(EXPECTED_HOURLY)),
            "model_name": "xgboost",
            "model_version": "xgb-v1",
            "feature_names": HOURLY_FEATURE_NAMES,
            "metadata": {},
        },
        artifacts_dir / HOURLY_MODEL_FILENAME,
    )
    joblib.dump(
        {
            "model": SpyModel(return_value=list(EXPECTED_DAILY)),
            "model_name": "xgboost",
            "model_version": "xgb-v1",
            "feature_names": DAILY_FEATURE_NAMES,
            "metadata": {"reference_plant_ids": list(REFERENCE_PLANT_IDS)},
        },
        artifacts_dir / "daily_model.joblib",
    )
    joblib.dump(
        {
            "model": SpyInvestmentModel(),
            "model_name": "hist_gradient_boosting",
            "model_version": "investment-hist-gradient-boosting-test",
            "feature_names": [
                "latitude",
                "longitude",
                "capacity_kwp",
                "installation_cost_thb",
                "monthly_electricity_bill_thb",
                "electricity_rate_thb_per_kwh",
                "self_consumption_pct",
                "roof_shading_pct",
                "roof_orientation",
            ],
            "metadata": {
                "target_names": [
                    "annual_generation_kwh",
                    "annual_savings_thb",
                    "payback_years",
                ],
                "disclaimer": "test investment disclaimer",
            },
        },
        artifacts_dir / INVESTMENT_MODEL_FILENAME,
    )
    service = ForecastingService(artifacts_dir=str(artifacts_dir))
    service.load_models()
    return service


@pytest.fixture()
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """TestClient + sqlite test DB + stub artifact + stub weather

    คืน {"client", "session_factory", "db_path"}
    """
    # ---- sqlite ไฟล์ชั่วคราว (ไม่ใช้ PostgreSQL จริง) ----
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def override_get_db() -> Any:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # ให้ dependency db_session (ที่ wrap get_session_factory) ใช้ engine เดียวกัน
    app.dependency_overrides[db_session] = override_get_db

    # ---- stub artifact (SpyModel) ----
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir()
    app.state.forecasting = make_stub_service(artifacts_dir)

    # ---- stub weather (canned payload, ไม่ยิง Open-Meteo จริง) ----
    async def fake_fetch(
        latitude: float,
        longitude: float,
        forecast_days: int = 3,
        client: Any = None,
    ) -> dict[str, Any]:
        fake_fetch.calls.append((latitude, longitude, forecast_days))
        return make_weather_payload()

    fake_fetch.calls = []  # type: ignore[attr-defined]
    monkeypatch.setattr(weather_service, "fetch_hourly_forecast", fake_fetch)

    yield {
        "client": TestClient(app),
        "session_factory": testing_session,
        "fetch_calls": fake_fetch.calls,  # type: ignore[attr-defined]
    }

    app.dependency_overrides.clear()
    app.state.forecasting = None
    weather_service.clear_weather_cache()
    engine.dispose()


@pytest.fixture()
def client(api: dict[str, Any]) -> TestClient:
    return api["client"]  # type: ignore[no-any-return]


@pytest.fixture()
def session_factory(api: dict[str, Any]) -> Callable[[], Any]:
    return api["session_factory"]  # type: ignore[no-any-return]

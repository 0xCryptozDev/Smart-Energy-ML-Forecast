"""Integration tests ตาม Project.md §19 rule 5:

(a) spy/mock predict() — ยืนยันว่า ForecastingService เรียก model.predict() ของ
    artifact จริง (stub artifact bundle แทนโมเดลจริง)
(b) เมื่อ artifact หาย/เสีย → ModelArtifactError ต้อง raise
    และ **ไม่มีค่าพยากรณ์ใด ๆ ถูกส่งกลับ** (ห้าม fallback เป็นสูตร/ค่า mock)
"""

from pathlib import Path

import joblib
import pandas as pd
import pytest

from app.services.forecasting import (
    HOURLY_MODEL_FILENAME,
    ForecastingService,
    ModelArtifactError,
)


class SpyModel:
    """Stub โมเดลที่บันทึกว่าถูกเรียก predict() หรือไม่ (คืนค่าคงที่เพื่อ assertion เท่านั้น)"""

    def __init__(self, return_value):
        self.return_value = return_value
        self.predict_calls: list = []

    def predict(self, features):
        self.predict_calls.append(features)
        return self.return_value


def make_service_with_stub_artifacts(tmp_path: Path) -> ForecastingService:
    """เขียน stub artifacts (joblib) ลง disk แล้วโหลดผ่าน load_models() จริง

    คืน service ที่โหลด artifact แล้ว — spy อยู่ที่ service.hourly.model /
    service.daily.model (joblib load สร้าง object ใหม่ จึงต้องดึงกลับจาก service)
    """
    joblib.dump(
        {
            "model": SpyModel(return_value=[3.1, 2.5]),
            "model_name": "xgboost",
            "model_version": "xgb-v1",
            "feature_names": ["irradiation", "ambient_temperature", "hour"],
            "metadata": {},
        },
        tmp_path / HOURLY_MODEL_FILENAME,
    )
    joblib.dump(
        {
            "model": SpyModel(return_value=[15.7]),
            "model_name": "xgboost",
            "model_version": "xgb-v1",
            "feature_names": ["daily_irradiation", "day_of_year"],
            "metadata": {},
        },
        tmp_path / "daily_model.joblib",
    )

    service = ForecastingService(artifacts_dir=str(tmp_path))
    service.load_models()
    return service


def test_predict_calls_real_model_predict(tmp_path: Path) -> None:
    """(a) predict_hourly/predict_daily ต้องเรียก model.predict() ของ artifact จริง"""
    service = make_service_with_stub_artifacts(tmp_path)
    hourly_spy = service.hourly.model
    daily_spy = service.daily.model

    hourly_features = pd.DataFrame(
        {"irradiation": [0.8, 0.6], "ambient_temperature": [32.0, 31.0], "hour": [11, 12]}
    )
    daily_features = pd.DataFrame({"daily_irradiation": [6.2], "day_of_year": [297]})

    hourly_result = service.predict_hourly(hourly_features)
    daily_result = service.predict_daily(daily_features)

    # spy ยืนยันว่าโมเดลถูกเรียกจริง 1 ครั้งต่อโมเดล ด้วย feature ที่ส่งเข้าไป
    assert len(hourly_spy.predict_calls) == 1
    assert hourly_spy.predict_calls[0] is hourly_features
    assert len(daily_spy.predict_calls) == 1
    assert daily_spy.predict_calls[0] is daily_features
    # ค่าที่คืนมาเป็นค่าจากโมเดล ไม่ใช่ค่าที่ service คำนวณเอง
    assert list(hourly_result) == [3.1, 2.5]
    assert list(daily_result) == [15.7]


def test_predict_rejects_feature_schema_mismatch(tmp_path: Path) -> None:
    """feature ไม่ตรง schema ตอน train ต้อง raise ไม่เรียกโมเดล"""
    service = make_service_with_stub_artifacts(tmp_path)
    hourly_spy = service.hourly.model

    bad_features = pd.DataFrame({"wrong_column": [1.0]})
    with pytest.raises(ValueError, match="Feature schema mismatch"):
        service.predict_hourly(bad_features)
    assert hourly_spy.predict_calls == []  # โมเดลไม่ถูกเรียก


def test_missing_artifact_raises_and_returns_no_predictions(tmp_path: Path) -> None:
    """(b) artifact หาย → ModelArtifactError raise และไม่มีค่าพยากรณ์คืนกลับ"""
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    service = ForecastingService(artifacts_dir=str(empty_dir))

    with pytest.raises(ModelArtifactError, match="Missing hourly model artifact"):
        service.load_models()

    # หลังจากโหลดไม่สำเร็จ ทุกความพยายามพยากรณ์ต้อง raise — ไม่มีค่าใดคืนกลับ
    features = pd.DataFrame({"irradiation": [0.8]})
    with pytest.raises(ModelArtifactError, match="refusing to predict"):
        service.predict_hourly(features)
    with pytest.raises(ModelArtifactError, match="refusing to predict"):
        service.predict_daily(features)
    assert service.loaded is False

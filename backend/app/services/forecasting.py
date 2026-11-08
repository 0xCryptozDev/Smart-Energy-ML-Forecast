"""Forecasting service — โหลด model artifact และเรียก predict() เท่านั้น.

ข้อบังคับสูงสุด (Project.md §19 rule 1, rule 2):
- ค่ากำลังผลิตรายชั่วโมง (kW) และพลังงานรายวัน (kWh) ต้องมาจาก `model.predict()`
  ของ artifact ที่ฝึกและบันทึกจริงเท่านั้น
- **ห้ามมี** สูตรฟิสิกส์ (capacity × irradiance × efficiency, power × time,
  kWp scaling), ค่า mock หรือ hardcoded prediction ในไฟล์นี้โดยเด็ดขาด
- ถ้า artifact หาย/โหลดไม่ได้ → raise ModelArtifactError ให้ API ตอบ error ชัดเจน
  (ไม่มี fallback เป็นสูตร)
"""

import logging
import os
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.model_loader import (
    ArtifactBundle,
    load_artifact_bundle,
    validate_feature_schema,
)

logger = logging.getLogger("backend.forecasting")

# ชื่อไฟล์ artifact ที่ pipeline ฝั่ง ml/ ต้องสร้างไว้ใน MODEL_ARTIFACTS_DIR
HOURLY_MODEL_FILENAME = "hourly_model.joblib"
CAPACITY_MODEL_FILENAME = "hourly_capacity_model.joblib"
DAILY_MODEL_FILENAME = "daily_model.joblib"
FEATURE_SCHEMA_FILENAME = "feature_schema.json"


class ModelArtifactError(RuntimeError):
    """โหลด model artifact ไม่สำเร็จ — ระบบจะไม่พยากรณ์ใด ๆ จนกว่าจะแก้ไข artifact"""


class ForecastingService:
    """โหลด artifact (hourly + daily) ครั้งเดียวตอน startup และ expose predict()

    การใช้งาน: สร้างครั้งเดียวใน main.py lifespan → เก็บใน app.state.forecasting
    """

    def __init__(self, artifacts_dir: str | None = None) -> None:
        self.artifacts_dir = Path(
            artifacts_dir or os.environ.get("MODEL_ARTIFACTS_DIR", "ml/artifacts")
        )
        self.hourly: ArtifactBundle | None = None
        self.daily: ArtifactBundle | None = None

    # ------------------------------------------------------------------ load

    def load_models(self) -> None:
        """โหลด model artifacts ทั้งสองชุด — ถ้าไฟล์ไม่มี/เสีย ให้ raise ทันที

        ไม่มี fallback ใด ๆ: ระบบจะไม่พยากรณ์จนกว่า artifact จะพร้อม (§19 rule 2)
        """
        filename = CAPACITY_MODEL_FILENAME if (self.artifacts_dir / CAPACITY_MODEL_FILENAME).exists() else HOURLY_MODEL_FILENAME
        self.hourly = self._load_one(filename, "hourly")
        self.daily = self._load_one(DAILY_MODEL_FILENAME, "daily")

    def _load_one(self, filename: str, label: str) -> ArtifactBundle:
        path = self.artifacts_dir / filename
        if not path.exists():
            raise ModelArtifactError(
                f"Missing {label} model artifact at '{path}'. "
                "Run the ML training pipeline (ml/scripts) to produce it. "
                "The API will not generate predictions without a real artifact."
            )
        try:
            bundle = load_artifact_bundle(path)
        except Exception as exc:  # noqa: BLE001 - artifact เสียหายต้อง fail ชัดเจน
            raise ModelArtifactError(
                f"Failed to load {label} model artifact at '{path}': {exc}"
            ) from exc
        logger.info("Loaded %s model artifact from %s", label, path)
        return bundle

    # ------------------------------------------------------------- status

    @property
    def loaded(self) -> bool:
        """True เมื่อ artifact ทั้งสองชุดโหลดสำเร็จ"""
        return self.hourly is not None and self.daily is not None

    def describe(self) -> str:
        """รายละเอียด artifact ที่โหลดไว้ (ใช้แสดงใน /health)"""
        if not self.loaded:
            return "not loaded (missing or corrupt artifacts)"
        assert self.hourly is not None and self.daily is not None  # for type checkers
        return (
            f"hourly={self.hourly.model_name}:{self.hourly.model_version}, "
            f"daily={self.daily.model_name}:{self.daily.model_version}"
        )

    # ------------------------------------------------------------ predict

    def predict_hourly(self, features: pd.DataFrame) -> np.ndarray:
        """เรียก predict() ของโมเดลรายชั่วโมง → กำลังผลิต (kW)

        Args:
            features: DataFrame ที่มีคอลัมน์ตรงกับ feature schema ตอน train

        Raises:
            ModelArtifactError: ถ้ายังไม่ได้โหลด artifact หรือ feature ไม่ตรง schema
        """
        if self.hourly is None:
            raise ModelArtifactError(
                "Hourly model artifact is not loaded — refusing to predict "
                "(no formula/mock fallback allowed, Project.md §19)."
            )
        validate_feature_schema(features, self.hourly.feature_names)
        # ✅ ไม่ต้อง preprocess แยก — artifact ที่ทีม ml ส่งมาพร้อม predict() ที่
        #    รวม preprocessing ไว้แล้ว (hourly = XGBRegressor, daily = sklearn
        #    Pipeline) — feature DataFrame ที่สร้างฝั่ง weather.py ใช้ได้ตรง ๆ
        return self.hourly.model.predict(features)

    def predict_daily(self, features: pd.DataFrame) -> np.ndarray:
        """เรียก predict() ของโมเดลพลังงานรายวัน → พลังงาน (kWh)

        **ห้าม** ใช้ผลรวมจากโมเดลรายชั่วโมง หรือ power × time แทนการเรียกโมเดลนี้
        """
        if self.daily is None:
            raise ModelArtifactError(
                "Daily model artifact is not loaded — refusing to predict "
                "(no formula/mock fallback allowed, Project.md §19)."
            )
        validate_feature_schema(features, self.daily.feature_names)
        return self.daily.model.predict(features)

"""Model artifact loading helpers (joblib).

Artifact ที่ฝั่ง ml/scripts ต้องสร้าง (Project.md §6.2 step 11):
- โมเดล hourly และ daily แยกไฟล์ (ต่าง target ต่างฝึก)
- feature schema / feature names ที่ใช้ตอน train (เก็บพร้อม metadata)
- preprocessing pipeline (ถ้ามี) พร้อม preprocessing version

ไฟล์นี้ทำหน้าที่ **โหลดและตรวจสอบเท่านั้น** — ไม่มีการฝึกโมเดลและ
ไม่มีการคำนวณค่าพยากรณ์ใด ๆ
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import joblib

logger = logging.getLogger("backend.ml")


@dataclass(frozen=True)
class ArtifactBundle:
    """ผลโหลด artifact หนึ่งชุด (hourly หรือ daily)"""

    model: object                      # โมเดล/pipeline ที่มี .predict()
    model_name: str                    # เช่น "random_forest" / "xgboost"
    model_version: str                 # เช่น "xgb-v1"
    feature_names: tuple[str, ...]     # feature schema ตอน train (ลำดับสำคัญ)
    metadata: dict                     # metadata อื่น ๆ ที่บันทึกมาพร้อม artifact


def load_artifact_bundle(path: Path) -> ArtifactBundle:
    """โหลด artifact ไฟล์เดียว (joblib) และตรวจโครงสร้างขั้นต่ำ

    Raises:
        ValueError: ถ้าไฟล์โหลดได้แต่โครงสร้างไม่ตรงที่ระบบคาดหวัง
        ข้อผิดพลาดอื่นจาก joblib (ไฟล์เสียหาย) จะปล่อยให้ caller จัดการ
    """
    artifact = joblib.load(path)
    if not isinstance(artifact, dict) or "model" not in artifact:
        raise ValueError(
            f"Artifact at '{path}' has unexpected structure: "
            "expected a dict with at least the 'model' key "
            "(see ml/scripts save format)"
        )
    model = artifact["model"]
    if not hasattr(model, "predict"):
        raise ValueError(
            f"Artifact at '{path}' does not expose a predict() method — "
            "refusing to use it for forecasting"
        )
    feature_names = tuple(artifact.get("feature_names") or ())
    return ArtifactBundle(
        model=model,
        model_name=str(artifact.get("model_name", "unknown")),
        model_version=str(artifact.get("model_version", "unknown")),
        feature_names=feature_names,
        metadata=dict(artifact.get("metadata") or {}),
    )


def load_feature_schema(path: Path) -> list[str]:
    """โหลด feature schema (feature_schema.json) ที่ใช้ตอน train"""
    with Path(path).open(encoding="utf-8") as f:
        schema = json.load(f)
    if not isinstance(schema, list) or not all(isinstance(x, str) for x in schema):
        raise ValueError(f"Feature schema at '{path}' must be a list of column names")
    return schema


def validate_feature_schema(
    features: object, expected_columns: tuple[str, ...] | list[str]
) -> None:
    """ตรวจว่า DataFrame ที่จะให้โมเดล predict มีคอลัมน์ครบตาม schema ตอน train

    Placeholder เพื่อกัน feature mismatch ระหว่าง train ↔ inference (§19 rule 7)
    """
    import pandas as pd

    if not isinstance(features, pd.DataFrame):
        raise ValueError("features must be a pandas DataFrame")
    if not expected_columns:
        # artifact ยังไม่ได้แนบ schema → แจ้งเตือนแล้วผ่านไปก่อน (จะบังคับหลังจากฝึกจริง)
        logger.warning("Artifact has no feature schema recorded; skipping validation")
        return
    missing = [c for c in expected_columns if c not in features.columns]
    if missing:
        raise ValueError(
            f"Feature schema mismatch: missing columns {missing} "
            "(inference features must match training schema exactly)"
        )


# ✅ ปิดงาน C2: artifact ที่ทีม ml ส่งมาตั้งแต่ hourly/daily แล้วรวม preprocessing
#    ไว้ในตัว object ที่มี .predict() (daily เป็น sklearn Pipeline) — ไม่ต้องโหลด
#    pipeline แยกอีก · ถ้า artifact ในอนาคตแยก preprocessing ค่อยเพิ่มขั้น transform
#    ที่นี่พร้อมตรวจ preprocessing version

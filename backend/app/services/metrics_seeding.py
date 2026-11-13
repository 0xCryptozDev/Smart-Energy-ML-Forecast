"""Seeding ผลประเมินโมเดล (FR-11) จาก evaluation reports ของทีม ml ตอน startup.

อ่านไฟล์ที่ทีม ml/ สร้างไว้ใน MODEL_ARTIFACTS_DIR:
- ``evaluation_report.json``        — รายชั่วโมง (ทีม A): results.<model>.test.{mae_kw,rmse_kw,r2}
- ``daily_evaluation_report.json``  — รายวัน (ทีม B): test.<model>.{mae,rmse,r2}
                                     test_period จาก metadata.split.test.dates

กติกา: **idempotent** — ถ้าข้อมูลตรงกับ reports แล้วจะไม่แตะ; ถ้า artifact
เปลี่ยนหลัง retrain จะ synchronize ตารางให้หน้า Present แสดงโมเดลที่ active จริง
ไฟล์หาย / JSON เสีย → log warning แล้วผ่าน (endpoint /models/metrics ยังตอบ
ได้ปกติ แค่ว่าง) — ค่า mae/rmse/r2 เป็น**ข้อมูล input จากทีม ml** ไม่ใช่ค่า
พยากรณ์ที่ระบบคำนวณเอง จึงไม่ขัด §19
"""

import json
import logging
from pathlib import Path
from typing import Any

from sqlalchemy import exc as sqlalchemy_exc

from app.db.models import ModelMetrics

logger = logging.getLogger("backend.metrics_seeding")

HOURLY_REPORT_FILENAME = "evaluation_report_capacity.json"
LEGACY_HOURLY_REPORT_FILENAME = "evaluation_report.json"
DAILY_REPORT_FILENAME = "daily_evaluation_report.json"
TEST_PERIOD_MAX_LENGTH = 100


def _date_range(dates: list[str]) -> str | None:
    """แปลงรายการวันที่ test set เป็นช่วง "แรก..ท้าย" เช่น "2020-06-13..2020-06-17\""""
    if not dates:
        return None
    return f"{dates[0]}..{dates[-1]}"


def _rows_from_hourly_report(report: dict[str, Any]) -> list[ModelMetrics]:
    """โครง hourly (ทีม A): results.<model_name>.test.{mae_kw, rmse_kw, r2}

    ไฟล์ไม่มีวันที่ split เป็นรายวัน (มีแต่ข้อความ "time-based 60/20/20 ตามวัน")
    จึงใช้ข้อความนั้นเป็น test_period
    """
    version = str(report.get("model_version", "unknown"))
    rows: list[ModelMetrics] = []
    for model_name, result in (report.get("results") or {}).items():
        test = (result.get("test_all") or result.get("test")) if isinstance(result, dict) else None
        if not test or "mae_kw" not in test:
            continue
        rows.append(
            ModelMetrics(
                model_name=str(model_name),
                model_version=version,
                mae=float(test["mae_kw"]),
                rmse=float(test["rmse_kw"]),
                r2=float(test["r2"]),
                test_period=(str(report.get("split"))[:TEST_PERIOD_MAX_LENGTH]
                             if report.get("split") else None),
            )
        )
    return rows


def _rows_from_daily_report(report: dict[str, Any]) -> list[ModelMetrics]:
    """โครง daily (ทีม B): test.<model_name>.{mae, rmse, r2} — ต่อโมเดล 1 เซกชัน"""
    version = str(report.get("model_version", "unknown"))
    test_dates = (
        report.get("metadata", {}).get("split", {}).get("test", {}).get("dates") or []
    )
    test_period = _date_range([str(d) for d in test_dates])
    rows: list[ModelMetrics] = []
    for model_name, test in (report.get("test") or {}).items():
        if not isinstance(test, dict) or "mae" not in test:
            continue
        rows.append(
            ModelMetrics(
                model_name=str(model_name),
                model_version=version,
                mae=float(test["mae"]),
                rmse=float(test["rmse"]),
                r2=float(test["r2"]),
                test_period=test_period,
            )
        )
    return rows


def _load_report_rows(path: Path) -> list[ModelMetrics]:
    if not path.exists():
        logger.warning("Evaluation report not found, skipping: %s", path)
        return []
    try:
        with path.open(encoding="utf-8") as handle:
            report = json.load(handle)
    except (OSError, ValueError) as exc:
        logger.warning("Failed to read/parse evaluation report %s: %s", path, exc)
        return []
    if path.name in {HOURLY_REPORT_FILENAME, LEGACY_HOURLY_REPORT_FILENAME}:
        return _rows_from_hourly_report(report)
    return _rows_from_daily_report(report)


def seed_model_metrics(session_factory: Any, artifacts_dir: Path | str) -> int:
    """เติมตาราง model_metrics จาก evaluation reports — คืนจำนวนแถวที่ insert

    - ตารางว่าง → insert แถวจากทั้งสองไฟล์ (ถ้ามี) แล้วคืนจำนวนแถว
    - ตารางมีข้อมูลตรงกับ reports → ไม่แตะ (idempotent) คืน 0
    - ตารางมีข้อมูลเก่าจาก artifact ก่อน retrain → แทนที่ด้วย report ปัจจุบัน
    - ไฟล์หาย/เสีย → ไม่ insert คืน 0 (warning แล้วผ่าน)
    - error DB → log warning แล้วผ่าน (ไม่ทำ server ตายตอน startup)
    """
    artifacts = Path(artifacts_dir)
    hourly_report = artifacts / HOURLY_REPORT_FILENAME
    if not hourly_report.exists():
        hourly_report = artifacts / LEGACY_HOURLY_REPORT_FILENAME
    rows = _load_report_rows(hourly_report)
    rows += _load_report_rows(artifacts / DAILY_REPORT_FILENAME)
    if not rows:
        return 0

    db = session_factory()
    try:
        existing = db.query(ModelMetrics).all()

        def signature(row: ModelMetrics) -> tuple:
            return (
                row.model_name,
                row.model_version,
                round(float(row.mae), 9),
                round(float(row.rmse), 9),
                round(float(row.r2), 9),
                row.test_period,
            )

        existing_signatures = sorted(map(signature, existing), key=repr)
        report_signatures = sorted(map(signature, rows), key=repr)
        if existing_signatures == report_signatures:
            logger.info("model_metrics already matches evaluation reports")
            return 0
        if existing:
            db.query(ModelMetrics).delete()
        db.add_all(rows)
        db.commit()
        logger.info("Seeded %d model_metrics row(s) from evaluation reports", len(rows))
        return len(rows)
    except sqlalchemy_exc.SQLAlchemyError as exc:
        db.rollback()
        logger.warning("Failed to seed model_metrics: %s", exc)
        return 0
    finally:
        db.close()

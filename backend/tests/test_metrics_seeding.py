"""Tests ของ metrics seeding — เติม model_metrics จาก evaluation reports ตอน startup

โครง JSON ตัวอย่างด้านล่างคัดลอกตามไฟล์จริงของทีม ml:
- hourly  (evaluation_report.json, ทีม A): results.<model>.test.{mae_kw,rmse_kw,r2}
- daily   (daily_evaluation_report.json, ทีม B): test.<model>.{mae,rmse,r2}
  + metadata.split.test.dates → test_period "แรก..ท้าย"
"""

import json
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db.models import Base, ModelMetrics
from app.services.metrics_seeding import seed_model_metrics

HOURLY_REPORT = {
    "task": "hourly_power_kw",
    "model_version": "xgboost-v1",
    "split": "time-based 60/20/20 ตามวัน (ไม่สุ่ม)",
    "results": {
        "baseline_climatology": {"test": {"mae_kw": 1647.77, "rmse_kw": 3113.14, "r2": 0.7784}},
        "random_forest": {"test": {"mae_kw": 714.17, "rmse_kw": 1608.11, "r2": 0.9409}},
        "xgboost": {"test": {"mae_kw": 632.79, "rmse_kw": 1537.29, "r2": 0.946}},
    },
}

DAILY_REPORT = {
    "task": "daily_energy_kwh",
    "model_version": "daily-xgboost-v1",
    "test": {
        "baseline": {"mae": 19148.38, "rmse": 22443.42, "r2": 0.3388},
        "random_forest": {"mae": 16894.55, "rmse": 19906.31, "r2": 0.4799},
        "xgboost": {"mae": 10090.02, "rmse": 14362.32, "r2": 0.7293},
    },
    "metadata": {"split": {"test": {"dates": ["2020-06-13", "2020-06-14", "2020-06-17"]}}},
}


def make_session_factory(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'metrics.db'}", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def write_reports(tmp_path: Path, hourly=HOURLY_REPORT, daily=DAILY_REPORT) -> Path:
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    if hourly is not None:
        (artifacts / "evaluation_report.json").write_text(json.dumps(hourly), encoding="utf-8")
    if daily is not None:
        (artifacts / "daily_evaluation_report.json").write_text(json.dumps(daily), encoding="utf-8")
    return artifacts


def test_seed_inserts_rows_from_both_reports(tmp_path: Path) -> None:
    artifacts = write_reports(tmp_path)
    factory = make_session_factory(tmp_path)

    inserted = seed_model_metrics(factory, artifacts)
    assert inserted == 6  # hourly 3 โมเดล + daily 3 โมเดล

    db = factory()
    try:
        rows = db.query(ModelMetrics).order_by(ModelMetrics.id).all()
    finally:
        db.close()
    by_name = {(row.model_name, row.model_version): row for row in rows}
    hourly_xgb = by_name[("xgboost", "xgboost-v1")]
    assert hourly_xgb.mae == 632.79 and hourly_xgb.rmse == 1537.29 and hourly_xgb.r2 == 0.946
    assert hourly_xgb.test_period == "time-based 60/20/20 ตามวัน (ไม่สุ่ม)"
    daily_xgb = by_name[("xgboost", "daily-xgboost-v1")]
    assert daily_xgb.mae == 10090.02 and daily_xgb.r2 == 0.7293
    assert daily_xgb.test_period == "2020-06-13..2020-06-17"
    assert ("baseline", "daily-xgboost-v1") in by_name


def test_seed_is_idempotent_when_data_exists(tmp_path: Path) -> None:
    artifacts = write_reports(tmp_path)
    factory = make_session_factory(tmp_path)

    assert seed_model_metrics(factory, artifacts) == 6
    assert seed_model_metrics(factory, artifacts) == 0  # มีข้อมูลแล้ว → ไม่แตะ

    db = factory()
    try:
        count = db.execute(text("SELECT COUNT(*) FROM model_metrics")).scalar()
    finally:
        db.close()
    assert count == 6  # ไม่มีการ insert ซ้ำ


def test_seed_tolerates_missing_reports(tmp_path: Path) -> None:
    factory = make_session_factory(tmp_path)
    assert seed_model_metrics(factory, tmp_path / "no-such-dir") == 0
    assert seed_model_metrics(factory, write_reports(tmp_path, daily=None)) == 3  # เฉพาะ hourly

    db = factory()
    try:
        rows = db.query(ModelMetrics).all()
    finally:
        db.close()
    assert {row.model_version for row in rows} == {"xgboost-v1"}


def test_seed_tolerates_corrupt_json(tmp_path: Path) -> None:
    artifacts = write_reports(tmp_path, hourly={"results": {"xgboost": {"test": {}}}})
    (artifacts / "daily_evaluation_report.json").write_text("{not-json", encoding="utf-8")
    factory = make_session_factory(tmp_path)

    # hourly มี section test ว่าง (ไม่มี mae_kw) + daily JSON เสีย → ไม่ insert และไม่ crash
    assert seed_model_metrics(factory, artifacts) == 0

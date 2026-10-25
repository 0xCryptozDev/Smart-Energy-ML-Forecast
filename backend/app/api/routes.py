"""REST API routes (FastAPI APIRouter) — API contract v1.

ตามสัญญา Project.md §12:
| Method | Endpoint                     | หน้าที่                       | FR   |
|--------|------------------------------|-------------------------------|------|
| GET    | /api/v1/locations            | รายชื่อจังหวัดและพิกัด          | FR-01 |
| POST   | /api/v1/forecasts            | สร้างผลพยากรณ์                 | FR-03, FR-04, FR-05 |
| GET    | /api/v1/forecasts            | ดูประวัติพร้อม pagination       | FR-10 |
| GET    | /api/v1/forecasts/{id}       | ดูผลพยากรณ์ตาม ID             | FR-10 |
| GET    | /api/v1/models/metrics       | แสดงผลประเมินโมเดล             | FR-11 |

สถานะ scaffold: endpoint พยากรณ์/ประวัติยังเป็น stub (501 Not Implemented)
ยกเว้น /locations ที่อ่านจากไฟล์ static JSON ได้ทันที (ไม่มีการสร้างค่าพยากรณ์)
"""

import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request, status

from app.schemas.forecast import ForecastRequest

logger = logging.getLogger("backend.api")

api_router = APIRouter(prefix="/api/v1")

# ไฟล์รายชื่อจังหวัด (ข้อมูล static ที่ตรวจสอบได้ ไม่ใช่ค่าพยากรณ์)
_LOCATIONS_FILE = Path(__file__).resolve().parent.parent / "data" / "locations_th.json"


@api_router.get("/locations", tags=["locations"])
def list_locations() -> dict:
    """รายชื่อจังหวัดและพิกัดที่ระบบรองรับ (FR-01)

    อ่านจาก app/data/locations_th.json (พิกัดจริงของจังหวัด)
    """
    if not _LOCATIONS_FILE.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="locations data file is missing",
        )
    with _LOCATIONS_FILE.open(encoding="utf-8") as f:
        locations = json.load(f)
    return {"locations": locations, "count": len(locations)}


@api_router.post("/forecasts", tags=["forecasts"])
def create_forecast(request: ForecastRequest, http_request: Request) -> dict:
    """สร้างผลพยากรณ์กำลังผลิตรายชั่วโมง (kW) และพลังงานรายวัน (kWh) (FR-03, FR-04, FR-05)

    ขั้นตอนที่ต้องทำ (ยังไม่ implement):
      1. เรียก Open-Meteo ด้วย services.weather (timeout + error handling)
      2. แปลงข้อมูลอากาศเป็น feature ที่ตรงกับตอน train
      3. เรียก predict() ของโมเดลรายชั่วโมง → kW, โมเดลรายวัน → kWh (แยกกัน, §19 rule 1)
      4. เรียงลำดับผลรายชั่วโมงเป็นคำแนะนำช่วงเวลา (services.recommendations)
      5. บันทึก forecast run ลง PostgreSQL

    **ห้าม** คำนวณค่าพยากรณ์ด้วยสูตร/ค่า mock — ถ้า model artifact ไม่พร้อม
    ต้องตอบ error อย่างชัดเจน
    """
    # ตรวจสถานะโมเดลก่อน เพื่อ fail อย่างชัดเจนแทนการส่งค่าจากสูตร
    service = getattr(http_request.app.state, "forecasting", None)
    if service is None or not service.loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Model artifacts are not loaded. "
                "Forecast is unavailable — the system never falls back to "
                "formula/mock predictions (Project.md §19)."
            ),
        )
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="POST /forecasts is not implemented yet (scaffold)",
    )


@api_router.get("/forecasts", tags=["forecasts"])
def list_forecasts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> dict:
    """ดูประวัติการพยากรณ์พร้อม pagination (FR-10) — stub"""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="GET /forecasts is not implemented yet (scaffold)",
    )


@api_router.get("/forecasts/{forecast_id}", tags=["forecasts"])
def get_forecast(forecast_id: str) -> dict:
    """ดูผลพยากรณ์ตาม ID (FR-10) — stub"""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="GET /forecasts/{id} is not implemented yet (scaffold)",
    )


@api_router.get("/models/metrics", tags=["models"])
def get_model_metrics() -> dict:
    """แสดงผลประเมินโมเดล MAE / RMSE / R² ของ RF และ XGBoost (FR-11) — stub"""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="GET /models/metrics is not implemented yet (scaffold)",
    )

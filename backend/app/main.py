"""FastAPI application entry point.

- โหลด model artifact (hourly + daily) ตอน startup ผ่าน services.forecasting
- หาก artifact หาย/เสีย: บันทึกสถานะไว้และให้ endpoint พยากรณ์ตอบ error ชัดเจน
  **ห้าม fallback ไปใช้สูตรคำนวณ** (Project.md §19 rule 2)
- เก็บ timestamp เป็น UTC และแสดงผล timezone Asia/Bangkok
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.db.models import Base
from app.db.session import get_engine, get_session_factory
from app.services.forecasting import ForecastingService
from app.services.metrics_seeding import seed_model_metrics

logger = logging.getLogger("backend")
logging.basicConfig(level=logging.INFO)

# Origins ของ frontend (React + Vite dev server) — browser ยิงข้าม origin ตรงเข้า backend
DEFAULT_FRONTEND_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


def _frontend_origins() -> list[str]:
    """Return local origins plus optional comma-separated production origins."""
    configured = os.environ.get("FRONTEND_ORIGINS", "")
    production_origins = [
        origin.strip().rstrip("/")
        for origin in configured.split(",")
        if origin.strip()
    ]
    return list(dict.fromkeys([*DEFAULT_FRONTEND_ORIGINS, *production_origins]))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """โหลด model artifacts และเตรียม schema ฐานข้อมูลครั้งเดียวตอน startup"""
    service = ForecastingService()
    app.state.forecasting = service
    try:
        service.load_models()
        logger.info("Model artifacts loaded: %s", service.describe())
    except Exception as exc:  # noqa: BLE001 - ต้องจับทุก error เพื่อไม่ให้ server ล่ม
        # สถานะ loaded=False → /api/v1/forecasts จะตอบ 503 พร้อมข้อความ error ชัดเจน
        # ไม่มี fallback เป็นสูตร/ค่า mock ตาม Project.md §19
        logger.error("Failed to load model artifacts: %s", exc)

    # สร้างตารางถ้ายังไม่มี — DB ล่มตอน startup ต้องไม่ทำ server ตาย
    # (log error แล้วปล่อยให้ endpoint ที่ใช้ DB ตอบ 503 ภายหลัง)
    try:
        Base.metadata.create_all(get_engine())
        logger.info("Database schema verified/created")
        # เติมผลประเมินโมเดลจาก evaluation reports (idempotent — มีข้อมูลแล้วไม่แตะ)
        seeded = seed_model_metrics(get_session_factory(), service.artifacts_dir)
        if seeded:
            logger.info("Model metrics seeded from evaluation reports: %d row(s)", seeded)
    except Exception as exc:  # noqa: BLE001 - DB ล่มตอน startup ต้องไม่ crash
        logger.error("Database initialization failed at startup: %s", exc)
    yield
    app.state.forecasting = None


app = FastAPI(
    title="Solar Energy ML Forecast API",
    version="0.1.0",
    description=(
        "REST API พยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์ด้วย Machine Learning "
        "และประเมินความคุ้มทุนสำหรับบ้านจาก artifacts ที่ฝึกจริงเท่านั้น"
    ),
    lifespan=lifespan,
)

# อนุญาต frontend dev server (Vite) เรียก API ข้าม origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=_frontend_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["health"])
def health() -> dict:
    """ตรวจสอบสถานะ Backend (FR-08)

    รายงานสถานะโหลดของ model artifact เพื่อให้เห็นชัดว่าระบบพร้อมพยากรณ์หรือไม่
    """
    service: ForecastingService | None = getattr(app.state, "forecasting", None)
    return {
        "status": "ok",
        "service": "solar-energy-ml-forecast-backend",
        "models_loaded": bool(service and service.loaded),
        "investment_model_loaded": bool(service and service.investment is not None),
        "models_detail": service.describe() if service else "not initialized",
    }


app.include_router(api_router)

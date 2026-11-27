"""REST API routes (FastAPI APIRouter) — API contract v1.

ตามสัญญา Project.md §12:
| Method | Endpoint                     | หน้าที่                       | FR   |
|--------|------------------------------|-------------------------------|------|
| GET    | /api/v1/locations            | รายชื่อจังหวัดและพิกัด          | FR-01 |
| POST   | /api/v1/forecasts            | สร้างผลพยากรณ์                 | FR-03, FR-04, FR-05 |
| GET    | /api/v1/forecasts            | ดูประวัติพร้อม pagination       | FR-10 |
| GET    | /api/v1/forecasts/{id}       | ดูผลพยากรณ์ตาม ID             | FR-10 |
| GET    | /api/v1/models/metrics       | แสดงผลประเมินโมเดล             | FR-11 |

ข้อบังคับ (Project.md §19): ค่า kW/kWh ทุกค่าต้องมาจาก predict() ของ artifact
ที่โหลดจริง — route นี้ทำหน้าที่ orchestrate เท่านั้น (เรียก weather → build
features → predict → เรียงลำดับผล → บันทึก DB) **ไม่มี** การคำนวณ/แต่งค่าพยากรณ์
"""

import functools
import csv
import json
import logging
import math
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import exc as sqlalchemy_exc
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    ForecastDaily,
    ForecastHourly,
    ForecastRun,
    InvestmentEstimate,
    Location,
    ModelMetrics,
    SolarSystemConfig,
)
from app.db.session import get_session_factory
from app.schemas.forecast import (
    DEFAULT_DISCLAIMER,
    DailyPrediction,
    ForecastRequest,
    ForecastResponse,
    HourlyPrediction,
    InvestmentRequest,
    InvestmentResponse,
    Recommendation,
)
from app.services import recommendations as recommendations_service
from app.services import weather as weather_service
from app.services.forecasting import ForecastingService, ModelArtifactError
from app.services.weather import FeatureBuildError, WeatherServiceError

logger = logging.getLogger("backend.api")

api_router = APIRouter(prefix="/api/v1")

# ไฟล์รายชื่อจังหวัด (ข้อมูล static ที่ตรวจสอบได้ ไม่ใช่ค่าพยากรณ์)
_LOCATIONS_FILE = Path(__file__).resolve().parent.parent / "data" / "locations_th.json"
_EGAT_FILE = Path(__file__).resolve().parent.parent / "data" / "egat_contract_capacity_annual.csv"
_RESIDENTIAL_EVALUATION_FILE = "residential_evaluation_report.json"
_INVESTMENT_EVALUATION_FILE = "investment_evaluation_report.json"

# Asia/Bangkok (UTC+7, ไม่มี daylight saving) — เก็บ DB เป็น UTC แสดงผลเป็น +07:00
BANGKOK_TZ = timezone(timedelta(hours=7))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def db_session() -> Generator[Session, None, None]:
    """FastAPI dependency เหมือน get_db แต่แปลง error การเชื่อมต่อ/ตั้งค่าเป็น 503"""
    try:
        factory = get_session_factory()
    except (RuntimeError, sqlalchemy_exc.SQLAlchemyError) as exc:
        logger.error("Database is unavailable: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc
    db = factory()
    try:
        yield db
    finally:
        db.close()


@functools.lru_cache(maxsize=1)
def _load_locations() -> tuple[dict[str, Any], ...]:
    """อ่านรายชื่อจังหวัดจาก static JSON (cache ไว้ใน process)"""
    if not _LOCATIONS_FILE.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="locations data file is missing",
        )
    with _LOCATIONS_FILE.open(encoding="utf-8") as f:
        locations = json.load(f)
    return tuple(locations)


def _find_province(province_code: str) -> dict[str, Any]:
    """หาจังหวัดตามรหัส — ไม่พบ → 404 (input จากภายนอกต้อง validate เสมอ)"""
    for location in _load_locations():
        if str(location.get("province_code")) == province_code:
            return location
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Unknown province_code '{province_code}' — see GET /api/v1/locations",
    )


def _to_bangkok(value: datetime) -> datetime:
    """แปลง timestamp เป็น Asia/Bangkok (+07:00) — ค่า naive ถือว่าเป็น UTC (วิธีเก็บใน DB)"""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(BANGKOK_TZ)


def _iso_bangkok(value: datetime) -> str:
    return _to_bangkok(value).isoformat()


def _model_version(service: ForecastingService) -> str:
    """model_version ของ run — สองโมเดลต่างเวอร์ชันกันให้ระบุทั้งคู่ (trace กลับได้)"""
    assert service.hourly is not None and service.daily is not None
    hourly_version = service.hourly.model_version
    daily_version = service.daily.model_version
    return hourly_version if hourly_version == daily_version else f"{hourly_version}|{daily_version}"


def _response_disclaimer(http_request: Request) -> str:
    """disclaimer ของ response — ใช้ข้อความจาก artifact metadata key "disclaimer" ถ้ามี

    ข้อความนี้เป็นเอกสาร/ข้อจำกัดที่ **ทีม ml เป็นเจ้าของ** ไม่ใช่ค่าพยากรณ์
    จึงไม่เกี่ยวกับ fallback ของค่า kW/kWh (§19 rule 1/2 ยังครบถ้วน — ค่าพยากรณ์
    มาจาก predict() เท่านั้น) ถ้า metadata ไม่ระบุ key นี้ ใช้ default ของระบบ
    """
    service: ForecastingService | None = getattr(http_request.app.state, "forecasting", None)
    if service is not None and service.hourly is not None:
        metadata_disclaimer = service.hourly.metadata.get("disclaimer")
        if service.daily is not None:
            metadata_disclaimer = service.daily.metadata.get("disclaimer") or metadata_disclaimer
        if metadata_disclaimer:
            return str(metadata_disclaimer)
        if service.hourly.metadata.get("capacity_feature"):
            return ("โมเดลรายชั่วโมงฝึกจาก UNISOLAR ประเทศออสเตรเลีย; โมเดลรายวันฝึกจากอินเดีย "
                    "ยังไม่ยืนยันความแม่นยำกับระบบจริงในไทย ผลระบบที่ไม่เคยฝึกมีความไม่แน่นอนสูง")
    return DEFAULT_DISCLAIMER


def _validate_capacity_against_metadata(service: ForecastingService, capacity_kwp: float) -> None:
    """ตรวจ system_capacity_kwp กับ metadata ของ artifact (§19 rule 8) — metadata-driven

    - ถ้า artifact metadata มี `supported_capacity_kwp` (list ของ kWp ที่มีหลักฐาน
      ข้อมูลฝึกรองรับ) → capacity ที่ไม่อยู่ใน list ตอบ 422 พร้อมข้อความข้อจำกัด
      (`capacity_limitation`) — ระบบไม่เดา list เอง
    - ถ้ายังไม่มี key นี้ (สถานะปัจจุบันของ artifact รายชั่วโมง ทีม A จะประกาศภายหลัง)
      → ผ่านเงื่อนไข >0 ของ Pydantic ตามเดิม
    """
    metadata = service.hourly.metadata if service.hourly is not None else {}
    if not math.isfinite(capacity_kwp):
        raise HTTPException(status_code=422, detail="system_capacity_kwp must be finite")
    trained_range = metadata.get("trained_capacity_kwp_range")
    if metadata.get("capacity_feature"):
        if "capacity_kwp" not in service.hourly.feature_names or not isinstance(trained_range, (list, tuple)) or len(trained_range) != 2:
            raise HTTPException(status_code=503, detail="Capacity model metadata is incomplete")
        try:
            lower, upper = map(float, trained_range)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=503, detail="Capacity model metadata has an invalid range") from exc
        if not (math.isfinite(lower) and math.isfinite(upper) and 0 < lower <= upper):
            raise HTTPException(status_code=503, detail="Capacity model metadata has an invalid range")
        if not lower <= capacity_kwp <= upper:
            raise HTTPException(status_code=422, detail=f"system_capacity_kwp must be within the trained range {lower}–{upper} kWp")
        if service.daily is not None and "capacity_kwp" in service.daily.feature_names:
            daily_range = service.daily.metadata.get("trained_capacity_kwp_range")
            if not isinstance(daily_range, (list, tuple)) or len(daily_range) != 2:
                raise HTTPException(status_code=503, detail="Daily capacity model metadata is incomplete")
            daily_lower, daily_upper = map(float, daily_range)
            if not daily_lower <= capacity_kwp <= daily_upper:
                raise HTTPException(
                    status_code=422,
                    detail=f"system_capacity_kwp must be within the daily trained range {daily_lower}–{daily_upper} kWp",
                )
        return
    supported = metadata.get("supported_capacity_kwp")
    if supported:
        supported_values = [float(value) for value in supported]
        if float(capacity_kwp) not in supported_values:
            limitation = str(metadata.get("capacity_limitation") or "").strip()
            detail = (
                f"system_capacity_kwp {capacity_kwp} is not supported. "
                f"Supported values (from the model artifact metadata): {supported_values}."
            )
            if limitation:
                detail = f"{detail} Limitation: {limitation}"
            raise HTTPException(
                status_code=422,  # Unprocessable Content (FastAPI ใช้เลขเดียวกับ validation error)
                detail=detail,
            )
    # ยังไม่มี supported_capacity_kwp ใน metadata → ไม่เดา list เอง (รอทีม A ประกาศ)


def _require_loaded_service(http_request: Request) -> ForecastingService:
    """ดึง forecasting service จาก app.state — ถ้า artifact ไม่พร้อม → 503 (§19 rule 2)"""
    service: ForecastingService | None = getattr(http_request.app.state, "forecasting", None)
    if service is None or not service.loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Model artifacts are not loaded. "
                "Forecast is unavailable — the system never falls back to "
                "formula/mock predictions (Project.md §19)."
            ),
        )
    return service


def _investment_response(
    estimate: InvestmentEstimate, province_name: str
) -> InvestmentResponse:
    """Map a saved estimate to the public response without recalculating outputs."""
    return InvestmentResponse(
        investment_id=str(estimate.id),
        forecast_id=(
            str(estimate.forecast_run_id)
            if estimate.forecast_run_id is not None
            else None
        ),
        province=province_name,
        province_code=estimate.province_code,
        system_capacity_kwp=estimate.system_capacity_kwp,
        installation_cost_thb=estimate.installation_cost_thb,
        monthly_electricity_bill_thb=estimate.monthly_electricity_bill_thb,
        electricity_rate_thb_per_kwh=estimate.electricity_rate_thb_per_kwh,
        self_consumption_pct=estimate.self_consumption_pct,
        roof_shading_pct=estimate.roof_shading_pct,
        roof_orientation=estimate.roof_orientation,
        model_name=estimate.model_name,
        model_version=estimate.model_version,
        annual_generation_kwh=estimate.annual_generation_kwh,
        annual_savings_thb=estimate.annual_savings_thb,
        payback_years=estimate.payback_years,
        worthwhile_probability=estimate.worthwhile_probability,
        is_worthwhile=estimate.is_worthwhile,
        disclaimer=estimate.disclaimer,
        created_at=estimate.created_at,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@api_router.get("/locations", tags=["locations"])
def list_locations() -> dict:
    """รายชื่อจังหวัดและพิกัดที่ระบบรองรับ (FR-01)

    อ่านจาก app/data/locations_th.json (พิกัดจริงของจังหวัด)
    """
    locations = _load_locations()
    return {"locations": list(locations), "count": len(locations)}


@api_router.get("/models/capabilities", tags=["models"])
def get_model_capabilities(http_request: Request) -> dict:
    """Expose the active model contract so clients can set capacity limits."""
    service = _require_loaded_service(http_request)
    assert service.hourly is not None and service.daily is not None
    metadata = service.hourly.metadata
    return {
        "hourly_model_version": service.hourly.model_version,
        "daily_model_version": service.daily.model_version,
        "hourly_capacity_feature": bool(metadata.get("capacity_feature")),
        "hourly_capacity_kwp_range": metadata.get("trained_capacity_kwp_range"),
        "recommended_capacity_kwp": metadata.get("recommended_capacity_kwp"),
        "residential_model": bool(metadata.get("residential_model")),
        "hourly_supported_capacity_kwp": metadata.get("supported_capacity_kwp"),
        "hourly_source": metadata.get("provenance", {}).get("dataset"),
        "daily_capacity_feature": "capacity_kwp" in service.daily.feature_names,
        "investment_model_available": service.investment is not None,
        "investment_model_version": (
            service.investment.model_version if service.investment is not None else None
        ),
        "investment_input_ranges": (
            service.investment.metadata.get("input_ranges")
            if service.investment is not None
            else None
        ),
        "disclaimer": _response_disclaimer(http_request),
    }


@api_router.post(
    "/investment/estimate",
    tags=["investment"],
    response_model=InvestmentResponse,
)
def estimate_investment(
    request: InvestmentRequest,
    http_request: Request,
    db: Session = Depends(db_session),
) -> InvestmentResponse:
    """Estimate household solar value using the trained model only.

    No payback, saving or energy formula exists in this API path.  All three
    numeric outputs and the viability class are returned by the persisted model.
    """
    service = _require_loaded_service(http_request)
    if service.investment is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Investment model artifact is not loaded. The system will not "
                "fall back to a payback formula."
            ),
        )
    location = _find_province(request.province_code)
    linked_run: ForecastRun | None = None
    if request.forecast_id is not None:
        try:
            run_id = int(request.forecast_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=404, detail="Forecast run not found") from exc
        try:
            linked_run = (
                db.query(ForecastRun)
                .options(
                    joinedload(ForecastRun.system_config).joinedload(
                        SolarSystemConfig.location
                    )
                )
                .filter(ForecastRun.id == run_id)
                .one_or_none()
            )
        except sqlalchemy_exc.SQLAlchemyError as exc:
            logger.error("Failed to load linked forecast run %s: %s", run_id, exc)
            raise HTTPException(status_code=503, detail="Database is unavailable") from exc
        if linked_run is None:
            raise HTTPException(status_code=404, detail="Forecast run not found")
        linked_config = linked_run.system_config
        if (
            linked_config.location.province_code != request.province_code
            or not math.isclose(
                linked_config.capacity_kwp,
                request.system_capacity_kwp,
                rel_tol=0,
                abs_tol=1e-6,
            )
        ):
            raise HTTPException(
                status_code=409,
                detail="Province and system capacity must match the linked forecast run",
            )
    features = pd.DataFrame(
        [
            {
                "latitude": float(location["latitude"]),
                "longitude": float(location["longitude"]),
                "capacity_kwp": request.system_capacity_kwp,
                "installation_cost_thb": request.installation_cost_thb,
                "monthly_electricity_bill_thb": request.monthly_electricity_bill_thb,
                "electricity_rate_thb_per_kwh": request.electricity_rate_thb_per_kwh,
                "self_consumption_pct": request.self_consumption_pct,
                "roof_shading_pct": request.roof_shading_pct,
                "roof_orientation": request.roof_orientation,
            }
        ]
    )
    try:
        predicted, probability, predicted_class = service.predict_investment(features)
    except (ModelArtifactError, ValueError) as exc:
        logger.error("Investment artifact is not usable: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Investment model artifact error: {exc}",
        ) from exc
    if (
        predicted.shape != (1, 3)
        or probability.shape != (1,)
        or predicted_class.shape != (1,)
        or not np.isfinite(predicted).all()
        or not np.isfinite(probability).all()
    ):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Investment model returned an invalid prediction shape or value",
        )
    target_names = service.investment.metadata.get("target_names")
    if target_names != ["annual_generation_kwh", "annual_savings_thb", "payback_years"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Investment model target metadata is missing or incompatible",
        )
    disclaimer = str(service.investment.metadata.get("disclaimer") or DEFAULT_DISCLAIMER)
    estimate = InvestmentEstimate(
        forecast_run=linked_run,
        province_code=request.province_code,
        system_capacity_kwp=request.system_capacity_kwp,
        installation_cost_thb=request.installation_cost_thb,
        monthly_electricity_bill_thb=request.monthly_electricity_bill_thb,
        electricity_rate_thb_per_kwh=request.electricity_rate_thb_per_kwh,
        self_consumption_pct=request.self_consumption_pct,
        roof_shading_pct=request.roof_shading_pct,
        roof_orientation=request.roof_orientation,
        model_name=service.investment.model_name,
        model_version=service.investment.model_version,
        annual_generation_kwh=float(predicted[0, 0]),
        annual_savings_thb=float(predicted[0, 1]),
        payback_years=float(predicted[0, 2]),
        worthwhile_probability=float(probability[0]),
        is_worthwhile=bool(predicted_class[0]),
        disclaimer=disclaimer,
    )
    try:
        db.add(estimate)
        db.commit()
        db.refresh(estimate)
    except sqlalchemy_exc.SQLAlchemyError as exc:
        db.rollback()
        logger.error("Failed to persist investment estimate: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Failed to save the investment estimate to history",
        ) from exc
    return _investment_response(estimate, str(location["province_name_th"]))


@api_router.get("/models/evaluation", tags=["models"])
def get_model_evaluation(http_request: Request) -> dict:
    """Return rich benchmark reports for the public model-evaluation page."""
    service = _require_loaded_service(http_request)

    def read_report(filename: str) -> dict | None:
        path = service.artifacts_dir / filename
        if not path.exists():
            return None
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.error("Could not read evaluation report %s: %s", path, exc)
            return None
        return value if isinstance(value, dict) else None

    return {
        "active_models": {
            "hourly": {
                "name": service.hourly.model_name,
                "version": service.hourly.model_version,
            },
            "daily": {
                "name": service.daily.model_name,
                "version": service.daily.model_version,
            },
            "investment": (
                {
                    "name": service.investment.model_name,
                    "version": service.investment.model_version,
                }
                if service.investment is not None
                else None
            ),
        },
        "residential_forecast": read_report(_RESIDENTIAL_EVALUATION_FILE),
        "investment": read_report(_INVESTMENT_EVALUATION_FILE),
    }


@api_router.get("/reference/egat-capacity", tags=["reference"])
def get_egat_capacity() -> dict:
    """National annual contracted capacity for context; not a solar forecast input."""
    if not _EGAT_FILE.exists():
        raise HTTPException(status_code=500, detail="EGAT reference data file is missing")
    with _EGAT_FILE.open(encoding="utf-8-sig", newline="") as source:
        rows = list(csv.reader(source))
    if len(rows) < 2 or len(rows[0]) != 9:
        raise HTTPException(status_code=500, detail="EGAT reference data has an invalid schema")
    annual = []
    for row in rows[1:]:
        if len(row) != 9:
            raise HTTPException(status_code=500, detail="EGAT reference data has an invalid row")
        try:
            annual.append({
                "year_be": int(row[0]),
                "renewable_mw": float(row[6].replace(",", "")) if row[6].strip() not in ("", "-", "–") else None,
                "total_mw": float(row[8].replace(",", "")),
            })
        except ValueError as exc:
            raise HTTPException(status_code=500, detail="EGAT reference data has an invalid value") from exc
    annual.sort(key=lambda item: item["year_be"])
    return {
        "source": "EGAT",
        "scope": "Thailand national electricity system",
        "unit": "MW contracted capacity",
        "solar_only": False,
        "used_for_prediction": False,
        "annual": annual,
    }


@api_router.post("/forecasts", tags=["forecasts"], response_model=ForecastResponse)
async def create_forecast(
    request: ForecastRequest, http_request: Request, db: Session = Depends(db_session)
) -> ForecastResponse:
    """สร้างผลพยากรณ์กำลังผลิตรายชั่วโมง (kW) และพลังงานรายวัน (kWh) (FR-03, FR-04, FR-05)

    ลำดับการทำงาน: ตรวจจังหวัด → เรียก Open-Meteo (cache/TTL) → แปลงเป็น feature
    ตาม schema ของ artifact → predict() สองโมเดลแยกกัน (§19 rule 1) →
    คำแนะนำชั่วโมงจากผลชุดเดียวกัน → บันทึกลง DB (run + hourly + daily)

    ค่าผิดพลาดที่เป็นไปได้: 404 จังหวัดไม่พบ · 502 อากาศล่ม/ข้อมูลไม่ครบ ·
    503 artifact/DB ไม่พร้อม · 500 feature schema ไม่ตรง artifact — **ไม่มี**
    fallback เป็นสูตร/ค่า mock ในทุกกรณี (§19 rule 2)
    """
    service = _require_loaded_service(http_request)
    assert service.hourly is not None and service.daily is not None

    # 0. ตรวจ capacity กับ metadata ของ artifact ก่อนเรียก weather
    _validate_capacity_against_metadata(service, request.system_capacity_kwp)

    # 1. ตรวจ province_code กับ static locations (404 ถ้าไม่พบ)
    location = _find_province(request.province_code)

    # 2. เรียก Open-Meteo (TTL cache ภายใน) — ล่ม/ข้อมูลไม่ครบ → 502 ไม่มี fallback
    try:
        payload = await weather_service.fetch_hourly_forecast(
            latitude=float(location["latitude"]),
            longitude=float(location["longitude"]),
            forecast_days=request.forecast_days,
        )
    except WeatherServiceError as exc:
        logger.error("Weather service failed for %s: %s", request.province_code, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Weather service error: {exc}",
        ) from exc

    # 3. แปลง payload เป็น feature DataFrame ตาม schema; โมเดลใหม่รับ capacity_kwp
    #    parse payload "ครั้งเดียว" — เวลา/วันที่ที่ได้รับประกันว่า align กับแถว feature
    #    ⚠️ plant_id — ยังเป็นคำถามเปิดรอ PM/ทีม B: ชั่วคราวใช้ reference_plant_ids
    #    ตัวแรกจาก metadata ของ artifact รายวัน (จุดแก้เดียว อยู่ใน weather.py)
    reference_plant_ids = service.daily.metadata.get("reference_plant_ids") or []
    plant_id = float(reference_plant_ids[0]) if reference_plant_ids else None
    try:
        features = weather_service.build_feature_data(
            payload,
            service.hourly.feature_names,
            service.daily.feature_names,
            plant_id=plant_id,
            capacity_kwp=request.system_capacity_kwp,
        )
    except WeatherServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Weather service error: {exc}",
        ) from exc
    except FeatureBuildError as exc:
        logger.error("Feature build failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
    hourly_features = features.hourly
    daily_features = features.daily
    hourly_times = features.hourly_times
    daily_dates = features.daily_dates

    # 4. ตรวจจำนวนแถว feature กับเวลา/วันที่ (ป้องกันการ align ผิดโดยไม่รู้ตัว)
    if len(hourly_times) != len(hourly_features) or len(daily_dates) != len(daily_features):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Feature row count mismatch against weather payload — refusing to align rows arbitrarily",
        )

    # 5. predict() ของสองโมเดล **แยกกัน** — kW จากโมเดลรายชั่วโมง, kWh จากโมเดลรายวัน
    try:
        hourly_pred = service.predict_hourly(hourly_features)
        daily_pred = service.predict_daily(daily_features)
    except ModelArtifactError as exc:
        logger.error("Artifact not usable during prediction: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Model artifact error: {exc}",
        ) from exc
    except ValueError as exc:  # feature schema mismatch จาก validate_feature_schema
        logger.error("Feature schema mismatch: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc

    if len(hourly_pred) != len(hourly_times) or len(daily_pred) != len(daily_dates):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Model prediction row count does not match feature rows — refusing to fabricate values",
        )

    # 6. สร้างผลรายชั่วโมง — ค่า power_kw เป็นค่าที่โมเดลคืน "เท่านั้น"
    #    หมายเหตุ: energy_kwh ใส่ค่าเดียวกับ power_kw (identity mapping ของ output
    #    เดียวกัน ไม่มีการคำนวณเพิ่ม) — semantics สุดท้ายของ energy_kwh รายชั่วโมง
    #    รอทีม A/B ยืนยัน (ห้ามคำนวณ power × time เด็ดขาด ตาม §19 rule 1)
    hourly_rows: list[HourlyPrediction] = [
        HourlyPrediction(
            time=hourly_times[i],
            power_kw=float(hourly_pred[i]),
            energy_kwh=float(hourly_pred[i]),  # identity mapping — รอยืนยันจาก A/B
        )
        for i in range(len(hourly_pred))
    ]

    # 7. ผลรายวัน — ตรงจากโมเดลรายวันโดยตรง (ห้ามรวมจากรายชั่วโมง, §19 rule 3)
    daily_rows: list[DailyPrediction] = [
        DailyPrediction(date=daily_dates[i], energy_kwh=float(daily_pred[i]))
        for i in range(len(daily_pred))
    ]

    # 8. คำแนะนำชั่วโมง — จัดอันดับจากผลรายชั่วโมงชุดเดียวกันที่สร้างไว้ด้านบน (C4)
    recommendations: list[Recommendation] = [
        Recommendation(**item)
        for item in recommendations_service.recommend_hours(
            [{"time": row.time.isoformat(), "power_kw": row.power_kw} for row in hourly_rows]
        )
    ]

    # 9. บันทึกลง DB (config + run + hourly + daily) — save ล้มเหลว → 503
    #    (ไม่คืนผลโดยไม่บันทึก เพื่อให้ history/audit ครบถ้วน)
    payload_hourly = payload.get("hourly") or {}
    snapshot_hourly: list[dict[str, Any]] = [
        {key: values[i] for key, values in payload_hourly.items()}
        for i in range(len(payload_hourly.get("time") or []))
    ]
    if len(snapshot_hourly) != len(hourly_rows):
        # misalignment ของ snapshot ต้อง fail ชัด ไม่ใช่เก็บ null เงียบ ๆ (§19 rule 3)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Weather snapshot rows do not align with hourly predictions — "
                "refusing to save without complete audit data"
            ),
        )
    # snapshot ของ feature รายวันที่ใช้ predict (§19 rule 3 — daily ต้อง trace กลับได้)
    snapshot_daily: list[dict[str, float]] = [
        {key: float(value) for key, value in daily_features.iloc[i].to_dict().items()}
        for i in range(len(daily_rows))
    ]
    model_version = _model_version(service)
    save_kwargs: dict[str, Any] = dict(
        location=location,
        request=request,
        model_version=model_version,
        hourly_rows=hourly_rows,
        daily_rows=daily_rows,
        snapshot_hourly=snapshot_hourly,
        snapshot_daily=snapshot_daily,
    )
    try:
        try:
            run = _save_forecast_run(db, **save_kwargs)
        except sqlalchemy_exc.IntegrityError:
            # race: 2 request สร้าง location เดียวกันพร้อมกัน — rollback แล้ว
            # re-query location (อีกฝั่ง commit แล้ว) แล้วบันทึกใหม่อีกครั้งเดียว
            db.rollback()
            logger.warning(
                "Concurrent location insert for province %s — retrying save once",
                request.province_code,
            )
            try:
                run = _save_forecast_run(db, **save_kwargs)
            except sqlalchemy_exc.IntegrityError as retry_exc:
                # ยังชนกันอีก = ปัญหาอื่นที่ไม่ใช่ DB unavailable — ห้ามตอบ 503 หลอก
                db.rollback()
                logger.error("Retry after concurrent location insert failed: %s", retry_exc)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=(
                        "Could not persist the forecast run after a concurrent "
                        "location insert"
                    ),
                ) from retry_exc
    except sqlalchemy_exc.SQLAlchemyError as exc:
        db.rollback()
        logger.error("Failed to persist forecast run: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to persist the forecast run — forecast was not returned without a saved history",
        ) from exc

    response = ForecastResponse(
        forecast_id=str(run.id),
        province=str(location["province_name_th"]),
        system_capacity_kwp=request.system_capacity_kwp,
        model_version=model_version,
        hourly=hourly_rows,
        daily=daily_rows,
        recommended_hours=recommendations,
        # ข้อความข้อจำกัดจาก artifact metadata (ทีม ml เป็นเจ้าของข้อความ)
        disclaimer=_response_disclaimer(http_request),
    )
    logger.info(
        "Forecast run %s created for province %s (%d hourly / %d daily rows)",
        run.id, request.province_code, len(hourly_rows), len(daily_rows),
    )
    return response


def _save_forecast_run(
    db: Session,
    *,
    location: dict[str, Any],
    request: ForecastRequest,
    model_version: str,
    hourly_rows: list[HourlyPrediction],
    daily_rows: list[DailyPrediction],
    snapshot_hourly: list[dict[str, Any]],
    snapshot_daily: list[dict[str, float]],
) -> ForecastRun:
    """บันทึก config + run + hourly + daily ลง DB ใน transaction เดียว (commit ภายใน)

    Raises:
        sqlalchemy_exc.IntegrityError: เช่น race ระหว่างสร้าง location — caller
        (create_forecast) rollback แล้ว re-query/ลองใหม่เอง
        sqlalchemy_exc.SQLAlchemyError: error DB อื่น ๆ — caller ตอบ 503
    """
    location_id = _location_db_id(db, request.province_code)
    config = SolarSystemConfig(
        location_id=location_id,
        capacity_kwp=request.system_capacity_kwp,
    )
    run = ForecastRun(
        system_config=config,
        model_version=model_version,
        weather_source="open-meteo",
        status="completed",
    )
    run.hourly_predictions = [
        ForecastHourly(
            timestamp_utc=row.time.astimezone(timezone.utc),
            predicted_power_kw=row.power_kw,
            # snapshot อากาศรายชั่วโมงที่ใช้เป็น feature (§19 rule 3 audit)
            weather_snapshot_json=snapshot_hourly[i],
        )
        for i, row in enumerate(hourly_rows)
    ]
    run.daily_predictions = [
        ForecastDaily(
            date=row.date,
            predicted_energy_kwh=row.energy_kwh,
            # snapshot feature รายวันที่ใช้ predict — ทำให้ kWh trace กลับถึงโมเดลรายวันได้
            weather_snapshot_json=snapshot_daily[i],
        )
        for i, row in enumerate(daily_rows)
    ]
    db.add(config)
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def _location_db_id(db: Session, province_code: str) -> int:
    """หา id ของ location ในตาราง locations — ถ้ายังไม่มีให้สร้างจาก static JSON

    หมายเหตุ: ถ้า 2 request สร้างจังหวัดเดียวกันพร้อมกัน request หนึ่งจะได้
    IntegrityError ตอน flush — caller ต้อง rollback + เรียกใหม่ (re-query
    จะเจอแถวที่อีกฝั่ง commit ไปแล้ว)
    """
    existing = (
        db.query(Location).filter(Location.province_code == province_code).one_or_none()
    )
    if existing is not None:
        return int(existing.id)
    data = _find_province(province_code)
    row = Location(
        province_code=str(data["province_code"]),
        province_name_th=str(data["province_name_th"]),
        latitude=float(data["latitude"]),
        longitude=float(data["longitude"]),
    )
    db.add(row)
    db.flush()  # ให้ได้ id ก่อนใช้เป็น FK — commit จริงที่เดียวกับ run
    return int(row.id)


@api_router.get("/forecasts", tags=["forecasts"])
def list_forecasts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(db_session),
) -> dict:
    """ดูประวัติการพยากรณ์พร้อม pagination (FR-10)

    คืน {"items": [...สรุปรัน...], "total", "page", "page_size"} — เวลาแสดงเป็น Asia/Bangkok
    """
    try:
        query = (
            db.query(ForecastRun)
            .options(
                # โหลด config + location แบบ join เดียว กัน N+1 ตอน access ใน items
                joinedload(ForecastRun.system_config).joinedload(SolarSystemConfig.location),
                joinedload(ForecastRun.investment_estimates),
            )
            .order_by(ForecastRun.id.desc())
        )
        total = query.count()
        runs = query.offset((page - 1) * page_size).limit(page_size).all()
    except sqlalchemy_exc.SQLAlchemyError as exc:
        logger.error("Failed to list forecast runs: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc

    items = [
        {
            "forecast_id": str(run.id),
            "province": run.system_config.location.province_name_th,
            "province_code": run.system_config.location.province_code,
            "system_capacity_kwp": run.system_config.capacity_kwp,
            "model_version": run.model_version,
            "status": run.status,
            "weather_source": run.weather_source,
            "created_at": _iso_bangkok(run.forecast_created_at),
            "investment_count": len(run.investment_estimates),
            "has_investment": bool(run.investment_estimates),
        }
        for run in runs
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@api_router.get("/forecasts/{forecast_id}", tags=["forecasts"], response_model=ForecastResponse)
def get_forecast(
    forecast_id: str, http_request: Request, db: Session = Depends(db_session)
) -> ForecastResponse:
    """ดูผลพยากรณ์ตาม ID (FR-10) — สร้าง response เต็มจากข้อมูลที่บันทึกใน DB

    ค่า kW/kWh ทุกค่าอ่านกลับจาก forecast_hourly / forecast_daily ที่บันทึกจาก
    predict() ตอนสร้าง run — **ไม่** คำนวณใหม่ · ไม่พบ → 404
    disclaimer อ่านจาก artifact metadata ปัจจุบัน (เอกสาร ไม่ใช่ค่าพยากรณ์)
    """
    try:
        run_id = int(forecast_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Forecast '{forecast_id}' not found",
        ) from exc

    try:
        run = (
            db.query(ForecastRun)
            .options(
                joinedload(ForecastRun.system_config).joinedload(
                    SolarSystemConfig.location
                ),
                joinedload(ForecastRun.hourly_predictions),
                joinedload(ForecastRun.daily_predictions),
                joinedload(ForecastRun.investment_estimates),
            )
            .filter(ForecastRun.id == run_id)
            .one_or_none()
        )
    except sqlalchemy_exc.SQLAlchemyError as exc:
        logger.error("Failed to load forecast run %s: %s", run_id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Forecast '{forecast_id}' not found",
        )

    hourly_rows = sorted(run.hourly_predictions, key=lambda row: row.id)
    daily_rows = sorted(run.daily_predictions, key=lambda row: row.id)

    hourly = [
        HourlyPrediction(
            time=_to_bangkok(row.timestamp_utc),
            power_kw=row.predicted_power_kw,
            # identity mapping เดียวกับตอนสร้าง run (semantics รอทีม A/B ยืนยัน)
            energy_kwh=row.predicted_power_kw,
        )
        for row in hourly_rows
    ]
    daily = [
        DailyPrediction(date=row.date, energy_kwh=row.predicted_energy_kwh)
        for row in daily_rows
    ]
    recommended = recommendations_service.recommend_hours(
        [
            {"time": _to_bangkok(row.timestamp_utc).isoformat(), "power_kw": row.predicted_power_kw}
            for row in hourly_rows
        ]
    )
    investment_rows = sorted(
        run.investment_estimates,
        key=lambda row: (row.created_at, row.id),
        reverse=True,
    )

    return ForecastResponse(
        forecast_id=str(run.id),
        province=run.system_config.location.province_name_th,
        system_capacity_kwp=run.system_config.capacity_kwp,
        model_version=run.model_version,
        hourly=hourly,
        daily=daily,
        recommended_hours=[Recommendation(**item) for item in recommended],
        investments=[
            _investment_response(row, run.system_config.location.province_name_th)
            for row in investment_rows
        ],
        disclaimer=_response_disclaimer(http_request),
    )


@api_router.get("/models/metrics", tags=["models"])
def get_model_metrics(db: Session = Depends(db_session)) -> dict:
    """แสดงผลประเมินโมเดล MAE / RMSE / R² (FR-11, §19 rule 4) — ว่างได้ถ้ายังไม่มีข้อมูล"""
    try:
        rows = db.query(ModelMetrics).order_by(ModelMetrics.id).all()
    except sqlalchemy_exc.SQLAlchemyError as exc:
        logger.error("Failed to load model metrics: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc

    return {
        "models": [
            {
                "model_name": row.model_name,
                "model_version": row.model_version,
                "mae": row.mae,
                "rmse": row.rmse,
                "r2": row.r2,
                "test_period": row.test_period,
                "created_at": _iso_bangkok(row.created_at) if row.created_at else None,
            }
            for row in rows
        ]
    }

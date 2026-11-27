"""Pydantic schemas ตามสัญญา API ใน Project.md §12 (ตัวอย่าง JSON ที่ตกลงกัน)

หมายเหตุเรื่องความหมายของ field (สำคัญ — Project.md §19):
- hourly[].power_kw        : ผล `predict()` ของ "โมเดลรายชั่วโมง" เท่านั้น
- daily[].energy_kwh       : ผล `predict()` ของ "โมเดลพลังงานรายวัน" (ฝึกแยกต่างหาก)
                             **ไม่ใช่** ค่าที่คำนวณจาก power × time
- hourly[].energy_kwh      : เก็บไว้ตามสัญญา §12; ต้องมาจากโมเดลที่ฝึกจริงเท่านั้น
                             (ดูหมายเหตุใน Roles §1 ว่าผลรายชั่วโมง/รายวันอาจไม่รวมกันพอดี)
- timestamps แสดงเป็น Asia/Bangkok (offset +07:00) เก็บใน DB เป็น UTC
"""

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

# ข้อความ disclaimer default ของระบบ — ใช้เมื่อ artifact metadata ไม่มี key "disclaimer"
# (ถ้า metadata ระบุ ให้ใช้ข้อความจาก artifact ซึ่งทีม ml เป็นเจ้าของข้อความ)
DEFAULT_DISCLAIMER = (
    "ผลเป็นค่าประมาณจากโมเดลทดลองที่ยังไม่ยืนยันความแม่นยำ"
    "กับระบบจริงในประเทศไทย"
)


class ForecastRequest(BaseModel):
    """Request body ของ POST /api/v1/forecasts (ตามตัวอย่าง §12)"""

    province_code: str = Field(
        ...,
        min_length=2,
        max_length=2,
        description="รหัสจังหวัดตาม locations (เช่น \"10\" = Bangkok)",
        examples=["10"],
    )
    system_capacity_kwp: float = Field(
        ...,
        gt=0,
        description="กำลังติดตั้งโซลาร์เซลล์ (kWp > 0) — การใช้ค่านี้ในการทำนาย"
        "ต้องมีหลักฐานข้อมูลฝึกรองรับ (§19 rule 8)",
        examples=[5.0],
    )
    forecast_days: int = Field(
        default=3,
        ge=1,
        le=7,
        description="จำนวนวันพยากรณ์ล่วงหน้า (1-7 วัน ตามขอบเขต Open-Meteo)",
        examples=[3],
    )


class HourlyPrediction(BaseModel):
    """กำลังผลิตรายชั่วโมงจากโมเดล ML รายชั่วโมง"""

    time: dt.datetime = Field(
        ...,
        description="เวลาเริ่มชั่วโมง (ISO 8601, timezone Asia/Bangkok +07:00)",
        examples=["2026-10-24T11:00:00+07:00"],
    )
    power_kw: float = Field(..., description="กำลังผลิตที่คาดการณ์ (kW) จากโมเดลรายชั่วโมง", examples=[3.1])
    energy_kwh: float = Field(..., description="พลังงานของชั่วโมงนั้น (kWh) — ต้องมาจากโมเดลจริง", examples=[3.1])


class DailyPrediction(BaseModel):
    """พลังงานรายวันจากโมเดล ML รายวัน (ฝึกแยกต่างหาก)"""

    date: dt.date = Field(..., description="วันที่ (ตาม Asia/Bangkok)", examples=["2026-10-24"])
    energy_kwh: float = Field(..., description="พลังงานรวมของวัน (kWh) จากโมเดลรายวันโดยตรง", examples=[15.7])


class Recommendation(BaseModel):
    """ช่วงเวลาแนะนำการใช้ไฟ จัดเรียงจากผลพยากรณ์รายชั่วโมง (§19 rule 6)"""

    start: str = Field(..., description="เวลาเริ่ม (HH:MM, Asia/Bangkok)", examples=["11:00"])
    end: str = Field(..., description="เวลาสิ้นสุด (HH:MM, Asia/Bangkok)", examples=["14:00"])
    reason: str = Field(
        ...,
        description="เหตุผลสั้น ๆ จากการจัดอันดับผล ML",
        examples=["คาดว่ากำลังผลิตสูง"],
    )


class InvestmentRecord(BaseModel):
    """ผลประเมินพร้อม inputs สำหรับแสดงย้อนหลังในรอบพยากรณ์เดียวกัน"""

    investment_id: str
    forecast_id: str | None = None
    province: str
    province_code: str
    system_capacity_kwp: float
    installation_cost_thb: float
    monthly_electricity_bill_thb: float
    electricity_rate_thb_per_kwh: float
    self_consumption_pct: float
    roof_shading_pct: float
    roof_orientation: Literal["south", "east_west", "flat", "north"]
    model_name: str
    model_version: str
    annual_generation_kwh: float
    annual_savings_thb: float
    payback_years: float
    worthwhile_probability: float = Field(..., ge=0, le=1)
    is_worthwhile: bool
    disclaimer: str
    created_at: dt.datetime


class ForecastResponse(BaseModel):
    """Response ของ POST /api/v1/forecasts และ GET /api/v1/forecasts/{id} (ตาม §12)"""

    forecast_id: str = Field(..., description="ID ของ forecast run (จาก PostgreSQL)", examples=["example-id"])
    province: str = Field(..., description="ชื่อจังหวัด", examples=["Bangkok"])
    system_capacity_kwp: float = Field(..., gt=0, description="กำลังติดตั้งที่ใช้พยากรณ์ (kWp)", examples=[5.0])
    model_version: str = Field(..., description="เวอร์ชันโมเดล/ artifact ที่ใช้ทำนาย", examples=["xgb-v1"])
    timezone: str = Field(default="Asia/Bangkok", description="Timezone ที่ใช้แสดงผล", examples=["Asia/Bangkok"])
    hourly: list[HourlyPrediction] = Field(default_factory=list, description="ผลพยากรณ์รายชั่วโมง (kW)")
    daily: list[DailyPrediction] = Field(default_factory=list, description="ผลพยากรณ์พลังงานรายวัน (kWh)")
    recommended_hours: list[Recommendation] = Field(
        default_factory=list,
        description="ช่วงเวลาแนะนำใช้ไฟ จากการจัดอันดับผลรายชั่วโมง",
    )
    investments: list[InvestmentRecord] = Field(
        default_factory=list,
        description="ผลประเมินความคุ้มทุนทั้งหมดที่ต่อจากรอบพยากรณ์นี้",
    )
    disclaimer: str = Field(
        default=DEFAULT_DISCLAIMER,
        description="ข้อความแจ้งข้อจำกัดของโมเดล (FR-08) — ใช้จาก artifact metadata "
        'key "disclaimer" ถ้ามี มิฉะนั้นใช้ข้อความ default ของระบบ',
    )


class InvestmentRequest(BaseModel):
    """Inputs a homeowner can obtain from a bill, quote and roof survey."""

    forecast_id: str | None = Field(
        default=None,
        description="รอบพยากรณ์ต้นทาง ถ้ามาจากปุ่มประเมินความคุ้มทุนต่อ",
    )
    province_code: str = Field(..., min_length=2, max_length=2, examples=["10"])
    system_capacity_kwp: float = Field(..., ge=1.0, le=6.0, examples=[3.0])
    installation_cost_thb: float = Field(..., ge=37000, le=373000, examples=[145000])
    monthly_electricity_bill_thb: float = Field(..., ge=800, le=12000, examples=[3200])
    electricity_rate_thb_per_kwh: float = Field(..., ge=3.2, le=6.5, examples=[4.2])
    self_consumption_pct: float = Field(..., ge=30, le=95, examples=[70])
    roof_shading_pct: float = Field(..., ge=0, le=40, examples=[10])
    roof_orientation: Literal["south", "east_west", "flat", "north"] = Field(
        default="south", examples=["south"]
    )


class InvestmentResponse(InvestmentRecord):
    """All numeric estimates come from the investment model artifact."""

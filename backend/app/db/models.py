"""SQLAlchemy ORM models — ตาม Database Design ใน Project.md §13

- locations, solar_system_configs, forecast_runs, forecast_hourly, model_metrics
- timestamp ทั้งหมดเก็บเป็น **UTC** (แสดงผลเป็น Asia/Bangkok ที่ API layer)
- forecast_hourly เก็บ weather_snapshot_json เพื่อพิสูจน์ที่มาของผลพยากรณ์ (§19 rule 3)
"""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    JSON,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class ของ ORM models ทั้งหมด"""


class Location(Base):
    """จังหวัดที่รองรับ พร้อมพิกัด (FR-01)"""

    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    province_code: Mapped[str] = mapped_column(String(2), unique=True, nullable=False)
    province_name_th: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)

    system_configs: Mapped[list["SolarSystemConfig"]] = relationship(back_populates="location")


class SolarSystemConfig(Base):
    """ข้อมูลระบบโซลาร์เซลล์ของผู้ใช้ (FR-02) — capacity ที่เปิดให้กรอกต้องมีหลักฐานรองรับ"""

    __tablename__ = "solar_system_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id"), nullable=False)
    capacity_kwp: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False  # UTC
    )

    location: Mapped[Location] = relationship(back_populates="system_configs")
    forecast_runs: Mapped[list["ForecastRun"]] = relationship(back_populates="system_config")


class ForecastRun(Base):
    """รอบการพยากรณ์ 1 ครั้ง พร้อม metadata ของโมเดลที่ใช้ (§19 rule 3)"""

    __tablename__ = "forecast_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    system_config_id: Mapped[int] = mapped_column(
        ForeignKey("solar_system_configs.id"), nullable=False
    )
    # 120 กันล้นเมื่อ hourly/daily ต่างเวอร์ชัน (format "<hourly>|<daily>")
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    weather_source: Mapped[str] = mapped_column(String(50), nullable=False, default="open-meteo")
    forecast_created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False  # UTC
    )
    # สถานะรอบพยากรณ์: pending / completed / failed
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    system_config: Mapped[SolarSystemConfig] = relationship(back_populates="forecast_runs")
    hourly_predictions: Mapped[list["ForecastHourly"]] = relationship(
        back_populates="forecast_run", cascade="all, delete-orphan"
    )
    daily_predictions: Mapped[list["ForecastDaily"]] = relationship(
        back_populates="forecast_run", cascade="all, delete-orphan"
    )
    investment_estimates: Mapped[list["InvestmentEstimate"]] = relationship(
        back_populates="forecast_run", cascade="all, delete-orphan"
    )


class InvestmentEstimate(Base):
    """ผลประเมินความคุ้มทุนที่ผูกกลับไปยังรอบพยากรณ์ต้นทางได้"""

    __tablename__ = "investment_estimates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    forecast_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("forecast_runs.id"), nullable=True, index=True
    )
    province_code: Mapped[str] = mapped_column(String(2), nullable=False)
    system_capacity_kwp: Mapped[float] = mapped_column(Float, nullable=False)
    installation_cost_thb: Mapped[float] = mapped_column(Float, nullable=False)
    monthly_electricity_bill_thb: Mapped[float] = mapped_column(Float, nullable=False)
    electricity_rate_thb_per_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    self_consumption_pct: Mapped[float] = mapped_column(Float, nullable=False)
    roof_shading_pct: Mapped[float] = mapped_column(Float, nullable=False)
    roof_orientation: Mapped[str] = mapped_column(String(20), nullable=False)
    model_name: Mapped[str] = mapped_column(String(50), nullable=False)
    model_version: Mapped[str] = mapped_column(String(120), nullable=False)
    annual_generation_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    annual_savings_thb: Mapped[float] = mapped_column(Float, nullable=False)
    payback_years: Mapped[float] = mapped_column(Float, nullable=False)
    worthwhile_probability: Mapped[float] = mapped_column(Float, nullable=False)
    is_worthwhile: Mapped[bool] = mapped_column(Boolean, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    forecast_run: Mapped[ForecastRun | None] = relationship(
        back_populates="investment_estimates"
    )


class ForecastHourly(Base):
    """ผลพยากรณ์รายชั่วโมง (kW) — ค่าจาก model.predict() ของโมเดลรายชั่วโมงเท่านั้น"""

    __tablename__ = "forecast_hourly"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    forecast_run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id"), nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    predicted_power_kw: Mapped[float] = mapped_column(Float, nullable=False)
    weather_snapshot_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    forecast_run: Mapped[ForecastRun] = relationship(back_populates="hourly_predictions")


class ForecastDaily(Base):
    """ผลพยากรณ์พลังงานรายวัน (kWh) — ค่าจาก model.predict() ของ "โมเดลรายวัน" ที่ฝึกแยกต่างหาก

    แยกตารางออกจาก ForecastHourly ตาม §6.4/§19 เพื่อให้ค่า kWh ทุกค่า
    trace กลับถึงโมเดลรายวันได้ (ห้ามเก็บ kWh ที่ได้จากการรวม/คูณผลรายชั่วโมง)
    """

    __tablename__ = "forecast_daily"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    forecast_run_id: Mapped[int] = mapped_column(ForeignKey("forecast_runs.id"), nullable=False)
    # วันที่ตาม Asia/Bangkok (เก็บเป็น date ไม่มีส่วนเวลา)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    predicted_energy_kwh: Mapped[float] = mapped_column(Float, nullable=False)
    # snapshot ของอากาศรายวัน (ค่าเฉลี่ย/ผลรวมที่ใช้เป็น feature ของโมเดลรายวัน)
    weather_snapshot_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    forecast_run: Mapped[ForecastRun] = relationship(back_populates="daily_predictions")


class ModelMetrics(Base):
    """ผลประเมินโมเดลบน time-based holdout (FR-11, §19 rule 4)"""

    __tablename__ = "model_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_name: Mapped[str] = mapped_column(String(50), nullable=False)  # random_forest / xgboost
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    mae: Mapped[float] = mapped_column(Float, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, nullable=False)
    r2: Mapped[float] = mapped_column(Float, nullable=False)
    # ช่วงเวลา test set (time-based holdout) เช่น "2020-06-01..2020-06-17"
    test_period: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False  # UTC
    )

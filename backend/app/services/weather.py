"""Open-Meteo weather forecast client (FR-03).

เรียก Open-Meteo forecast API พร้อม timeout / TTL cache / error handling
ตาม NFR: logging, timeout, cache, error handling สำหรับ Weather API

กติกาสำคัญ: service นี้ **ห้ามสร้างข้อมูลอากาศปลอม** — ถ้าเรียก API ไม่สำเร็จ
หรือข้อมูลไม่ครบ (มีค่า null ในช่วงเวลาที่ต้องใช้) ต้อง raise WeatherServiceError
ให้ caller จัดการ (ไม่มี fake/mock data และไม่เติมค่าให้ช่องว่าง)
"""

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx
import numpy as np
import pandas as pd

logger = logging.getLogger("backend.weather")

# ตัวแปร hourly ที่ขอจาก Open-Meteo — ต้องตรงกับ feature schema ตอน train
# (ตรวจหน่วย/นิยาม IRRADIATION ของ Kaggle เทียบกับ shortwave_radiation ก่อนใช้จริง §5.3)
HOURLY_VARIABLES = [
    "temperature_2m",
    "shortwave_radiation",
    "relative_humidity_2m",
    "wind_speed_10m",
]

DEFAULT_TIMEOUT_SECONDS = 15.0

# TTL cache ของผล Open-Meteo (in-memory, ลดการเรียก API ซ้ำตาม NFR)
# key = (latitude, longitude, forecast_days) → (monotonic_time, payload)
WEATHER_CACHE_TTL_SECONDS = float(os.environ.get("WEATHER_CACHE_TTL_SECONDS", "900"))
_WEATHER_CACHE: dict[tuple[float, float, int], tuple[float, dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()  # lock เดียวพอ — cache เขียน/อ่านสั้น ๆ ไม่ซับซ้อน


class WeatherServiceError(RuntimeError):
    """เกิดข้อผิดพลาดในการดึงข้อมูลพยากรณ์อากาศจาก Open-Meteo"""


class FeatureBuildError(RuntimeError):
    """สร้าง feature ที่ schema ต้องการจาก payload อากาศไม่ได้ — ห้ามเติมค่ามั่ว

    มักเกิดเมื่อ feature schema ของ artifact มีชื่อคอลัมน์ที่ยังไม่ได้แมปไว้
    ใน OPEN_METEO_FEATURE_MAP — ต้องแก้ mapping ในไฟล์นี้ ไม่ใช่ invent ค่า
    """


# ---------------------------------------------------------------------------
# Feature mapping — ✅ ฝั่ง "รายชั่วโมง" ยืนยันแล้วจาก artifact จริงของทีม A
# ---------------------------------------------------------------------------
# ✅ ยืนยันแล้ว (artifact รายชั่วโมง, model_version "xgboost-v1", ทีม A/kanakarn):
#    feature_names จริง = ["shortwave_radiation_wm2", "temperature_2m_c",
#    "hour_sin", "hour_cos", "day_sin", "day_cos"]
#    - shortwave_radiation_wm2 = ค่า Open-Meteo shortwave_radiation ตรง ๆ
#      (หน่วย W/m² ตรงกันอยู่แล้ว — ทีม A จัดการหน่วยฝั่ง train เรียบร้อย
#      **ห้ามแปลงหน่วยซ้ำ**)
#    - temperature_2m_c = temperature_2m ตรง ๆ (°C)
#    - hour_sin/cos, day_sin/cos = sin/cos(2π·hour/24), sin/cos(2π·day_of_year/365)
#      **คำนวณจากเวลาท้องถิ่น Asia/Bangkok (+07:00) ไม่ใช่ UTC** (ตาม metadata
#      ของ artifact: inference ต้องใช้ feature เวลาท้องถิ่นของจุดพยากรณ์)
CONFIRMED_FEATURE_ALIASES: dict[str, str] = {
    "shortwave_radiation_wm2": "shortwave_radiation",
    "temperature_2m_c": "temperature_2m",
}

# ⚠️ ยังเป็น "ข้อสมมติ" เฉพาะฝั่งรายวัน (schema จริงรอทีม B) — ฝั่งรายชั่วโมง
#    ไม่อ้างถึงชื่อเหล่านี้แล้ว เมื่อทีม B ยืนยัน schema ให้ย้ายขึ้น CONFIRMED
#    หรือลบทิ้งตามที่ artifact ระบุ
ASSUMED_FEATURE_ALIASES: dict[str, str] = {
    "irradiation": "shortwave_radiation",
    "ambient_temperature": "temperature_2m",
    "relative_humidity_2m": "relative_humidity_2m",
    "wind_speed_10m": "wind_speed_10m",
}

# ตัวแปร confirmed ชนะเสมอกรณีชื่อทับกัน
OPEN_METEO_FEATURE_MAP: dict[str, str] = {**ASSUMED_FEATURE_ALIASES, **CONFIRMED_FEATURE_ALIASES}

# Time/cyclical features — **คำนวณจากเวลาท้องถิ่น Asia/Bangkok เสมอ**
# (build_feature_data ส่ง bangkok_time เข้ามา ไม่ใช่คอลัมน์ UTC ของ payload)
TIME_FEATURE_BUILDERS: dict[str, Callable[[pd.Series], pd.Series]] = {
    # ✅ ยืนยันแล้วจาก artifact รายชั่วโมง (สูตรตาม metadata ของทีม A)
    "hour_sin": lambda ts: np.sin(2 * np.pi * ts.dt.hour / 24),
    "hour_cos": lambda ts: np.cos(2 * np.pi * ts.dt.hour / 24),
    "day_sin": lambda ts: np.sin(2 * np.pi * ts.dt.day_of_year / 365),
    "day_cos": lambda ts: np.cos(2 * np.pi * ts.dt.day_of_year / 365),
    # ⚠️ ชื่อ time feature เรียบ ๆ ยังเป็นข้อสมมติของฝั่งรายวัน (รอทีม B)
    "day_of_year": lambda ts: ts.dt.day_of_year,
    "month": lambda ts: ts.dt.month,
    "day": lambda ts: ts.dt.day,
    "day_of_week": lambda ts: ts.dt.dayofweek,
    "year": lambda ts: ts.dt.year,
}

# กติกา aggregation ฝั่ง daily: feature ที่มีคีย์เหล่านี้ = ผลรวมต่อวัน
# (daily_irradiation = ผลรวม irradiation ของวัน) ที่เหลือ = ค่าเฉลี่ยต่อวัน
# ⚠️ กติกานี้ก็ยังเป็นข้อสมมติ รอยืนยันนิยาม label รายวันจากทีม A/B (B1)
DAILY_SUM_KEYWORDS = ("irradiation", "radiation", "precipitation", "rain", "snow")

# override ราย feature ได้ที่นี่ เช่น {"daily_wind_speed_10m_max": "max"}
DAILY_AGG_OVERRIDE: dict[str, str] = {}

# offset ของ Asia/Bangkok (ไม่มี DST จึงคงที่)
BANGKOK_UTC_OFFSET_HOURS = 7


def get_base_url() -> str:
    """ค่า base URL ของ Open-Meteo จาก environment (ไม่ hardcode secret/ค่าที่ config ได้)"""
    return os.environ.get("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")


def _cache_key(latitude: float, longitude: float, forecast_days: int) -> tuple[float, float, int]:
    return (round(latitude, 4), round(longitude, 4), int(forecast_days))


def _cache_get(key: tuple[float, float, int]) -> dict[str, Any] | None:
    """อ่าน cache ถ้ายังไม่หมด TTL — ถ้าหมดอายุให้ลบทิ้งแล้วคืน None"""
    now = time.monotonic()
    with _CACHE_LOCK:
        hit = _WEATHER_CACHE.get(key)
        if hit is None:
            return None
        stored_at, payload = hit
        if now - stored_at >= WEATHER_CACHE_TTL_SECONDS:
            _WEATHER_CACHE.pop(key, None)
            return None
        return payload


def _cache_set(key: tuple[float, float, int], payload: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        _WEATHER_CACHE[key] = (time.monotonic(), payload)


def clear_weather_cache() -> None:
    """ล้าง cache ทั้งหมด (ใช้ในเทสต์ หรือเมื่อต้องการบังคับดึงใหม่)"""
    with _CACHE_LOCK:
        _WEATHER_CACHE.clear()


async def fetch_hourly_forecast(
    latitude: float,
    longitude: float,
    forecast_days: int = 3,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """ดึงพยากรณ์อากาศรายชั่วโมงจาก Open-Meteo (FR-03) พร้อม TTL cache

    Args:
        latitude/longitude: พิกัดจังหวัด
        forecast_days: จำนวนวันล่วงหน้า (1-7)
        client: ใส่ httpx.AsyncClient ที่ share ไว้ได้ (เช่นตอนทดสอบ)

    Returns:
        dict ตอบกลับจาก Open-Meteo (hourly time series)

    Raises:
        WeatherServiceError: เมื่อ request ล้มเหลว / timeout / ข้อมูลไม่ครบ
        (ไม่มี fallback เป็นข้อมูลปลอมในทุกกรณี)
    """
    key = _cache_key(latitude, longitude, forecast_days)
    cached = _cache_get(key)
    if cached is not None:
        logger.debug("Weather cache hit for %s", key)
        return cached

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(HOURLY_VARIABLES),
        "forecast_days": forecast_days,
        "timezone": "UTC",  # ดึงเป็น UTC แล้วค่อยแปลงเป็น Asia/Bangkok ตอนแสดงผล
    }
    timeout = httpx.Timeout(DEFAULT_TIMEOUT_SECONDS)
    try:
        if client is not None:
            response = await client.get(get_base_url(), params=params)
        else:
            async with httpx.AsyncClient(timeout=timeout) as own_client:
                response = await own_client.get(get_base_url(), params=params)
        response.raise_for_status()
        data = response.json()
    except httpx.TimeoutException as exc:
        logger.error("Open-Meteo request timed out: %s", exc)
        raise WeatherServiceError("weather forecast request timed out") from exc
    except httpx.HTTPError as exc:
        logger.error("Open-Meteo request failed: %s", exc)
        raise WeatherServiceError("weather forecast request failed") from exc
    except ValueError as exc:
        # ครอบคลุม json.JSONDecodeError เมื่อ response ไม่ใช่ JSON ที่ถูกต้อง
        logger.error("Open-Meteo returned invalid JSON: %s", exc)
        raise WeatherServiceError("weather forecast returned invalid JSON") from exc

    # ตรวจว่ามี hourly data ครบก่อนส่งต่อ — ข้อมูลไม่ครบให้ error ไม่ใช่แถมค่า
    hourly = (data or {}).get("hourly")
    if not hourly or not hourly.get("time"):
        raise WeatherServiceError("weather forecast response has no hourly data")

    _cache_set(key, data)
    return data


# ---------------------------------------------------------------------------
# แปลง payload เป็น feature DataFrame ตาม schema ของ artifact
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WeatherFeatureData:
    """ผลแปลง payload อากาศเป็น features — parse payload "ครั้งเดียว"

    ทุก field มาจาก frame เดียวกันเพื่อกันปัญหาลำดับแถว/วันที่ไม่ตรงกัน:
    `daily_dates` ใช้ลำดับเดียวกับ index ของ `daily` เสมอ (แหล่งลำดับวันที่ที่เดียว
    ของทั้งระบบ = sorted(set(day_keys)) ด้านล่าง)
    """

    hourly: pd.DataFrame   # 1 แถวต่อชั่วโมง
    daily: pd.DataFrame    # 1 แถวต่อวัน (index = วันที่ Asia/Bangkok, sorted)
    daily_dates: list      # วันที่รายวัน == list(daily.index) ตามลำดับ
    hourly_times: list     # เวลา Asia/Bangkok (tz-aware) == จำนวนแถว hourly


def _payload_hourly_frame(payload: dict[str, Any]) -> pd.DataFrame:
    """แปลงส่วน hourly ของ payload เป็น DataFrame (time เป็น UTC tz-aware)

    Raises:
        WeatherServiceError: ถ้าข้อมูลไม่ครบ (คอลัมน์ตัวแปรหาย หรือมีค่า null)
    """
    hourly = (payload or {}).get("hourly") or {}
    times = hourly.get("time")
    if not times:
        raise WeatherServiceError("weather data incomplete: missing hourly time column")

    frame = pd.DataFrame({"time": pd.to_datetime(times, utc=True)})
    for variable in HOURLY_VARIABLES:
        values = hourly.get(variable)
        if values is None or len(values) != len(frame):
            raise WeatherServiceError(
                f"weather data incomplete: missing hourly variable '{variable}'"
            )
        frame[variable] = pd.to_numeric(pd.Series(values), errors="coerce")
        if frame[variable].isna().any():
            # ค่าขาดช่วง → error ตามกติกา ห้ามเติมค่า (interpolate/fill ไม่อนุญาต)
            raise WeatherServiceError(
                f"weather data incomplete: null values in hourly variable '{variable}'"
            )
    return frame


def _resolve_hourly_feature(
    name: str, frame: pd.DataFrame, local_time: pd.Series
) -> pd.Series:
    """หาค่าคอลัมน์ feature รายชั่วโมงจาก mapping / time features — ไม่ได้ก็ raise

    `local_time` คือเวลาท้องถิ่น Asia/Bangkok (tz-aware) — time/cyclical feature
    ทุกตัวคำนวณจากตัวแปรนี้ ไม่ใช่คอลัมน์ time (UTC) ของ payload
    """
    if name in OPEN_METEO_FEATURE_MAP:
        variable = OPEN_METEO_FEATURE_MAP[name]
        if variable not in frame.columns:
            raise WeatherServiceError(
                f"weather data incomplete: hourly variable '{variable}' "
                f"(feature '{name}') missing from payload"
            )
        return frame[variable]
    if name in TIME_FEATURE_BUILDERS:
        return TIME_FEATURE_BUILDERS[name](local_time).astype(float)
    raise FeatureBuildError(
        f"Cannot build hourly feature '{name}' from the Open-Meteo payload. "
        "Add a mapping in app/services/weather.py OPEN_METEO_FEATURE_MAP "
        "or TIME_FEATURE_BUILDERS once the training schema is confirmed "
        "(docs/dataset.md). Refusing to invent values (Project.md §19)."
    )


def build_feature_frames(
    payload: dict[str, Any],
    hourly_feature_names: tuple[str, ...] | list[str],
    daily_feature_names: tuple[str, ...] | list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(สัญญาเดิม) คืน (DataFrame_hourly, DataFrame_daily) — delegate ไป build_feature_data"""
    data = build_feature_data(payload, hourly_feature_names, daily_feature_names)
    return data.hourly, data.daily


def build_feature_data(
    payload: dict[str, Any],
    hourly_feature_names: tuple[str, ...] | list[str],
    daily_feature_names: tuple[str, ...] | list[str],
) -> WeatherFeatureData:
    """แปลง payload Open-Meteo เป็น features ครบ hourly/daily + เวลา/วันที่ที่ align กัน

    - hourly: 1 แถวต่อชั่วโมง คอลัมน์ตาม `hourly_feature_names` — แมปจาก
      OPEN_METEO_FEATURE_MAP หรือคำนวณ time/cyclical feature จาก **เวลาท้องถิ่น
      Asia/Bangkok** (ตาม metadata ของ artifact รายชั่วโมง ไม่ใช่ UTC ของ payload)
    - daily: 1 แถวต่อวันตาม Asia/Bangkok (group จากชั่วโมง) — feature ที่ขึ้นต้น
      ด้วย "daily_" จะรวมจากค่ารายชั่วโมง (ผลรวม/ค่าเฉลี่ยตามกติกา) ส่วน time
      feature (เช่น day_of_year) ใช้ค่าจากวันนั้น
    - ลำดับวันที่ของ `daily_dates` กับ index ของ `daily` มาจากแหล่งเดียวกัน
      (sorted) — caller จึง map ผล predict รายวันกลับไปยังวันที่ได้เสมอ แม้
      payload ไม่ได้เรียงเวลา

    Raises:
        WeatherServiceError: payload ไม่ครบ / มีค่า null (ห้ามเติมค่า)
        FeatureBuildError: feature ที่ schema ต้องการสร้างจาก payload ไม่ได้
    """
    frame = _payload_hourly_frame(payload)

    # เวลาท้องถิ่น Asia/Bangkok — ใช้ทั้ง time/cyclical feature และการ group รายวัน
    bangkok_time = frame["time"].dt.tz_convert(f"+{BANGKOK_UTC_OFFSET_HOURS:02d}:00")

    # ---- hourly frame ----
    hourly_frame = pd.DataFrame(index=frame.index)
    for name in hourly_feature_names:
        hourly_frame[name] = _resolve_hourly_feature(name, frame, bangkok_time)

    # ---- daily frame (group ตามวันที่ Asia/Bangkok) ----
    day_keys = bangkok_time.dt.date.tolist()
    sorted_days = sorted(set(day_keys))  # แหล่งลำดับวันที่ที่เดียวของทั้งระบบ
    daily_frame = pd.DataFrame(index=sorted_days)
    for name in daily_feature_names:
        daily_frame[name] = _aggregate_daily_feature(
            name, frame, bangkok_time, day_keys, sorted_days
        )

    if hourly_frame.empty or daily_frame.empty:
        raise WeatherServiceError("weather data incomplete: no usable rows in payload")
    return WeatherFeatureData(
        hourly=hourly_frame,
        daily=daily_frame,
        daily_dates=sorted_days,
        hourly_times=list(bangkok_time),
    )


def _aggregate_daily_feature(
    name: str,
    frame: pd.DataFrame,
    bangkok_time: pd.Series,
    day_keys: list,
    sorted_days: list,
) -> pd.Series:
    """รวมค่ารายชั่วโมงเป็นค่ารายวัน 1 คอลัมน์ (1 แถวต่อวัน) ตามชื่อ feature

    - time feature (hour ยกเว้น) ใช้ค่าจากวันนั้นโดยตรง
    - "daily_<base>" → รวม feature ชื่อ <base>: ผลรวมถ้าตรง DAILY_SUM_KEYWORDS
      มิฉะนั้นค่าเฉลี่ย (แก้ราย feature ได้ที่ DAILY_AGG_OVERRIDE)
    - ชื่อตัวแปร Open-Meteo ตรง ๆ → ใช้ค่าเฉลี่ยของวัน
    """
    if name in DAILY_AGG_OVERRIDE:
        agg = DAILY_AGG_OVERRIDE[name]
    elif name in TIME_FEATURE_BUILDERS:
        # time feature รายวัน เช่น day_of_year — ใช้ค่าของวันนั้น (แถวแรกของกลุ่ม)
        values = TIME_FEATURE_BUILDERS[name](bangkok_time).astype(float)
        return values.groupby(day_keys).first().reindex(sorted_days)
    elif name.startswith("daily_"):
        base = name[len("daily_"):]
        agg = "sum" if any(keyword in base for keyword in DAILY_SUM_KEYWORDS) else "mean"
    else:
        # ชื่อตรงกับตัวแปร Open-Meteo → ค่าเฉลี่ยรายวัน
        base, agg = name, "mean"

    source = _resolve_hourly_feature(base, frame, bangkok_time)
    grouped = source.groupby(day_keys)
    if agg == "sum":
        result = grouped.sum()
    elif agg == "max":
        result = grouped.max()
    elif agg == "min":
        result = grouped.min()
    else:
        result = grouped.mean()
    return result.reindex(sorted_days)

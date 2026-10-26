"""Open-Meteo weather forecast client (FR-03).

Stub สำหรับเรียก Open-Meteo forecast API พร้อม timeout / error handling
ตาม NFR: logging, timeout, error handling สำหรับ Weather API

กติกาสำคัญ: service นี้ **ห้ามสร้างข้อมูลอากาศปลอม** — ถ้าเรียก API ไม่สำเร็จ
ต้อง raise WeatherServiceError ให้ caller จัดการ (ไม่มี fake/mock data)
"""

import logging
import os
from typing import Any

import httpx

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


class WeatherServiceError(RuntimeError):
    """เกิดข้อผิดพลาดในการดึงข้อมูลพยากรณ์อากาศจาก Open-Meteo"""


def get_base_url() -> str:
    """ค่า base URL ของ Open-Meteo จาก environment (ไม่ hardcode secret/ค่าที่ config ได้)"""
    return os.environ.get("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast")


async def fetch_hourly_forecast(
    latitude: float,
    longitude: float,
    forecast_days: int = 3,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """ดึงพยากรณ์อากาศรายชั่วโมงจาก Open-Meteo (FR-03)

    Args:
        latitude/longitude: พิกัดจังหวัด
        forecast_days: จำนวนวันล่วงหน้า (1-7)
        client: ใส่ httpx.AsyncClient ที่ share ไว้ได้ (เช่นตอนทดสอบ)

    Returns:
        dict ตอบกลับจาก Open-Meteo (hourly time series)

    Raises:
        WeatherServiceError: เมื่อ request ล้มเหลว / timeout / ข้อมูลไม่ครบ
    """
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
    return data

    # TODO: cache ผลลัพธ์ตาม NFR (เช่น TTL 15 นาที) เพื่อลดการเรียกซ้ำ
    # TODO: แปลง response เป็น feature DataFrame ที่ตรงกับ feature schema ตอน train
    #       (ต้องยืนยันหน่วย radiation ระหว่าง Kaggle IRRADIATION กับ shortwave_radiation ก่อน)

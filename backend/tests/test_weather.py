"""Unit tests ของ weather service — TTL cache + feature builder ตาม artifact จริง

ยืนยันกติกา: ข้อมูลอากาศขาดช่วง/feature สร้างไม่ได้ → raise ชัดเจน ห้ามเติมค่า
schema ทั้ง hourly (ทีม A) และ daily (ทีม B) ตรงตาม feature_names ของ artifact
"""

import httpx
import numpy as np
import pytest

from app.services import weather as weather_service
from app.services.weather import (
    FeatureBuildError,
    WeatherServiceError,
    build_feature_data,
    build_feature_frames,
    clear_weather_cache,
    fetch_hourly_forecast,
)
from tests.conftest import DAILY_FEATURE_NAMES, REFERENCE_PLANT_IDS
from tests.conftest import HOURLY_FEATURE_NAMES as CONFTEST_HOURLY_FEATURE_NAMES
from tests.conftest import make_weather_payload


@pytest.fixture(autouse=True)
def _clean_cache() -> None:
    clear_weather_cache()
    yield
    clear_weather_cache()


def _counting_transport(counter: list[int]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        counter.append(1)
        return httpx.Response(200, json=make_weather_payload())

    return httpx.MockTransport(handler)


# ---------------------------------------------------------------------------
# TTL cache
# ---------------------------------------------------------------------------


def test_fetch_caches_by_location_and_days() -> None:
    counter: list[int] = []
    client = httpx.AsyncClient(transport=_counting_transport(counter))

    import asyncio

    async def run() -> None:
        await fetch_hourly_forecast(13.75, 100.5, 1, client=client)
        await fetch_hourly_forecast(13.75, 100.5, 1, client=client)  # cache hit
        await fetch_hourly_forecast(13.75, 100.5, 3, client=client)  # key ต่างวัน
        await fetch_hourly_forecast(18.78, 98.98, 1, client=client)  # key ต่างพิกัด

    asyncio.run(run())
    assert len(counter) == 3  # เรียก API จริงแค่ 3 ครั้ง (1 ครั้งถูก cache ทดแทน)


# ---------------------------------------------------------------------------
# build_feature_data — schema จริงจาก artifact ทั้งสองฝั่ง
# ---------------------------------------------------------------------------


def test_build_feature_data_matches_real_artifact_schema() -> None:
    """ตรวจทั้งชื่อคอลัมน์และค่าตามสูตรใน metadata ของทีม A (hourly) + B (daily)"""
    data = build_feature_data(
        make_weather_payload(),
        CONFTEST_HOURLY_FEATURE_NAMES,
        DAILY_FEATURE_NAMES,
        plant_id=float(REFERENCE_PLANT_IDS[0]),
    )
    assert list(data.hourly.columns) == CONFTEST_HOURLY_FEATURE_NAMES
    assert list(data.daily.columns) == DAILY_FEATURE_NAMES
    assert len(data.hourly) == 24 and len(data.daily) == 2

    payload = make_weather_payload()
    radiation = payload["hourly"]["shortwave_radiation"]
    temperature = payload["hourly"]["temperature_2m"]

    # --- hourly: ผ่านตรง ๆ (W/m² และ °C — ห้ามแปลงหน่วยซ้ำ) ---
    assert data.hourly["shortwave_radiation_wm2"].tolist() == pytest.approx(radiation)
    assert data.hourly["temperature_2m_c"].tolist() == pytest.approx(temperature)

    # --- hourly: cyclical จากเวลาท้องถิ่น +07 (UTC h → local (h+7)%24) ---
    local_hours = [(h + 7) % 24 for h in range(24)]
    assert data.hourly["hour_sin"].tolist() == pytest.approx(
        np.sin(2 * np.pi * np.array(local_hours) / 24)
    )
    local_doy = [298] * 17 + [299] * 7  # 17 ชม.แรก = 25 ต.ค., ที่เหลือ = 26 ต.ค.
    assert data.hourly["day_sin"].tolist() == pytest.approx(
        np.sin(2 * np.pi * np.array(local_doy) / 365)
    )

    # --- daily: mean/max/min ตรงค่าจาก canned payload (แบ่งวันตาม +07) ---
    day1 = slice(0, 17)
    day2 = slice(17, 24)
    assert data.daily["radiation_mean_wm2"].tolist() == pytest.approx(
        [np.mean(radiation[day1]), np.mean(radiation[day2])]
    )
    assert data.daily["radiation_max_wm2"].tolist() == pytest.approx(
        [max(radiation[day1]), max(radiation[day2])]
    )
    assert data.daily["temperature_mean_c"].tolist() == pytest.approx(
        [np.mean(temperature[day1]), np.mean(temperature[day2])]
    )
    assert data.daily["temperature_min_c"].tolist() == pytest.approx(
        [min(temperature[day1]), min(temperature[day2])]
    )
    assert data.daily["temperature_max_c"].tolist() == pytest.approx(
        [max(temperature[day1]), max(temperature[day2])]
    )

    # --- daily: day_sin/cos จาก day_of_year เวลาท้องถิ่น + plant_id จาก metadata ---
    assert data.daily["day_sin"].tolist() == pytest.approx(
        np.sin(2 * np.pi * np.array([298, 299]) / 365)
    )
    assert data.daily["day_cos"].tolist() == pytest.approx(
        np.cos(2 * np.pi * np.array([298, 299]) / 365)
    )
    assert data.daily["plant_id"].tolist() == pytest.approx(
        [float(REFERENCE_PLANT_IDS[0])] * 2
    )
    assert data.daily_dates == list(data.daily.index)


def test_cyclical_time_features_use_bangkok_local_time_not_utc() -> None:
    """17:00 UTC = 00:00 ของวันถัดไปแบบ +07 → hour_sin=0, hour_cos=1

    (ถ้าคำนวณจาก UTC จะได้ hour=17 ไม่ตรง metadata ของ artifact)
    """
    payload = make_weather_payload()
    hourly_frame, _ = build_feature_frames(
        payload, ["hour_sin", "hour_cos"], ["day_sin"], plant_id=1.0
    )
    assert hourly_frame["hour_sin"].iloc[17] == pytest.approx(0.0, abs=1e-9)
    assert hourly_frame["hour_cos"].iloc[17] == pytest.approx(1.0)
    # ข้ามเที่ยงคืน local แล้ว day_sin เปลี่ยนวัน (298 → 299) ตามเวลาท้องถิ่น
    _, daily_frame = build_feature_frames(
        payload, ["hour_sin"], ["day_sin"], plant_id=1.0
    )
    assert daily_frame["day_sin"].tolist() == pytest.approx(
        np.sin(2 * np.pi * np.array([298, 299]) / 365)
    )


def test_daily_dates_stay_aligned_when_payload_is_unsorted() -> None:
    """payload เวลาไม่เรียง → daily_dates กับ index ของ daily frame ต้องเป็นลำดับเดียวกันเสมอ

    กันบั๊ก map kWh ผิดวันแบบเงียบ (ลำดับวันที่มาจากแหล่งเดียว: sorted)
    """
    import datetime as dt

    payload = make_weather_payload()
    order = list(range(10, 24)) + list(range(0, 10))  # สลับช่วงเวลาให้ไม่ sort
    for key in payload["hourly"]:
        payload["hourly"][key] = [payload["hourly"][key][i] for i in order]

    data = build_feature_data(
        payload,
        ["shortwave_radiation_wm2", "hour_sin"],
        ["radiation_mean_wm2", "day_sin"],
        plant_id=1.0,
    )

    assert data.daily_dates == [dt.date(2026, 10, 25), dt.date(2026, 10, 26)]
    assert list(data.daily.index) == data.daily_dates
    # mean ต่อวันยังถูกต้องแม้ payload ไม่เรียง (group ตามวันที่ ไม่ใช่ตำแหน่งแถว)
    radiation = make_weather_payload()["hourly"]["shortwave_radiation"]
    assert data.daily["radiation_mean_wm2"].tolist() == pytest.approx(
        [np.mean(radiation[:17]), np.mean(radiation[17:])]
    )
    # hourly_times ตรงจำนวนแถว hourly เสมอ
    assert len(data.hourly_times) == 24


# ---------------------------------------------------------------------------
# กรณี error — ห้ามเติมค่า / ห้ามเดา
# ---------------------------------------------------------------------------


def test_build_feature_frames_null_values_raise_not_filled() -> None:
    payload = make_weather_payload()
    payload["hourly"]["temperature_2m"][10] = None  # ขาดช่วงกลางวัน
    with pytest.raises(WeatherServiceError, match="weather data incomplete"):
        build_feature_frames(
            payload, ["temperature_2m_c"], ["radiation_mean_wm2"], plant_id=1.0
        )


def test_build_feature_frames_unknown_feature_raises_clearly() -> None:
    """feature ที่ยังไม่มี mapping (hourly) → FeatureBuildError (ห้ามเติมค่ามั่ว)"""
    with pytest.raises(FeatureBuildError, match="mystery_feature"):
        build_feature_frames(
            make_weather_payload(), ["mystery_feature"], ["radiation_mean_wm2"], plant_id=1.0
        )


def test_build_feature_frames_unknown_daily_feature_raises_clearly() -> None:
    """feature รายวันที่ไม่อยู่ใน CONFIRMED_DAILY_AGGREGATIONS → FeatureBuildError"""
    with pytest.raises(FeatureBuildError, match="daily_irradiation"):
        build_feature_frames(
            make_weather_payload(), ["hour_sin"], ["daily_irradiation"], plant_id=1.0
        )


def test_build_feature_frames_plant_id_required_not_invented() -> None:
    """plant_id ไม่ถูกส่ง → raise ชัดเจน (รอ PM/B ตัดสิน ห้ามเดาค่า)"""
    with pytest.raises(FeatureBuildError, match="plant_id"):
        build_feature_frames(
            make_weather_payload(), ["hour_sin"], ["plant_id"], plant_id=None
        )


def test_build_feature_frames_missing_variable_raises_incomplete() -> None:
    payload = make_weather_payload()
    del payload["hourly"]["shortwave_radiation"]
    with pytest.raises(WeatherServiceError, match="shortwave_radiation"):
        build_feature_frames(
            payload, ["shortwave_radiation_wm2"], ["radiation_mean_wm2"], plant_id=1.0
        )

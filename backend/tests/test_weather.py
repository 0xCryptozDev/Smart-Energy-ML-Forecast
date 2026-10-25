"""Unit tests ของ weather service — TTL cache + build_feature_frames

ยืนยันกติกา: ข้อมูลอากาศขาดช่วง/feature สร้างไม่ได้ → raise ชัดเจน ห้ามเติมค่า
"""

import httpx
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
# build_feature_frames
# ---------------------------------------------------------------------------


def test_build_feature_frames_matches_requested_schema() -> None:
    hourly_frame, daily_frame = build_feature_frames(
        make_weather_payload(),
        ["irradiation", "ambient_temperature", "hour"],
        ["daily_irradiation", "day_of_year"],
    )
    assert list(hourly_frame.columns) == ["irradiation", "ambient_temperature", "hour"]
    assert len(hourly_frame) == 24
    # mapping: irradiation ← shortwave_radiation, ambient_temperature ← temperature_2m
    assert hourly_frame["irradiation"].tolist() == pytest.approx(
        make_weather_payload()["hourly"]["shortwave_radiation"]
    )
    assert hourly_frame["hour"].tolist() == list(range(24))

    # 1 แถวต่อวันตาม Asia/Bangkok: 17 ชม.แรก = 2026-10-25, 7 ชม.ท้าย = 2026-10-26
    assert len(daily_frame) == 2
    assert daily_frame["day_of_year"].tolist() == [298, 299]  # 25 และ 26 ต.ค.
    # daily_irradiation = ผลรวม irradiation ของวัน (ไม่ใช่ค่าเฉลี่ย)
    radiation = make_weather_payload()["hourly"]["shortwave_radiation"]
    assert daily_frame["daily_irradiation"].tolist() == pytest.approx(
        [sum(radiation[:17]), sum(radiation[17:])]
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
        payload, ["irradiation", "hour"], ["daily_irradiation", "day_of_year"]
    )

    assert data.daily_dates == [dt.date(2026, 10, 25), dt.date(2026, 10, 26)]
    assert list(data.daily.index) == data.daily_dates
    # ผลรวมต่อวันยังถูกต้องแม้ payload ไม่เรียง (group ตามวันที่ ไม่ใช่ตำแหน่งแถว)
    radiation = make_weather_payload()["hourly"]["shortwave_radiation"]
    assert data.daily["daily_irradiation"].tolist() == pytest.approx(
        [sum(radiation[:17]), sum(radiation[17:])]
    )
    # hourly_times ตรงจำนวนแถว hourly เสมอ
    assert len(data.hourly_times) == 24


def test_build_feature_frames_null_values_raise_not_filled() -> None:
    payload = make_weather_payload()
    payload["hourly"]["temperature_2m"][10] = None  # ขาดช่วงกลางวัน
    with pytest.raises(WeatherServiceError, match="weather data incomplete"):
        build_feature_frames(
            payload, ["ambient_temperature"], ["daily_irradiation"]
        )


def test_build_feature_frames_unknown_feature_raises_clearly() -> None:
    """feature ที่ยังไม่มี mapping → FeatureBuildError (ห้ามเติมค่ามั่ว)"""
    with pytest.raises(FeatureBuildError, match="mystery_feature"):
        build_feature_frames(
            make_weather_payload(), ["mystery_feature"], ["daily_irradiation"]
        )


def test_build_feature_frames_missing_variable_raises_incomplete() -> None:
    payload = make_weather_payload()
    del payload["hourly"]["wind_speed_10m"]
    with pytest.raises(WeatherServiceError, match="wind_speed_10m"):
        build_feature_frames(payload, ["wind_speed_10m"], [])

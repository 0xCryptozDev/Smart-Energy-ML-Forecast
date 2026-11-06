"""Integration tests ของ /api/v1/forecasts และ /api/v1/models/metrics (C2-C4)

ยืนยันตาม Project.md §19:
- ค่า kW/kWh ใน response = ค่าที่ SpyModel.predict() คืน "เท่านั้น" (ไม่มีการแต่งค่า)
- artifact ไม่โหลด → 503 และไม่มีค่าพยากรณ์ใด ๆ · weather ล่ม → 502 · จังหวัดไม่พบ → 404
- บันทึกลง DB ครบทั้ง hourly/daily และอ่านกลับได้ตรงกัน
- recommended_hours มาจากผลรายชั่วโมงชุดเดียวกับ response
"""

import datetime as dt
import json

import numpy as np
import pytest
from sqlalchemy import exc as sqlalchemy_exc, text

from tests.conftest import EXPECTED_DAILY, EXPECTED_HOURLY, PAYLOAD_HOURS, make_weather_payload

PROVINCE_BKK = {
    "province_code": "10",
    "system_capacity_kwp": 5.0,
    "forecast_days": 1,
}


def create_forecast(client) -> dict:
    response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)
    assert response.status_code == 200, response.text
    return response.json()


def test_new_province_uses_model_forecast_path(client) -> None:
    response = client.post(
        "/api/v1/forecasts",
        json={"province_code": "96", "system_capacity_kwp": 5.0, "forecast_days": 1},
    )
    assert response.status_code == 200, response.text
    assert response.json()["province"] == "นราธิวาส"
    assert response.json()["hourly"]


# ---------------------------------------------------------------------------
# (1) POST /forecasts สำเร็จ — ค่าตรงกับที่โมเดลคืน + บันทึก DB ครบ + คำแนะนำชุดเดียวกัน
# ---------------------------------------------------------------------------


def test_post_forecast_values_come_from_model_only(client, session_factory) -> None:
    body = create_forecast(client)

    # ค่า power_kw ทุกค่า = ค่าที่ SpyModel.predict คืนเป๊ะ ๆ (ไม่มีการแต่งค่า)
    assert len(body["hourly"]) == PAYLOAD_HOURS
    for i, row in enumerate(body["hourly"]):
        assert row["power_kw"] == pytest.approx(EXPECTED_HOURLY[i])
        # energy_kwh เป็น identity mapping ของ output เดียวกัน (ไม่มีการคำนวณเพิ่ม)
        assert row["energy_kwh"] == row["power_kw"]
        assert row["time"].endswith("+07:00")  # แสดงเวลา Asia/Bangkok

    # kWh รายวันมาจากโมเดลรายวันโดยตรง (ไม่ใช่ผลรวมของ hourly)
    assert [d["date"] for d in body["daily"]] == ["2026-10-25", "2026-10-26"]
    assert [d["energy_kwh"] for d in body["daily"]] == pytest.approx(EXPECTED_DAILY)

    # metadata ของ run
    assert body["province"] == "กรุงเทพมหานคร"
    assert body["model_version"] == "xgb-v1"
    assert body["timezone"] == "Asia/Bangkok"
    assert body["system_capacity_kwp"] == 5.0
    assert "disclaimer" in body

    # บันทึกลง DB ครบทั้ง hourly/daily — ค่าใน DB = ค่าที่โมเดลคืน
    db = session_factory()
    try:
        runs = db.execute(text("SELECT id FROM forecast_runs")).fetchall()
        assert len(runs) == 1
        hourly_rows = db.execute(
            text("SELECT predicted_power_kw FROM forecast_hourly ORDER BY id")
        ).fetchall()
        assert [row[0] for row in hourly_rows] == pytest.approx(EXPECTED_HOURLY)
        daily_rows = db.execute(
            text("SELECT date, predicted_energy_kwh FROM forecast_daily ORDER BY id")
        ).fetchall()
        assert [str(row[0]) for row in daily_rows] == ["2026-10-25", "2026-10-26"]
        assert [row[1] for row in daily_rows] == pytest.approx(EXPECTED_DAILY)
        forecast_id = runs[0][0]
    finally:
        db.close()

    assert body["forecast_id"] == str(forecast_id)


def test_post_forecast_recommendations_from_same_results(client) -> None:
    """recommended_hours ต้องมาจากผลรายชั่วโมงชุดเดียวกับ response (4 ชั่วโมงสูงสุดติดกัน)"""
    body = create_forecast(client)

    top4 = sorted(body["hourly"], key=lambda r: r["power_kw"], reverse=True)[:4]
    top4.sort(key=lambda r: r["time"])  # 4 ชั่วโมงสูงสุดคือ index 20-23 (ติดกัน)
    times = [dt.datetime.fromisoformat(row["time"]) for row in top4]

    assert len(body["recommended_hours"]) == 1
    window = body["recommended_hours"][0]
    assert window["start"] == times[0].strftime("%H:%M")  # "03:00" (UTC 20:00 + 7)
    assert window["end"] == (times[-1] + dt.timedelta(hours=1)).strftime("%H:%M")  # "07:00"
    assert window["reason"]


def test_post_forecast_records_weather_snapshot(client, session_factory) -> None:
    """เก็บ weather snapshot ทั้งฝั่ง hourly และ daily (feature ที่ใช้ predict) ไว้ตรวจย้อนกลับ (§19 rule 3)"""
    create_forecast(client)
    db = session_factory()
    try:
        hourly_rows = db.execute(
            text(
                "SELECT weather_snapshot_json FROM forecast_hourly ORDER BY id LIMIT 1"
            )
        ).fetchall()
        daily_rows = db.execute(
            text(
                "SELECT weather_snapshot_json FROM forecast_daily ORDER BY id LIMIT 1"
            )
        ).fetchall()
    finally:
        db.close()

    snapshot = _loads(hourly_rows[0][0])
    assert snapshot["time"] == "2026-10-25T00:00"
    assert "shortwave_radiation" in snapshot

    daily_snapshot = _loads(daily_rows[0][0])
    # snapshot daily = feature รายวัน 8 ตัวจริงจาก artifact ทีม B → kWh ตรวจย้อนกลับได้
    assert set(daily_snapshot) == {
        "radiation_mean_wm2",
        "radiation_max_wm2",
        "temperature_mean_c",
        "temperature_min_c",
        "temperature_max_c",
        "day_sin",
        "day_cos",
        "plant_id",
    }
    # plant_id มาจาก metadata.reference_plant_ids ตัวแรกของ artifact (4135001)
    assert daily_snapshot["plant_id"] == pytest.approx(4135001.0)
    assert daily_snapshot["radiation_mean_wm2"] == pytest.approx(
        float(np.mean(make_weather_payload()["hourly"]["shortwave_radiation"][:17]))
    )


def _loads(value):
    return json.loads(value) if isinstance(value, str) else value


# ---------------------------------------------------------------------------
# (2) artifact ไม่โหลด → 503 และไม่มีค่าพยากรณ์
# ---------------------------------------------------------------------------


def test_post_forecast_artifact_missing_returns_503(client, session_factory) -> None:
    from app.main import app
    from app.services.forecasting import ForecastingService

    saved = app.state.forecasting
    app.state.forecasting = ForecastingService(artifacts_dir="definitely/missing/dir")
    try:
        response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)
        assert response.status_code == 503
        assert "never falls back" in response.json()["detail"]
    finally:
        app.state.forecasting = saved

    # ไม่มีค่าพยากรณ์ถูกบันทึก
    db = session_factory()
    try:
        count = db.execute(text("SELECT COUNT(*) FROM forecast_runs")).scalar()
    finally:
        db.close()
    assert count == 0


# ---------------------------------------------------------------------------
# (3b) race สร้าง location พร้อมกัน — IntegrityError ต้อง retry ไม่ใช่ตอบ 503 หลอก
# ---------------------------------------------------------------------------


def test_post_forecast_location_race_retries_and_succeeds(
    client, session_factory, monkeypatch
) -> None:
    """fault injection: ครั้งแรกชน IntegrityError (race) → rollback + retry แล้วสำเร็จ"""
    import app.api.routes as routes_module
    from sqlalchemy.exc import IntegrityError

    original = routes_module._location_db_id
    calls = {"n": 0}

    def flaky_location(db, province_code):
        calls["n"] += 1
        if calls["n"] == 1:  # จำลองว่าอีก request แทรก location เดียวกันก่อน
            raise IntegrityError(
                "INSERT INTO locations ...", {}, Exception("UNIQUE constraint failed: locations.province_code")
            )
        return original(db, province_code)

    monkeypatch.setattr(routes_module, "_location_db_id", flaky_location)
    response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)
    assert response.status_code == 200, response.text
    assert calls["n"] == 2  # ลองใหม่หลัง rollback แล้วสำเร็จ
    body = response.json()
    assert len(body["hourly"]) == PAYLOAD_HOURS  # ผลยังครบจากโมเดลเดิม

    db = session_factory()
    try:
        count = db.execute(text("SELECT COUNT(*) FROM forecast_runs")).scalar()
    finally:
        db.close()
    assert count == 1


def test_post_forecast_persistent_integrity_error_is_500_not_503(
    client, monkeypatch
) -> None:
    """IntegrityError ที่ไม่หายเอง ต้องตอบ 500 ตรงไปตรงมา ไม่ใช่ 503 'DB unavailable' หลอก"""
    import app.api.routes as routes_module
    from sqlalchemy.exc import IntegrityError

    def always_conflict(db, province_code):
        raise IntegrityError(
            "INSERT INTO locations ...", {}, Exception("UNIQUE constraint failed: locations.province_code")
        )

    monkeypatch.setattr(routes_module, "_location_db_id", always_conflict)
    response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)
    assert response.status_code == 500
    assert "concurrent location insert" in response.json()["detail"]


# ---------------------------------------------------------------------------
# (3) weather error → 502 · ข้อมูลอากาศไม่ครบ → 502
# ---------------------------------------------------------------------------


def test_post_forecast_weather_down_returns_502(
    client, session_factory, monkeypatch
) -> None:
    from app.services import weather as weather_service
    from app.services.weather import WeatherServiceError

    async def broken_fetch(*args, **kwargs):
        raise WeatherServiceError("weather forecast request failed")

    monkeypatch.setattr(weather_service, "fetch_hourly_forecast", broken_fetch)
    response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)
    assert response.status_code == 502
    assert "Weather service error" in response.json()["detail"]

    db = session_factory()
    try:
        count = db.execute(text("SELECT COUNT(*) FROM forecast_runs")).scalar()
    finally:
        db.close()
    assert count == 0


def test_post_forecast_incomplete_weather_returns_502(
    client, session_factory, monkeypatch
) -> None:
    """ค่าอากาศขาดช่วง (null) → 502 — ห้ามเติมค่าและห้ามพยากรณ์"""
    from app.services import weather as weather_service

    from tests.conftest import make_weather_payload

    async def holey_fetch(*args, **kwargs):
        payload = make_weather_payload()
        payload["hourly"]["shortwave_radiation"][5] = None  # ช่วงขาด
        return payload

    monkeypatch.setattr(weather_service, "fetch_hourly_forecast", holey_fetch)
    response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)
    assert response.status_code == 502
    assert "weather data incomplete" in response.json()["detail"]

    db = session_factory()
    try:
        count = db.execute(text("SELECT COUNT(*) FROM forecast_runs")).scalar()
    finally:
        db.close()
    assert count == 0


# ---------------------------------------------------------------------------
# (4) province ไม่พบ → 404
# ---------------------------------------------------------------------------


def test_post_forecast_unknown_province_returns_404(client, api) -> None:
    response = client.post(
        "/api/v1/forecasts",
        json={"province_code": "99", "system_capacity_kwp": 5.0, "forecast_days": 1},
    )
    assert response.status_code == 404
    assert "Unknown province_code" in response.json()["detail"]
    assert api["fetch_calls"] == []  # ไม่เรียก weather สำหรับจังหวัดที่ไม่รู้จัก


def test_post_forecast_rejects_invalid_body(client) -> None:
    # capacity <= 0 / province_code ยาวผิด ต้องถูก Pydantic ตีกลับเป็น 422
    assert (
        client.post(
            "/api/v1/forecasts",
            json={"province_code": "10", "system_capacity_kwp": 0, "forecast_days": 1},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/forecasts",
            json={"province_code": "1000", "system_capacity_kwp": 5.0},
        ).status_code
        == 422
    )


# ---------------------------------------------------------------------------
# (4b) capacity validation ตาม metadata ของ artifact (§19 rule 8, metadata-driven)
# ---------------------------------------------------------------------------


def test_post_forecast_capacity_rejected_when_metadata_declares_list(
    client, monkeypatch
) -> None:
    """ถ้า artifact metadata มี supported_capacity_kwp → ค่านอก list ต้อง 422"""
    from app.main import app

    service = app.state.forecasting
    monkeypatch.setitem(service.hourly.metadata, "supported_capacity_kwp", [5.0, 10.0])
    monkeypatch.setitem(
        service.hourly.metadata,
        "capacity_limitation",
        "trained on utility-scale plants only",
    )

    rejected = client.post(
        "/api/v1/forecasts",
        json={**PROVINCE_BKK, "system_capacity_kwp": 3.0},
    )
    assert rejected.status_code == 422
    assert "3.0" in rejected.json()["detail"]
    assert "utility-scale plants only" in rejected.json()["detail"]

    accepted = client.post(
        "/api/v1/forecasts",
        json={**PROVINCE_BKK, "system_capacity_kwp": 5.0},
    )
    assert accepted.status_code == 200


def test_post_forecast_capacity_passes_when_metadata_has_no_list(client) -> None:
    """สถานะปัจจุบัน: metadata ยังไม่มี supported_capacity_kwp → ผ่านแค่ >0 (ไม่เดา list เอง)"""
    from app.main import app

    assert "supported_capacity_kwp" not in app.state.forecasting.hourly.metadata
    response = client.post(
        "/api/v1/forecasts",
        json={**PROVINCE_BKK, "system_capacity_kwp": 99.0},
    )
    assert response.status_code == 200


# ---------------------------------------------------------------------------
# (4c) disclaimer จาก artifact metadata + capacity preset จริง [23616, 27326]
# ---------------------------------------------------------------------------


def test_post_forecast_disclaimer_from_artifact_metadata(client, monkeypatch) -> None:
    """metadata มี key "disclaimer" → response ใช้ข้อความจาก artifact (ทีม ml เป็นเจ้าของ)"""
    from app.main import app

    monkeypatch.setitem(
        app.state.forecasting.hourly.metadata,
        "disclaimer",
        "ข้อความจากทีม A: โมเดลฝึกจากโรงไฟฟ้า utility-scale ในอินเดีย",
    )
    body = create_forecast(client)
    assert body["disclaimer"] == (
        "ข้อความจากทีม A: โมเดลฝึกจากโรงไฟฟ้า utility-scale ในอินเดีย"
    )


def test_post_forecast_disclaimer_default_when_metadata_absent(client) -> None:
    """metadata ไม่มี key "disclaimer" → ใช้ default ของระบบ (stub ใน conftest ไม่ใส่ key)"""
    from app.main import app
    from app.schemas.forecast import DEFAULT_DISCLAIMER

    assert "disclaimer" not in app.state.forecasting.hourly.metadata
    body = create_forecast(client)
    assert body["disclaimer"] == DEFAULT_DISCLAIMER


def test_get_forecast_disclaimer_also_read_from_metadata(client, monkeypatch) -> None:
    """GET /forecasts/{id} reconstruct ต้องใช้ disclaimer จาก metadata เช่นกัน"""
    from app.main import app

    monkeypatch.setitem(
        app.state.forecasting.hourly.metadata, "disclaimer", "meta-disclaimer"
    )
    created = create_forecast(client)
    assert created["disclaimer"] == "meta-disclaimer"
    fetched = client.get(f"/api/v1/forecasts/{created['forecast_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["disclaimer"] == "meta-disclaimer"


def test_post_forecast_real_capacity_presets_from_artifact(client, monkeypatch) -> None:
    """จำลองสถานะจริงหลังนี้: supported_capacity_kwp = [23616, 27326] (artifact fd6fb99)

    5.0 (kWp บ้าน) → 422 · 23616 (preset โรงอ้างอิง A) → ผ่าน
    """
    from app.main import app

    monkeypatch.setitem(
        app.state.forecasting.hourly.metadata,
        "supported_capacity_kwp",
        [23616, 27326],
    )
    rejected = client.post(
        "/api/v1/forecasts",
        json={**PROVINCE_BKK, "system_capacity_kwp": 5.0},
    )
    assert rejected.status_code == 422
    assert "23616" in rejected.json()["detail"]

    accepted = client.post(
        "/api/v1/forecasts",
        json={**PROVINCE_BKK, "system_capacity_kwp": 23616},
    )
    assert accepted.status_code == 200


# ---------------------------------------------------------------------------
# (5) GET /forecasts pagination + GET by id อ่านกลับได้ตรง + 404
# ---------------------------------------------------------------------------


def test_list_forecasts_pagination(client, session_factory) -> None:
    create_forecast(client)
    # run ที่ 2 (จังหวัดเชียงใหม่)
    response = client.post(
        "/api/v1/forecasts",
        json={"province_code": "50", "system_capacity_kwp": 3.0, "forecast_days": 1},
    )
    assert response.status_code == 200

    full = client.get("/api/v1/forecasts").json()
    assert full["total"] == 2
    assert full["page"] == 1 and full["page_size"] == 20
    assert len(full["items"]) == 2
    # เรียงจากรันล่าสุดก่อน
    assert full["items"][0]["province"] == "เชียงใหม่"
    assert full["items"][0]["forecast_id"] == response.json()["forecast_id"]
    assert full["items"][1]["province"] == "กรุงเทพมหานคร"

    paged = client.get("/api/v1/forecasts?page=2&page_size=1").json()
    assert paged["total"] == 2 and paged["page"] == 2 and paged["page_size"] == 1
    assert len(paged["items"]) == 1
    assert paged["items"][0]["province"] == "กรุงเทพมหานคร"

    assert (
        client.get("/api/v1/forecasts?page=0").status_code == 422
    )  # page ต้อง >= 1


def test_get_forecast_by_id_reads_back_exact_values(client) -> None:
    created = create_forecast(client)
    response = client.get(f"/api/v1/forecasts/{created['forecast_id']}")
    assert response.status_code == 200
    body = response.json()

    # อ่านกลับจาก DB ได้ค่าตรงกับตอนสร้างทุกด้าน (ค่าจากโมเดลเดียวกัน)
    assert body["forecast_id"] == created["forecast_id"]
    assert body["province"] == created["province"]
    assert body["model_version"] == created["model_version"]
    assert body["hourly"] == created["hourly"]
    assert body["daily"] == created["daily"]
    assert body["recommended_hours"] == created["recommended_hours"]
    for row in body["hourly"]:
        assert row["power_kw"] == row["energy_kwh"]  # identity เดิม ไม่คำนวณใหม่


def test_get_forecast_missing_returns_404(client) -> None:
    assert client.get("/api/v1/forecasts/999999").status_code == 404
    assert client.get("/api/v1/forecasts/not-an-int").status_code == 404


# ---------------------------------------------------------------------------
# (5b) DB save fail → 503 (fault injection — docs/api.md error table)
# ---------------------------------------------------------------------------


def test_post_forecast_db_save_failure_returns_503(client, session_factory) -> None:
    """commit ลง DB ล้มเหลว → 503 และ**ไม่คืนผลพยากรณ์** — ไม่มี run ค้างใน DB

    fault injection: override dependency db_session ด้วย proxy session ที่
    commit() โยน SQLAlchemyError (เส้นทางเดียวกับที่ route จับเป็น 503)
    """
    from app.api.routes import db_session
    from app.main import app

    class FailingCommitSession:
        """Proxy session — ทุก method ส่งต่อ session จริง ยกเว้น commit ที่โยน error"""

        def __init__(self, inner) -> None:
            self._inner = inner

        def commit(self) -> None:
            raise sqlalchemy_exc.OperationalError(
                "COMMIT", {}, Exception("injected db failure")
            )

        def rollback(self) -> None:
            self._inner.rollback()

        def close(self) -> None:
            self._inner.close()

        def __getattr__(self, name: str):  # noqa: ANN204 - proxy ทั่วไป
            return getattr(self._inner, name)

    def failing_db():
        db = FailingCommitSession(session_factory())
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[db_session] = failing_db
    response = client.post("/api/v1/forecasts", json=PROVINCE_BKK)

    assert response.status_code == 503
    assert "Failed to persist the forecast run" in response.json()["detail"]

    # ตารางทั้งสามต้องว่าง — transaction ที่ commit ไม่สำเร็จต้องไม่หลงเหลือข้อมูล
    db = session_factory()
    try:
        assert db.execute(text("SELECT COUNT(*) FROM forecast_runs")).scalar() == 0
        assert db.execute(text("SELECT COUNT(*) FROM forecast_hourly")).scalar() == 0
        assert db.execute(text("SELECT COUNT(*) FROM forecast_daily")).scalar() == 0
        assert db.execute(text("SELECT COUNT(*) FROM solar_system_configs")).scalar() == 0
    finally:
        db.close()


# ---------------------------------------------------------------------------
# (6) GET /models/metrics
# ---------------------------------------------------------------------------


def test_model_metrics_empty_then_with_data(client, session_factory) -> None:
    empty = client.get("/api/v1/models/metrics")
    assert empty.status_code == 200
    assert empty.json() == {"models": []}

    # ใส่ข้อมูลจำลองลง DB แล้วอ่านกลับ (ค่า metrics เป็นข้อมูล input ของเทสต์
    # ไม่ใช่ค่าพยากรณ์ — endpoint ทำหน้าที่อ่านเท่านั้น)
    db = session_factory()
    try:
        from app.db.models import ModelMetrics

        db.add(
            ModelMetrics(
                model_name="xgboost",
                model_version="xgb-v1",
                mae=0.42,
                rmse=0.61,
                r2=0.88,
                test_period="2020-06-01..2020-06-17",
            )
        )
        db.commit()
    finally:
        db.close()

    body = client.get("/api/v1/models/metrics").json()
    assert len(body["models"]) == 1
    metric = body["models"][0]
    assert metric["model_name"] == "xgboost"
    assert metric["model_version"] == "xgb-v1"
    assert metric["mae"] == pytest.approx(0.42)
    assert metric["rmse"] == pytest.approx(0.61)
    assert metric["r2"] == pytest.approx(0.88)
    assert metric["test_period"] == "2020-06-01..2020-06-17"

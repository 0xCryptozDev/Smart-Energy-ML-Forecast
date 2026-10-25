"""ทดสอบ /health endpoint ด้วย TestClient (สัญญา §12: GET /health)"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "solar-energy-ml-forecast-backend"
    # ฟิลด์บอกสถานะโมเดลต้องมีเสมอ (ไม่ว่าจะโหลด artifact สำเร็จหรือไม่)
    assert "models_loaded" in body
    assert "models_detail" in body


def test_locations_returns_province_list() -> None:
    response = client.get("/api/v1/locations")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] >= 15
    first = body["locations"][0]
    assert {"province_code", "province_name_th", "latitude", "longitude"} <= set(first)


def test_forecasts_list_empty_without_db_override() -> None:
    """GET /forecasts ใช้งานได้แล้ว (ตรวจรายละเอียดใน test_api_forecasts.py ด้วย sqlite)"""
    response = client.get("/api/v1/forecasts")
    assert response.status_code in (200, 503)  # 200 เมื่อ DB พร้อม, 503 เมื่อ DB ยังไม่ตั้งค่า

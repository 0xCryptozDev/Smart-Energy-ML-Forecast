# REST API — ตัวอย่างสัญญาเบื้องต้น

> สถานะ: **ตัวอย่างสัญญาเบื้องต้น** — คัดลอกจาก `Project.md` §12 · Backend (จารุกิตติ์) รับผิดชอบการ implement จริง · ห้ามใช้ค่าตัวอย่างด้านล่างเป็นผลพยากรณ์จริง

## Endpoints

| Method | Endpoint | หน้าที่ |
|---|---|---|
| GET | `/api/v1/locations` | รายชื่อจังหวัดและพิกัดที่รองรับ |
| POST | `/api/v1/forecasts` | สร้างผลพยากรณ์ |
| GET | `/api/v1/forecasts/{id}` | ดูผลพยากรณ์ตาม ID |
| GET | `/api/v1/forecasts` | ดูประวัติพร้อม pagination |
| GET | `/api/v1/models/metrics` | แสดงผลประเมินโมเดล |
| GET | `/health` | ตรวจสอบสถานะ Backend |

## ตัวอย่าง Request — `POST /api/v1/forecasts`

```json
{
  "province_code": "10",
  "system_capacity_kwp": 5.0,
  "forecast_days": 3
}
```

## ตัวอย่าง Response (ค่าจำลองเพื่ออธิบายรูปแบบ ไม่ใช่ผลจากโมเดลจริง)

```json
{
  "forecast_id": "example-id",
  "province": "Bangkok",
  "system_capacity_kwp": 5.0,
  "model_version": "xgb-v1",
  "timezone": "Asia/Bangkok",
  "hourly": [
    {"time": "2026-10-24T11:00:00+07:00", "power_kw": 3.1, "energy_kwh": 3.1}
  ],
  "daily": [
    {"date": "2026-10-24", "energy_kwh": 15.7}
  ],
  "recommended_hours": [
    {"start": "11:00", "end": "14:00", "reason": "คาดว่ากำลังผลิตสูง"}
  ],
  "disclaimer": "ผลเป็นค่าประมาณจากโมเดลทดลองที่ยังไม่ยืนยันความแม่นยำกับระบบจริงในประเทศไทย"
}
```

## ข้อผูกพัน ML-Only ที่ API ต้องทำตาม

- `power_kw` และ `energy_kwh` ต้องมาจาก `predict()` ของ artifact รายชั่วโมงและรายวัน **แยกกัน** พร้อม `model_version`
- หาก model artifact หาย/เสีย ต้องตอบ error ชัดเจน — **ห้าม fallback เป็นสูตรหรือค่า mock** (`Project.md` §19)
- เก็บ `prediction_timestamp`, `weather_source`, input feature snapshot กับผลพยากรณ์ทุกครั้ง
- Note: Database design (§13) เพิ่มตาราง `forecast_daily` (`forecast_run_id`, `date`, `predicted_energy_kwh`) แยกผลโมเดลรายวันออกจาก `forecast_hourly` ตาม §6.4/§19 — ค่า kWh ต้อง trace กลับถึงโมเดลรายวันได้

## TODO

- [ ] ระบุ request/response schema ฉบับเต็มของทุก endpoint (Pydantic)
- [ ] กำหนด error format และรหัสสถานะ (4xx/5xx)
- [ ] ยืนยัน field จริงหลัง implement backend แล้วอัปเดตเอกสารนี้

---
อิงจาก `Project.md` §12 และ §19

# REST API — สัญญาฉบับ implement จริง (Backend C1–C4)

> สถานะ: **ตรงกับโค้ดจริงใน `backend/app`** · Backend (จารุกิตติ์) รับผิดชอบการ implement ·
> ค่า kW/kWh ทุกค่าใน response มาจาก `predict()` ของ model artifact ที่โหลดจริงเท่านั้น
> (`Project.md` §19) — ตัวเลขในตัวอย่างด้านล่างเป็นรูปแบบเท่านั้น ไม่ใช่ผลพยากรณ์จริง

## Endpoints

| Method | Endpoint | หน้าที่ | สถานะ |
|---|---|---|---|
| GET | `/api/v1/locations` | รายชื่อจังหวัดและพิกัดที่รองรับ | implemented |
| POST | `/api/v1/forecasts` | สร้างผลพยากรณ์ (hourly + daily + คำแนะนำ) | implemented |
| GET | `/api/v1/forecasts` | ดูประวัติพร้อม pagination | implemented |
| GET | `/api/v1/forecasts/{id}` | ดูผลพยากรณ์ตาม ID | implemented |
| GET | `/api/v1/models/metrics` | แสดงผลประเมินโมเดล | implemented |
| GET | `/health` | ตรวจสอบสถานะ Backend | implemented |

Base path: ทุก endpoint API อยู่ใต้ prefix `/api/v1` (ยกเว้น `/health`)

## GET /api/v1/locations

Response `200`:

```json
{
  "locations": [
    {"province_code": "10", "province_name_th": "กรุงเทพมหานคร", "latitude": 13.7563, "longitude": 100.5018}
  ],
  "count": 15
}
```

อ่านจากไฟล์ static `backend/app/data/locations_th.json` (ไม่ใช้ DB)

## POST /api/v1/forecasts

Request body (Pydantic: `ForecastRequest`):

| Field | Type | Constraints | คำอธิบาย |
|---|---|---|---|
| `province_code` | string | ความยาว 2, ต้องมีใน `/locations` | รหัสจังหวัด เช่น `"10"` |
| `system_capacity_kwp` | number | > 0 | กำลังติดตั้ง (kWp) — เก็บเป็น metadata ของ run ยังไม่ใช้เป็น feature ทำนาย (§19 rule 8: ต้องมีหลักฐานข้อมูลฝึกรองรับก่อน) |
| `forecast_days` | integer | 1–7 (default 3) | จำนวนวันพยากรณ์ล่วงหน้า (ขอบเขต Open-Meteo) |

Response `200` (Pydantic: `ForecastResponse`):

```json
{
  "forecast_id": "1",
  "province": "กรุงเทพมหานคร",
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
    {"start": "11:00", "end": "14:00", "reason": "คาดว่ากำลังผลิตสูงในช่วงนี้ (จัดอันดับจากผลพยากรณ์ของโมเดล ML)"}
  ],
  "disclaimer": "ผลเป็นค่าประมาณจากโมเดลทดลองที่ยังไม่ยืนยันความแม่นยำกับระบบจริงในประเทศไทย"
}
```

หมายเหตุ field (สำคัญ — §19):

- `hourly[].power_kw` — ผล `predict()` ของ **โมเดลรายชั่วโมง** เท่านั้น
- `daily[].energy_kwh` — ผล `predict()` ของ **โมเดลรายวัน** (ฝึกแยกต่างหาก) โดยตรง
  **ไม่ใช่** การรวม/คูณจากผลรายชั่วโมง → เก็บในตาราง `forecast_daily` แยกจาก `forecast_hourly`
- `hourly[].energy_kwh` — ใส่ค่าเดียวกับ `power_kw` ของแถวเดียวกัน (identity mapping
  ของ output เดียวกัน ไม่มีการคำนวณเพิ่ม) — **semantics สุดท้ายรอทีม A/B ยืนยัน**
- `hourly[].time` / `daily[].date` — Asia/Bangkok (`+07:00`) แปลงจาก UTC ของ Open-Meteo
- `recommended_hours` — จัดอันดับจากผลรายชั่วโมง **ชุดเดียวกัน** กับที่อยู่ใน response ·
  1 ช่วงไม่ข้ามวันที่ (แบ่งที่เที่ยงคืน) · `end` เป็น exclusive end และอาจเป็น
  `"24:00"` (ISO 8601 = สิ้นวัน) เมื่อช่วงจบที่ชั่วโมง 23:00 — **frontend ควรแสดง
  start–end ต่อกันตามปกติ ไม่ต้อง sort ใหม่**
- `model_version` — เวอร์ชันของ artifact; ถ้า hourly/daily ต่างเวอร์ชันกัน แสดงเป็น `"<hourly>|<daily>"`

## GET /api/v1/forecasts

Query parameters: `page` (int ≥ 1, default 1), `page_size` (int 1–100, default 20)

Response `200`:

```json
{
  "items": [
    {
      "forecast_id": "1",
      "province": "กรุงเทพมหานคร",
      "province_code": "10",
      "system_capacity_kwp": 5.0,
      "model_version": "xgb-v1",
      "status": "completed",
      "weather_source": "open-meteo",
      "created_at": "2026-10-26T00:27:41+07:00"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 5
}
```

เรียงจากรันล่าสุดก่อน (`id` มากไปน้อย) — `created_at` เป็นเวลา Asia/Bangkok

## GET /api/v1/forecasts/{id}

Response `200`: โครงเดียวกับ `POST /forecasts` (สร้างใหม่จากข้อมูลที่บันทึกใน DB —
ค่า kW/kWh อ่านกลับจาก `forecast_hourly` / `forecast_daily` **ไม่คำนวณใหม่**)

## GET /api/v1/models/metrics

Response `200` (คืนลิสต์ว่างได้ถ้ายังไม่มีข้อมูล):

```json
{
  "models": [
    {
      "model_name": "xgboost",
      "model_version": "xgb-v1",
      "mae": 0.42,
      "rmse": 0.61,
      "r2": 0.88,
      "test_period": "2020-06-01..2020-06-17",
      "created_at": "2026-10-26T00:27:41+07:00"
    }
  ]
}
```

## GET /health

Response `200`:

```json
{
  "status": "ok",
  "service": "solar-energy-ml-forecast-backend",
  "models_loaded": false,
  "models_detail": "not loaded (missing or corrupt artifacts)"
}
```

## Error format และรหัสสถานะ

Error ทุกกรณีเป็น JSON รูปแบบเดียว: `{"detail": "<ข้อความภาษาอังกฤษอ่านได้>"}`

| สถานะ | เมื่อไร | ตัวอย่าง `detail` |
|---|---|---|
| `404 Not Found` | `province_code` ไม่มีใน locations | `Unknown province_code '99' — see GET /api/v1/locations` |
| `404 Not Found` | ไม่พบ forecast id / id ไม่ใช่ตัวเลข | `Forecast '999' not found` |
| `422 Unprocessable Entity` | request body/query ผิด schema (Pydantic) | รูปแบบ standard ของ FastAPI (`detail` เป็น list) |
| `500 Internal Server Error` | feature schema ของ artifact สร้างจาก payload อากาศไม่ได้ (ยังไม่มี mapping) | `Cannot build hourly feature 'x' from the Open-Meteo payload...` |
| `500 Internal Server Error` | จำนวนแถวผล predict ไม่ตรงกับแถว feature | `Model prediction row count does not match feature rows — refusing to fabricate values` |
| `502 Bad Gateway` | Open-Meteo ล่ม / timeout / JSON เสีย | `Weather service error: weather forecast request failed` |
| `502 Bad Gateway` | ข้อมูลอากาศไม่ครบ (มีค่า null หรือคอลัมน์หาย) | `Weather service error: weather data incomplete: null values in hourly variable 'shortwave_radiation'` |
| `503 Service Unavailable` | model artifact ไม่พร้อม (หาย/เสีย) | `Model artifacts are not loaded. Forecast is unavailable — the system never falls back to formula/mock predictions (Project.md §19).` |
| `503 Service Unavailable` | บันทึกลง DB ไม่สำเร็จ | `Failed to persist the forecast run — forecast was not returned without a saved history` |
| `503 Service Unavailable` | DB ยังไม่พร้อม (ยังไม่ตั้ง `DATABASE_URL` / connect ไม่ได้) | `Database is unavailable` |

**ไม่มี fallback**: ทุกกรณีที่โมเดล/อากาศ/DB ไม่พร้อม API ตอบ error ชัดเจน —
ห้ามส่งค่าพยากรณ์จากสูตรหรือค่า mock กลับไปเด็ดขาด (§19 rule 2)

## ข้อผูกพัน ML-Only ที่ API ทำตามแล้ว

- `power_kw` และ `daily[].energy_kwh` มาจาก `predict()` ของ artifact รายชั่วโมงและรายวัน **แยกกัน** พร้อม `model_version`
- artifact หาย/เสีย → `503` · weather API ล่ม/ข้อมูลไม่ครบ → `502` — **ไม่มี fallback**
- เก็บ `forecast_created_at`, `weather_source`, weather snapshot รายชั่วโมง
  (`forecast_hourly.weather_snapshot_json`) และ snapshot ของ **feature รายวัน** ที่ใช้
  predict (`forecast_daily.weather_snapshot_json`) — kWh รายวัน trace กลับถึง
  โมเดลรายวันได้ทุกแถว
- Database: `forecast_runs` + `forecast_hourly` + `forecast_daily` (kWh รายวัน trace
  กลับถึงโมเดลรายวันได้) ตาม §6.4/§13/§19

## สิ่งที่รอยืนยันจากทีม A/B (ข้อสมมติในโค้ดปัจจุบัน)

- ชื่อ feature ↔ ตัวแปร Open-Meteo: `ambient_temperature → temperature_2m`,
  `irradiation → shortwave_radiation` (แก้ได้ที่ `OPEN_METEO_FEATURE_MAP` ใน
  `backend/app/services/weather.py`) — **รอยืนยันหน่วย/นิยาม IRRADIATION จาก docs/dataset.md**
- นิยาม daily features: `daily_irradiation` = ผลรวม irradiation ต่อวัน, feature อื่น = ค่าเฉลี่ย
  (แก้ได้ที่ `DAILY_SUM_KEYWORDS` / `DAILY_AGG_OVERRIDE`) — รอยืนยัน label รายวันจาก B1
- semantics ของ `hourly[].energy_kwh` — รอยืนยันจาก A/B

---
อิงจาก `Project.md` §12 และ §19 · อัปเดตตรงกับโค้ดจริงแล้ว (backend branch `jarukit`)

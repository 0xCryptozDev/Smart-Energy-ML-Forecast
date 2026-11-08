# REST API — สัญญาฉบับ implement จริง (Backend C1–C4)

## Capacity model (9 พ.ย. 2026)

`POST /api/v1/forecasts` ใช้ `ml/artifacts/hourly_capacity_model.joblib` (`random-forest-cap-v1`) เมื่อไฟล์มีอยู่ และใช้ `hourly_model.joblib` ตาม metadata เดิมเมื่อไม่มีไฟล์ใหม่ รายชั่วโมงรับ `system_capacity_kwp` เป็น feature `capacity_kwp` จริง พร้อม GHI, อุณหภูมิ, ความชื้น, ลม, เมฆ และ feature เวลา รวม 10 ตัว ไม่มีการคูณสเกลผลทำนาย ช่วงที่รับคือ **29.45–384.12 kWp** ตาม `trained_capacity_kwp_range` ใน artifact; นอกช่วงตอบ `422` ก่อนเรียก Open-Meteo และก่อนบันทึก DB

`model_version` ใน response และประวัติระบุเวอร์ชันรายชั่วโมงและรายวัน (เช่น `random-forest-cap-v1|daily-xgboost-v1`) เพื่อ trace ที่มา รายวันยังใช้โมเดลเดิมจากอินเดียซึ่ง **ไม่รับ capacity เป็น feature** จึงไม่ควรตีความผล kWh รายวันว่าเฉพาะขนาดที่กรอก รายชั่วโมงฝึกจาก UNISOLAR ออสเตรเลีย (25 ระบบ); holdout ระบบใหม่ MAE 2.38 kW, R² 0.415 จึงยังไม่ยืนยันความแม่นยำกับระบบจริงในไทย Disclaimer ใน response ระบุข้อจำกัดนี้ EGAT อยู่ที่ `/api/v1/reference/egat-capacity` และไม่เข้าทางพยากรณ์

`GET /api/v1/models/capabilities` คืนเวอร์ชันโมเดลรายชั่วโมง/รายวัน, `hourly_capacity_feature`, `hourly_capacity_kwp_range`, `hourly_supported_capacity_kwp`, `hourly_source`, `daily_capacity_feature` และ `disclaimer` จาก artifact ที่โหลดอยู่ UI ใช้ endpoint นี้อ่านช่วงที่รับจริง หาก artifact ใหม่ไม่อยู่ ระบบโหลด artifact เดิมและคืน list ของ capacity เดิมตาม metadata

รายละเอียดโมเดลรายชั่วโมง Kaggle ด้านล่างเป็นบันทึกสัญญาเดิมที่ใช้เฉพาะเมื่อไม่มี artifact UNISOLAR

## ส่วนเพิ่ม 6 พ.ย. 2026

- `GET /api/v1/locations` คืน `count: 77` พร้อมรหัส ชื่อ และพิกัดจังหวัดสำหรับ Open-Meteo
- `GET /api/v1/reference/egat-capacity` คืน `annual: [{year_be, renewable_mw, total_mw}]` และ `solar_only: false`, `used_for_prediction: false` หน่วย MW ตามสัญญาระดับประเทศ ไม่ใช่กำลังโซลาร์รายจังหวัด
- `POST /api/v1/forecasts` ใช้ `predict()` ของโมเดลเดิม; EGAT ไม่เข้า prediction path และ `system_capacity_kwp` ยังไม่ใช่ feature ของโมเดล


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
  "count": 77
}
```

อ่านจากไฟล์ static `backend/app/data/locations_th.json` (ไม่ใช้ DB)

## POST /api/v1/forecasts

Request body (Pydantic: `ForecastRequest`):

| Field | Type | Constraints | คำอธิบาย |
|---|---|---|---|
| `province_code` | string | ความยาว 2, ต้องมีใน `/locations` | รหัสจังหวัด เช่น `"10"` |
| `system_capacity_kwp` | number | > 0; artifact metadata ประกาศ `supported_capacity_kwp: [23616, 27326]` — ค่าที่ไม่อยู่ใน list ถูกตีกลับ 422 | กำลังติดตั้ง — **ใช้เฉพาะค่าที่ artifact รองรับ** (โรงไฟฟ้าอ้างอิง A = 23616, B = 27326 — peak รายชั่วโมงวัดจริง ไม่ใช่ nameplate ดู `capacity_basis` ใน metadata และ docs/dataset.md §5) — เก็บเป็น metadata ของ run ยังไม่ใช้เป็น feature ทำนาย (§19 rule 8) |
| `forecast_days` | integer | 1–7 (default 3) | จำนวนวันพยากรณ์ล่วงหน้า (ขอบเขต Open-Meteo) |

Response `200` (Pydantic: `ForecastResponse`):

```json
{
  "forecast_id": "1",
  "province": "กรุงเทพมหานคร",
  "system_capacity_kwp": 5.0,
  "model_version": "xgboost-v1",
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
- `model_version` — เวอร์ชันของ artifact; ✅ จริงแล้วทั้งสองฝั่ง: hourly =
  `"xgboost-v1"` (ทีม A), daily = `"daily-xgboost-v1"` (ทีม B) — ต่างเวอร์ชันกัน
  จึงแสดงเป็น `"xgboost-v1|daily-xgboost-v1"` · ถ้าเท่ากันจะแสดงค่าเดียว
- `recommended_hours` — จัดอันดับจากผลรายชั่วโมง **ชุดเดียวกัน** กับที่อยู่ใน response ·
  1 ช่วงไม่ข้ามวันที่ (แบ่งที่เที่ยงคืน) · `end` เป็น exclusive end และอาจเป็น
  `"24:00"` (ISO 8601 = สิ้นวัน) เมื่อช่วงจบที่ชั่วโมง 23:00 — **frontend ควรแสดง
  start–end ต่อกันตามปกติ ไม่ต้อง sort ใหม่**

### ข้อจำกัดของโมเดลรายชั่วโมง (จาก metadata ของ artifact ทีม A — แสดง/อ้างอิงใน disclaimer)

- โมเดลฝึกจากข้อมูล **โรงไฟฟ้า utility-scale ในอินเดีย** (Kaggle) — target คือ
  ค่าเฉลี่ยของ `sum(AC_POWER)` รายชั่วโมง ผลทำนายจึงเป็น **สเกลโรงไฟฟ้า** ไม่สะท้อน
  สเกลบ้านเรือนหรือขนาด kWp ที่ผู้ใช้กรอก (MAE บน test set ≈ 846 kW)
- **ห้ามคูณ/ย่อสเกลตาม kWp** — โมเดลทำนายเฉพาะสเกลโรงที่ฝึกเท่านั้น
  (`capacity_limitation` ใน metadata) · ✅ `supported_capacity_kwp` ยืนยันแล้ว:
  **[23616, 27326]** (peak รายชั่วโมงวัดจริงของ Plant 2 / Plant 1 — ไม่ใช่ nameplate
  เหตุผลอยู่ใน `capacity_basis` + docs/dataset.md §5) — ค่าอื่นนอก list = 422
- `disclaimer` ใน response — ✅ มาจาก artifact metadata key `disclaimer` (ทีม A เป็น
  เจ้าของข้อความ, ระบุที่มาอินเดีย) · ถ้า artifact ไม่มี key นี้ ใช้ข้อความ default
  ของระบบ — เป็นเอกสาร ไม่ใช่ค่าพยากรณ์ จึงไม่ขัด §19
- **หมายเหตุฝั่ง UI (ทีม D)**: แนะนำให้ Dashboard แสดงตัวเลือกเป็น
  **"โรงไฟฟ้าอ้างอิง A (23,616 kW) / B (27,326 kW)"** แทนช่องกรอก kWp อิสระ
  (ผู้ใช้กรอกค่าอื่นจะโดน 422 ทันที)
- **ข้อจำกัดของ M3**: artifact รายวัน (`daily_model.joblib`, ทีม B) มาแล้ว —
  ✅ daily ยืนยันแล้ว: model_version `"daily-xgboost-v1"` · feature 8 ตัว
  (`radiation_mean_wm2`, `radiation_max_wm2`, `temperature_mean_c`,
  `temperature_min_c`, `temperature_max_c`, `day_sin`, `day_cos`, `plant_id`)
  · artifact เป็น sklearn **Pipeline ที่รวม preprocessing ไว้แล้ว** backend เรียก
  `predict()` ตรง ๆ ไม่มี transform แยก · ⚠️ `plant_id` ยังเป็น**คำถามเปิดรอ
  PM/ทีม B ตัดสิน** (โมเดลใช้เลือก behavior ต่อโรง แต่ไทยไม่มี plant ของผู้ใช้) —
  ชั่วคราว backend ใช้ `metadata.reference_plant_ids` ตัวแรก [4135001] เป็นค่าคงที่
  (จุดแก้เดียวใน weather.py ห้าม hardcode ที่อื่น) · หมายเหตุ: ถ้า artifact หาย/
  ไม่ครบ startup จะโหลดไม่สำเร็จและ `POST /forecasts` ตอบ 503 ตาม §19 rule 2
  (**พฤติกรรมถูกต้อง ไม่มี fallback**)
- **เวอร์ชันไลบรารี**: artifact รายวัน train ด้วย scikit-learn 1.8.0 / Python 3.13
  ส่วน backend venv เป็น 1.9.1 / 3.12 — ตอนโหลดจะเห็น `InconsistentVersionWarning`
  (ทีมรับทราบแล้ว รอจัด env เดียวกันภายหลัง; ต้อง re-train ถ้าพฤติกรรมเปลี่ยน)
- **Domain shift**: feature ตอน train มาจาก sensor ของโรงไฟฟ้า ส่วน inference ใช้
  Open-Meteo — นิยาม/หน่วยอาจไม่เท่ากันจริง (เช่น IRRADIATION ของ Kaggle เทียบ
  shortwave_radiation W/m²) ตามข้อจำกัดใน `docs/evaluation.md`
- `hour_sin/cos`, `day_sin/cos` ที่ backend สร้างให้ inference คำนวณจาก **เวลาท้องถิ่น
  Asia/Bangkok (+07:00)** ตาม metadata ของ artifact (ไม่ใช่ UTC ของ Open-Meteo)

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
      "model_version": "xgboost-v1",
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

ข้อมูลมาจาก **seeding ตอน startup**: backend parse
`ml/artifacts/evaluation_report.json` (hourly, ทีม A) และ
`ml/artifacts/daily_evaluation_report.json` (daily, ทีม B) แล้วเติมตาราง
`model_metrics` — idempotent (มีข้อมูลแล้วไม่ insert ซ้ำ) · ไฟล์หาย/parse ไม่ได้
→ log warning แล้วผ่าน endpoint ยังตอบได้ปกติ · ค่า mae/rmse/r2 เป็นข้อมูลจาก
ทีม ml ไม่ใช่ค่าที่ backend คำนวณเอง

```json
{
  "models": [
    {
      "model_name": "xgboost",
      "model_version": "xgboost-v1",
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

## สถานะการยืนยัน feature schema (แหล่งความจริง = `feature_names` ใน artifact)

### ✅ รายชั่วโมง — ยืนยันแล้วจาก artifact จริง (ทีม A, model_version "xgboost-v1")

- `shortwave_radiation_wm2` ← Open-Meteo `shortwave_radiation` ตรง ๆ
  (**W/m² อยู่แล้ว ไม่ต้องแปลงหน่วย** — ทีม A จัดการหน่วยฝั่ง train แล้ว)
- `temperature_2m_c` ← Open-Meteo `temperature_2m` ตรง ๆ (°C)
- `hour_sin`/`hour_cos` = sin/cos(2π·hour/24) และ `day_sin`/`day_cos` =
  sin/cos(2π·day_of_year/365) — คำนวณจาก **เวลาท้องถิ่น Asia/Bangkok (+07:00)**
  ไม่ใช่ UTC (ตาม metadata ของ artifact)
- ชื่อสมมติเดิม (`irradiation`, `ambient_temperature`, `hour`) ถูกตัดออกจาก
  เส้นทางรายชั่วโมงแล้ว — backend ผูก builder กับ `feature_names` ของ artifact
  เป็น single source of truth

### ✅ รายวัน — ยืนยันแล้วจาก artifact จริง (ทีม B, model_version "daily-xgboost-v1")

- `radiation_mean_wm2` / `radiation_max_wm2` = ค่าเฉลี่ย / สูงสุดของ
  `shortwave_radiation` ในวันนั้น (แบ่งวันตามเวลาท้องถิ่น +07:00)
- `temperature_mean_c` / `temperature_min_c` / `temperature_max_c` = เฉลี่ย / ต่ำสุด /
  สูงสุดของ `temperature_2m` ในวันนั้น
- `day_sin` / `day_cos` = sin/cos(2π·day_of_year/365) จากเวลาท้องถิ่น (สูตรเดียวกับ hourly)
- `plant_id` — ⚠️ **คำถามเปิดรอ PM/ทีม B** (ดูหัวข้อข้อจำกัด) — ชั่วคราวใช้ตัวแรก
  ของ `metadata.reference_plant_ids` เป็นค่าคงที่
- ชื่อสมมติเดิมฝั่ง daily (`daily_irradiation` ฯลฯ) ถูกลบออกแล้ว — artifact เป็น
  sklearn **Pipeline ที่รวม preprocessing** backend เรียก `predict()` ตรง ๆ

### ✅ metadata อื่น ๆ ของ artifact — ยืนยันแล้ว (origin/kanakarn fd6fb99, origin/rattanapon 5fdf5a4)

- `supported_capacity_kwp: [23616, 27326]` — backend บังคับด้วย 422 ทันที
  (metadata-driven, ไม่ hardcode list ในโค้ด)
- `disclaimer` (ข้อความไทยระบุว่าฝึกจากข้อมูลอินเดีย) — ส่งออกทาง response ทุกครั้ง
- `capacity_limitation`, `capacity_basis` — อ้างอิงในหัวข้อข้อจำกัดด้านบน
- `reference_plant_ids: [4135001, 4136001]` — ใช้ตัวแรกเป็น `plant_id` ชั่วคราว

### ⚠️ ยังรออยู่

- semantics ของ `plant_id` ตอนพยากรณ์ในไทย — รอ PM/ทีม B ตัดสิน
- semantics ของ `hourly[].energy_kwh` — รอ PM/ทีม A/B ตัดสิน (ตอนนี้ = identity mapping
  ของ `power_kw`)

---
อิงจาก `Project.md` §12 และ §19 · อัปเดตตรงกับโค้ดจริงแล้ว (backend branch `jarukit`)

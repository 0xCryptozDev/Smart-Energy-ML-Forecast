# ส่งมอบ B1–B4 — rattanapon

> บันทึกส่งมอบงานเดิมก่อนเพิ่ม 77 จังหวัดและข้อมูล EGAT; งานโมเดลรายวันต่ออยู่ใน [แผนงานรอบถัดไป](next-phase.md)

27 ต.ค. 2026 · งานวิจัยเชิงทดลองพร้อมตรวจทานข้ามทีม · ไม่เปลี่ยน `main`

## ทำซ้ำจากโฟลเดอร์หลัก

ใช้ Python 3.13 และ environment แยกจากระบบ แพ็กเกจ ML/test ตรึงไว้ใน `ml/requirements-b.txt`

```powershell
python -m venv .venv
python -m pip --python .venv install -r ml/requirements-b.txt
& ./.venv/Scripts/python.exe ml/scripts/prepare_daily.py --input data/raw --output data/processed
& ./.venv/Scripts/python.exe ml/scripts/train_daily.py --input data/processed --output ml/artifacts
& ./.venv/Scripts/python.exe ml/scripts/evaluate_models.py
& ./.venv/Scripts/python.exe ml/scripts/validate_thai_weather.py
& ./.venv/Scripts/python.exe ml/scripts/predict_daily.py --days 3 --plant-id 4135001
```

`prepare_daily.py` ต้องอ่าน RAW 15 นาที ไม่ใช้ hourly CSV เป็น label input; ค่า `--output` รับทั้ง directory และ path `.csv`
`evaluate_models.py` ต้องมี hourly CSV/artifact จากทีม A; ไม่แก้ไฟล์ hourly เดิม
คำสั่งสุดท้ายต้องใช้อินเทอร์เน็ตและสร้างผลตามเวลาปัจจุบันใหม่ ไม่คาดหวังผลเหมือน smoke snapshot เดิม

## สิ่งที่ส่งให้ทีม C — backend

โหลด `ml/artifacts/daily_model.joblib` ด้วย loader เดิมได้โดยตรง เพราะเป็น dictionary รูปแบบเดิมและ `model` เป็น sklearn Pipeline ที่มี `.predict()`

1. อ่าน `feature_names` และ metadata จาก artifact รายวันเอง ห้ามใช้ `feature_schema.json` ของรายชั่วโมงกับรายวัน; schema รายวันแยกชื่อ `daily_feature_schema.json`
2. สร้าง hourly DataFrame ที่มี `shortwave_radiation_wm2`, `temperature_2m_c` และ DatetimeIndex ที่ระบุ timezone ของพื้นที่ มีครบ 00–23 ทุกวัน
3. เรียก `build_daily_features(hourly_weather, plant_id)` จาก `ml/scripts/prepare_daily.py`; ถ้าย้ายเข้า shared module ต้องคงกติกาและทดสอบ parity เดิม
4. ส่งเฉพาะ **weather forecast ที่ดึงก่อนเริ่มวันเป้าหมาย**; ตัวอย่าง `predict_daily.py` ตัดวันปัจจุบันออกและ reject วันไม่ครบ ห้ามเอา observed weather ของอนาคตมาอ้างว่าเป็น forecast
5. ระบุโรงอ้างอิง `4135001` หรือ `4136001` เป็น feature จริง ห้ามใช้ capacity ratio สร้าง prediction และห้ามแปลงตัวเลข preset `23616/27326` เป็น nameplate kWp จริง ข้อตกลง A เรื่อง preset ต้องอธิบายเป็นโรงอ้างอิงและยืนยัน mapping ร่วมกันก่อนใช้ UI
6. ส่ง feature columns ตามลำดับใน schema ให้ `ForecastingService.predict_daily()`; pipeline เรียก preprocessing แล้ว predict ให้เอง ไม่เรียก transform ซ้ำ ไม่รวมผล hourly เพื่อสร้าง kWh
7. เก็บ `model_name`, `model_version`, `trained_at`, feature snapshot, weather retrieval time/source และ artifact hash ใน forecast run; metadata `dataset_sha256` ใช้ตรวจชุดฝึก
8. artifact หาย/เสีย, schema ไม่ตรง, อากาศไม่ครบ, output ติดลบ/NaN ต้อง fail ชัดเจน ไม่มี fallback หรือ hardcoded prediction

CLI `predict_daily.py` มีตัวอย่าง complete flow และ snapshot จริงใน `daily_openmeteo_smoke.json`

## สิ่งที่ส่งให้ทีม D — frontend

- `docs/figures/hourly_actual_vs_predicted.png`, `daily_actual_vs_predicted.png`: กราฟ Actual vs Predicted และ MAE
- `ml/artifacts/b_evaluation_report.json`: metrics ของทุกโมเดล รวม baseline, time split, รายโรงและ error segments; `daily_evaluation_report.json` เก็บรายวันแยก
- `docs/figures/hourly_test_predictions.csv`, `ml/artifacts/daily_test_predictions.csv`: จุดข้อมูลจริงสำหรับสร้าง Recharts ไม่ต้อง digitize รูป
- `docs/figures/thai_weather_domain.png` และ `data/processed/thai_weather_validation.json`: หลักฐานข้อจำกัดข้อมูลอากาศไทย
- แสดง disclaimer จาก daily metadata, จำนวนวัน test ที่น้อย, Plant 2 daily R² ติดลบ และข้อจำกัด capacity; หน่วย MAE/RMSE ของ hourly เป็น kW ส่วน daily เป็น kWh ห้ามตีความ NMAE เป็น accuracy
- โมเดลรายชั่วโมงและรายวันแยกกัน ผลรวมอาจไม่ตรงกัน ห้ามปรับค่าบนหน้าเว็บให้ตรงโดยสร้างค่าพยากรณ์ใหม่

## สิ่งที่ต้องตรวจร่วมกับทีม A / PM

- รายงาน A1 ยืนยันหน่วยจากสเกลข้อมูล แต่ยังต้องหา independent source ยืนยันหน่วย AC_POWER และฐานเวลา/การวัดจริง; B ยึดสมมติฐานเดิมและบันทึกไว้ให้ตรวจย้อนหลัง
- raw data มีเพียง 34 วัน ไม่มี archived weather forecasts; ค่าประเมินเป็น sensor-weather proxy ไม่ใช่ day-ahead backtest
- hourly A อาจมีจำนวน slot ต่อชั่วโมงไม่ครบ; B แยกตรวจ full-day labels เอง ควรปรับคุณภาพ hourly ในงาน A ภายหลัง
- NASA และ DEDE ใช้ศึกษา weather domain เท่านั้น; DEDE local file มี 7,416 พื้นที่ ขัดกับชื่อ catalog 38 สถานีและไม่มีหน่วย/สถานีที่ตรวจยืนยันได้
- รอ review จากคนละคนตาม `HANDOFF.md`; ยังไม่ทำ merge หรือเปิดให้บริการระบบบ้านเรือนอิสระ

## เกณฑ์ที่ยังเป็นงานข้ามทีม

- การเรียก endpoint `/api/v1/forecasts` จริง, DB migration/บันทึกผล และ API metrics ยังอยู่ในงาน C
- UI และการแสดงกราฟ/คำเตือนจริงอยู่ในงาน D; backend endpoint ใน checkout นี้ยังเป็น scaffold จึงยังตรวจ Dashboard/API end-to-end จริงไม่ได้
- การทดสอบข้ามโรงที่ไม่เคยเห็น, archived-forecast backtest และ independent Thai generation test ยังไม่มีหลักฐาน จึงไม่ทำเครื่องหมายว่าผ่าน

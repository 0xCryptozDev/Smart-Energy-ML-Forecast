# Dataset — ข้อมูลหลัก Kaggle Solar Power Generation Data

> ผู้รับผิดชอบ: **ฆนาการ ศรีเพ็ญ (66073498)** — แพ็กเกจ A1–A2 · อิงจาก `Project.md` §5.1 และ §18
> สถานะ: **โครงร่าง (skeleton)** — เติมผลตรวจจริงจากไฟล์ CSV ที่ `data/raw/kaggle/`

## แหล่งข้อมูล

- ดาวน์โหลดเองจาก: https://www.kaggle.com/datasets/anikannal/solar-power-generation-data ไปไว้ที่ `data/raw/kaggle/` (ดู `data/README.md`)
- โรงไฟฟ้าโซลาร์ 2 แห่งในอินเดีย — generation data + weather sensor data

## 1. Data Dictionary

คอลัมน์ตามข้อกำหนด (`Project.md` §5.1) — เติมหน่วย/ค่าจริงที่ตรวจได้จากไฟล์:

- [ ] `DATE_TIME` — format จริงคืออะไร, interval กี่นาที/ชั่วโมง
- [ ] `PLANT_ID` — มีกี่ plant
- [ ] `SOURCE_KEY` — มีกี่ inverter ต่อ plant
- [ ] `AC_POWER` — หน่วยจริง (kW? W?), ช่วงค่า, ค่ากลางคืน
- [ ] `DC_POWER` — หน่วยจริง, สัดส่วน DC→AC
- [ ] `DAILY_YIELD` / `TOTAL_YIELD` — หน่วย + **ห้ามใช้เป็น feature** (leakage, §5.1)
- [ ] `AMBIENT_TEMPERATURE` — หน่วย (°C)
- [ ] `MODULE_TEMPERATURE` — หน่วย + ตัดสินใจว่าจะใช้หรือไม่ (Open-Meteo ไม่มีค่านี้ตรง ๆ → §18)
- [ ] `IRRADIATION` — นิยาม/หน่วยจริง (GHI? kW/m²? W/m²?) — ห้ามถือว่าเท่ากับ Open-Meteo radiation variable ทันที (§5.3)

## 2. การตรวจสอบหน่วย (Units Verification)

- [ ] พิสูจน์หน่วย `AC_POWER` จากข้อมูลเอง (เทียบ `DAILY_YIELD`, จำนวน inverter, magnitude ช่วงกลางวัน)
- [ ] สรุปหน่วย `IRRADIATION` พร้อมหลักฐาน/กราฟ
- [ ] ระบุวิธีแปลงหน่วยเป็น kW ที่จะใช้ตอนแสดงผล (บันทึกลง metadata ของ artifact ด้วย)

## 3. Interval และ Timezone

- [ ] ตรวจว่า interval สม่ำเสมอหรือไม่ มีช่วงหายหรือไม่
- [ ] timezone จริงของ `DATE_TIME` เป็น local time ของอินเดีย (IST) หรืออื่น ๆ — บันทึกข้อสรุป
- [ ] กำหนดมาตรฐานเวลาของ pipeline (เก็บ UTC, แสดงผล Asia/Bangkok — §5.3)

## 4. ระดับการทำนาย: Inverter หรือ Plant

- [ ] ตรวจจำนวน `SOURCE_KEY` ต่อ timestamp จริง
- [ ] ตัดสินใจ + บันทึกเหตุผล: ทำนายระดับ inverter หรือ plant (แนะนำกำหนดชัดตั้งแต่ต้น — §18)
- [ ] ถ้าเลือก plant: ยืนยันวิธีรวม `AC_POWER` ของทุก inverter ต่อ timestamp ให้ถูกต้องก่อนฝึก

## 5. ข้อจำกัดด้าน Capacity (kWp)

- [ ] ตรวจว่าชุดข้อมูลมีกำลังติดตั้งจริงของแต่ละ inverter/plant ที่เชื่อถือได้หรือไม่
- [ ] ถ้าไม่มี → **ห้ามเปิดให้กรอก kWp อิสระแล้วอ้างว่าทำนายได้ทุกขนาด** (§19 ข้อ 8) — จำกัดตัวเลือกใน UI/API ตามหลักฐาน
- [ ] สรุปข้อจำกัดที่ backend (จารุกิตติ์) ต้องใช้ validate ใน `POST /api/v1/forecasts`

---
อิงจาก `Project.md` §5.1, §5.3, §18, §19

# Dataset — ข้อมูลหลัก Kaggle Solar Power Generation Data

> ผู้รับผิดชอบ: **ฆนาการ ศรีเพ็ญ (66073498)** — แพ็กเกจ A1–A2 · อิงจาก `Project.md` §5.1 และ §18
> สถานะ: **ตรวจสอบแล้ว (2026-10-25)** — ผลตรวจจาก script `ml/scripts/audit_data.py` รันกับไฟล์จริงที่ `data/raw/Solar_Power_Generation_Data/` (ดู log การตรวจใน PR ของ branch `kanakarn`)

## แหล่งข้อมูล

**เพิ่ม 6 พ.ย. 2026:** `data/raw/egat/contract_capacity_annual_2512_2568.csv` เป็นกำลังผลิตตามสัญญารายปีระดับประเทศของ กฟผ. (พ.ศ. 2512–2568, MW) ไม่ใช่การผลิตไฟฟ้าจริง ไม่แยกจังหวัดและไม่แยกโซลาร์ ใช้เป็นบริบทเท่านั้น ห้าม join กับ label จาก Kaggle หรืออ้างว่าเป็นข้อมูลฝึกของ 77 จังหวัด รายชื่อ 77 จังหวัดเป็นเพียงข้อมูลพิกัดสำหรับเรียกอากาศ


- ดาวน์โหลดเองจาก: https://www.kaggle.com/datasets/anikannal/solar-power-generation-data ไปไว้ที่ `data/raw/kaggle/` (ดู `data/README.md`) — **ครบแล้ว ณ ตอนนี้** อยู่ที่ `data/raw/Solar_Power_Generation_Data/`
- โรงไฟฟ้าโซลาร์ 2 แห่งในอินเดีย — generation data + weather sensor data
- ช่วงข้อมูลทั้ง 4 ไฟล์: **2020-05-15 ถึง 2020-06-17 (34 วัน)** — สั้น ต้องระบุในข้อจำกัดโมเดล

## 1. Data Dictionary

คอลัมน์ตามข้อกำหนด (`Project.md` §5.1) — ผลตรวจจากไฟล์จริง:

- [x] `DATE_TIME` — **สอง format ต่างกัน**: Plant 1 = `dd-mm-YYYY HH:MM` (เช่น `15-05-2020 00:00`), Plant 2 = ISO `YYYY-mm-dd HH:MM:SS` — script เตรียมข้อมูลต้อง parse แบบยืดหยุ่น · interval **15 นาที** สม่ำเสมอ (มี gap เล็กน้อย 1–5 จุดต่อไฟล์)
- [x] `PLANT_ID` — 2 plants: `4135001` (Plant 1), `4136001` (Plant 2)
- [x] `SOURCE_KEY` — generation file: **22 inverter/plant** · weather file: **1 sensor/plant**
- [x] `AC_POWER` — **หน่วย kW** (หลักฐาน §2) · กลางคืน = 0 เด็ดขาด (max ช่วง 23:00–04:00 ทั้งสองโรง = 0.0) · ต่อ inverter: max 1,411.0 (P1) / 1,385.4 (P2)
- [x] `DC_POWER` — หน่วย kW **แต่คอลัมน์ของ Plant 1 ผิดปกติบวม ~10 เท่า** (DC/AC median = 10.22; หาร 10 แล้วได้ ~1.02 เท่ากับ Plant 2 พอดี) → **ห้ามใช้ DC ของ Plant 1 เป็น feature**, Plant 2 ใช้ได้ (DC/AC = 1.022)
- [x] `DAILY_YIELD` / `TOTAL_YIELD` — หน่วย kWh ตาม nominal **แต่ข้อมูลเชื่อถือไม่ได้**: สองโรงผลิตต่างกัน ~30% (∫AC 5.29M vs 4.08M) แต่ ΔTOTAL_YIELD กลับใกล้เคียงกันผิดปกติ (225,760 vs 224,484) · **ห้ามใช้เป็น feature และห้ามใช้เป็น label** (leakage §5.1 + คุณภาพ) — พลังงานจริงอ้างจากการ integrate `AC_POWER` เท่านั้น
- [x] `AMBIENT_TEMPERATURE` — °C (P1: 20.4–35.3, P2: 20.9–39.2 — สมเหตุผล)
- [x] `MODULE_TEMPERATURE` — °C (18.1–66.6) · **ตัดสินใจ: ไม่ใช้เป็น feature ตอน inference** เพราะ Open-Meteo ไม่มีค่านี้ตรง ๆ (§18) — ใช้ได้เฉพาะตอน train ถ้าทำ derived feature ที่คำนวณซ้ำจาก Open-Meteo ได้ (ambient + radiation)
- [x] `IRRADIATION` — **kW/m²** (max 1.2217 / 1.0988 — สเกล GHI ช่วงเที่ยง) · Open-Meteo `shortwave_radiation` เป็น W/m² → ตอนทำ feature ต้อง normalize ให้หน่วยเดียวกัน (แนะนำแปลงเป็น W/m² ทั้งคู่) — ไม่ถือว่าเท่ากัน 100% (sensor เป็นค่า POA บนผืนโซลาร์ อาจต่างจาก GHI)

## 2. การตรวจสอบหน่วย (Units Verification)

- [x] พิสูจน์หน่วย `AC_POWER` = **kW** จากข้อมูลเอง หลักฐาน 3 ชั้น:
  1. Plant 2: DC/AC median = 1.022 → ทั้งสองคอลัมน์หน่วยเดียวกัน และค่าใกล้ 1 สมดุลกับ efficiency อินเวอร์เตอร์จริง
  2. ขนาดอินเวอร์เตอร์: AC ต่อ inverter สูงสุด ~1.4 kW→ถ้า W จะเล็กผิดปกติ, ถ้า kW = ~1.4 MW/ตัว สมดุลกับ central inverter ของโรงไฟฟ้า utility-scale 22 ตัว
  3. Physics check: พลังงานต่อวันจาก ∫sum(AC)dt = 120,140 (P2) / 155,710 (P1) kWh → หารด้วยกำลังผลิต peak ~33 MW ได้ **4–5 equivalent sun-hours/วัน ตรงกับอินเดียฤดูร้อน** (สมมติฐาน W ให้ค่าเป็นพันเท่าที่เป็นไปไม่ได้)
- [x] สรุปหน่วย `IRRADIATION` = kW/m² (หลักฐาน: max 1.22 = สเกล GHI ช่วงเที่ยงตรง 1.0–1.3, กลางคืน = 0) + กราฟ/ตัวเลขประกอบใน log ของ `audit_data.py`
- [x] วิธีแปลงหน่วยเพื่อแสดงผล: `AC_POWER` อยู่ใน **kW อยู่แล้ว ไม่ต้องแปลง** — kW รายชั่วโมง = ค่าเฉลี่ย 15-min ภายในชั่วโมง, kWh รายวัน = ∫sum(AC)dt ต่อวัน · **บันทึกใน artifact metadata**: `{"power_unit": "kW", "energy_unit": "kWh", "irradiance_unit": "kW/m² (source) / W/m² (feature)", "source": "kaggle-plant1+2"}`

## 3. Interval และ Timezone

- [x] Interval **15 นาที สม่ำเสมอ** — Plant 1: 3,158 timestamps (มี gap 4 จุด), Plant 2: 3,259 timestamps (gap 5 จุด) · **ระวัง**: จำนวนแถว ≠ จำนวน timestamps เพราะ 1 timestamp มี 22 แถว (ต่อ inverter)
- [x] timezone = **local time ประเทศอินเดีย (IST, UTC+5:30)** โดยข้อมูลไม่มี tz marker — หลักฐาน: ชั่วโมงที่ `IRRADIATION` เฉลี่ยสูงสุด = 12:00–12:59 ทั้งสองโรง สอดคล้อง solar noon อินเดียตะวันตก ~12:45–13:15 IST
- [x] มาตรฐาน pipeline: **parse เป็น naive → ติดป้าย Asia/Kolkata (IST) → convert เป็น UTC สำหรับเก็บ → แสดงผล Asia/Bangkok** (§5.3)

## 4. ระดับการทำนาย: Inverter หรือ Plant

- [x] จำนวน `SOURCE_KEY` ต่อ timestamp จริง: **ไม่เท่ากัน!** Plant 1 = 4–22 ตัว (101/3,158 timestamps มี inverter หาย ≈ 3.2%), Plant 2 = 12–22 ตัว (**904/3,259 timestamps ≈ 27.7%** มี inverter หาย)
- [x] ตัดสินใจ: **ทำนายระดับ PLANT** — เหตุผล: (1) use case ของระบบคือผู้ใช้มีระบบโซลาร์หนึ่งชุด ไม่ได้สนใจราย inverter (2) Open-Meteo เป็นข้อมูลระดับพื้นที่ ไม่มีนัยถึง inverter รายตัว (3) inverter หาย 27.7% ใน P2 ทำให้ label ระดับ inverter เพี้ยนถ้าไม่แก้ — รวมที่ระดับ plant แล้ว noise ลดลง
- [x] วิธีรวมระดับ plant (ยืนยันก่อน train): **sum `AC_POWER` ของทุก inverter ที่รายงานใน timestamp นั้น** โดย
  - เตรียม 2 ระดับ: (a) 15-min สำหรับ train โมเดลหลัก, (b) resample เป็นรายชั่วโมง (mean) เป็น target ตามข้อกำหนดระบบ
  - timestamps ที่ inverter หาย: รวมจากตัวที่รายงาน + เก็บคอลัมน์ `n_inverters_reporting` ไว้กรอง/ถ่วงน้ำหนักตอน train (ตัดสินใจขั้นสุดท้ายตอนทำ `prepare_data.py` — รายงานใน M2)
  - ⚠️ **M1 จุดตัดสินใจร่วม:** ให้ทีมรับทราบว่า P2 สูญเสียข้อมูลบาง inverter เยอะ — ถ้าฝึกรวมสองโรง ควรถ่วงน้ำหนักหรือกรอง timestamps ที่ inverter หายเกิน ~10%

## 5. ข้อจำกัดด้าน Capacity (kWp)

- [x] **ข้อมูลไม่มีคอลัมน์กำลังติดตั้ง (nameplate) เลย** — ทั้ง inverter และ plant · ประมาณจากข้อมูลได้เฉพาะ "กำลังผลิตสูงสุดที่เคยเกิดจริง": Plant-level sum(AC) peak ≈ 29,150 kW (P1) / ~33,261 kW ต่อ irradiance p95 — **ไม่ใช่ nameplate ที่เชื่อถือได้**
- [x] ตามกติกา §19 ข้อ 8 → **ห้ามเปิดให้กรอก kWp อิสระ** อ้างว่าโมเดลทำนายได้ทุกขนาด — ข้อสรุป (2026-10-26 ตอบรีวิว PM):
  1. `supported_capacity_kwp = [23616, 27326]` — คือกำลังผลิตสูงสุดรายชั่วโมงที่วัดได้จริงของโรงอ้างอิง 2 แห่ง (Plant 2 / Plant 1) **ไม่ใช่ nameplate kWp** — เป็นตัวเลือกเดียวที่มีหลักฐานรองรับ เพราะโมเดลไม่ได้รับ capacity เป็น feature ผลทำนายจึงอยู่สเกลโรงเสมอ
  2. **ค่าระดับบ้านเรือน (3–100 kWp) ให้บริการไม่ได้** แม้จะเป็น preset ที่ UI อยากได้ — การคูณสเกลค่าทำนายถูกห้ามตาม §6.3/§6.4 และยังไม่มีข้อมูลฝึกหลายขนาด (defer จนกว่าจะมีข้อมูล)
  3. Backend: ค่านอก `supported_capacity_kwp` → ตอบ **422** + ข้อความอธิบายข้อจำกัด · รายการ/เหตุผล/disclaimer ฝังใน artifact metadata (`supported_capacity_kwp`, `capacity_basis`, `disclaimer`) ให้ API อ่านจาก metadata โดยตรง
- [x] สรุปสำหรับ backend (จารุกิตติ์) ใช้ validate ใน `POST /api/v1/forecasts`:
  - `capacity_kwp` ต้องเป็นค่าจากรายการ preset ที่ artifact metadata ประกาศ (ไม่รับอิสระ)
  - ตัวอย่างโครง metadata ที่ API ควรอ่าน: `{"supported_capacity_kwp": [...], "power_unit": "kW"}`
  - หาก artifact หาย/ไม่มี metadata → error ชัดเจน ห้าม fallback (กติกา ML-Only)

## 6. สรุปข้อผิดปกติของชุดข้อมูล (สำหรับทีมทุกคน)

| ปัญหา | ผลกระทบ | การจัดการใน pipeline |
|---|---|---|
| `DATE_TIME` 2 formats | parse ผิดถ้า fix format เดียว | try `dd-mm-YYYY HH:MM` ก่อน แล้ว fallback ISO |
| DC ของ Plant 1 บวม 10x | feature พิษถ้าใช้ | ตัด `DC_POWER` ออกจาก features ทั้งชุด (ข้อมูล inference จริงจาก Open-Meteo ก็ไม่มี DC อยู่แล้ว) |
| `DAILY_YIELD`/`TOTAL_YIELD` เดินไม่ตรงการผลิตจริง | label พิษ / leakage | ไม่ใช้ทั้งสองคอลัมน์ — label สร้างจาก ∫AC |
| inverter หาย 3.2% (P1) / 27.7% (P2) | label ระดับ plant ต่ำกว่าจริงช่วงที่หาย | sum เฉพาะตัวที่รายงาน + เก็บ `n_inverters_reporting` กรอง/ถ่วงตอน train |
| ข้อมูลสั้น 34 วัน (ฤดูร้อนอินเดียเท่านั้น) | โมเดลอาจ generalize แย่ | ระบุใน `docs/evaluation.md` + cross-validate by day |
| `IRRADIATION` (kW/m², POA) ≠ Open-Meteo GHI (W/m²) ตรง ๆ | domain shift ระหว่าง train/inference | normalize หน่วย + ระบุความไม่แน่นอนใน evaluation |

---
อิงจาก `Project.md` §5.1, §5.3, §18, §19 · ตัวเลขทั้งหมดตรวจซ้ำได้ด้วย `python ml/scripts/audit_data.py data/raw`


## 7. UNISOLAR — ชุดข้อมูลเฟสใหม่ (capacity เป็น feature จริง)

> เพิ่ม 2026-11-06 ตามแผน `docs/next-phase.md` · ผู้ทำ: ฆนาการ (A) · **สถานะ: ฝึกจากชุดเต็มแล้ว (25 ระบบ) — artifact `hourly_capacity_model.joblib` (random-forest-cap-v1)**

- **คืออะไร:** 42 ระบบ PV ใน 5 วิทยาเขตของ La Trobe University, **ออสเตรเลีย** · generation 15-min (ม.ค. 2020–เม.ย. 2022) + GHI รายชั่วโมง + weather 15-min + **metadata kWp รายระบบ (มีจริง 25/42 ระบบ, ช่วง 21.4–539.8 kWp)**
- **สิทธิ์:** CC BY-NC-SA 4.0 (Kaggle page) — ใช้เพื่อการศึกษาได้ ต้องอ้างอิงแหล่ง · ไม่ใช่ไทย → คง disclaimer §6.3
- **ตรวจจากตัวอย่างจริง** (github.com/CDAC-lab/UNISOLAR): โครงสร้าง 5 CSV ตรงตามนี้ —

| ไฟล์ | เนื้อหา | หมายเหตุ |
|---|---|---|
| `Solar_Site_Details.csv` | kWp, แผง, inverter, พิกัด lat/lon ต่อ site | kWp ว่าง 17/42 ระบบ — ใช้เฉพาะ 25 ระบบที่มี |
| `Solar_Generation_sub.csv` | generation 15-min ต่อ site (kW) | มีค่าว่าง/หลุดช่วง — dropna ตอนเตรียม |
| `Weather_data_sub.csv` | temp/RH/wind 15-min ต่อ campus | ระดับ campus (สถานีใกล้สุด) ไม่ใช่ต่อ site |
| `Solar_Irradiance.csv` | GHI (W/m²) + CloudOpacity รายชั่วโมง ต่อ campus | **Timestamp เป็น UTC** — ต้องแปลง (offset 10 ชม. คงที่, ไม่จัดการ DST) |
| `Monthly_Summary_Solar.csv` | สรุปรายเดือน | ไม่ใช้ฝึก |

- **สคริปต์:** `ml/scripts/prepare_unisolar.py` (join ทุกอย่างรายชั่วโมงระดับ site + `capacity_kwp` เป็น feature) → `train_hourly_capacity.py` (RF/XGB, มี `capacity_kwp` ใน schema, holdout ระดับ site, MAE แยกระบบ + normalized per kWp)
- **ผลฝึกจากชุดเต็ม (2026-11-06):** 25 ระบบ (campus Bundoora) · 102,784 แถวรายชั่วโมง · split ตามเวลา 60/20/20 + holdout site ไม่เคยฝึก [21, 27, 34, 37]
  - โมเดลที่เลือก: **Random Forest** (`random-forest-cap-v1`) — val MAE 1.6 kW vs baseline 3.1 kW
  - test (ระบบที่ฝึก, ช่วงเวลาใหม่): MAE 1.15 kW · R² 0.731
  - **ระบบไม่เคยฝึก (holdout site): MAE 2.38 kW · R² 0.415** — generalize ได้ระดับปานกลาง, site 27 (ขนาดต่างจาก train มาก) แย่สุด (MAE 12.84 kW) → API ต้อง จำกัด kWp ในช่วงฝึก + แสดง uncertainty (รายละเอียดใน `ml/artifacts/evaluation_report_capacity.json`)
- **สิ่งที่ทำแล้ว:** ดาวน์โหลดชุดเต็มจาก Kaggle (ต้องมี `kaggle.json`) — หมายเหตุ: ชุดเต็มไม่มีไฟล์ GHI ใน zip จึงใช้ GHI จาก GitHub ตัวอย่างของโปรเจกต์เดียวกัน (ครอบคลุมช่วง 2019-12–2022-05 ตรงกัน)

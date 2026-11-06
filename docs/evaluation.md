# Model Evaluation — B1–B4: ผลจริงและข้อจำกัด

> **ขอบเขตใหม่ 6 พ.ย. 2026:** ผลประเมินด้านล่างมาจากข้อมูลโรงไฟฟ้าอินเดีย ไม่ใช่การตรวจความแม่นยำครบ 77 จังหวัดไทย ไฟล์ EGAT เป็นสถิติกำลังผลิตตามสัญญารายปีระดับประเทศ ไม่ใช่ label ทดสอบโมเดล ดู [แผนการประเมินรอบถัดไป](next-phase.md)

ผู้รับผิดชอบ: **รัตนพล ศรีโนนยาง (66044213)** · branch `rattanapon` · ตรวจเมื่อ 27 ต.ค. 2026

สถานะ: เตรียมข้อมูล ฝึกโมเดล ประเมินผล และวิเคราะห์ข้อมูลไทยแล้ว พร้อมส่งตรวจข้ามทีม
ผลทั้งหมดเป็นการทดลองกับโรงไฟฟ้าอ้างอิง ยังไม่ผ่านการยืนยันกำลังผลิตจริงในไทยหรือการตรวจรับทั้งเว็บ
หลักฐานตัวเลขเต็ม: `ml/artifacts/b_evaluation_report.json` และ `data/processed/thai_weather_validation.json`

## 1. B1 — Label และการป้องกัน leakage

- อ่าน generation/weather ดิบจาก `data/raw/Solar_Power_Generation_Data/` โดยตรง เพราะค่าเฉลี่ยรายชั่วโมงเดิมไม่มีจำนวน interval ครบถ้วนให้ตรวจ label รายวัน
- แปลงเวลาเป็น `Asia/Kolkata` ตามข้อตกลง A1; กำหนดวันจากเที่ยงคืนท้องถิ่น และบันทึก `day_start_utc` เพิ่ม
- ใช้เฉพาะวันที่มีครบ **96 ช่วง × 15 นาที และ 22 inverter ทุกช่วง** พร้อม weather ที่ครบและเป็นค่าจำกัด ไม่เติมข้อมูลที่หาย ไม่ปรับสเกลผลรวม inverter
- `energy_kwh = sum(AC_POWER ที่วัดจริงระดับ plant ทุกช่วง) × 0.25 ชั่วโมง` ใช้เฉพาะสร้าง label; inference เรียกโมเดลรายวันโดยตรง
- duplicate ที่ค่าตรงกันตัดออกก่อนรวม; duplicate ที่ขัดแย้ง, ค่าติดลบ, NaN/inf, ช่วงเวลาหาย หรือ inverter หาย ทำให้วันนั้นถูกปฏิเสธ บันทึกเหตุผลรายวัน
- ยึด **สมมติฐานหน่วย AC_POWER = kW จาก A1** เพื่อให้ตรงโมเดลรายชั่วโมง หลักฐานเชิงสเกลใน `docs/dataset.md` ยังไม่แทนเอกสารเครื่องวัด/หน่วยต้นทางที่ยืนยันอิสระ หากหน่วยต้นทางเปลี่ยนต้องสร้าง label และฝึกใหม่ทั้งสองงาน
- ผลคัดกรอง: ผ่าน **35 plant-days** (Plant 1 = 15, Plant 2 = 20), ปฏิเสธ **33 plant-days** จาก 68 ตัวอย่างเริ่มต้น
- output: `daily_kaggle.csv`, `daily_quality_report.json` พร้อม SHA-256 ของข้อมูลต้นทางและชุดฝึก

Features ตามลำดับใน `daily_feature_schema.json`:

| Feature | นิยาม | สิ่งที่ต้องมีตอนใช้งาน |
|---|---|---|
| `radiation_mean_wm2` | ค่าเฉลี่ยรังสีของ 24 ชั่วโมง | Open-Meteo `shortwave_radiation` W/m² |
| `radiation_max_wm2` | ค่าสูงสุดของรังสีเฉลี่ยรายชั่วโมง | เช่นเดียวกัน |
| `temperature_mean_c` | อุณหภูมิเฉลี่ยทั้งวัน | Open-Meteo `temperature_2m` °C |
| `temperature_min_c` / `temperature_max_c` | อุณหภูมิต่ำสุด/สูงสุดของ 24 ชั่วโมง | เช่นเดียวกัน |
| `day_sin` / `day_cos` | รอบปีจากวันเป้าหมาย ใช้คาบ 365.25 วัน | ปฏิทินของพื้นที่พยากรณ์ |
| `plant_id` | โรงอ้างอิง 4135001 หรือ 4136001 | เลือกโรงอ้างอิงชัดเจน ไม่อนุมานจาก kWp อิสระ |

ใช้ `build_daily_features()` ร่วมกันระหว่าง training และ inference โดย training รวม weather 15 นาทีเป็นค่าเฉลี่ยรายชั่วโมงก่อน ไม่มี target, yield หรือค่าที่ทำนายรายชั่วโมงใน features

**ข้อจำกัดเรื่องเวลาออกพยากรณ์:** Kaggle มี observed weather ของวันเป้าหมาย ไม่มี historical weather forecast ที่ออกก่อนวันนั้น จึงเป็น **sensor-weather / perfect-weather proxy evaluation** แม้ split ตามเวลาและไม่มี target leakage ก็ยังไม่ใช่ผล backtest การพยากรณ์ล่วงหน้าจริง ห้ามสรุปคะแนนนี้เป็นความแม่นยำ day-ahead; ต้องเก็บ archived forecasts และเวลาออกพยากรณ์ก่อนจึงทดสอบข้ออ้างนั้นได้

## 2. B2 — โมเดลรายวันและ Time-based Holdout

ฝึก Random Forest และ XGBoost ด้วย sklearn Pipeline (`SimpleImputer` + regressor) ที่ fit เฉพาะ train; ตรวจข้อมูลนำเข้าไม่ให้มีค่าหายอยู่แล้ว แต่เก็บ preprocessing ไว้ใน artifact เดียวกับโมเดล เลือก hyperparameters และชนิดโมเดลจาก **validation MAE เท่านั้น** ไม่ refit บน test

| งาน | Train | Validation | Test |
|---|---|---|---|
| รายชั่วโมง (กติกาข้อมูล A เดิม) | 15 พ.ค.–3 มิ.ย. 2020, 680 แถว | 4–9 มิ.ย., 282 แถว | 10–17 มิ.ย., 384 แถว |
| รายวัน (เฉพาะวันสมบูรณ์ B) | 16 พ.ค.–8 มิ.ย. 2020, 18 แถว / 13 วัน | 9–12 มิ.ย., 8 แถว / 4 วัน | 13–17 มิ.ย., 9 แถว / 5 วัน |

แบ่งตามวันร่วมกันทุก plant; บางวันถูกตัดออกตามคุณภาพข้อมูล สองโมเดลภายในงานเดียวกันใช้ test rows เดียวกัน แต่ hourly/daily มีชุดวันที่ผ่านคุณภาพต่างกันและมีหน่วยต่างกัน จึงไม่เปรียบเทียบ MAE ข้ามงานโดยตรง

- RF รายวัน: 200 trees, `max_depth=None`, `min_samples_leaf=3`
- XGBoost รายวัน: 300 trees, depth 3, learning rate 0.05
- Validation MAE: RF **20,334.86**, XGBoost **14,951.07**, train-only per-plant mean baseline **26,934.73 kWh**
- เลือก **`daily-xgboost-v1`** จาก validation; ไม่ใช้ baseline เป็น production fallback
- artifact: `daily_model.joblib` พร้อม schema, dataset hash, เวอร์ชัน preprocessing, library versions, เวลาฝึก UTC และวันที่ split; เก็บ artifacts ของ RF/XGB สำหรับตรวจซ้ำแยกด้วย
- ไม่มีการคูณ capacity, scaling, การบวกผลพยากรณ์รายชั่วโมง หรือ clipping เพื่อสร้างค่ารายวัน

## 3. B3 — ผลทดสอบจริง

| งาน / หน่วย | Model | MAE | RMSE | R² | NMAE ต่อ mean label |
|---|---|---:|---:|---:|---:|
| hourly / kW | Train hourly climatology baseline | 1,647.77 | 3,113.14 | 0.7784 | 32.02% |
| hourly / kW | RF (B rerun) | 720.26 | 1,616.20 | 0.9403 | 14.00% |
| hourly / kW | XGBoost | 632.79 | 1,537.29 | 0.9460 | 12.30% |
| daily / kWh | Train per-plant mean baseline | 19,148.38 | 22,443.42 | 0.3389 | 14.71% |
| daily / kWh | RF | 16,751.22 | 19,768.56 | 0.4871 | 12.86% |
| daily / kWh | XGBoost | 10,090.02 | 14,362.32 | 0.7293 | 7.75% |

NMAE คือ MAE / mean measured label ของ test set ไม่ใช่ MAPE และไม่ใช่ normalized ด้วย capacity ที่ยังไม่ทราบจริง

สำหรับ hourly ใช้ `evaluate_models.py` ฝึกคู่เปรียบเทียบใหม่ใน environment B โดยรักษาลำดับแถวที่เวลาเท่ากัน พร้อมประเมิน **artifact A ที่มีอยู่จริง** แยกชื่อ `saved_hourly_artifact`; ค่าของ XGBoost ที่ฝึกใหม่ตรงกับ artifact เดิม ส่วน RF ที่ฝึกใหม่ต่างจากตัวเลขรายงาน A เดิม (714.17) จึงแสดงเป็น B rerun ชัดเจน ไม่แก้ artifact หรือ `evaluation_report.json` ของ A

![Hourly evaluation](figures/hourly_actual_vs_predicted.png)

![Daily evaluation](figures/daily_actual_vs_predicted.png)

ผลโมเดลรายวันแยก plant:

| โรง | Test rows | XGB MAE (kWh) | XGB R² |
|---|---:|---:|---:|
| 4135001 | 4 | 4,540.54 | 0.9281 |
| 4136001 | 5 | 14,529.60 | **−1.8301** |

คะแนนรวมได้รับผลจากความต่างของสเกลระหว่างโรง และอาจซ่อนปัญหาภายในแต่ละโรงได้ โดยเฉพาะ **Plant 2 มี R² ติดลบ** แม้ MAE ดีกว่า train-only baseline; ยังอ้างว่าโมเดลทั่วไปแม่นยำไม่ได้ จำนวน test เพียง 5 วันไม่เพียงพอสำหรับข้อสรุปด้านฤดูกาลหรือความแน่นอนเชิงสถิติ ทั้งสอง plant ปรากฏใน train อยู่แล้ว ผลแยกโรงนี้ **ไม่ใช่การทดสอบกับโรงที่ไม่เคยเห็น**

### Error รายชั่วโมงของ artifact A ที่โหลดจริง

กำหนดช่วงเวลาเป็น IST ตามข้อมูลฝึก; เปลี่ยนจากนิยาม night เดิมของ A เพื่อไม่รวมชั่วโมงเช้า/เย็นที่ยังมีแสงแดด

| กลุ่ม | Rows | MAE (kW) | RMSE (kW) |
|---|---:|---:|---:|
| เช้า 06–09 | 64 | 487.24 | 787.69 |
| กลางวัน 10–14 | 80 | 2,285.57 | 3,226.92 |
| เย็น 15–18 | 64 | 410.35 | 736.39 |
| กลางคืน 19–05 | 176 | 15.34 | 15.43 |
| daylight รังสีต่ำกว่าหรือเท่ากับ train Q25 | 57 | 103.32 | 149.95 |

กลางคืน label เป็นศูนย์ แต่ XGB ยังให้ **11.79–16.71 kW**: บันทึกเป็น model bias ไม่แก้ผลด้วยค่า hardcoded zero; R²/NMAE ที่หารด้วย label คงที่ศูนย์รายงานเป็น `null` แทน NaN

Kaggle ไม่มี cloud cover จึงใช้รังสีต่ำในช่วง 06–18 เป็น **proxy เท่านั้น** รังสีต่ำอาจมาจากมุมดวงอาทิตย์ ไม่ใช่เมฆ ต้องไม่เรียกกลุ่มนี้ว่าเป็นหลักฐานความแม่นยำวันที่เมฆมากจริง

รายงาน B ยังรับข้อจำกัด hourly จาก A: การเฉลี่ยรายชั่วโมงเดิมอาจมีไม่ครบ 4 ช่วงเวลา; B ไม่แก้ชุดฝึก A เงียบ ๆ ส่วน daily labels ตรวจ completeness จากข้อมูลดิบเอง

## 4. B4 — NASA POWER และ DEDE

### NASA POWER

ตรวจ CSV 4 จังหวัด ปี 2023–2024 รวมจังหวัดละ **17,544 ชั่วโมง / 731 วันครบ** ไม่พบค่า missing ใน radiation/temperature ของไฟล์ชุดนี้ อ่าน `-END HEADER-`, sentinel `-999`, หน่วยและเวลาอย่างชัดเจน

- Header กำหนด radiation เป็น **Wh/m² ของช่วงหนึ่งชั่วโมง**: เมื่อนำมาหารหนึ่งชั่วโมงค่าตัวเลขตรงกับ mean W/m² เพื่อเปรียบเทียบช่วงค่า; รวมทั้งวันแล้วหาร 1,000 ได้ kWh/m²/day เฉพาะการวิเคราะห์อากาศ
- Header ระบุ **LST (Local Solar Time)** ซึ่งไม่จำเป็นต้องตรงเวลา `Asia/Bangkok`; ไม่จับคู่ timestamp แบบตรงชั่วโมงกับข้อมูลอื่น
- ช่วง feature ใน train hourly Kaggle: radiation 0–969.04 W/m², temperature 20.97–37.34°C ใช้เฉพาะ train กำหนดขอบเขต

| จังหวัด | Temperature min–max °C | ชั่วโมงอุณหภูมินอกช่วง train | ชั่วโมงรังสีนอกช่วง train |
|---|---|---:|---:|
| กรุงเทพฯ | 14.33–44.43 | 7.81% | 0.10% |
| เชียงใหม่ | 8.90–40.06 | 26.14% | 0.05% |
| นครราชสีมา | 10.84–43.30 | 11.24% | 0.07% |
| ภูเก็ต | 24.73–33.52 | 0.00% | 0.60% |

การอยู่นอกช่วงเป็นสัญญาณให้ตรวจ domain shift; การอยู่ในช่วงไม่ได้พิสูจน์ว่าความสัมพันธ์อากาศกับกำลังผลิตเหมือนโรงอินเดีย โดยเฉพาะข้อมูลฝึกมีเพียง พ.ค.–มิ.ย. 2020 ขณะที่ข้อมูลไทยครอบคลุมทั้งปี

### DEDE

- CSV ใน repo มี **7,416 แถว / 77 จังหวัด / 12 เดือน** คอลัมน์จังหวัด อำเภอ ตำบล และพิกัด; ค่าเดือนเป็น numeric ไม่พบค่าติดลบ/หายในไฟล์นี้
- ชื่อไฟล์/ทรัพยากรระบุ พ.ศ. 2560 (2017) แต่ไม่มีวันเวลา sensor ID หรือหน่วยกำกับ จึงไม่สรุปว่าแต่ละแถวเป็นสถานีวัดจริง หรือใช้แทน hourly ground truth
- หน้า catalog กล่าวถึง 38 สถานี ซึ่งไม่ตรงจำนวนแถวในไฟล์ ต้องตรวจที่มาของการแปลงข้อมูลก่อนอ้างว่าเป็นข้อมูลสถานี 38 จุด
- รายงานค่ารายเดือนใน **native units ที่ยังไม่ยืนยัน** และเส้น seasonal shape ที่หารด้วย annual mean ของแต่ละชุด ไม่สมมติแปลง MJ เป็น kWh จากขนาดตัวเลข
- บันทึกแถวพื้นที่ใกล้พิกัด NASA แต่ละจังหวัดเพื่อช่วยตรวจสอบใน JSON; ใช้ระยะใกล้ในพิกัดเป็นตัวเลือกเชิงพรรณนา ไม่อ้างว่าเป็นสถานีเดียวกัน
- NASA 2023–2024 และ DEDE 2017 ต่างช่วงเวลา/ตำแหน่ง ไม่มีคู่ข้อมูลที่ยืนยันแล้ว จึง **ไม่รายงาน paired MAE, calibration หรือความแม่นยำกำลังผลิตไทย**

![Thai weather domains](figures/thai_weather_domain.png)

Domain shift ที่ยังควบคุมไม่ได้: ภูมิอากาศ/ฤดูกาล, พิกัดและเวลาท้องถิ่น, การวางแผงและ POA/GHI ที่ไม่ยืนยัน, ชนิดแผง, กำลังติดตั้ง, efficiency inverter, ข้อมูลอากาศวัดจริงเทียบกับ forecast และพฤติกรรมเมื่อใช้กับระบบใหม่ ต้องมี **AC_POWER ของไทยจริง** และ weather forecasts ที่ออกล่วงหน้าจึงยืนยันหรือ calibrate กำลังผลิตได้

### Disclaimer สำหรับ Dashboard

> ผลเป็นการประมาณเชิงทดลองจากโรงไฟฟ้าอ้างอิงในอินเดียเพียง 34 วัน การประเมินใช้ข้อมูลอากาศที่วัดจริงแทนพยากรณ์ที่ออกล่วงหน้า ยังไม่ยืนยันความแม่นยำในประเทศไทยหรือระบบตามขนาด kWp ที่ผู้ใช้กรอก ผลรายชั่วโมงและรายวันมาจากคนละโมเดลจึงอาจรวมกันไม่พอดี

ข้อความเดียวกันเก็บใน metadata ของโมเดลรายวัน ให้ทีม backend/frontend อ่านไปแสดงได้

## 5. หลักฐานการ inference จริงและส่งต่องาน

ทดสอบ `predict_daily.py` กับ Open-Meteo กรุงเทพฯ เมื่อ **27 ต.ค. 2026 เวลา 14:06 น. ไทย** สำหรับวันอนาคต 28–30 ต.ค. โดยใช้โรงอ้างอิง 4135001; ผลมาจาก daily artifact `predict()` โดยตรง เก็บ `daily_openmeteo_smoke.json` พร้อม raw weather, retrieval time, input features, model version และ SHA-256

นี่เป็นหลักฐานการเชื่อมต่อและรูปแบบข้อมูล ไม่ใช่การวัดความแม่นยำในไทย เวลา retrieval ไม่ใช่เวลา model run ของผู้ให้บริการ และการพยากรณ์เดือนตุลาคมยังต่างฤดูกาลจากข้อมูลฝึก

ทีม C ต้องเชื่อม feature builder กับ endpoint จริงและบันทึก DB; ทีม D ต้องใช้ metrics/กราฟ/คำเตือนจริง เอกสารส่งต่อและคำสั่งทำซ้ำอยู่ที่ [b-handoff.md](b-handoff.md) เอกสารทดสอบอยู่ที่ [b-verification.md](b-verification.md)

## 6. แหล่งข้อมูลและการอ้างอิง

- [Kaggle Solar Power Generation Data](https://www.kaggle.com/datasets/anikannal/solar-power-generation-data) — ข้อมูลฝึกที่อยู่ใน repo; หน่วยยังยึดข้อตกลง A1
- [NASA POWER Hourly API](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) — temporal resolution และข้อจำกัด LST; หน่วยของไฟล์ชุดนี้อ่านจาก header จริง
- [DEDE catalog](https://pei.dede.go.th/dataset/sed01) และ [ทรัพยากรปี 2560](https://pei.dede.go.th/dataset/sed01/resource/41ab6cb8-beb9-4262-ad50-ff643b418997) — catalog ไม่มีหน่วยให้ยืนยันกับ local CSV
- [Open-Meteo Forecast API](https://open-meteo.com/en/docs) — `shortwave_radiation` เป็น W/m² เฉลี่ยชั่วโมงก่อนหน้า; ไม่สมมติว่าการ timestamp/การวัดเท่ากับ sensor Kaggle ทุกประการ

อิง `Project.md` §6.2–6.4, §17, §19 และ `Project-Roles.md` §3 (B1–B4)

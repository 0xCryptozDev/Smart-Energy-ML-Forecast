# ☀️ Solar Energy: ระบบพยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์ด้วย Machine Learning

> **อัปเดต 6 พ.ย. 2026:** ระบบเลือกได้ครบ 77 จังหวัดเพื่อเรียก Open-Meteo ตามพิกัด แต่ยังไม่มีการตรวจความแม่นยำจากผลผลิตโซลาร์จริงครบทุกจังหวัด ไฟล์ EGAT ที่เพิ่มเป็นกำลังผลิตตามสัญญารายปีของระบบไฟฟ้าทั้งประเทศ แสดงเป็นบริบทเท่านั้น ไม่ใช้ฝึกหรือสร้างผลพยากรณ์ ขนาดโรงอ้างอิงใน UI เป็น peak AC kW ไม่ใช่ nameplate kWp; การพยากรณ์ตามขนาดติดตั้งจริงต้องรอข้อมูลและโมเดลใหม่ตาม [แผนงาน](docs/next-phase.md)

> **Project Specification / Development Guide**  
> สถานะ: หัวข้อโปรเจกต์ได้รับการอนุมัติจากอาจารย์แล้ว  
> ขอบเขต: **พยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์เท่านั้น** โดยใช้ Machine Learning และแสดงผลผ่านเว็บไซต์

## 1. ภาพรวมโครงการ

พัฒนาเว็บแอปพลิเคชันที่ให้ผู้ใช้เลือกจังหวัดและกรอกข้อมูลระบบโซลาร์เซลล์ จากนั้นระบบดึงข้อมูลพยากรณ์อากาศจาก Open-Meteo และใช้โมเดล Machine Learning เพื่อคาดการณ์กำลังผลิตไฟฟ้ารายชั่วโมง พยากรณ์พลังงานไฟฟ้ารายวันด้วยโมเดล ML อีกชุด แสดง Dashboard และแนะนำช่วงเวลาที่เหมาะกับการใช้เครื่องใช้ไฟฟ้าตามช่วงที่คาดว่าระบบผลิตไฟได้สูง

**วัตถุประสงค์**
1. สร้างและเปรียบเทียบโมเดล Random Forest กับ XGBoost เพื่อทำนายกำลังผลิตไฟฟ้า
2. เชื่อมต่อข้อมูลพยากรณ์อากาศเพื่อทำนายล่วงหน้า
3. แสดงผลกำลังผลิต (kW) และพลังงาน (kWh) ใน Dashboard
4. แนะนำช่วงเวลาที่มีแนวโน้มผลิตไฟฟ้าสูงเพื่อช่วยวางแผนใช้ไฟ
5. ประเมินข้อจำกัดของการใช้โมเดลที่ฝึกจากข้อมูลอินเดียกับพื้นที่ประเทศไทย

## 2. ขอบเขต (Scope)

### 2.1 In Scope
- เลือกจังหวัดในประเทศไทย (แปลงเป็นพิกัดละติจูด/ลองจิจูดของจังหวัด)
- กรอกกำลังติดตั้งโซลาร์เซลล์ (kWp) และข้อมูลระบบที่จำเป็น
- ดึงพยากรณ์อากาศรายชั่วโมงผ่าน Open-Meteo
- พยากรณ์กำลังผลิตรายชั่วโมงและพลังงานรวมรายวัน
- กราฟรายชั่วโมง/รายวัน, ตัวชี้วัดสรุป, เวลาอัปเดต และสถานะข้อมูล
- แนะนำช่วงเวลาการใช้ไฟฟ้าจากช่วงที่คาดว่าจะผลิตได้สูง
- บันทึกประวัติการพยากรณ์และค่าตั้งต้นระบบลง PostgreSQL
- ฝึกและประเมิน Random Forest/XGBoost โดยใช้ข้อมูล Kaggle
- ตรวจสอบความเหมาะสมของข้อมูลสภาพอากาศไทยด้วย NASA POWER และ DEDE เท่าที่ข้อมูลรองรับ

### 2.2 Out of Scope — **ห้ามนำมารวมในโปรเจกต์นี้**
- Smart Energy Assistant Chatbot หรือระบบสนทนา AI
- การจำแนก Intent, RAG หรือ LLM Chatbot
- วิเคราะห์พฤติกรรมการใช้ไฟบ้าน / K-Means / Isolation Forest
- พยากรณ์ความต้องการไฟฟ้าระดับประเทศ
- การคำนวณ ROI, ระยะเวลาคืนทุน, ราคาติดตั้งหรือ Learning Curve
- ระบบซื้อขายไฟฟ้า การควบคุมอุปกรณ์ IoT จริง หรือการสั่งเปิด-ปิดเครื่องใช้ไฟฟ้า
- การรับประกันว่าผลพยากรณ์ตรงกับระบบโซลาร์จริงทุกพื้นที่

## 3. ผู้ใช้งานและ User Flow

**ผู้ใช้งานหลัก:** เจ้าของบ้านหรือผู้สนใจระบบโซลาร์เซลล์ที่ต้องการดูแนวโน้มการผลิตไฟฟ้าล่วงหน้า

1. เปิดเว็บไซต์ → เลือกจังหวัด
2. ระบุกำลังติดตั้ง (kWp) และข้อมูลระบบที่ระบบรองรับ
3. กด “พยากรณ์การผลิตไฟฟ้า”
4. Backend ขอข้อมูลสภาพอากาศล่วงหน้าจาก Open-Meteo
5. แปลงข้อมูลให้ตรงกับ Feature ที่ใช้ Train → เรียกโมเดล
6. แปลงผลทำนายเป็น kW ตามกำลังติดตั้งและข้อจำกัดระบบ
7. เรียกโมเดล ML สำหรับพยากรณ์พลังงานรายวัน (kWh) โดยตรง ไม่ใช้สูตรคำนวณจากกำลังผลิต
8. แสดง Dashboard และคำแนะนำช่วงเวลาใช้ไฟ
9. ผู้ใช้เรียกดูประวัติการพยากรณ์ได้

## 4. เทคโนโลยี

| ส่วน | เทคโนโลยี | หน้าที่ |
|---|---|---|
| Frontend | React + Vite | หน้าเว็บและ Dashboard |
| Charts | Recharts | กราฟรายชั่วโมง/รายวัน |
| Backend | Python + FastAPI | REST API, preprocessing, inference |
| Machine Learning | scikit-learn Random Forest, XGBoost | ฝึก/เปรียบเทียบโมเดล Regression |
| Data Processing | pandas, NumPy | รวมข้อมูลและสร้าง Features |
| Database | PostgreSQL | ข้อมูลระบบและประวัติการพยากรณ์ |
| Weather Forecast | Open-Meteo | พยากรณ์อากาศรายชั่วโมง |
| Deployment | Docker Compose (แนะนำ) | รัน frontend/backend/database |
| Experiment | Jupyter Notebook | EDA และประเมินโมเดล |

## 5. Dataset และแหล่งข้อมูล

### 5.1 ข้อมูลหลัก: Kaggle — Solar Power Generation Data

- แหล่ง: https://www.kaggle.com/datasets/anikannal/solar-power-generation-data
- มีข้อมูลจากโรงไฟฟ้าโซลาร์ 2 แห่งในอินเดีย แยกข้อมูลการผลิตไฟฟ้าและข้อมูลสภาพแวดล้อม
- ตัวแปรสำคัญ: `DATE_TIME`, `PLANT_ID`, `SOURCE_KEY`, `AC_POWER`, `DC_POWER`, `DAILY_YIELD`, `TOTAL_YIELD`, `AMBIENT_TEMPERATURE`, `MODULE_TEMPERATURE`, `IRRADIATION`
- **Target:** `AC_POWER` (ต้องตรวจสอบหน่วยจากข้อมูลต้นฉบับก่อนนำมาแสดงเป็น kW)
- รวม generation กับ weather โดย `PLANT_ID` และ timestamp ที่ปรับ timezone/format ให้ตรงกัน
- ตรวจสอบว่าหนึ่งช่วงเวลามีหลาย inverter (`SOURCE_KEY`) จึงต้องเลือกให้ชัดว่าจะทำนายระดับ inverter หรือระดับ plant; หากเป็นระดับ plant ให้รวม `AC_POWER` ของ inverter ในแต่ละ timestamp อย่างถูกต้องก่อนฝึก
- ห้ามรวมค่า `DAILY_YIELD` หรือ `TOTAL_YIELD` ที่รู้หลังช่วงพยากรณ์มาเป็น Feature เพราะเสี่ยง data leakage

### 5.2 ข้อมูลเสริมจากโปรเจกต์เก่า (เฉพาะที่ตรง Scope)

| แหล่ง | URL | บทบาท |
|---|---|---|
| NASA POWER | https://power.larc.nasa.gov/ | ข้อมูลรังสีดวงอาทิตย์/อุณหภูมิย้อนหลังในไทย ใช้ศึกษาและช่วยปรับเทียบข้อมูลสภาพอากาศ |
| DEDE สถานีรังสีดวงอาทิตย์ | https://pei.dede.go.th/dataset/sed01 | ข้อมูลตรวจวัดรังสีจริง ใช้ตรวจสอบข้อมูลสภาพอากาศของไทยตามสถานีและช่วงเวลาที่มี |

**ข้อสำคัญ:** NASA POWER และ DEDE ไม่ใช่ข้อมูลกำลังผลิตไฟฟ้าจริงของระบบผู้ใช้ จึงใช้ยืนยันความแม่นยำของ `AC_POWER` ในประเทศไทยไม่ได้โดยลำพัง

### 5.3 ข้อมูลสำหรับพยากรณ์ขณะใช้งาน

**Open-Meteo:** https://open-meteo.com/

- เลือก hourly variables ที่ตรงกับ Feature เช่น อุณหภูมิอากาศและรังสีดวงอาทิตย์
- ตรวจสอบนิยามและหน่วยของ `IRRADIATION` ใน Kaggle เทียบกับ radiation variable จาก API; ห้ามถือว่าเหมือนกันทันที
- ใช้ timezone `Asia/Bangkok` สำหรับเวลาที่แสดงแก่ผู้ใช้ และเก็บ timestamp มาตรฐาน UTC ในฐานข้อมูล
- Open-Meteo ไม่ได้ให้ `MODULE_TEMPERATURE` ตรงตาม Dataset เสมอไป ต้องมีวิธีประมาณค่าโดยระบุสมมติฐาน หรือฝึกโมเดลใหม่โดยใช้เฉพาะ Features ที่มีในเวลาพยากรณ์จริง
- ตรวจสอบเงื่อนไขการใช้บริการและโควตาของ API ก่อน Deploy

## 6. การออกแบบ Machine Learning

### 6.1 Problem Definition
- ประเภท: Supervised Regression
- Input: ตัวแปรสภาพอากาศ + ชั่วโมงของวัน + ฤดูกาล/วันในปี + ข้อมูลระบบที่รองรับจริง
- Output: กำลังผลิตไฟฟ้าที่คาดการณ์ ณ แต่ละชั่วโมง
- Models: Random Forest Regressor และ XGBoost Regressor

### 6.2 Data Pipeline
1. ดาวน์โหลดข้อมูล Kaggle และตรวจสอบ schema/หน่วย/ช่วงเวลาจริง
2. แปลง datetime และ timezone ให้ถูกต้อง
3. รวมข้อมูล generation กับ weather ตาม plant และเวลา
4. จัดการ missing values, duplicates, negative values และ outliers อย่างมีเหตุผล
5. กำหนดระดับการทำนาย (inverter หรือ plant) และตรวจสอบข้อมูลกำลังติดตั้งจริง หากไม่มีข้อมูลกำลังติดตั้งที่เชื่อถือได้ ห้ามอ้างว่ารองรับขนาดระบบ kWp ใดก็ได้
6. สร้าง Feature เฉพาะข้อมูลที่ทราบได้ ณ เวลาพยากรณ์ เช่น radiation, ambient temperature, hour, day-of-year
7. แยก train/validation/test ตามลำดับเวลา ไม่สุ่มแถวปะปนกัน และพิจารณาทดสอบแยก plant เพื่อดู generalization
8. Train Random Forest และ XGBoost พร้อมปรับ hyperparameters บน validation เท่านั้น
9. เปรียบเทียบ MAE, RMSE, R² และพิจารณา normalized MAE เมื่อเทียบข้ามขนาดระบบ
10. วิเคราะห์ error กลางวัน/เช้า/เย็น/เมฆมาก และตรวจสอบค่าทำนายช่วงกลางคืน
11. เลือกโมเดลที่เหมาะสม บันทึก model artifact, feature schema, unit conversion, preprocessing version
12. ทดสอบ end-to-end ด้วยข้อมูล Open-Meteo จริง ก่อนเปิดใช้ Dashboard

### 6.3 การใช้โมเดลกับประเทศไทย
- หลีกเลี่ยงการอ้างว่าโมเดลแม่นยำในไทยจากการทดสอบ Kaggle อินเดียเพียงอย่างเดียว
- ตรวจสอบความต่างด้านภูมิอากาศ พิกัด ชนิดแผง ขนาดระบบ และประสิทธิภาพ inverter
- ถ้าไม่มีข้อมูลกำลังผลิตจริงจากไทย ให้ระบุผลเป็น **การประมาณเชิงทดลอง** และแสดงข้อจำกัด
- หากมีข้อมูลกำลังผลิตจริงของไทยในอนาคต ให้ใช้เป็น independent test set และ calibration set ที่แยกจากกัน
- ห้ามใช้สูตรคูณกำลังติดตั้งหรือปรับสเกลค่าทำนายเป็นผลลัพธ์ของระบบอื่น หากจะรับ kWp เป็น input ต้องมีข้อมูลฝึกหลายขนาดระบบที่มี capacity เป็น feature และทดสอบกับระบบที่ไม่เคยเห็น มิฉะนั้นให้จำกัดการทำนายไว้กับขนาด/ชนิดระบบที่มีหลักฐานรองรับ และระบุข้อจำกัดชัดเจน

### 6.4 พยากรณ์พลังงานรายวันด้วย ML โดยตรง

- **โมเดลรายชั่วโมง:** ทำนายกำลังผลิตเฉลี่ยรายชั่วโมง (`predicted_power_kw`) ด้วย Random Forest หรือ XGBoost ที่ฝึกจริง
- **โมเดลรายวัน:** ฝึกโมเดล regression แยกต่างหากให้ทำนายพลังงานรวมรายวัน (`predicted_energy_kwh`) โดยตรง จากตัวแปรพยากรณ์อากาศรายวัน/รายชั่วโมงที่ทราบล่วงหน้า
- Label ของพลังงานรายวันในขั้นสร้างชุดฝึกต้องมาจากการรวมข้อมูลการผลิตที่วัดจริงตามระยะเวลาอย่างถูกต้อง (การเตรียม label ไม่ใช่สูตรพยากรณ์ตอนใช้งาน)
- ห้ามใช้สูตร `power × time`, `capacity × irradiation × efficiency`, การคูณอัตราส่วนขนาดระบบ หรือค่าคงที่อื่นเพื่อ **สร้างค่าพยากรณ์** ใน production
- อนุญาตให้ทำการแปลงหน่วย, จัดรูปข้อมูล, ตรวจความถูกต้อง และคำนวณ metric สำหรับประเมินโมเดลเท่านั้น โดยต้องไม่แทนที่ output ของโมเดล
- กราฟรายชั่วโมงใช้ผลโมเดลรายชั่วโมง และกราฟ/การ์ดพลังงานรายวันใช้ผลโมเดลรายวันโดยตรง ทั้งสองผลอาจไม่รวมกันได้พอดี ต้องแสดงคำอธิบายข้อจำกัดนี้อย่างตรงไปตรงมา

## 7. ระบบแนะนำช่วงเวลาใช้เครื่องใช้ไฟฟ้า

- ใช้ค่าพยากรณ์กำลังผลิตรายชั่วโมงเป็นหลัก
- เลือก 2–4 ชั่วโมงที่คาดว่าจะผลิตได้สูง (หรือช่วงเวลาต่อเนื่องที่เหมาะสม)
- แสดงเหตุผลสั้น ๆ เช่น “คาดว่าผลิตไฟได้สูงสุดช่วง 11:00–14:00 น.”
- คำแนะนำเป็น **แนวทางวางแผน** ไม่ใช่การรับประกันว่าค่าไฟจะลดลงจริง
- ไม่สั่งเปิด/ปิดอุปกรณ์ และไม่อ้างว่าสามารถคำนวณเงินที่ประหยัดได้หากไม่มีข้อมูลโหลดและอัตราค่าไฟที่เพียงพอ

## 8. Functional Requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | เลือกจังหวัดในประเทศไทย | Must |
| FR-02 | กรอกกำลังติดตั้งโซลาร์เซลล์ (kWp > 0) | Must |
| FR-03 | ดึงข้อมูล Open-Meteo ตามพิกัดและช่วงเวลา | Must |
| FR-04 | พยากรณ์กำลังผลิตรายชั่วโมงด้วย ML | Must |
| FR-05 | รวมผลเป็นพลังงานรายวัน (kWh) | Must |
| FR-06 | แสดงกราฟรายชั่วโมง/รายวัน | Must |
| FR-07 | แสดงช่วงเวลาที่เหมาะสมในการใช้ไฟ | Must |
| FR-08 | แสดงเวลาอัปเดต แหล่งข้อมูล และคำเตือนความคลาดเคลื่อน | Must |
| FR-09 | เก็บประวัติการพยากรณ์ใน PostgreSQL | Should |
| FR-10 | ดูประวัติและเรียกดูผลย้อนหลัง | Should |
| FR-11 | เปรียบเทียบผล Random Forest และ XGBoost ในหน้า Model Evaluation | Should |

## 9. Non-Functional Requirements

- UI ใช้งานง่าย รองรับมือถือและเดสก์ท็อป
- Validate input และจัดการกรณี API ล่มหรือข้อมูลพยากรณ์ไม่ครบ
- เก็บ API configuration/credentials ใน environment variables
- มี logging, error handling, timeout และ caching สำหรับการดึง Weather API
- ใช้ schema validation ทั้ง Request/Response ด้วย Pydantic
- เก็บ metadata ของโมเดล (version, training date, metrics)
- มี unit tests สำหรับ feature engineering, conversion และ energy aggregation
- ระบุแหล่งข้อมูลและข้อจำกัดบน Dashboard

## 10. หน้าเว็บไซต์

### 10.1 Forecast Dashboard (หน้าหลัก)
- จังหวัด, ขนาดระบบ kWp, ปุ่มพยากรณ์
- KPI: กำลังผลิตสูงสุดที่คาดการณ์ (kW), พลังงานวันนี้/พรุ่งนี้ (kWh), ชั่วโมงที่ผลิตสูงสุด
- Line chart: กำลังผลิตรายชั่วโมง
- Bar chart: พลังงานรวมรายวัน
- การ์ดแนะนำช่วงเวลาใช้เครื่องใช้ไฟฟ้า
- แสดงเวลาพยากรณ์ล่าสุดและข้อจำกัดการประมาณ

### 10.2 Forecast History
- ประวัติการพยากรณ์ตามวัน จังหวัด และขนาดระบบ
- เปิดดูรายละเอียดผลเดิม

### 10.3 Model Evaluation (สำหรับนำเสนอผลงาน)
- เปรียบเทียบ MAE / RMSE / R² ของ Random Forest และ XGBoost
- กราฟ Actual vs Predicted บน test set
- ข้อมูลเวอร์ชันโมเดลและคำอธิบายข้อจำกัด

## 11. Architecture

```text
React + Vite Dashboard
        |
        | REST API
        v
Python FastAPI ----------------------> PostgreSQL
        |                              (config, runs, hourly predictions)
        | 
        +----> Open-Meteo API (forecast weather)
        |
        +----> Feature Engineering
        |
        +----> Trained ML Model (Random Forest / XGBoost)
        |
        +----> ML outputs (hourly kW + daily kWh) → recommended hours
        |
        +----> JSON response to Dashboard

Offline ML pipeline:
Kaggle generation + weather -> cleaning/join -> training -> evaluation -> saved model
NASA POWER + DEDE -> Thai weather validation / adaptation study
```

## 12. REST API (ตัวอย่างสัญญาเบื้องต้น)

| Method | Endpoint | หน้าที่ |
|---|---|---|
| GET | `/api/v1/locations` | รายชื่อจังหวัดและพิกัดที่รองรับ |
| POST | `/api/v1/forecasts` | สร้างผลพยากรณ์ |
| GET | `/api/v1/forecasts/{id}` | ดูผลพยากรณ์ตาม ID |
| GET | `/api/v1/forecasts` | ดูประวัติพร้อม pagination |
| GET | `/api/v1/models/metrics` | แสดงผลประเมินโมเดล |
| GET | `/health` | ตรวจสอบสถานะ Backend |

ตัวอย่าง Request:

```json
{
  "province_code": "10",
  "system_capacity_kwp": 5.0,
  "forecast_days": 3
}
```

ตัวอย่าง Response (ค่าจำลองเพื่ออธิบายรูปแบบ ไม่ใช่ผลจากโมเดลจริง):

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

## 13. Database Design (เบื้องต้น)

### `locations`
- `id`, `province_code`, `province_name_th`, `latitude`, `longitude`

### `solar_system_configs`
- `id`, `location_id`, `capacity_kwp`, `created_at`

### `forecast_runs`
- `id`, `system_config_id`, `model_version`, `weather_source`, `forecast_created_at`, `status`, `error_message`

### `forecast_hourly`
- `id`, `forecast_run_id`, `timestamp_utc`, `predicted_power_kw`, `predicted_energy_kwh`, `weather_snapshot_json`

### `model_metrics`
- `id`, `model_name`, `model_version`, `mae`, `rmse`, `r2`, `test_period`, `created_at`

> ตารางนี้เป็นแบบร่างสำหรับเริ่มพัฒนา สามารถปรับตามการออกแบบจริง โดยไม่เพิ่ม Scope นอกเหนือการพยากรณ์การผลิตไฟฟ้า

## 14. โครงสร้างโปรเจกต์

```text
solar-energy-forecast/
├── Project.md
├── README.md
├── docker-compose.yml
├── .env.example
├── frontend/
│   ├── src/
│   │   ├── pages/              # Dashboard, History, ModelEvaluation
│   │   ├── components/         # ForecastChart, DailyChart, RecommendationCard
│   │   ├── services/           # API client
│   │   └── App.jsx
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/                 # routes
│   │   ├── schemas/             # Pydantic
│   │   ├── services/            # weather, forecasting, recommendations
│   │   ├── ml/                  # model loading, feature processing
│   │   └── db/                  # models, session
│   ├── requirements.txt
│   └── Dockerfile
├── ml/
│   ├── notebooks/              # EDA, model comparison
│   ├── scripts/                # prepare_data, train, evaluate
│   ├── artifacts/              # saved model + feature metadata
│   └── requirements.txt
├── data/
│   ├── raw/                    # Kaggle, NASA POWER, DEDE (ไม่ commit)
│   └── processed/              # cleaned datasets (ไม่ commit)
└── docs/
    ├── api.md
    ├── dataset.md
    └── evaluation.md
```

## 15. แผนพัฒนา (Roadmap)

| ระยะ | งาน | ผลลัพธ์ |
|---|---|---|
| 1 | สำรวจ Kaggle, ตรวจหน่วย/เวลา, ทำ EDA | Data Dictionary และกราฟข้อมูล |
| 2 | รวมข้อมูลและสร้าง Features ที่ใช้งานจริงได้ | Clean Dataset |
| 3 | Train Random Forest และ XGBoost, แยกข้อมูลตามเวลา | Model + Evaluation Report |
| 4 | ทดสอบข้อมูล Open-Meteo, ความเข้ากันได้ของ Feature | Inference Pipeline |
| 5 | ออกแบบ PostgreSQL และ FastAPI | REST API |
| 6 | สร้าง React Dashboard และกราฟ | Frontend |
| 7 | สร้าง Recommendation Engine ที่จัดอันดับช่วงเวลาจากผล ML เท่านั้น | คำแนะนำช่วงใช้ไฟ |
| 8 | ตรวจข้อมูลไทยด้วย NASA POWER/DEDE, ทดสอบระบบ | Validation + Limitations |
| 9 | Docker, เอกสาร, Demo และนำเสนอ | Final Project |

## 16. เกณฑ์ตรวจรับ (Acceptance Criteria)

- [ ] ผู้ใช้เลือกจังหวัดและกรอกขนาดระบบโซลาร์ได้
- [ ] ระบบเรียก Open-Meteo และจัดการ error ได้
- [ ] มีผลเปรียบเทียบ Random Forest กับ XGBoost บน test set ที่แยกตามเวลา
- [ ] ไม่มี feature leakage จากข้อมูลที่ไม่รู้ ณ เวลาพยากรณ์
- [ ] ระบบพยากรณ์รายชั่วโมงและแสดงหน่วย kW ถูกต้อง
- [ ] พยากรณ์พลังงานรายวัน (kWh) จากโมเดล ML ที่ฝึกแยกโดยตรง ไม่ใช้สูตรคำนวณจากผลพยากรณ์รายชั่วโมง
- [ ] Dashboard มีกราฟรายชั่วโมงและรายวัน
- [ ] ระบบแนะนำช่วงเวลาที่คาดว่าผลิตไฟได้สูง
- [ ] มีการระบุว่าโมเดลฝึกจากข้อมูลอินเดีย และยังมีข้อจำกัดในการใช้กับไทย
- [ ] PostgreSQL บันทึกและเรียกดูประวัติได้
- [ ] ระบบรันและสาธิตได้ครบกระบวนการ

## 17. ความเสี่ยงและข้อจำกัด

1. **Domain shift:** Dataset หลักมาจากอินเดีย จึงอาจไม่แม่นกับระบบในไทย
2. **Feature mismatch:** อุณหภูมิแผงและนิยามรังสีอาจต่างจาก Open-Meteo
3. **Scale mismatch:** ต้องรู้หน่วยและระดับ inverter/plant ก่อนนำค่ากำลังผลิตไปปรับตามขนาด kWp
4. **Weather uncertainty:** ข้อมูลพยากรณ์อากาศเองมีความคลาดเคลื่อน
5. **No real Thai generation ground truth:** NASA/DEDE ตรวจข้อมูลแสงแดดได้ แต่ไม่ยืนยันกำลังผลิตจริง
6. **Usage advice:** คำแนะนำเป็นการเลือกช่วงที่ผลิตไฟได้มาก ไม่ใช่ผลพิสูจน์การประหยัดค่าไฟจริง

## 18. สิ่งที่ต้องเตรียมก่อนเริ่มเขียนโค้ด

- [ ] ดาวน์โหลด Kaggle Solar Power Generation Data และตรวจสอบชื่อไฟล์/คอลัมน์จริง
- [ ] ตรวจสอบหน่วย `AC_POWER`, `IRRADIATION`, interval และ timezone
- [ ] เลือกระดับการทำนาย: plant หรือ inverter (แนะนำกำหนดให้ชัดตั้งแต่ต้น)
- [ ] ตัดสินใจว่าจะใช้ `MODULE_TEMPERATURE` หรือไม่ โดยอิงข้อมูลที่หาได้จริงจาก Open-Meteo
- [ ] ตรวจสอบว่ามีข้อมูลกำลังติดตั้งจริงสำหรับใช้เป็น ML feature หรือจำกัด input ขนาดระบบไว้เฉพาะที่โมเดลรองรับ ห้ามใช้สูตร scaling แทน ML
- [ ] เตรียมข้อมูล NASA POWER และ DEDE เท่าที่เข้าถึงได้
- [ ] ออกแบบ UI Dashboard และ JSON API
- [ ] สร้าง baseline model และกำหนดตัวชี้วัดก่อนปรับปรุงโมเดล

---

**Project Rule:** ทุก Feature, Dataset, Model และหน้าจอต้องตอบโจทย์ **“การพยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์ด้วย Machine Learning”** เท่านั้น หากไม่เกี่ยวกับเป้าหมายนี้โดยตรง ให้ถือว่าอยู่นอก Scope ของโปรเจกต์

## 19. ข้อบังคับ ML-Only (สำคัญที่สุด)

1. ผลพยากรณ์ทุกค่าที่แสดงเป็น **กำลังผลิตรายชั่วโมง (kW)** หรือ **พลังงานรายวัน (kWh)** ต้องเกิดจากการเรียก `predict()` ของโมเดล ML ที่ผ่านการฝึกและบันทึก artifact จริง ไม่ใช่สมการทางฟิสิกส์ สูตร Excel ค่า mock หรือ hardcoded response
2. FastAPI ต้องโหลด model artifact พร้อม preprocessing pipeline และ feature schema ที่ใช้ตอน train; หากไฟล์โมเดลเสียหาย/ไม่มีอยู่ ให้ API ตอบ error อย่างชัดเจน **ห้าม fallback ไปใช้สูตรคำนวณ**
3. ต้องเก็บ `model_name`, `model_version`, `prediction_timestamp`, `weather_source` และ input feature snapshot กับผลพยากรณ์ เพื่อพิสูจน์ที่มาของค่าที่ Dashboard แสดง
4. โมเดลกำลังผลิตรายชั่วโมงและโมเดลพลังงานรายวันต้องผ่านการประเมินด้วย **time-based holdout** โดยรายงาน MAE, RMSE, R² และ baseline เปรียบเทียบ; ห้ามสุ่มข้อมูลช่วงเวลาเดียวกันกระจายข้าม train/test
5. ต้องมี integration test ที่ mock/spying `predict()` เพื่อยืนยันว่า endpoint forecast เรียกโมเดลจริง และทดสอบว่าเมื่อไม่พบ model artifact จะไม่มีผลพยากรณ์ส่งกลับ
6. ระบบแนะนำช่วงใช้เครื่องใช้ไฟฟ้าใช้ **การเรียงลำดับค่าพยากรณ์รายชั่วโมงจาก ML** และเงื่อนไขช่วงเวลาที่ผู้ใช้สะดวกเท่านั้น ไม่ต้องมี ML model แยกสำหรับคำแนะนำ และห้ามสร้างค่ากำลังผลิตขึ้นเอง
7. ตัวแปรที่ใช้ตอน inference ต้องมีจริงใน Open-Meteo หรือเป็นข้อมูลระบบที่ตรวจสอบได้ และต้องมีความหมาย/หน่วยตรงกับตอน train; ห้ามใช้ค่าจริงในอนาคตหรือ target เป็น input
8. ถ้าชุด Kaggle ไม่มีข้อมูลขนาดติดตั้งของแต่ละ inverter/plant ที่เชื่อถือได้ ต้อง **ไม่เปิดให้ผู้ใช้กรอกขนาด kWp แบบอิสระแล้วอ้างว่าทำนายเฉพาะระบบนั้นได้** จนกว่าจะเพิ่มข้อมูลฝึกที่รองรับความแตกต่างด้าน capacity
9. การตรวจ NASA POWER/DEDE เป็นการตรวจข้อมูลรังสีดวงอาทิตย์ ไม่ใช่หลักฐานว่าค่าพยากรณ์กำลังผลิตในประเทศไทยแม่นยำ ต้องมีข้อมูลกำลังผลิตจริงในไทยสำหรับยืนยันความแม่นยำภาคสนาม
10. คำว่า “ไม่ใช้สูตรคณิตศาสตร์” ในโปรเจกต์นี้หมายถึง **ไม่ใช้สูตรคณิตศาสตร์เป็นกลไกสร้างผลพยากรณ์**; การฝึก ML, การเตรียม label, การคำนวณ metrics และการจัดอันดับผลทำนายยังมีการดำเนินการเชิงคณิตศาสตร์ตามธรรมชาติและไม่สามารถห้ามทั้งหมดได้

### Acceptance tests เพิ่มเติม
- [ ] `POST /api/forecast` ส่งคืนค่าจากโมเดล ML ที่โหลดจริง พร้อม `model_version`
- [ ] โมเดลรายชั่วโมงให้ค่า kW และโมเดลรายวันให้ค่า kWh จาก `predict()` แยกกัน
- [ ] ปิดหรือเอา model artifact ออกแล้ว API ต้อง fail อย่างชัดเจน ไม่ส่งค่าที่คำนวณด้วยสูตร
- [ ] ไม่มีสูตรคูณ irradiation/capacity/efficiency หรือ scaling กำลังผลิตใน prediction path
- [ ] Dashboard และ recommendations ใช้ forecast run เดียวกัน และตรวจย้อนกลับถึง model artifact ได้
- [ ] หากยังไม่มีหลักฐานรองรับหลายขนาดระบบ UI ต้องจำกัดการกรอก capacity และแจ้งข้อจำกัด

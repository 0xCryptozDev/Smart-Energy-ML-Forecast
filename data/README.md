# data/ — ชุดข้อมูลของโปรเจกต์

## ข้อมูล EGAT และ 77 จังหวัด (เพิ่ม 6 พ.ย. 2026)

`raw/egat/contract_capacity_annual_2512_2568.csv` เป็นสถิติ **กำลังผลิตตามสัญญา (MW) รายปี พ.ศ. 2512–2568 ของระบบไฟฟ้าไทยทั้งประเทศ** จากไฟล์ที่ผู้ใช้ให้มา หมวด “พลังงานทดแทน” ไม่แยกโซลาร์ ไม่มีจังหวัด ผลผลิตจริงรายชั่วโมง หรือขนาดแผง ใช้เป็นบริบท Dashboard ผ่าน `GET /api/v1/reference/egat-capacity` เท่านั้น ไม่ใช้ฝึกหรืออนุมานโมเดล แหล่งเผยแพร่: [กฟผ.](https://www.egat.co.th/home/statistics-all-latest/)

รายชื่อ 77 จังหวัดใน `backend/app/data/locations_th.json` ใช้รหัส/ชื่อจาก [Thailand Geography JSON](https://github.com/thailand-geography-data/thailand-geography-json) และพิกัดจาก [Open Admin Data](https://github.com/open-admin-data/thailand-administrative-divisions) (CC BY 4.0) พร้อมรักษาพิกัด 15 จังหวัดเดิมไว้ เป็นพิกัดสำหรับเรียก Open-Meteo ไม่ใช่หลักฐานว่าโมเดลถูกตรวจสอบกับการผลิตจริงครบ 77 จังหวัด สคริปต์นำเข้า: `tools/import_reference_data.py`

> ✅ **ไฟล์ข้อมูลทั้งหมดถูก commit ไว้ใน repo นี้แล้ว** (repo เป็น private เพื่อให้ทีม clone แล้วมีข้อมูลครบ ไม่ต้องหาเอง) — ⚠️ ห้ามทำ repo public เพราะมีลิขสิทธิ์ของแหล่งข้อมูลเดิมปนอยู่

## สิ่งที่มีอยู่แล้วใน `data/raw/`

### `nasa_power/` — NASA POWER (จากโปรเจกต์เดิม Smart Energy Assistant Chatbot)
ข้อมูลรังสีดวงอาทิตย์/อุณหภูมิย้อนหลัง ปี 2023–2024 จำนวน 4 จังหวัด:

- `nasa_power_bangkok_2023_2024.csv`
- `nasa_power_chiangmai_2023_2024.csv`
- `nasa_power_nakhonratchasima_2023_2024.csv`
- `nasa_power_phuket_2023_2024.csv`

บทบาท: ใช้ตรวจสอบ/ปรับเทียบข้อมูลสภาพอากาศไทย (B4) — **ไม่ใช่ข้อมูลกำลังผลิตไฟฟ้าจริง** ตาม `Project.md` §5.2

### `dede_irradiance/` — DEDE สถานีรังสีดวงอาทิตย์
- `data_solar_intensity_2560.xlsx`
- `dede_irradiance_stations_2560.csv`

บทบาท: ข้อมูลตรวจวัดรังสีจริงของไทย ใช้ตรวจสอบข้อมูลสภาพอากาศตามสถานีและช่วงเวลาที่มี (B4)

## Kaggle Solar Power Generation Data (ข้อมูลหลัก) — มีใน repo แล้ว ✅

### `Solar_Power_Generation_Data/` — Kaggle Solar Power Generation Data (ข้อมูลหลัก) ✅ มีแล้ว
- แหล่ง: https://www.kaggle.com/datasets/anikannal/solar-power-generation-data
- ไฟล์ที่มี: `Plant_1_Generation_Data.csv`, `Plant_1_Weather_Sensor_Data.csv`, `Plant_2_Generation_Data.csv`, `Plant_2_Weather_Sensor_Data.csv`
- ใช้เป็น training data สำหรับโมเดลรายชั่วโมงและรายวัน — ต้องตรวจหน่วย/interval/timezone ก่อนใช้ ดู checklist ที่ `docs/dataset.md`

---
อิงจาก `Project.md` §5 และไฟล์จริงใน `data/raw/` ณ วันที่ตรวจสอบ

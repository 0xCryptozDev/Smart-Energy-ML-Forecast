# Data Scan — ชุดข้อมูลกำลังผลิตโซลาร์ไทย (ตามแผน next-phase)

> ผู้ตรวจ: **ฆนาการ ศรีเพ็ญ (66073498)** — แพ็กเกจ A · สแกนเมื่อ 2026-11-06 · ประกอบ `docs/next-phase.md`
>
> **เกณฑ์ที่ต้องมีครบ 4 อย่าง (ตามแผน):** ① timestamp ② พิกัด/จังหวัด ③ กำลังติดตั้ง DC kWp (nameplate) ④ สภาพอากาศ

## ผลสแกน 8 แหล่ง

| # | แหล่ง | มีอะไร | ① ts | ② จังหวัด | ③ kWp | ④ อากาศ | สิทธิ์ | สรุป |
|---|---|---|---|---|---|---|---|---|
| 1 | Zenodo [17109911](https://zenodo.org/records/17109911) — Thai power system | generation รวมรายภูมิภาค รายชั่วโมง 2023–24 (ตรวจไฟล์จริง: ไม่มีคอลัมน์โซลาร์แยก) | ✓ | ✗ (แค่ 5 ภูมิภาค) | ✗ | ✗ | CC BY 4.0 | ใช้เป็นบริบทได้ ไม่ใช่ label โซลาร์ |
| 2 | [DEDE pei.dede.go.th](https://pei.dede.go.th/en/dataset/electric_solar) + [pvstatus](https://pvstatus.dede.go.th/en/section_1-1.php) | ปริมาณไฟฟ้าจากแสงอาทิตย์ — สถิติรวมระดับประเทศ/รายปี | ✗ | ✗ | ✗ | ✗ | เปิด (ราชการ) | รวมเกินกว่าจะฝึกได้ |
| 3 | [data.go.th](https://data.go.th) (ค้น "พลังงานแสงอาทิตย์") | ชุดสถิติพลังงานรายปี (EPPO/DEDE mirror) | ✗ | บางชุด | ✗ | ✗ | เปิด (ราชการ) | ไม่มี time series รายโรง |
| 4 | [EGAT](https://www.egat.co.th/home/statistics-all-latest/) (ไฟล์ใน repo แล้ว) | กำลังผลิตตามสัญญารายปีระดับประเทศ 2512–2568 | ✗ | ✗ | ✗ | ✗ | ใช้ประกอบได้ | **แผน next-phase ระบุเองว่าใช้ไม่ได้เป็น label** |
| 5 | Kaggle ค้น "Thailand solar" | ไม่มีชุดไทยรายโรง (มีแต่อินเดีย/อเมริกา) | — | — | — | — | — | dead end |
| 6 | [UNISOLAR (Kaggle cdaclab)](https://www.kaggle.com/datasets/cdaclab/unisolar) | 42 ระบบ PV มหาวิทยาลัย La Trobe **ออสเตรเลีย**: generation 15-min 2 ปี + irradiance + อากาศ + **spec/capacity รายระบบ** + พิกัด | ✓ | ✓ (พิกัด) | ✓ (ยืนยันจากตัวอย่างจริง: kWp มี 25/42 ระบบ, 21.4–539.8 kWp) | ✓ | **CC BY-NC-SA 4.0** (ยืนยันแล้ว — ใช้เพื่อการศึกษาได้) | **ครบ 4 เงื่อนไข — แต่ไม่ใช่ไทย · pipeline พร้อมที่ `prepare_unisolar.py`/`train_hourly_capacity.py` — รอดาวน์โหลดชุดเต็ม (Kaggle)** |
| 7 | Mendeley [dbh93b6vp8](https://data.mendeley.com/datasets/dbh93b6vp8/3) (PV Production) | kWh + kWh/kWp — ไม่ยืนยันว่าไทย | ? | ? | ? | ? | ต้องตรวจ | ยังไม่ยืนยัน — ตรวจต่อถ้าทีมสนใจ |
| 8 | ข้อมูลใน repo (DEDE irradiance 2560 / NASA POWER) | รังสี ไม่ใช่การผลิตจริง | — | — | — | — | มีอยู่แล้ว | ใช้เป็น weather feature ได้ ไม่ใช่ label |

## ข้อสรุป

**ไม่พบชุดข้อมูลกำลังผลิตโซลาร์ไทยรายโรงที่วัดจริง (measured) แบบเปิดเผย** ที่มีครบ 4 เงื่อนไข — ที่มีอยู่ทั้งหมดเป็นสถิติรวมระดับประเทศ/ภูมิภาครายปี ซึ่งเกณฑ์ห้ามข้ามของแผน next-phase ระบุชัดว่าใช้ไม่ได้

## ทางเลือกที่เสนอทีม (เรียงตามแนะนำ)

1. **ขอข้อมูลจากพาร์ทเนอร์จริง** — อาจารย์สายพลังงาน/บริษัทโซลาร์ที่ไทย (ข้อมูล monitoring ระบบลูกค้า 1–3 ระบบก็เพียงพอเริ่ม) — ตอบโจทย์ "ไทย" เต็มที่สุด ถูกกติกา §6.3 (มีข้อมูลจริงไทยเป็น test/calibration set)
2. **ใช้ UNISOLAR เป็นชุดฝึก capacity-as-feature ข้ามประเทศ (ชั่วคราว)** — ครบ 4 เงื่อนไขและมีหลายขนาดระบบ (เงื่อนไข §6.3 ข้อ "ข้อมูลฝึกหลายขนาด") · ข้อแลก: ไม่ใช่ไทย → คง disclaimer ว่า "ยังไม่ยืนยันความแม่นยำในไทย" + ใช้ Zenodo ไทยรายภูมิภาคเป็น sanity check ระดับระบบ (บริบท ไม่ใช่ label) · ต้องยืนยันสิทธิ์ก่อนดาวน์โหลดจริง
3. **คงสถานะปัจจุบัน** (Kaggle อินเดีย 2 โรง + preset โรงอ้างอิง) — ไม่ต้องทำอะไร แต่ไม่ได้ขยาย ability ตามแผน

**ข้อเสนอของ A:** ทำข้อ 1 ควบคู่ข้อ 2 — เริ่มฝึก UNISOLAR ไปก่อนได้ทันที (ไม่บล็อกใคร) และถ้าได้ข้อมูลไทยจากพาร์ทเนอร์มาแล้ว ใช้เป็น independent test set ตาม §6.3 พอดี

## Sources

- [Zenodo 17109911 — Thai power system hourly](https://zenodo.org/records/17109911)
- [DEDE — ปริมาณพลังงานไฟฟ้าที่ผลิตจากแสงอาทิตย์](https://pei.dede.go.th/en/dataset/electric_solar)
- [DEDE PV status](https://pvstatus.dede.go.th/en/section_1-1.php)
- [UNISOLAR — Kaggle](https://www.kaggle.com/datasets/cdaclab/unisolar) · [paper (ResearchGate)](https://www.researchgate.net/publication/363145257_UNISOLAR_An_Open_Dataset_of_Photovoltaic_Solar_Energy_Generation_in_a_Large_Multi-Campus_University_Setting)
- [Mendeley PV Production Dataset](https://data.mendeley.com/datasets/dbh93b6vp8/3)
- [IEA PVPS — Thailand](https://iea-pvps.org/about-iea-pvps/members/thailand)

# HANDOFF — สรุปงานรายคน (ก๊อปลงกลุ่มได้เลย)

> **อัปเดตงานต่อ 6 พ.ย. 2026:** ให้ใช้ [แผนงานใหม่ของทั้ง 4 คน](docs/next-phase.md) สำหรับการเพิ่มข้อมูล EGAT, 77 จังหวัด และโมเดลที่รองรับขนาดติดตั้งจริง เนื้อหา M1–M5 ด้านล่างเป็นบันทึกงานเดิม

> แบ่งงานตาม `Project-Roles.md` §3 รายละเอียดเต็มใน `Project.md` อ่านก่อนเริ่มทำ

## 🚫 กติกา ML-Only (ห้ามละเมิด — ใช้กับทุกคน)

1. ค่าพยากรณ์ทุกค่า (kW รายชั่วโมง / kWh รายวัน) ต้องมาจาก `predict()` ของโมเดลที่ฝึกและบันทึกจริง — **ห้ามใช้สูตร ค่า mock หรือ hardcoded** สร้างค่าพยากรณ์
2. Model artifact หาย/เสีย → API ต้อง **error ชัดเจน** — ห้าม fallback ไปคำนวณด้วยสูตร
3. **ไม่มี Chatbot / Intent / RAG / LLM** ในโปรเจกต์นี้

## 🌿 Git Workflow (บังคับใช้ทุกคน)

### Branch เดี่ยวต่อคน — แตกจาก `main` และห้าม push ตรงเข้า `main`

| คน | Branch | รับผิดชอบ |
|---|---|---|
| ฆนาการ (A) | `kanakarn` | ข้อมูล + โมเดลรายชั่วโมง |
| รัตนพล (B) | `rattanapon` | โมเดลรายวัน + ประเมิน |
| จารุกิตติ์ (C) | `jarukit` | backend |
| นรวัฒน์ (D) | `norawat` | frontend |

### กติกาเวลาใช้ AI ช่วยทำงาน

- บรรทัดแรกของ prompt ต้องบอก AI ว่า **"ทำงานบน branch <ชื่อ>"** เช่น "ทำงานบน branch kanakarn"
- **ห้ามให้ AI merge เอง** และห้าม commit เข้า branch ของคนอื่น

### งานก้อนใหญ่ → แตก sub-branch

- แตกจาก branch ตัวเอง เช่น `kanakarn/a2-prepare-data`, `jarukit/c2-inference`
- ทำเสร็จ merge เข้า **branch ตัวเองก่อน** แล้วจึงรอคิว merge เข้า `main`

### แผน Merge ตาม Milestone (Project-Roles.md §5)

| Milestone | ใคร merge อะไร ลง `main` |
|---|---|
| **M1** | ทุกคน merge เอกสารข้อตกลง (`docs/*.md`, ตัดสินใจ capacity/feature) **ก่อนใครเริ่ม train/UI** — `main` คือ single source of truth |
| **M2** | `kanakarn` + `rattanapon` ทำงานขนานได้ (คนละไฟล์ script) — merge เมื่อ artifact + feature schema ผ่านตรวจ |
| **M3** | `jarukit` merge หลัง A/B มี artifact จริง (backend ต้องมีของโหลด) โดยยึดสัญญาใน `docs/api.md` |
| **M4–M5** | `norawat` merge รวม + Docker Compose ปิดท้าย |

### ลำดับ merge แนะนำ

`kanakarn` → `rattanapon` → `jarukit` → `norawat` (data → model → API → UI)

- ทุก merge ต้องมีคนรีวิว (**คนละคนกับผู้เขียน** — ใช้หน้าที่ตรวจทานข้ามส่วนตาม Project-Roles.md §2) และแนบผล test

### จุดที่ conflict ง่าย + วิธีกัน

| ไฟล์ | วิธีกัน |
|---|---|
| backend `routes.py`/schemas ↔ frontend `api.js` | ยึด `docs/api.md` เป็นตัวตั้ง — เปลี่ยนที่เอกสารก่อนแล้วค่อยแก้โค้ดสองฝั่ง |
| `requirements.txt` สองไฟล์ (backend/ml) | ให้เจ้าของโฟลเดอร์เป็นคนแก้ |
| README/HANDOFF | ให้ PM จารุกิตติ์เป็นผู้รวม |

---

## 👩‍🔬 A — ฆนาการ ศรีเพ็ญ (66073498) · ข้อมูล + โมเดลรายชั่วโมง (A1–A4) · branch `kanakarn`

- **หน้าที่สรุป:** ตรวจข้อมูล Kaggle (หน่วย/เวลา/ระดับ inverter-plant/capacity) แล้วเตรียมข้อมูลและฝึกโมเดลกำลังผลิตรายชั่วโมง (kW)
- **โฟลเดอร์ที่รับผิดชอบ:** `data/`, `ml/scripts/prepare_data.py`, `ml/scripts/train_hourly.py`, `docs/dataset.md`
- **ไฟล์ stub ที่รอ:** `ml/scripts/prepare_data.py`, `ml/scripts/train_hourly.py`
- **งานแรก M1:** ดาวน์โหลด Kaggle → ตรวจหน่วย `AC_POWER`/`IRRADIATION`, interval, timezone, เลือกระดับการทำนาย และข้อสรุปเรื่อง capacity → เติม `docs/dataset.md`

## 👨‍🔬 B — รัตนพล ศรีโนนยาง (66044213) · โมเดลรายวัน + การประเมิน (B1–B4) · branch `rattanapon`

- **หน้าที่สรุป:** สร้าง label พลังงานรายวันจากข้อมูลวัดจริง ฝึกโมเดล kWh **โดยตรง** ประเมิน RF vs XGBoost และตรวจข้อมูลไทยด้วย NASA POWER/DEDE
- **โฟลเดอร์ที่รับผิดชอบ:** `ml/scripts/prepare_daily.py`, `ml/scripts/train_daily.py`, `docs/evaluation.md`
- **ไฟล์ stub ที่รอ:** `ml/scripts/prepare_daily.py`, `ml/scripts/train_daily.py`
- **งานแรก M1:** นิยาม label/feature รายวัน (ข้อมูลที่มีได้ก่อนวันเป้าหมาย) และวิธีกัน leakage

## 👨‍💻 C — จารุกิตติ์ โลบไธสง (66053541) · Backend + PM (C1–C4) · branch `jarukit`

- **หน้าที่สรุป:** FastAPI/Pydantic, เชื่อม Open-Meteo, โหลด artifact ทั้งสองแล้วเรียก `predict()` แยก kW/kWh, PostgreSQL + ประวัติ/metrics, ระบบแนะนำเวลา (จัดอันดับผล ML เท่านั้น)
- **โฟลเดอร์ที่รับผิดชอบ:** `backend/`, `docker-compose.yml`, `.env.example`
- **ไฟล์ stub ที่รอ:** endpoints ตาม `docs/api.md` (`/api/v1/locations`, `/api/v1/forecasts`, `/api/v1/models/metrics`, `/health`)
- **งานแรก M1:** โครง API + รายชื่อจังหวัด/พิกัด + validation ของ capacity (รอข้อสรุปจาก A) + สรุปข้อตกลงทีม

## 🎨 D — นรวัฒน์ ดูการดี (66080795) · Frontend + ประกอบระบบ (D1–D4) · branch `norawat`

- **หน้าที่สรุป:** React Dashboard (กราฟ kW รายชั่วโมง, kWh รายวัน, การ์ดแนะนำเวลา), หน้า History/Model Evaluation, Docker Compose ประกอบทั้งระบบ
- **โฟลเดอร์ที่รับผิดชอบ:** `frontend/`
- **ไฟล์ stub ที่รอ:** หน้า Dashboard / History / Model Evaluation เรียก API ตาม `docs/api.md`
- **งานแรก M1:** wireframe + ระบุสถานะหน้าจอ (loading/error/empty) ก่อนเขียนโค้ดจริง

---

📌 จุดตัดสินใจร่วม M1: ระดับ inverter/plant, หน่วยข้อมูล, feature schema, capacity ที่รองรับ — ตัดสินร่วมกันก่อนเริ่ม training/UI · ทุกคนแตก branch ตัวเองก่อนลงมือ แล้ว merge ตามแผนด้านบน

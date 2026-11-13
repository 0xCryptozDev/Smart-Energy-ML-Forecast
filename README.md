# ☀️ Solar Energy ML Forecast

> **อัปเดต 6 พ.ย. 2026:** เลือกพิกัดได้ครบ 77 จังหวัดเพื่อดึงอากาศจาก Open-Meteo แต่โมเดลยังฝึกจากโรงไฟฟ้า 2 แห่งในอินเดีย ข้อมูล EGAT รายปีเป็นบริบทของระบบไฟฟ้าทั้งประเทศ ไม่ใช่ข้อมูลผลิตโซลาร์หรือข้อมูลฝึก ดู [แผนงานถัดไป](docs/next-phase.md)

ระบบพยากรณ์การผลิตไฟฟ้าจากโซลาร์เซลล์ด้วย Machine Learning — ผู้ใช้เลือกจังหวัดและกรอกข้อมูลระบบโซลาร์เซลล์ ระบบดึงพยากรณ์อากาศจาก Open-Meteo แล้วใช้โมเดล ML ทำนาย **กำลังผลิตรายชั่วโมง (kW)** และ **พลังงานรายวัน (kWh)** แสดงผลบน Dashboard พร้อมแนะนำช่วงเวลาที่เหมาะกับการใช้เครื่องใช้ไฟฟ้า

> ## 🚫 กติกา ML-Only (ห้ามละเมิด)
> ค่าพยากรณ์ทุกค่าต้องมาจาก `predict()` ของโมเดล ML ที่ฝึกและบันทึก artifact จริง — **ห้ามใช้สูตร ค่า mock หรือ fallback** หาก artifact หาย/เสียต้อง error ชัดเจน · รายละเอียด: `Project.md` §19

> **🌿 เริ่มงาน:** แตก branch ชื่อตัวเอง (`jarukit` / `norawat` / `rattanapon` / `kanakarn`) ก่อนลงมือ — รายละเอียดที่ [HANDOFF.md](HANDOFF.md)

## เอกสารประกอบ

| เอกสาร | เนื้อหา |
|---|---|
| [Project.md](Project.md) | ข้อกำหนดโปรเจกต์ฉบับเต็ม (scope, ML design, API, acceptance criteria) |
| [Project-Roles.md](Project-Roles.md) | การแบ่งงานสมาชิก 4 คน และ milestones |
| [HANDOFF.md](HANDOFF.md) | สรุปงานรายคน + Git Workflow + งานแรก Milestone M1 |
| [docs/api.md](docs/api.md) | สัญญา REST API (โครงร่างเบื้องต้น) |
| [docs/dataset.md](docs/dataset.md) | ข้อมูล Kaggle + ข้อมูลเสริมไทย (checklist) |
| [docs/evaluation.md](docs/evaluation.md) | การประเมินโมเดลและข้อจำกัดข้อมูลไทย |

## Tech Stack

| ส่วน | เทคโนโลยี |
|---|---|
| Frontend | React + Vite, Recharts |
| Backend | Python + FastAPI (Pydantic) |
| Machine Learning | scikit-learn (Random Forest), XGBoost |
| Data Processing | pandas, NumPy |
| Database | PostgreSQL |
| Weather Forecast | Open-Meteo API |
| Deployment | Docker Compose |
| Experiment | Jupyter Notebook |

## โครงสร้างโปรเจกต์

```text
Smart Energy ML Forecast/
├── Project.md / Project-Roles.md / HANDOFF.md
├── frontend/          # React + Vite Dashboard
├── backend/           # FastAPI + PostgreSQL
├── ml/
│   ├── notebooks/     # EDA notebooks
│   ├── scripts/       # prepare_data, prepare_daily, train_hourly, train_daily
│   ├── artifacts/     # saved models + feature metadata
│   └── requirements.txt
├── data/
│   ├── raw/           # Kaggle, NASA POWER, DEDE (commit ไว้ใน repo — private)
│   └── processed/     # cleaned datasets (commit ได้เมื่อเตรียมเสร็จ)
└── docs/              # api.md, dataset.md, evaluation.md
```

## การรันโปรเจกต์

### รันทั้งระบบด้วย Docker Compose (ครบ frontend + backend + database)

```bash
cp .env.example .env   # ตั้งค่า credentials ก่อน
docker compose up --build
```

### รันแบบ Dev ทีละส่วน

**Frontend** (จาก `frontend/`)
```bash
npm install
npm run dev
```

**Backend** (จาก `backend/`)
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**ML Pipeline** (จาก `ml/`)
```bash
pip install -r requirements.txt
python scripts/prepare_data.py --input ../data/raw --output ../data/processed
python scripts/train_hourly.py --input ../data/processed --output artifacts
python scripts/train_hourly_capacity.py --input ../data/processed --output artifacts
python scripts/train_daily_capacity.py --input ../data/processed --output artifacts
```

สำหรับวันนำเสนอ ดูขั้นตอนเดโมและประเด็นอธิบายที่
[docs/presentation-demo.md](docs/presentation-demo.md)

## การดึงข้อมูล

ดูรายละเอียดที่ [data/README.md](data/README.md) — ข้อมูลครบทั้ง 3 ชุด (Kaggle / NASA POWER / DEDE) commit ไว้ใน repo แล้ว ทีม clone แล้วใช้ได้ทันที **แต่ repo นี้ต้องเป็น private เท่านั้น** เพราะมีข้อมูลที่อยู่ภายใต้ข้อกำหนดของแหล่งข้อมูลเดิม

---
อิงจากโค้ด/เอกสาร ณ การอ่าน `Project.md` (§1, §4, §12, §14, §19) และ `Project-Roles.md`

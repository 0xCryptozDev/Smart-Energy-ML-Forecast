# Model Progress Presentation Runbook

## ก่อนเริ่มนำเสนอ

```bash
docker compose up -d --build
docker compose ps
curl http://localhost:8000/health
```

เปิดหน้าเว็บที่ <http://localhost:5173> และ Swagger ที่
<http://localhost:8000/docs> หากต้องการแสดง API โดยตรง

## ลำดับเดโม 5 นาที

1. หน้า **Dashboard** เลือกจังหวัด เช่น กรุงเทพมหานคร
2. ใส่ขนาดระบบ `100 kWp` (ช่วงที่โมเดลรองรับ 29.45–384.12 kWp)
3. เลือกพยากรณ์ 1 วัน แล้วกดสร้างผลพยากรณ์
4. ชี้ให้เห็นกราฟกำลังผลิตรายชั่วโมง, พลังงานรายวัน และช่วงเวลาแนะนำใช้ไฟ
5. เปิดหน้า **ประเมินโมเดล** เพื่ออธิบาย time-based split, baseline และ holdout site
6. เปิดหน้า **ประวัติ** เพื่อยืนยันว่า forecast, model version และ weather snapshot ถูกบันทึก

## สิ่งที่พูดกับอาจารย์

- ระบบดึง weather forecast จริงจาก Open-Meteo แล้วสร้าง features ตาม schema ของ artifact
- ค่า kW และ kWh มาจาก `predict()` ของโมเดลที่ฝึกจริง ไม่มีสูตรหรือ mock fallback
- Hourly model เป็น Random Forest; daily model เป็น XGBoost และทั้งคู่รับ `capacity_kwp`
- Daily model เลือกจาก validation MAE; test MAE **5.519 kWh**, R² **0.9771**
- Unseen-site holdout: MAE **8.138 kWh**, R² **0.9689**
- ผลยังเป็นงานทดลอง เพราะฝึกจาก UNISOLAR ประเทศออสเตรเลีย ยังไม่ใช่หลักฐานความแม่นยำในไทย
- Daily target รวม measured hourly mean power ใน production window; วันฝึกต้องมีอย่างน้อย 10 ชั่วโมงและครอบคลุม 08:00–17:00

## คำสั่งฝึก daily model ซ้ำ

```bash
docker run --rm \
  -v "$PWD:/workspace" \
  -w /workspace \
  smart-energy-ml-forecast-backend \
  python ml/scripts/train_daily_capacity.py \
  --input data/processed \
  --output ml/artifacts

docker compose up -d --build backend
```

หลังฝึกต้องรัน tests และตรวจ forecast จริงก่อนนำเสนอเสมอ

## ปิดระบบหลังนำเสนอ

```bash
docker compose down
```

ไม่ใช้ `docker compose down -v` เพราะจะลบข้อมูลประวัติใน PostgreSQL volume

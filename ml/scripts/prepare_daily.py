"""Prepare daily energy dataset (labels + forecast features) for the daily model.

Stub — ยังไม่ implement logic ใด ๆ (ไม่มีสูตร ไม่มีการสร้างข้อมูลสังเคราะห์)
อ้างอิง: Project.md §6.4 และ Project-Roles.md §3 (B1)
"""

import argparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build daily energy labels from measured data + pre-forecast features"
    )
    parser.add_argument("--input", required=True, help="path ไปยังข้อมูล clean (data/processed)")
    parser.add_argument("--output", required=True, help="path ไฟล์ output ใน data/processed")
    return parser.parse_args()


def main() -> None:
    """TODO (แพ็กเกจ B1 — รัตนพล):
    - สร้าง label พลังงานรายวัน (kWh) จากข้อมูลวัดจริงตาม interval ที่ตรวจแล้ว
    - สร้าง feature ที่มีได้ก่อนวันเป้าหมาย (ไม่มี leakage จากอนาคต)
    - ห้ามใช้ผลทำนายรายชั่วโมงเป็น label/output
    - ตรวจ leakage และบันทึกคำอธิบาย label
    """
    raise NotImplementedError("prepare_daily.py ยังเป็น stub — รอ implement แพ็กเกจ B1")


if __name__ == "__main__":
    main()

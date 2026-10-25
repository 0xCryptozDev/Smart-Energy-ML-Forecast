"""Prepare hourly dataset from Kaggle Solar Power Generation Data.

Stub — ยังไม่ implement logic ใด ๆ (ไม่มีสูตร ไม่มีการสร้างข้อมูลสังเคราะห์)
อ้างอิง: Project.md §5.1, §6.2 (ข้อ 1-6), §18 และ docs/dataset.md
"""

import argparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Clean/join Kaggle generation + weather into hourly training dataset"
    )
    parser.add_argument("--input", required=True, help="path ไปยัง data/raw/kaggle")
    parser.add_argument("--output", required=True, help="path ไฟล์ output ใน data/processed")
    return parser.parse_args()


def main() -> None:
    """TODO (แพ็กเกจ A2 — ฆนาการ):
    - ตรวจ schema/หน่วย/interval/timezone ตาม docs/dataset.md
    - รวม generation + weather ตาม plant และเวลา
    - จัดการ missing/duplicate/negative/outlier
    - ตัด DAILY_YIELD/TOTAL_YIELD และ feature ที่ leakage
    - บันทึก clean dataset + รายงานคุณภาพข้อมูล
    """
    raise NotImplementedError("prepare_data.py ยังเป็น stub — รอ implement แพ็กเกจ A2")


if __name__ == "__main__":
    main()

"""Train hourly power (kW) models: Random Forest vs XGBoost.

Stub — ยังไม่ implement training logic (อนุญาตเฉพาะ stub โครง CLI)
อ้างอิง: Project.md §6.1, §6.2 (ข้อ 7-11) และ Project-Roles.md §3 (A3-A4)
"""

import argparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train hourly power models with time-based split, save artifacts"
    )
    parser.add_argument("--input", required=True, help="path ชุดข้อมูล hourly (data/processed)")
    parser.add_argument("--output", required=True, help="path โฟลเดอร์ artifacts")
    return parser.parse_args()


def main() -> None:
    """TODO (แพ็กเกจ A3-A4 — ฆนาการ):
    - แยก train/validation/test ตามลำดับเวลา (ห้ามสุ่มข้ามช่วง)
    - Train RF + XGBoost, ปรับ hyperparameters บน validation เท่านั้น
    - ประเมิน MAE/RMSE/R² เทียบ baseline
    - บันทึก artifact + preprocessing + feature schema + หน่วย + เวอร์ชัน (A4)
    - ทดสอบ predict() ด้วยข้อมูล Open-Meteo ร่วมกับผู้ดูแล API
    """
    raise NotImplementedError("train_hourly.py ยังเป็น stub — รอ implement แพ็กเกจ A3-A4")


if __name__ == "__main__":
    main()

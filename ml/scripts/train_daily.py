"""Train daily energy (kWh) model directly: Random Forest vs XGBoost.

Stub — ยังไม่ implement training logic (อนุญาตเฉพาะ stub โครง CLI)
อ้างอิง: Project.md §6.4 และ Project-Roles.md §3 (B2)
"""

import argparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train daily energy model directly (kWh), save artifacts"
    )
    parser.add_argument("--input", required=True, help="path ชุดข้อมูล daily (data/processed)")
    parser.add_argument("--output", required=True, help="path โฟลเดอร์ artifacts")
    return parser.parse_args()


def main() -> None:
    """TODO (แพ็กเกจ B2 — รัตนพล):
    - Train RF + XGBoost ทำนายพลังงานรายวันโดยตรง (ไม่ใช่จากผลรายชั่วโมง)
    - time-based holdout, ประเมิน MAE/RMSE/R² เทียบ baseline
    - บันทึก artifact + preprocessing + feature schema + เวอร์ชัน
    - ห้ามใช้สูตร power×time หรือ capacity×irradiation×efficiency สร้างค่าพยากรณ์ (§6.4)
    """
    raise NotImplementedError("train_daily.py ยังเป็น stub — รอ implement แพ็กเกจ B2")


if __name__ == "__main__":
    main()

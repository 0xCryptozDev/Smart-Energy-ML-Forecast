"""Prepare hourly dataset from Kaggle Solar Power Generation Data.

รวม generation + weather ระดับ plant แล้ว resample เป็นรายชั่วโมง
อ้างอิง: Project.md §5.1, §6.2 (ข้อ 1-6), §18 และ docs/dataset.md

การใช้งาน:
    python ml/scripts/prepare_data.py --input data/raw --output data/processed

Output (ใน --output):
    hourly_kaggle.csv      — ชุดข้อมูลรายชั่วโมงระดับ plant (ทั้ง 2 โรง)
    quality_report.json    — รายงานคุณภาพข้อมูลของทุกขั้นตอน
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # กัน console Windows ที่เป็น cp874

# ข้อสรุปจาก docs/dataset.md (A1): Plant 1 ใช้ dd-mm-YYYY, Plant 2 ใช้ ISO
DATE_FORMATS = ["%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M:%S"]
IST_OFFSET = pd.Timedelta(hours=5, minutes=30)  # ข้อมูลเป็น local IST (A1 §3)

# feature รายชั่วโมงที่โมเดลใช้ — ต้องมีจริงใน Open-Meteo ตอน inference (§19 ข้อ 7)
FEATURES = [
    "shortwave_radiation_wm2",
    "temperature_2m_c",
    "hour_sin",
    "hour_cos",
    "day_sin",
    "day_cos",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Clean/join Kaggle generation + weather into hourly training dataset"
    )
    parser.add_argument("--input", required=True,
                        help="path ไปยัง data/raw (หรือโฟลเดอร์ Solar_Power_Generation_Data โดยตรง)")
    parser.add_argument("--output", required=True, help="path โฟลเดอร์ output ใน data/processed")
    return parser.parse_args()


def parse_datetime(s: pd.Series) -> pd.Series:
    """parse DATE_TIME ที่มี 2 formats ต่างกันระหว่าง plant (docs/dataset.md §1)"""
    for fmt in DATE_FORMATS:
        try:
            return pd.to_datetime(s, format=fmt)
        except (ValueError, TypeError):
            continue
    raise ValueError(f"parse DATE_TIME ไม่ได้ด้วย format ใดเลย เช่น {s.iloc[0]!r}")


def load_plant_gen(path: Path) -> pd.DataFrame:
    """อ่าน generation file ของ 1 plant -> รวมเป็นระดับ plant ต่อ timestamp (A1 §4)"""
    df = pd.read_csv(path)
    df["ts"] = parse_datetime(df["DATE_TIME"])
    n_inverters = df["SOURCE_KEY"].nunique()

    # จัดการค่าผิดปกติ: negative -> 0 (บันทึกจำนวน), ตัดคอลัมน์ leakage (§6.2 ข้อ 4)
    negative_ac = int((df["AC_POWER"] < 0).sum())
    df["AC_POWER"] = df["AC_POWER"].clip(lower=0)

    plant = df.groupby("ts").agg(
        ac_sum_kw=("AC_POWER", "sum"),
        n_inverters_reporting=("SOURCE_KEY", "nunique"),
    )
    plant["frac_inverters_reporting"] = plant["n_inverters_reporting"] / n_inverters
    plant.attrs["plant_id"] = int(df["PLANT_ID"].iloc[0])
    plant.attrs["n_inverters"] = n_inverters
    plant.attrs["negative_ac_rows"] = negative_ac
    return plant


def load_plant_weather(path: Path) -> pd.DataFrame:
    """อ่าน weather sensor file ของ 1 plant (1 sensor ต่อ plant ตาม A1 §1)"""
    df = pd.read_csv(path)
    df["ts"] = parse_datetime(df["DATE_TIME"])
    dup = int(df["ts"].duplicated().sum())
    if dup:
        df = df.drop_duplicates(subset="ts", keep="first")
    df = df.set_index("ts")
    df.attrs["duplicate_ts_dropped"] = dup
    return df


def build_hourly(plant_id: int, gen: pd.DataFrame, wx: pd.DataFrame) -> pd.DataFrame:
    """join ราย 15-min แล้ว resample เป็นรายชั่วโมง + สร้าง features (§6.2 ข้อ 2-3, 6)"""
    df = gen.join(
        wx[["IRRADIATION", "AMBIENT_TEMPERATURE", "MODULE_TEMPERATURE"]],
        how="inner",
    )
    unmatched = len(gen) - len(df)
    if unmatched:
        print(f"    ⚠ plant {plant_id}: gen timestamps ไม่มี weather คู่ {unmatched} แถว (ตัดทิ้ง)")

    hour = df.index.hour
    df_out = pd.DataFrame({
        "plant_id": plant_id,
        # IRRADIATION เป็น kW/m² (A1 §2) -> แปลงเป็น W/m² ให้ตรงหน่วย Open-Meteo
        "shortwave_radiation_wm2": df["IRRADIATION"] * 1000.0,
        "temperature_2m_c": df["AMBIENT_TEMPERATURE"],
        "module_temperature_c": df["MODULE_TEMPERATURE"],
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "day_sin": np.sin(2 * np.pi * df.index.day_of_year / 365),
        "day_cos": np.cos(2 * np.pi * df.index.day_of_year / 365),
        "ac_sum_kw": df["ac_sum_kw"],
        "n_inverters_reporting": df["n_inverters_reporting"],
        "frac_inverters_reporting": df["frac_inverters_reporting"],
    }, index=df.index)

    # resample รายชั่วโมง: label = กำลังผลิตเฉลี่ยรายชั่วโมง (kW) ตาม §6.4
    hourly = df_out.resample("1h").agg({
        "shortwave_radiation_wm2": "mean",
        "temperature_2m_c": "mean",
        "module_temperature_c": "mean",
        "hour_sin": "first",
        "hour_cos": "first",
        "day_sin": "first",
        "day_cos": "first",
        "ac_sum_kw": "mean",
        "n_inverters_reporting": "mean",
        "frac_inverters_reporting": "mean",
        "plant_id": "first",
    })
    hourly.index.name = "timestamp_ist"
    return hourly.dropna(subset=["ac_sum_kw", "shortwave_radiation_wm2"])


def main() -> None:
    args = parse_args()
    in_dir = Path(args.input)
    if (in_dir / "Solar_Power_Generation_Data").is_dir():
        in_dir = in_dir / "Solar_Power_Generation_Data"
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    gen_files = sorted(in_dir.glob("Plant_*_Generation_Data.csv"))
    wx_files = sorted(in_dir.glob("Plant_*_Weather_Sensor_Data.csv"))
    if len(gen_files) != 2 or len(wx_files) != 2:
        raise SystemExit(f"ต้องมีข้อมูลครบ 2 plants (เจอ gen={len(gen_files)}, wx={len(wx_files)}) ที่ {in_dir}")

    report: dict = {"features": FEATURES, "plants": {}}
    hourly_all = []
    for gf, wf in zip(gen_files, wx_files):
        gen = load_plant_gen(gf)
        wx = load_plant_weather(wf)
        plant_id = gen.attrs["plant_id"]
        print(f"ตรวจ plant {plant_id} ({gf.name}):")

        hourly = build_hourly(plant_id, gen, wx)
        hourly_all.append(hourly)

        report["plants"][str(plant_id)] = {
            "source_files": [gf.name, wf.name],
            "n_inverters": gen.attrs["n_inverters"],
            "negative_ac_rows_clipped": gen.attrs["negative_ac_rows"],
            "weather_duplicate_ts_dropped": wx.attrs["duplicate_ts_dropped"],
            "rows_15min": int(len(gen)),
            "rows_hourly": int(len(hourly)),
            "time_range_ist": [str(hourly.index.min()), str(hourly.index.max())],
            "hours_with_missing_inverters_pct": round(
                float((hourly["frac_inverters_reporting"] < 1.0).mean() * 100), 2),
            "power_kw": {
                "mean": round(float(hourly["ac_sum_kw"].mean()), 2),
                "max": round(float(hourly["ac_sum_kw"].max()), 2),
            },
        }
        print(f"    รายชั่วโมง {len(hourly)} แถว | "
              f"ชั่วโมงที่ inverter ไม่ครบ {report['plants'][str(plant_id)]['hours_with_missing_inverters_pct']}% | "
              f"power mean {hourly['ac_sum_kw'].mean():.0f} kW max {hourly['ac_sum_kw'].max():.0f} kW")

    hourly_df = pd.concat(hourly_all).sort_index()
    csv_path = out_dir / "hourly_kaggle.csv"
    hourly_df.to_csv(csv_path, index=True)

    report["total_rows_hourly"] = int(len(hourly_df))
    report["timestamp_standard"] = "naive IST (Asia/Kolkata, UTC+5:30) — แสดงผลระบบเป็น Asia/Bangkok ตาม §5.3"
    report_path = out_dir / "quality_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n✓ บันทึก {csv_path} ({len(hourly_df)} แถว) และ {report_path}")


if __name__ == "__main__":
    main()

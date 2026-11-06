"""Prepare UNISOLAR hourly dataset — โมเดลที่รับ capacity (kWp) เป็น feature จริง (§6.3)

ตามแผน docs/next-phase.md: เตรียมข้อมูลจาก UNISOLAR (42 ระบบ PV, La Trobe
University, ออสเตรเลีย, CC BY-NC-SA 4.0) ให้มีครบ:
  generation 15-min ต่อ site + weather 15-min ต่อ campus + GHI รายชั่วโมง
  + capacity_kwp จาก site metadata (มีจริง 25/42 ระบบ)

ผลลัพธ์: รายชั่วโมงระดับ site — 1 แถวต่อ site-ชั่วโมง — โมเดลฝึกข้ามขนาดระบบ
และทดสอบกับระบบที่ไม่เคยเห็น (holdout site) ได้

การใช้งาน (ให้ --input ชี้โฟลเดอร์ที่มี 5 CSV ของ UNISOLAR — ตัวอย่างเต็มจาก Kaggle
หรือตัวอย่างย่อยจาก github.com/CDAC-lab/UNISOLAR):
    python ml/scripts/prepare_unisolar.py --input <folder> --output data/processed
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # กัน console Windows ที่เป็น cp874

# feature รายชั่วโมง — ทุกตัวต้องหาได้จริงตอน inference (§19 ข้อ 7):
#   GHI/อุณหภูมิ/ความชื้น/ลม/เมฆ = Open-Meteo · capacity_kwp = input ของระบบผู้ใช้
FEATURES = [
    "ghi_wm2",
    "temperature_2m_c",
    "relative_humidity_pct",
    "wind_speed_kmh",
    "cloud_cover_pct",
    "capacity_kwp",
    "hour_sin",
    "hour_cos",
    "day_sin",
    "day_cos",
]
LABEL = "power_kw"

# เวลาในข้อมูล UNISOLAR เป็น local time ของรัฐ Victoria ออสเตรเลีย
# (AEST UTC+10 / AEDT UTC+11 ช่วง DST) — GHI มาเป็น UTC ต้องแปลงก่อน join
# ใช้ offset คงที่ 10 ชม. และบันทึกข้อจำกัด DST ไว้ใน quality report
DEFAULT_UTC_OFFSET = 10


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Merge UNISOLAR generation+weather+irradiance+kWp into hourly site-level dataset"
    )
    parser.add_argument("--input", required=True, help="โฟลเดอร์ CSV ของ UNISOLAR (5 ไฟล์)")
    parser.add_argument("--output", required=True, help="โฟลเดอร์ output (data/processed)")
    parser.add_argument("--utc-offset", type=int, default=DEFAULT_UTC_OFFSET,
                        help="offset ชั่วโมงจาก UTC ของเวลา local ในข้อมูล (default 10 = AEST)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    in_dir = Path(args.input)
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    def find_one(pattern: str) -> Path:
        hits = [p for p in in_dir.glob("*.csv")
                if pattern.lower() in p.stem.lower()]
        if not hits:
            raise SystemExit(f"หาไฟล์ '{pattern}' ไม่เจอใน {in_dir}")
        return max(hits, key=lambda p: p.stat().st_size)  # ชุดเต็มมักใหญ่กว่า sub

    # ชื่อไฟล์ต่างกันระหว่างชุดเต็ม (Kaggle) กับตัวอย่าง (GitHub) — หาด้วย pattern
    sites = pd.read_csv(find_one("Site_Details"))
    gen = pd.read_csv(find_one("Generation"))
    wx = pd.read_csv(find_one("Weather"))
    ghi = pd.read_csv(find_one("Irradiance"))

    # ---- site metadata: เอาเฉพาะระบบที่มี kWp จริง (§6.3 ต้องการ nameplate) ----
    sites = sites[sites["kWp"].notna()].copy()
    sites["kWp"] = pd.to_numeric(sites["kWp"], errors="coerce")
    sites = sites[sites["kWp"] > 0]
    # 1 site = 1 แถว (ต่อ campus-site) — กันซ้ำเผื่อไฟล์เต็มมีหลายแถวต่อ site
    sites = sites.sort_values(["CampusKey", "SiteKey", "kWp"]).drop_duplicates(
        subset=["CampusKey", "SiteKey"], keep="last")
    print(f"sites ที่มี kWp: {len(sites)} ระบบ | kWp {sites['kWp'].min():.1f}-{sites['kWp'].max():.1f} "
          f"| campuses {sorted(sites['CampusKey'].unique())}")

    # ---- generation: 15-min ต่อ site -> รายชั่วโมง (mean) ----
    gen["ts"] = pd.to_datetime(gen["Timestamp"])
    gen = gen.dropna(subset=["SolarGeneration"]).copy()
    gen["SolarGeneration"] = gen["SolarGeneration"].clip(lower=0)
    gen_h = (gen.groupby(["CampusKey", "SiteKey",
                          pd.Grouper(key="ts", freq="1h")])["SolarGeneration"]
             .mean().rename("power_kw").reset_index())

    # ---- weather: 15-min ต่อ campus -> รายชั่วโมง (mean) ----
    wx["ts"] = pd.to_datetime(wx["Timestamp"])
    wx_h = (wx.groupby(["CampusKey", pd.Grouper(key="ts", freq="1h")])
            [["AirTemperature", "RelativeHumidity", "WindSpeed"]]
            .mean().reset_index())

    # ---- GHI + CloudOpacity: รายชั่วโมง ระดับ campus เป็น UTC -> แปลงเป็น local แล้ว join ----
    ghi["ts"] = pd.to_datetime(ghi["Timestamp_UTC"]) + pd.Timedelta(hours=args.utc_offset)
    campus_of_ghi = ghi["Campus"].iloc[0] if ghi["Campus"].nunique() == 1 else None
    ghi_h = (ghi.groupby(["Campus", pd.Grouper(key="ts", freq="1h")])
             .agg(ghi_wm2=("Ghi", "mean"), cloud_cover_pct=("CloudOpacity", "mean"))
             .reset_index())
    print(f"GHI: {ghi_h['Campus'].nunique()} campus ตัวอย่าง '{campus_of_ghi}' "
          f"| ช่วง {ghi_h['ts'].min()} -> {ghi_h['ts'].max()} (แปลง UTC+{args.utc_offset} แล้ว)")

    # ---- จับคู่ campus ของ GHI กับ CampusKey จากชื่อ ----
    # Bundoora คือวิทยาเขตหลัก (campus 1) — ส่วนที่เหลือเติมเมื่อยืนยันคู่ชื่อ-key
    # ได้จาก metadata เต็มบน Kaggle หรือ sample notebook ของ CDAC-lab
    GHI_CAMPUS_MAP = {"Bundoora": 1}
    ghi_h["CampusKey"] = ghi_h["Campus"].map(GHI_CAMPUS_MAP)
    unmapped = sorted(ghi_h.loc[ghi_h["CampusKey"].isna(), "Campus"].unique().tolist())
    if unmapped:
        print(f"⚠ campus GHI ที่ยังไม่มี key (ข้ามไปก่อน): {unmapped} — เติม GHI_CAMPUS_MAP ถ้าต้องใช้")
    ghi_h = ghi_h.dropna(subset=["CampusKey"])[["CampusKey", "ts", "ghi_wm2", "cloud_cover_pct"]]
    ghi_h["CampusKey"] = ghi_h["CampusKey"].astype(int)
    if ghi_h.empty:
        raise SystemExit("ไม่มี campus GHI ที่จับคู่ได้เลย — เพิ่ม GHI_CAMPUS_MAP ก่อน")

    # ---- join ทั้งหมดรายชั่วโมง ----
    df = (gen_h.merge(wx_h, on=["CampusKey", "ts"], how="inner")
               .merge(sites[["CampusKey", "SiteKey", "kWp"]], on=["CampusKey", "SiteKey"], how="inner")
               .merge(ghi_h, on=["CampusKey", "ts"], how="left"))
    df["ghi_wm2"] = df["ghi_wm2"].fillna(0.0)  # คืนหาไม่ได้ = กลางคืน/หลุดช่วง

    df = df.rename(columns={
        "AirTemperature": "temperature_2m_c",
        "RelativeHumidity": "relative_humidity_pct",
        "WindSpeed": "wind_speed_kmh",
        "CloudOpacity": "cloud_cover_pct",
        "kWp": "capacity_kwp",
    })

    # ---- time features (เวลาท้องถิ่นของ site) ----
    hour = df["ts"].dt.hour
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    df["day_sin"] = np.sin(2 * np.pi * df["ts"].dt.day_of_year / 365)
    df["day_cos"] = np.cos(2 * np.pi * df["ts"].dt.day_of_year / 365)

    df = df.dropna(subset=[LABEL] + [f for f in FEATURES if f != "ghi_wm2"])
    df = df[(df["ts"].dt.hour.between(5, 20)) | (df["power_kw"] > 0)]  # ตัดกลางคืนโล่ง ๆ

    out = df[["CampusKey", "SiteKey", "ts"] + FEATURES + [LABEL]].sort_values(["SiteKey", "ts"])
    csv_path = out_dir / "hourly_unisolar.csv"
    out.to_csv(csv_path, index=False)

    report = {
        "features": FEATURES,
        "label": LABEL,
        "rows_hourly": int(len(out)),
        "sites": sorted(out["SiteKey"].unique().tolist()),
        "n_sites": int(out["SiteKey"].nunique()),
        "capacity_kwp_range": [float(out["capacity_kwp"].min()), float(out["capacity_kwp"].max())],
        "time_range_local": [str(out["ts"].min()), str(out["ts"].max())],
        "utc_offset_used": args.utc_offset,
        "limitations": [
            "offset เวลาคงที่ UTC+10 ไม่ได้จัดการ DST (AEDT UTC+11 พ.ย.-เม.ย.) — GHI อาจเพี้ยน 1 ชม. ช่วง DST",
            "GHI ระดับ campus ใช้ร่วมทุก site ใน campus เดียวกัน",
            "weather ระดับ campus จากสถานีใกล้ที่สุด (ตามเอกสาร UNISOLAR)",
        ],
        "provenance": {
            "dataset": "UNISOLAR — La Trobe University, Australia (42 PV sites, 5 campuses)",
            "license": "CC BY-NC-SA 4.0 (Kaggle page) — ใช้เพื่อการศึกษา อ้างอิงแหล่งที่มา",
            "source": "https://www.kaggle.com/datasets/cdaclab/unisolar (ตัวอย่างย่อย: github.com/CDAC-lab/UNISOLAR)",
        },
    }
    (out_dir / "unisolar_quality_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n✓ บันทึก {csv_path} ({len(out)} แถว, {report['n_sites']} sites, "
          f"kWp {report['capacity_kwp_range'][0]:.1f}-{report['capacity_kwp_range'][1]:.1f})")
    print(f"✓ บันทึก {out_dir / 'unisolar_quality_report.json'}")


if __name__ == "__main__":
    main()

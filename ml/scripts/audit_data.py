# A1 — Data audit: ตรวจหน่วย/interval/timezone/ระดับการทำนาย ของข้อมูล Kaggle
# รัน: python ml/scripts/audit_data.py data/raw
# ผลลัพธ์ใช้เติม docs/dataset.md
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # กัน console Windows ที่เป็น cp874

base = Path(sys.argv[1]) / "Solar_Power_Generation_Data"
# Plant 1 ใช้ dd-mm-YYYY HH:MM แต่ Plant 2 ใช้ ISO — ลองทีละ format
FMTS = ["%d-%m-%Y %H:%M", "%Y-%m-%d %H:%M:%S"]


def parse_ts(s):
    for f in FMTS:
        try:
            return pd.to_datetime(s, format=f)
        except (ValueError, TypeError):
            continue
    raise ValueError(f"parse DATE_TIME ไม่ได้: {s.iloc[0]!r}")


def ts_quality(ts):
    uniq = pd.Series(ts.dropna().sort_values().unique())
    diffs = uniq.diff().dropna()
    print(f"    interval ที่พบบ่อย: {diffs.mode().iloc[0]}, อื่น ๆ ที่เจอ: "
          f"{dict(diffs.value_counts().head(5))}")
    print(f"    timestamps ไม่ซ้ำ: {len(uniq)}, ค่าว่าง: {int(ts.isna().sum())}")


print("=" * 70)
print("GENERATION DATA")
gen = {}
for f in sorted(base.glob("Plant_*_Generation_Data.csv")):
    df = pd.read_csv(f)
    df["ts"] = parse_ts(df["DATE_TIME"])
    key = f.name.split("_")[0] + " " + f.name.split("_")[1]
    gen[key] = df
    print(f"\n  {f.name}  ({len(df)} แถว)")
    print(f"    ช่วงเวลา: {df['ts'].min()}  ->  {df['ts'].max()}")
    n_inv = df["SOURCE_KEY"].nunique()
    cnt = df.groupby("ts")["SOURCE_KEY"].nunique()
    print(f"    PLANT_ID: {df['PLANT_ID'].unique()} | inverter {n_inv} ตัว | "
          f"ต่อ timestamp = {cnt.min()}-{cnt.max()} "
          f"(median {cnt.median():.0f}, timestamps ที่ inverter หาย: "
          f"{int((cnt < n_inv).sum())}/{len(cnt)})")
    ts_quality(df["ts"])

    day = df[df["ts"].dt.hour.between(7, 17)]
    print(f"    DC_POWER : min={df['DC_POWER'].min():.1f} max={df['DC_POWER'].max():.1f} "
          f"mean(กลางวัน,ต่อ inverter)={day['DC_POWER'].mean():.1f}")
    print(f"    AC_POWER : min={df['AC_POWER'].min():.1f} max={df['AC_POWER'].max():.1f} "
          f"mean(กลางวัน,ต่อ inverter)={day['AC_POWER'].mean():.1f}")
    night = df[~df["ts"].dt.hour.between(5, 21)]
    print(f"    กลางคืน (23:00-04:00) AC max: {night['AC_POWER'].max():.4f}")
    both = df[(df["DC_POWER"] > 1) & (df["AC_POWER"] > 1)]
    print(f"    DC/AC (แถวที่ผลิตจริง): median={(both['DC_POWER'] / both['AC_POWER']).median():.3f}")

    # พิสูจน์หน่วยด้วย TOTAL_YIELD (มิเตอร์สะสมระดับ plant, kWh):
    # ให้ ΔTOTAL_YIELD ตลอดช่วงข้อมูล เทียบกับ ∫ sum(AC) dt สองสมมติฐาน
    #   (ก) AC เป็น kW   -> พลังงาน = sum(AC) * 0.25 ชม.
    #   (ข) AC เป็น W    -> พลังงาน = sum(AC) * 0.25 / 1000
    plant_ts = df.groupby("ts").agg(sum_ac=("AC_POWER", "sum"),
                                    tot=("TOTAL_YIELD", "first"),
                                    dy=("DAILY_YIELD", "max"))
    d_tot = plant_ts["tot"].iloc[-1] - plant_ts["tot"].iloc[0]
    e_kw = plant_ts["sum_ac"].sum() * 0.25
    e_w = e_kw / 1000
    print(f"    ΔTOTAL_YIELD ตลอดช่วง = {d_tot:,.0f}  vs  "
          f"∫sum(AC): ถ้า kW = {e_kw:,.0f} | ถ้า W = {e_w:,.0f}")
    d_days = (plant_ts.index[-1] - plant_ts.index[0]).total_seconds() / 86400
    print(f"    -> เฉลี่ยต่อวัน: ΔTOTAL = {d_tot / d_days:,.0f} | "
          f"ถ้า kW = {e_kw / d_days:,.0f} | ถ้า W = {e_w / d_days:,.0f}")
    print(f"    DAILY_YIELD ต่อวัน (max): {plant_ts['dy'].groupby(plant_ts.index.date).max().describe()[['min', '50%', 'max']].round(0).to_dict()}")

print("\n" + "=" * 70)
print("WEATHER SENSOR DATA")
wx = {}
for f in sorted(base.glob("Plant_*_Weather_Sensor_Data.csv")):
    df = pd.read_csv(f)
    df["ts"] = parse_ts(df["DATE_TIME"])
    key = f.name.split("_")[0] + " " + f.name.split("_")[1]
    wx[key] = df
    print(f"\n  {f.name}  ({len(df)} แถว)")
    print(f"    ช่วงเวลา: {df['ts'].min()}  ->  {df['ts'].max()}")
    print(f"    PLANT_ID: {df['PLANT_ID'].unique()} | sensor {df['SOURCE_KEY'].nunique()} ตัว")
    ts_quality(df["ts"])
    print(f"    AMBIENT_TEMPERATURE: {df['AMBIENT_TEMPERATURE'].min():.1f} .. "
          f"{df['AMBIENT_TEMPERATURE'].max():.1f}")
    print(f"    MODULE_TEMPERATURE : {df['MODULE_TEMPERATURE'].min():.1f} .. "
          f"{df['MODULE_TEMPERATURE'].max():.1f}")
    print(f"    IRRADIATION: min={df['IRRADIATION'].min():.4f} max={df['IRRADIATION'].max():.4f} "
          f"mean(กลางวัน)={df[df['ts'].dt.hour.between(7, 17)]['IRRADIATION'].mean():.4f}")
    by_hour = df.groupby(df["ts"].dt.hour)["IRRADIATION"].mean()
    print(f"    ชั่วโมง IRRADIATION เฉลี่ยสูงสุด: {by_hour.idxmax()}:00 "
          f"(โซลาร์นูนจริงอินเดียตะวันตก ≈ 12:45-13:15 IST)")

print("\n" + "=" * 70)
print("MERGE + CAPACITY SCALE: AC plant-level ต่อ IRRADIATION (ต่อ plant)")
for key in sorted(gen):
    g, w = gen[key], wx[key]
    gts = g.groupby("ts")["AC_POWER"].sum().rename("ac").to_frame()
    m = gts.join(w.set_index("ts")["IRRADIATION"], how="inner")
    day = m[m["IRRADIATION"] > 0.2]
    est = (day["ac"] / day["IRRADIATION"]).quantile(0.95)
    print(f"  {key}: จับคู่ {len(m)}/{len(gts)} timestamps (15-min ตรงกัน "
          f"{len(m) / len(gts) * 100:.1f}%) | AC_plant/IRR (p95) = {est:,.0f}")

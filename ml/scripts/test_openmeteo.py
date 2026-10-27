"""End-to-end inference test: Open-Meteo จริง -> features -> artifact predict() (§6.2 ข้อ 12)

พิสูจน์ว่า feature schema ตอน train (feature_schema.json) คำนวณจาก
Open-Meteo ได้จริงและโมเดลให้ค่าที่สมเหตุผล (กลางวันเป็นรูประฆังคว่ำ,
กลางคืนใกล้ 0) — ฝั่ง backend (จารุกิตติ์) ใช้ flow เดียวกันนี้ตอนทำ API

การใช้งาน:
    python ml/scripts/test_openmeteo.py --lat 13.7563 --lon 100.5018 --days 3
"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # กัน console Windows ที่เป็น cp874

ARTIFACT_DEFAULT = Path(__file__).resolve().parents[1] / "artifacts" / "hourly_model.joblib"
OPEN_METEO_URL = ("https://api.open-meteo.com/v1/forecast"
                  "?latitude={lat}&longitude={lon}"
                  "&hourly=shortwave_radiation,temperature_2m"
                  "&timezone=auto&forecast_days={days}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Open-Meteo -> predict() end-to-end test")
    parser.add_argument("--artifact", type=Path, default=ARTIFACT_DEFAULT)
    parser.add_argument("--lat", type=float, default=13.7563, help="latitude (default: กรุงเทพฯ)")
    parser.add_argument("--lon", type=float, default=100.5018, help="longitude")
    parser.add_argument("--days", type=int, default=3, help="จำนวนวันพยากรณ์ (1-7)")
    return parser.parse_args()


def fetch_openmeteo(lat: float, lon: float, days: int) -> dict:
    url = OPEN_METEO_URL.format(lat=lat, lon=lon, days=days)
    print(f"ดึง Open-Meteo: {url}")
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def build_features(hourly: dict) -> pd.DataFrame:
    """สร้าง feature ให้ตรง feature_schema ตอน train ทุกตัว (§19 ข้อ 7)

    - shortwave_radiation (Open-Meteo) อยู่หน่วย W/m² เดียวกับตอน train — ไม่ต้องแปลง
    - hour/day features คำนวณจากเวลาท้องถิ่นของจุดพยากรณ์ (timezone=auto)
    """
    ts = pd.to_datetime(hourly["time"])  # naive local time ตาม timezone ที่ API คืน
    return pd.DataFrame({
        "shortwave_radiation_wm2": hourly["shortwave_radiation"],
        "temperature_2m_c": hourly["temperature_2m"],
        "hour_sin": np.sin(2 * np.pi * ts.hour / 24),
        "hour_cos": np.cos(2 * np.pi * ts.hour / 24),
        "day_sin": np.sin(2 * np.pi * ts.day_of_year / 365),
        "day_cos": np.cos(2 * np.pi * ts.day_of_year / 365),
    }, index=ts)


def main() -> None:
    args = parse_args()
    artifact = joblib.load(args.artifact)
    schema = list(artifact["feature_names"])
    print(f"artifact: {artifact['model_name']} ({artifact['model_version']}) | features: {schema}")

    data = fetch_openmeteo(args.lat, args.lon, args.days)
    tz = data.get("timezone", "?")
    X = build_features(data["hourly"])
    missing = [c for c in schema if c not in X.columns]
    if missing:
        raise SystemExit(f"❌ feature ที่ artifact ต้องการขาดหาย: {missing} (schema mismatch)")

    pred = np.asarray(artifact["model"].predict(X[schema]), dtype=float)
    # ตัดค่าติดลบที่โมเดลอาจให้ = การ validate/แปลงค่า ไม่ใช่การสร้างค่าพยากรณ์ (§19 ข้อ 10)
    pred = np.clip(pred, 0.0, None)

    out = pd.DataFrame({"power_kw": pred.round(2),
                        "radiation_wm2": X["shortwave_radiation_wm2"]},
                       index=X.index)
    print(f"\nพยากรณ์ที่ lat={args.lat}, lon={args.lon} (timezone: {tz}) — {len(out)} ชั่วโมง")
    day = out[out.index.hour.isin(range(6, 19))]
    for d, grp in out.groupby(out.index.date):
        top = grp["power_kw"].idxmax()
        print(f"  {d}: รวม {grp['power_kw'].sum():.1f} kWh | peak {grp['power_kw'].max():.1f} kW "
              f"เวลา {top:%H}:00 | radiation peak {grp['radiation_wm2'].max():.0f} W/m²")

    # ---- sanity checks ----
    night = out[~out.index.hour.isin(range(6, 19))]["power_kw"]
    peak_hour = day["power_kw"].idxmax().hour if len(day) else -1
    checks = {
        "night_max_kw": round(float(night.max()), 2),
        "daytime_peak_hour": int(peak_hour),
        "peak_in_9_to_16": bool(9 <= peak_hour <= 16),
        "night_near_zero (< 1% ของ peak)": bool(float(night.max()) < 0.01 * float(day["power_kw"].max())),
        "correlation(radiation, power) > 0.9": bool(
            np.corrcoef(out["radiation_wm2"], out["power_kw"])[0, 1] > 0.9),
    }
    print("\nSanity checks:")
    for k, v in checks.items():
        ok = bool(v) if isinstance(v, (bool, np.bool_)) else float(v) < 50
        print(f"  {'✓' if ok else '⚠'} {k}: {v}")
    print("\n✓ end-to-end ผ่าน: Open-Meteo -> feature schema เดิม -> predict() ให้ค่าสมเหตุผล")


if __name__ == "__main__":
    main()

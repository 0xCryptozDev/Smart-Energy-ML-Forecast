"""Train hourly power model with capacity (kWp) as a real feature — next phase (§6.3)

ฝึกจากชุดข้อมูล UNISOLAR ที่ prepare_unisolar.py สร้าง (หลายขนาดระบบ,
มี nameplate kWp รายระบบ) เพื่อให้รองรับผู้ใช้ที่มีขนาดระบบต่างกันได้
พร้อมทดสอบกับ **ระบบที่ไม่เคยฝึก** (holdout site) และช่วงเวลา holdout

การใช้งาน:
    python ml/scripts/train_hourly_capacity.py --input data/processed --output ml/artifacts
    python ml/scripts/train_hourly_capacity.py --holdout-sites 7,19   # กำหนดเอง
"""

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

sys.stdout.reconfigure(encoding="utf-8")  # กัน console Windows ที่เป็น cp874

# ต้องตรงกับ FEATURES ใน prepare_unisolar.py (§19 ข้อ 7)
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
RANDOM_STATE = 42
CSV_NAME = "hourly_unisolar.csv"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train capacity-aware hourly model, evaluate on unseen sites (holdout)"
    )
    parser.add_argument("--input", required=True, help="โฟลเดอร์ที่มี hourly_unisolar.csv")
    parser.add_argument("--output", required=True, help="โฟลเดอร์ artifacts")
    parser.add_argument("--holdout-sites", default="",
                        help="SiteKey ที่แยกไว้ทดสอบระบบไม่เคยเห็น เช่น 7,19 (default: ถ้ามี >=4 sites จะเลือกให้เอง)")
    return parser.parse_args()


def pick_holdout_sites(df: pd.DataFrame, n: int) -> list[int]:
    """เลือก holdout site แบบครอบคลุมช่วงขนาด: เล็กสุด + ใหญ่สุด + กลาง"""
    by_cap = df.groupby("SiteKey")["capacity_kwp"].first().sort_values()
    keys = by_cap.index.tolist()
    picks = [keys[0], keys[-1]]
    if n >= 3:
        picks.append(keys[len(keys) // 2])
    if n >= 4:
        picks.append(keys[len(keys) // 4])
    return sorted(set(int(k) for k in picks[:n]))


def metrics(y_true, y_pred) -> dict:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    return {"mae_kw": round(mae, 2), "rmse_kw": round(rmse, 2),
            "r2": round(float(r2_score(y_true, y_pred)), 4),
            "nmae": round(mae / float(np.mean(y_true)), 4)}


def time_split(df: pd.DataFrame, train_frac=0.6, val_frac=0.2):
    dates = pd.unique(pd.Series(sorted(df.index.date)))
    n_tr, n_val = int(len(dates) * train_frac), int(len(dates) * val_frac)
    return (df[df.index.date <= dates[n_tr - 1]],
            df[(df.index.date > dates[n_tr - 1]) & (df.index.date <= dates[n_tr + n_val - 1])],
            df[df.index.date > dates[n_tr + n_val - 1]])


def main() -> None:
    args = parse_args()
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(Path(args.input) / CSV_NAME, parse_dates=["ts"]).set_index("ts")

    all_sites = sorted(int(s) for s in df["SiteKey"].unique())
    if args.holdout_sites:
        holdout = [int(s) for s in args.holdout_sites.split(",") if s.strip()]
    elif len(all_sites) >= 4:
        holdout = pick_holdout_sites(df, max(2, len(all_sites) // 5))
    else:
        holdout = []
    train_all = df[~df["SiteKey"].isin(holdout)]
    print(f"sites ทั้งหมด {len(all_sites)} | holdout (ไม่เคยฝึก): {holdout} | "
          f"train sites: {[s for s in all_sites if s not in holdout]}")
    print(f"kWp ช่วงฝึก: {train_all['capacity_kwp'].min():.1f}-{train_all['capacity_kwp'].max():.1f}")

    train, val, test = time_split(train_all)
    print(f"split ตามเวลา: train {len(train)} | val {len(val)} | test {len(test)} แถว")

    # baseline: climatology — ค่าเฉลี่ยรายชั่วโมงของ site เดียวกันใน train
    # (site holdout ที่ไม่เคยเห็น: ใช้ site ที่ขนาด kWp ใกล้เคียงที่สุดใน train)
    def baseline_predict(part: pd.DataFrame) -> np.ndarray:
        cap_of = train.groupby("SiteKey")["capacity_kwp"].first()
        hourly = train.assign(_h=train.index.hour).groupby(["SiteKey", "_h"])[LABEL].mean()
        global_mean = float(train[LABEL].mean())
        out = []
        for sk, h in zip(part["SiteKey"], part.index.hour):
            if (sk, h) in hourly.index:
                out.append(hourly.loc[(sk, h)])
            else:
                near = (cap_of - cap_of.get(sk, cap_of.iloc[0])).abs().idxmin()
                out.append(hourly.get((near, h), global_mean))
        return np.asarray(out, dtype=float)

    val_mae_base = mean_absolute_error(val[LABEL], baseline_predict(val))

    grids = {
        "random_forest": [
            {"n_estimators": 300, "max_depth": d, "min_samples_leaf": l,
             "random_state": RANDOM_STATE, "n_jobs": -1}
            for d in (None, 14) for l in (1, 3)
        ],
        "xgboost": [
            {"n_estimators": n, "max_depth": md, "learning_rate": lr,
             "random_state": RANDOM_STATE, "n_jobs": -1, "verbosity": 0}
            for n in (300, 600) for md in (4, 6) for lr in (0.05, 0.1)
        ],
    }
    best_params: dict = {}
    for name, grid in grids.items():
        best = None
        for params in grid:
            model = (RandomForestRegressor(**params) if name == "random_forest"
                     else XGBRegressor(**params))
            model.fit(train[FEATURES], train[LABEL])
            mae = mean_absolute_error(val[LABEL], model.predict(val[FEATURES]))
            if best is None or mae < best[0]:
                best = (mae, params)
        best_params[name] = best[1]
        print(f"{name}: best {best[1]} (val MAE {best[0]:.1f} kW)")
    print(f"baseline (climatology) val MAE = {val_mae_base:.1f} kW")

    fitted = {
        "random_forest": RandomForestRegressor(**best_params["random_forest"]).fit(train[FEATURES], train[LABEL]),
        "xgboost": XGBRegressor(**best_params["xgboost"]).fit(train[FEATURES], train[LABEL]),
    }
    test_parts = {"test_all": test}
    if holdout:
        # ระบบไม่เคยฝึกถูกตัดออกจาก train/test ทั้งชุด — ประเมินในช่วงวัน test เดียวกัน
        unseen = df[df["SiteKey"].isin(holdout)]
        test_parts["test_unseen_sites"] = unseen[unseen.index.isin(test.index)]

    results = {}
    for name, model in fitted.items():
        entry = {}
        for label, part in test_parts.items():
            if len(part) == 0:
                continue
            pred = np.clip(model.predict(part[FEATURES]), 0.0, None)
            entry[label] = metrics(part[LABEL], pred)
            # แยกต่อ site + normalized ต่อขนาดระบบ (§6.2 ข้อ 9)
            for sk, grp in part.groupby("SiteKey"):
                p = np.clip(model.predict(grp[FEATURES]), 0.0, None)
                m = metrics(grp[LABEL], p)
                m["nmae_per_kwp"] = round(m["mae_kw"] / float(grp["capacity_kwp"].iloc[0]), 5)
                entry[f"{label}_site_{int(sk)}"] = m
        results[name] = entry
        print(f"\n[{name}] {json.dumps({k: v for k, v in entry.items() if 'site_' not in k}, ensure_ascii=False)}")

    val_scores = {n: mean_absolute_error(val[LABEL], m.predict(val[FEATURES])) for n, m in fitted.items()}
    best_name = min(val_scores, key=val_scores.get)
    print(f"\n✓ เลือกโมเดล: {best_name} (val MAE {val_scores[best_name]:.1f} kW)")

    model_version = f"{best_name.replace('_', '-')}-cap-v1"
    artifact = {
        "model": fitted[best_name],
        "model_name": best_name,
        "model_version": model_version,
        "feature_names": FEATURES,
        "metadata": {
            "target": LABEL,
            "target_unit": "kW (กำลังผลิตเฉลี่ยรายชั่วโมงระดับระบบ)",
            "capacity_feature": True,
            "trained_capacity_kwp_range": [float(train_all["capacity_kwp"].min()),
                                           float(train_all["capacity_kwp"].max())],
            "supported_capacity_kwp_note": (
                "รับ kWp ได้เฉพาะช่วงที่ฝึก — API ต้อง validate ว่าอยู่ใน "
                "trained_capacity_kwp_range (§6.3: ทดสอบกับระบบไม่เคยเห็นแล้ว แต่ห้ามอ้างนอกช่วง)"
            ),
            "holdout_sites": holdout,
            "label_definition": "mean ของ generation 15-min ภายในชั่วโมง (ข้อมูลวัดจริง UNISOLAR)",
            "timezone_train": "local เวลา Victoria ประเทศออสเตรเลีย (offset คงที่ UTC+10, ไม่จัดการ DST)",
            "weather_source_train": "UNISOLAR weather station + satellite GHI (hourly, campus-level)",
            "weather_source_inference": "Open-Meteo (ghi=shortwave_radiation, cloud_cover, temp, rh, wind)",
            "provenance": {
                "dataset": "UNISOLAR — La Trobe University, Australia",
                "license": "CC BY-NC-SA 4.0 (เพื่อการศึกษา ไม่เชิงพาณิชย์)",
                "source": "https://www.kaggle.com/datasets/cdaclab/unisolar",
            },
            "limitations": [
                "ฝึกจากข้อมูลออสเตรเลีย — ยังไม่ยืนยันความแม่นยำกับระบบจริงในไทย (§6.3)",
                "offset เวลา UTC+10 คงที่ ไม่จัดการ DST",
                "GHI/weather ระดับ campus ใช้ร่วมทุก site ใน campus เดียวกัน",
            ],
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "library_versions": {
                "python": platform.python_version(),
                "scikit-learn": __import__("sklearn").__version__,
                "xgboost": __import__("xgboost").__version__,
                "joblib": joblib.__version__,
                "pandas": pd.__version__,
            },
        },
    }
    path = out_dir / "hourly_capacity_model.joblib"
    joblib.dump(artifact, path)
    (out_dir / "feature_schema_capacity.json").write_text(
        json.dumps(FEATURES, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "task": "hourly_power_kw_capacity_feature",
        "model_version": model_version,
        "selected_model": best_name,
        "validation_mae": {k: round(float(v), 2) for k, v in val_scores.items()},
        "baseline_val_mae_kw": round(float(val_mae_base), 2),
        "features": FEATURES,
        "holdout_sites": holdout,
        "results": results,
        "generated_at": artifact["metadata"]["trained_at"],
    }
    (out_dir / "evaluation_report_capacity.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ บันทึก {path}, feature_schema_capacity.json, evaluation_report_capacity.json")


if __name__ == "__main__":
    main()

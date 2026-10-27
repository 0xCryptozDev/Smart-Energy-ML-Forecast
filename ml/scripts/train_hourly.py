"""Train hourly power (kW) models: Random Forest vs XGBoost.

ฝึกโมเดลกำลังผลิตรายชั่วโมงจากชุดข้อมูลจาก prepare_data.py
อ้างอิง: Project.md §6.1, §6.2 (ข้อ 7-11) และ Project-Roles.md §3 (A3-A4)

การใช้งาน:
    python ml/scripts/train_hourly.py --input data/processed --output ml/artifacts

Output (ใน --output):
    hourly_model.joblib     — artifact ของโมเดลที่ดีที่สุด (โครงสร้างตาม backend/app/ml/model_loader.py)
    feature_schema.json     — ลำดับ feature ณ ตอน train (§19 ข้อ 2)
    evaluation_report.json  — ผลประเมินทุกโมเดล (สำหรับ /api/v1/models/metrics)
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

# ต้องตรงกับ FEATURES ใน prepare_data.py ทุกตัวอักษร (§19 ข้อ 7)
FEATURES = [
    "shortwave_radiation_wm2",
    "temperature_2m_c",
    "hour_sin",
    "hour_cos",
    "day_sin",
    "day_cos",
]
LABEL = "ac_sum_kw"
RANDOM_STATE = 42


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Train hourly power models with time-based split, save artifacts"
    )
    parser.add_argument("--input", required=True, help="path ชุดข้อมูล hourly (data/processed)")
    parser.add_argument("--output", required=True, help="path โฟลเดอร์ artifacts")
    parser.add_argument("--min-reporting", type=float, default=1.0,
                        help="กรองชั่วโมงที่ frac_inverters_reporting ต่ำกว่าค่านี้ทิ้ง (default: 1.0 = ครบทุก inverter)")
    return parser.parse_args()


def time_based_split(df: pd.DataFrame, train_frac=0.6, val_frac=0.2):
    """แบ่ง train/val/test ตามลำดับวัน ห้ามสุ่มข้ามช่วง (§6.2 ข้อ 7, §19 ข้อ 4)"""
    dates = pd.unique(pd.Series(sorted(df.index.date)))
    n_train = int(len(dates) * train_frac)
    n_val = int(len(dates) * val_frac)
    return (
        df[df.index.date <= dates[n_train - 1]],
        df[(df.index.date > dates[n_train - 1]) & (df.index.date <= dates[n_train + n_val - 1])],
        df[df.index.date > dates[n_train + n_val - 1]],
    )


def metrics(y_true, y_pred) -> dict:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    return {
        "mae_kw": round(mae, 2),
        "rmse_kw": round(rmse, 2),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        # normalized MAE เทียบข้าม plant/ขนาดระบบได้ (§6.2 ข้อ 9)
        "nmae": round(mae / float(np.mean(y_true)), 4),
    }


def baseline_climatology(train: pd.DataFrame, X: pd.DataFrame) -> np.ndarray:
    """baseline อนุณาคม: ค่าเฉลี่ยกำลังผลิตของแต่ละชั่วโมงจาก train (§18 ข้อสุดท้าย)"""
    hour_mean = train.assign(_h=train.index.hour).groupby("_h")[LABEL].mean()
    return hour_mean.reindex(X.index.hour).to_numpy()


def grid_search(model_factory, param_grid, splits):
    """ลองทุกคอมบิบันทึกบน validation เท่านั้น (§6.2 ข้อ 8) — คืน (best params, val MAE)"""
    X_tr, y_tr, X_val, y_val = splits
    best: dict | None = None
    for params in param_grid:
        model = model_factory(params)
        model.fit(X_tr, y_tr)
        val_mae = mean_absolute_error(y_val, model.predict(X_val))
        if best is None or val_mae < best["val_mae"]:
            best = {"params": params, "val_mae": float(val_mae)}
    return best


def main() -> None:
    args = parse_args()
    csv_path = Path(args.input) / "hourly_kaggle.csv"
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(csv_path, parse_dates=["timestamp_ist"]).set_index("timestamp_ist")
    before = len(df)
    df = df[df["frac_inverters_reporting"] >= args.min_reporting]
    print(f"โหลด {before} แถว -> กรอง frac_inverters_reporting >= {args.min_reporting} "
          f"เหลือ {len(df)} แถว ({df['plant_id'].nunique()} plants)")

    train, val, test = time_based_split(df)
    print(f"แบ่งตามเวลา: train {len(train)} (ถึง {train.index.max()}) | "
          f"val {len(val)} (ถึง {val.index.max()}) | test {len(test)} แถว")

    splits = (train[FEATURES], train[LABEL], val[FEATURES], val[LABEL])

    # ---- baseline (§18: กำหนดตัวชี้วัดก่อนปรับปรุงโมเดล) ----
    baseline_mae = mean_absolute_error(val[LABEL], baseline_climatology(train, val[FEATURES]))
    print(f"\nBaseline (climatology) val MAE = {baseline_mae:.1f} kW")

    # ---- ปรับ hyperparameters บน validation เท่านั้น (§6.2 ข้อ 8) ----
    candidates = {"random_forest": [], "xgboost": []}
    rf_grid = [
        {"n_estimators": 300, "max_depth": d, "min_samples_leaf": l, "random_state": RANDOM_STATE, "n_jobs": -1}
        for d in (None, 12) for l in (1, 3)
    ]
    xgb_grid = [
        {"n_estimators": n, "max_depth": md, "learning_rate": lr,
         "random_state": RANDOM_STATE, "n_jobs": -1, "verbosity": 0}
        for n in (300, 600) for md in (4, 6) for lr in (0.05, 0.1)
    ]
    for name, factory, grid in (
        ("random_forest", lambda p: RandomForestRegressor(**p), rf_grid),
        ("xgboost", lambda p: XGBRegressor(**p), xgb_grid),
    ):
        best = grid_search(factory, grid, splits)
        candidates[name] = best["params"]
        print(f"{name}: best params {best['params']} (val MAE {best['val_mae']:.1f} kW)")

    # ---- ประเมินบน test set ที่ยังไม่เคยเห็น (§6.2 ข้อ 9-10) ----
    fitted = {"baseline_climatology": None}
    fitted["random_forest"] = RandomForestRegressor(**candidates["random_forest"]).fit(train[FEATURES], train[LABEL])
    fitted["xgboost"] = XGBRegressor(**candidates["xgboost"]).fit(train[FEATURES], train[LABEL])

    results: dict = {}
    for name, model in fitted.items():
        pred = baseline_climatology(train, test[FEATURES]) if model is None else model.predict(test[FEATURES])
        entry = {"test": metrics(test[LABEL], pred)}
        # แยกผลต่อ plant (generalization ข้ามโรง §6.2 ข้อ 7)
        for pid, grp in test.groupby("plant_id"):
            mask = (test["plant_id"] == pid).to_numpy()
            entry[f"test_plant_{pid}"] = metrics(grp[LABEL], pred[mask])
        # error ตามช่วงเวลา + ตรวจค่ากลางคืน (§6.2 ข้อ 10)
        hour = test.index.hour
        day_mask = (hour >= 7) & (hour <= 17)
        entry["test_night"] = metrics(test[LABEL][~day_mask], pred[~day_mask])
        entry["night_max_pred_kw"] = round(float(np.max(pred[~day_mask])), 2)
        results[name] = entry
        print(f"\n[{name}] test: {entry['test']} | night: {entry['test_night']} | night max pred {entry['night_max_pred_kw']} kW")
        for key, m in entry.items():
            if key.startswith("test_plant_"):
                print(f"    {key}: {m}")

    # ---- เลือกโมเดลจาก validation MAE (§6.2 ข้อ 11) ----
    val_scores = {n: mean_absolute_error(val[LABEL], m.predict(val[FEATURES]))
                  for n, m in fitted.items() if m is not None}
    val_scores["baseline_climatology"] = baseline_mae
    best_name = min(val_scores, key=val_scores.get)
    if best_name == "baseline_climatology":
        raise SystemExit("โมเดล ML แพ้ baseline ทุกตัว — ไม่บันทึก artifact ให้ใช้ baseline แทน (ห้ามฝ่ากติกา ML-Only)")
    print(f"\n✓ เลือกโมเดล: {best_name} (val MAE {val_scores[best_name]:.1f} kW)")

    # ---- บันทึก artifact + schema + รายงาน (A4, §6.2 ข้อ 11) ----
    model_version = f"{best_name.replace('_', '-')}-v1"
    artifact = {
        "model": fitted[best_name],
        "model_name": best_name,
        "model_version": model_version,
        "feature_names": FEATURES,
        "metadata": {
            "target": LABEL,
            "target_unit": "kW (กำลังผลิตเฉลี่ยรายชั่วโมงระดับ plant)",
            "label_definition": "mean ของ sum(AC_POWER) ราย 15-min ภายในชั่วโมง (ที่มา: ข้อมูลวัดจริง Kaggle)",
            "irradiance_unit": "W/m² (Kaggle IRRADIATION kW/m² × 1000 ให้ตรงหน่วย Open-Meteo shortwave_radiation)",
            "timezone_train": "naive IST (Asia/Kolkata) — inference ให้ backend ส่ง feature เวลาท้องถิ่นของจุดพยากรณ์",
            "weather_source_train": "Kaggle plant sensor (2 โรง อินเดีย 2020-05-15..2020-06-17)",
            "weather_source_inference": "Open-Meteo",
            "train_rows": int(len(train)), "val_rows": int(len(val)), "test_rows": int(len(test)),
            "min_inverters_reporting": args.min_reporting,
            "capacity_limitation": (
                "ข้อมูลฝึกไม่มีกำลังติดตั้ง (nameplate) และมีเพียง 2 ขนาดที่ใกล้กัน — "
                "โมเดลทำนายสเกลโรงอ้างอิงเท่านั้น ห้ามคูณสเกล kWp (§6.3, §19 ข้อ 8) · "
                "backend validate ให้ system_capacity_kwp อยู่ใน supported_capacity_kwp เท่านั้น "
                "(นอกรายการตอบ 422)"
            ),
            # ค่าเดียวที่ป้องกันได้ตามหลักฐาน: กำลังผลิตสูงสุดรายชั่วโมงที่วัดได้จริง
            # ของแต่ละโรงอ้างอิง (ไม่ใช่ nameplate kWp) — ตัวเลขจาก data/processed/hourly_kaggle.csv
            "supported_capacity_kwp": [23616, 27326],
            "capacity_basis": (
                "[23616 = peak รายชั่วโมงของ Plant 2, 27326 = ของ Plant 1] — "
                "คือสเกลผลลัพธ์ของโมเดล ไม่ใช่ขนาดติดตั้งจริง; "
                "ค่าระดับบ้านเรือน (3-100 kWp) ยังให้บริการไม่ได้จนกว่าจะมีข้อมูลฝึกหลายขนาด"
            ),
            "disclaimer": (
                "ค่าพยากรณ์มาจากการจำลองด้วยโมเดล ML ที่ฝึกจากข้อมูลโรงไฟฟ้าในประเทศอินเดีย "
                "ไม่ได้มีการตรวจสอบในโรงไฟฟ้าจริงในประเทศไทย "
                "ซึ่งไม่ควรนำข้อมูลนี้ไประบุขนาดระบบ kWp ที่แท้จริงได้"
            ),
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
    artifact_path = out_dir / "hourly_model.joblib"
    joblib.dump(artifact, artifact_path)
    (out_dir / "feature_schema.json").write_text(
        json.dumps(FEATURES, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "task": "hourly_power_kw",
        "model_version": model_version,
        "selected_model": best_name,
        "validation_mae": {k: round(v, 2) for k, v in val_scores.items()},
        "features": FEATURES,
        "split": "time-based 60/20/20 ตามวัน (ไม่สุ่ม)",
        "results": results,
        "dataset": {"rows": int(len(df)), "plants": sorted(int(p) for p in df["plant_id"].unique())},
        "generated_at": artifact["metadata"]["trained_at"],
    }
    (out_dir / "evaluation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ บันทึก {artifact_path}, feature_schema.json, evaluation_report.json ที่ {out_dir}")


if __name__ == "__main__":
    main()

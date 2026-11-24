"""Train hourly and daily residential PV models from measured NREL PVDAQ data."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.ml.capacity_scaled_model import CapacityScaledRegressor


HOURLY_FEATURES = ["ghi_wm2", "capacity_kwp", "hour_sin", "hour_cos", "day_sin", "day_cos"]
DAILY_FEATURES = ["ghi_daylight_mean_wm2", "ghi_daylight_max_wm2", "capacity_kwp", "day_sin", "day_cos"]
HOLDOUT_SYSTEM = 33


def score(actual: pd.Series, predicted: np.ndarray, unit: str) -> dict:
    mae = float(mean_absolute_error(actual, predicted))
    return {
        f"mae_{unit}": round(mae, 4),
        f"rmse_{unit}": round(float(np.sqrt(mean_squared_error(actual, predicted))), 4),
        "r2": round(float(r2_score(actual, predicted)), 4),
        "nmae": round(mae / max(float(actual.mean()), 1e-9), 4),
        "rows": len(actual),
    }


def split_dates(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    dates = sorted(frame.ts.dt.date.unique())
    first, second = int(len(dates) * .6), int(len(dates) * .8)
    return (
        frame[frame.ts.dt.date.isin(dates[:first])],
        frame[frame.ts.dt.date.isin(dates[first:second])],
        frame[frame.ts.dt.date.isin(dates[second:])],
    )


def daily_frame(hourly: pd.DataFrame) -> pd.DataFrame:
    source = hourly.copy()
    source["date"] = source.ts.dt.floor("D")
    source = source[(source.ts.dt.hour >= 5) & (source.ts.dt.hour <= 20)]
    rows = []
    for (system_id, date), group in source.groupby(["system_id", "date"]):
        if len(group) < 10:
            continue
        angle = 2 * np.pi * pd.Timestamp(date).day_of_year / 365.25
        rows.append({
            "system_id": int(system_id), "ts": pd.Timestamp(date),
            "capacity_kwp": float(group.capacity_kwp.iloc[0]),
            "ghi_daylight_mean_wm2": float(group.ghi_wm2.mean()),
            "ghi_daylight_max_wm2": float(group.ghi_wm2.max()),
            "day_sin": float(np.sin(angle)), "day_cos": float(np.cos(angle)),
            # Hourly values are measured mean kW; their one-hour sum is measured kWh/day.
            "energy_kwh": float(group.power_kw.sum()),
        })
    return pd.DataFrame(rows)


def candidate_estimators() -> dict[str, list[tuple[object, dict]]]:
    """Return a compact, reproducible benchmark beyond RF/XGBoost.

    Each candidate is tuned only on the validation period.  The test and unseen
    system sets stay untouched until the winning hyperparameters are frozen.
    """
    return {
        "ridge": [
            (Ridge(alpha=alpha), {"alpha": alpha}) for alpha in (0.1, 1.0, 10.0)
        ],
        "random_forest": [
            (
                RandomForestRegressor(
                    n_estimators=300,
                    max_depth=depth,
                    min_samples_leaf=leaf,
                    random_state=42,
                    n_jobs=-1,
                ),
                {"n_estimators": 300, "max_depth": depth, "min_samples_leaf": leaf},
            )
            for depth in (10, 16)
            for leaf in (1, 3)
        ],
        "extra_trees": [
            (
                ExtraTreesRegressor(
                    n_estimators=300,
                    max_depth=depth,
                    min_samples_leaf=leaf,
                    random_state=42,
                    n_jobs=-1,
                ),
                {"n_estimators": 300, "max_depth": depth, "min_samples_leaf": leaf},
            )
            for depth in (12, None)
            for leaf in (1, 3)
        ],
        "gradient_boosting": [
            (
                GradientBoostingRegressor(
                    n_estimators=250,
                    max_depth=depth,
                    learning_rate=rate,
                    random_state=42,
                    loss="huber",
                ),
                {"n_estimators": 250, "max_depth": depth, "learning_rate": rate, "loss": "huber"},
            )
            for depth in (2, 3)
            for rate in (0.03, 0.06)
        ],
        "hist_gradient_boosting": [
            (
                HistGradientBoostingRegressor(
                    max_iter=300,
                    max_leaf_nodes=leaves,
                    learning_rate=rate,
                    l2_regularization=1.0,
                    random_state=42,
                ),
                {"max_iter": 300, "max_leaf_nodes": leaves, "learning_rate": rate},
            )
            for leaves in (15, 31)
            for rate in (0.04, 0.08)
        ],
        "xgboost": [
            (
                XGBRegressor(
                    n_estimators=count,
                    max_depth=depth,
                    learning_rate=0.05,
                    subsample=0.9,
                    colsample_bytree=0.9,
                    random_state=42,
                    n_jobs=-1,
                    objective="reg:squarederror",
                ),
                {"n_estimators": count, "max_depth": depth, "learning_rate": 0.05},
            )
            for count in (300, 500)
            for depth in (3, 5)
        ],
    }


def fit_and_evaluate(
    frame: pd.DataFrame, features: list[str], label: str, unit: str
) -> tuple[object, dict]:
    development = frame[frame.system_id != HOLDOUT_SYSTEM].copy()
    unseen = frame[frame.system_id == HOLDOUT_SYSTEM].copy()
    train, validation, test = split_dates(development)
    normalized_label = train[label] / train["capacity_kwp"]
    fitted: dict[str, tuple[float, CapacityScaledRegressor, dict]] = {}
    for name, candidates in candidate_estimators().items():
        best: tuple[float, CapacityScaledRegressor, dict] | None = None
        for estimator, params in candidates:
            estimator.fit(train[features], normalized_label)
            model = CapacityScaledRegressor(
                estimator,
                max_yield_per_kwp=1.0 if unit == "kw" else None,
            )
            loss = float(
                mean_absolute_error(validation[label], model.predict(validation[features]))
            )
            if best is None or loss < best[0]:
                best = (loss, model, params)
        assert best is not None
        fitted[name] = best

    selected = min(fitted, key=lambda name: fitted[name][0])
    selected_model = fitted[selected][1]
    candidate_results = {}
    for name, (validation_mae, model, params) in fitted.items():
        candidate_results[name] = {
            "validation_mae": round(validation_mae, 4),
            "parameters": params,
            "test": score(test[label], model.predict(test[features]), unit),
            "unseen_system": score(unseen[label], model.predict(unseen[features]), unit),
        }
    report = {
        "selected_model": selected,
        "validation_mae": round(float(fitted[selected][0]), 4),
        "parameters": fitted[selected][2],
        "test": candidate_results[selected]["test"],
        "unseen_system": candidate_results[selected]["unseen_system"],
        "holdout_system_id": HOLDOUT_SYSTEM,
        "candidates": candidate_results,
    }
    return selected_model, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    hourly = pd.read_csv(args.input, parse_dates=["ts"]).dropna()
    daily = daily_frame(hourly)
    hourly_model, hourly_report = fit_and_evaluate(hourly, HOURLY_FEATURES, "power_kw", "kw")
    daily_model, daily_report = fit_and_evaluate(daily, DAILY_FEATURES, "energy_kwh", "kwh")
    created = datetime.now(timezone.utc).isoformat()
    capacity_range = [float(hourly.capacity_kwp.min()), float(hourly.capacity_kwp.max())]
    common_metadata = {
        "capacity_feature": True,
        "trained_capacity_kwp_range": capacity_range,
        "recommended_capacity_kwp": 3.0,
        "residential_model": True,
        "holdout_sites": [HOLDOUT_SYSTEM],
        "provenance": {
            "dataset": "NREL PVDAQ residential and small PV systems",
            "source": "https://data.openei.org/submissions/4568",
            "license": "CC BY 4.0",
        },
        "disclaimer": (
            "โมเดลสำหรับบ้านฝึกจากข้อมูลวัดจริงของระบบโซลาร์ขนาด 1–6 kWp ในสหรัฐฯ "
            "และทดสอบกับระบบที่ไม่อยู่ในชุดฝึก แต่ยังต้องเก็บข้อมูลบ้านในประเทศไทยเพื่อยืนยันความแม่นยำ"
        ),
        "limitations": [
            "ข้อมูลฝึกมาจากสหรัฐฯ ไม่ใช่ประเทศไทย",
            "ใช้ค่ารังสีบนระนาบแผงจาก PVDAQ เทียบกับ shortwave radiation ของพยากรณ์อากาศ",
            "รองรับเฉพาะ 1–6 kWp ตามช่วงข้อมูลวัดจริง ห้ามอ้างผลนอกช่วง",
            "ผลรายวันบน unseen site ยังมีความแปรปรวนสูง (ดู residential_evaluation_report.json)",
        ],
        "trained_at": created,
        "library_versions": {"python": platform.python_version(), "pandas": pd.__version__, "joblib": joblib.__version__},
    }
    args.output.mkdir(parents=True, exist_ok=True)
    joblib.dump({
        "model": hourly_model,
        "model_name": hourly_report["selected_model"],
        "model_version": f"residential-hourly-{hourly_report['selected_model']}-v2",
        "feature_names": HOURLY_FEATURES,
        "metadata": {**common_metadata, "target": "power_kw", "target_unit": "kW measured hourly mean"},
    }, args.output / "hourly_capacity_model.joblib")
    joblib.dump({
        "model": daily_model,
        "model_name": daily_report["selected_model"],
        "model_version": f"residential-daily-{daily_report['selected_model']}-v2",
        "feature_names": DAILY_FEATURES,
        "metadata": {**common_metadata, "target": "energy_kwh", "target_unit": "kWh/day from measured hourly power"},
    }, args.output / "daily_model.joblib")
    (args.output / "feature_schema_capacity.json").write_text(json.dumps(HOURLY_FEATURES, indent=2), encoding="utf-8")
    (args.output / "daily_feature_schema.json").write_text(json.dumps(DAILY_FEATURES, indent=2), encoding="utf-8")
    (args.output / "residential_evaluation_report.json").write_text(json.dumps({
        "model_scope": "residential", "capacity_kwp_range": capacity_range,
        "hourly": hourly_report, "daily": daily_report, "generated_at": created,
    }, indent=2), encoding="utf-8")
    print(json.dumps({"capacity_kwp_range": capacity_range, "hourly": hourly_report, "daily": daily_report}, indent=2))


if __name__ == "__main__":
    main()

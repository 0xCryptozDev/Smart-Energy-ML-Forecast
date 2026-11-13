"""Train a capacity-aware daily energy model from hourly UNISOLAR data.

The target is measured daily energy (kWh), calculated during dataset preparation
as the sum of 24 measured hourly mean-power values.  Inference still calls this
separate model directly; the backend never derives daily energy from its hourly
forecast.
"""

import argparse
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

FEATURES = [
    "ghi_daylight_mean_wm2",
    "ghi_daylight_max_wm2",
    "temperature_daylight_mean_c",
    "temperature_daylight_min_c",
    "temperature_daylight_max_c",
    "relative_humidity_daylight_mean_pct",
    "wind_speed_daylight_mean_kmh",
    "cloud_cover_daylight_mean_pct",
    "capacity_kwp",
    "day_sin",
    "day_cos",
]
LABEL = "energy_kwh"
RANDOM_STATE = 42


def metrics(actual: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(actual, predicted))
    rmse = float(np.sqrt(mean_squared_error(actual, predicted)))
    return {
        "mae": round(mae, 3),
        "rmse": round(rmse, 3),
        "r2": round(float(r2_score(actual, predicted)), 4),
        "nmae": round(mae / float(actual.mean()), 4),
    }


def build_daily_dataset(hourly: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sufficiently covered daylight site-days without target leakage.

    The upstream hourly preparation intentionally removes empty night rows.  A day
    is therefore eligible when it covers the core 08:00-17:00 production window
    with at least ten distinct hourly measurements.  Missing night rows represent
    zero production; missing core daylight coverage rejects the day.
    """
    hourly = hourly.copy()
    hourly["date"] = hourly.index.date
    rows: list[dict] = []
    for (site, date), group in hourly.groupby(["SiteKey", "date"], sort=True):
        hours = set(group.index.hour)
        if len(group) < 10 or min(hours) > 8 or max(hours) < 17:
            continue
        if group["capacity_kwp"].nunique() != 1:
            raise ValueError(f"capacity changes within site-day {site}/{date}")
        angle = 2 * np.pi * pd.Timestamp(date).day_of_year / 365.25
        rows.append(
            {
                "SiteKey": int(site),
                "date": pd.Timestamp(date),
                "ghi_daylight_mean_wm2": float(group["ghi_wm2"].mean()),
                "ghi_daylight_max_wm2": float(group["ghi_wm2"].max()),
                "temperature_daylight_mean_c": float(group["temperature_2m_c"].mean()),
                "temperature_daylight_min_c": float(group["temperature_2m_c"].min()),
                "temperature_daylight_max_c": float(group["temperature_2m_c"].max()),
                "relative_humidity_daylight_mean_pct": float(group["relative_humidity_pct"].mean()),
                "wind_speed_daylight_mean_kmh": float(group["wind_speed_kmh"].mean()),
                "cloud_cover_daylight_mean_pct": float(group["cloud_cover_pct"].mean()),
                "capacity_kwp": float(group["capacity_kwp"].iloc[0]),
                "day_sin": float(np.sin(angle)),
                "day_cos": float(np.cos(angle)),
                LABEL: float(group["power_kw"].sum()),
            }
        )
    daily = pd.DataFrame(rows).sort_values(["date", "SiteKey"]).reset_index(drop=True)
    if daily.empty or not np.isfinite(daily[[*FEATURES, LABEL]].to_numpy()).all():
        raise ValueError("no valid complete daily training rows")
    return daily


def pick_holdout_sites(frame: pd.DataFrame) -> list[int]:
    capacities = frame.groupby("SiteKey")["capacity_kwp"].first().sort_values()
    keys = capacities.index.tolist()
    count = max(2, len(keys) // 5)
    candidates = [keys[0], keys[-1], keys[len(keys) // 2], keys[len(keys) // 4]]
    return sorted({int(value) for value in candidates[:count]})


def time_split(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    dates = sorted(frame["date"].unique())
    train_end = int(len(dates) * 0.6)
    validation_end = train_end + int(len(dates) * 0.2)
    if train_end < 1 or validation_end >= len(dates):
        raise ValueError("not enough unique dates for a 60/20/20 time split")
    return (
        frame[frame.date.isin(dates[:train_end])].copy(),
        frame[frame.date.isin(dates[train_end:validation_end])].copy(),
        frame[frame.date.isin(dates[validation_end:])].copy(),
    )


def baseline(train: pd.DataFrame, frame: pd.DataFrame) -> np.ndarray:
    """Train-only average daily yield per kWp, scaled by the known capacity feature."""
    yield_per_kwp = float((train[LABEL] / train["capacity_kwp"]).mean())
    return frame["capacity_kwp"].to_numpy(dtype=float) * yield_per_kwp


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = args.input / "hourly_unisolar.csv" if args.input.is_dir() else args.input
    hourly = pd.read_csv(source, parse_dates=["ts"]).set_index("ts")
    daily = build_daily_dataset(hourly)
    holdout_sites = pick_holdout_sites(daily)
    development = daily[~daily.SiteKey.isin(holdout_sites)].copy()
    unseen = daily[daily.SiteKey.isin(holdout_sites)].copy()
    train, validation, test = time_split(development)
    test_start = test.date.min()
    unseen_test = unseen[unseen.date >= test_start].copy()

    grids = {
        "random_forest": [
            {"n_estimators": 300, "max_depth": depth, "min_samples_leaf": leaf,
             "random_state": RANDOM_STATE, "n_jobs": -1}
            for depth in (None, 14) for leaf in (1, 3)
        ],
        "xgboost": [
            {"n_estimators": count, "max_depth": depth, "learning_rate": rate,
             "random_state": RANDOM_STATE, "n_jobs": -1, "verbosity": 0,
             "objective": "reg:squarederror"}
            for count in (300, 600) for depth in (4, 6) for rate in (0.05, 0.1)
        ],
    }
    fitted: dict[str, object] = {}
    parameters: dict[str, dict] = {}
    validation_mae: dict[str, float] = {}
    for name, candidates in grids.items():
        best: tuple[float, object, dict] | None = None
        for params in candidates:
            model = (RandomForestRegressor(**params) if name == "random_forest"
                     else XGBRegressor(**params))
            model.fit(train[FEATURES], train[LABEL])
            score = float(mean_absolute_error(validation[LABEL], model.predict(validation[FEATURES])))
            if best is None or score < best[0]:
                best = (score, model, params)
        assert best is not None
        validation_mae[name], fitted[name], parameters[name] = best
        print(f"{name}: validation MAE {best[0]:.3f} kWh")

    selected = min(validation_mae, key=validation_mae.get)
    model = fitted[selected]
    results: dict[str, dict] = {}
    for name, candidate in fitted.items():
        results[name] = {
            "test": metrics(test[LABEL], np.clip(candidate.predict(test[FEATURES]), 0, None)),
            "test_unseen_sites": metrics(
                unseen_test[LABEL], np.clip(candidate.predict(unseen_test[FEATURES]), 0, None)
            ),
        }
    results["baseline_capacity_yield"] = {
        "test": metrics(test[LABEL], baseline(train, test)),
        "test_unseen_sites": metrics(unseen_test[LABEL], baseline(train, unseen_test)),
    }

    created = datetime.now(timezone.utc).isoformat()
    version = f"daily-{selected.replace('_', '-')}-capacity-v1"
    trained_range = [float(development.capacity_kwp.min()), float(development.capacity_kwp.max())]
    disclaimer = (
        "โมเดลรายชั่วโมงและรายวันฝึกจาก UNISOLAR ประเทศออสเตรเลียและรับขนาดระบบ kWp จริง "
        "ผ่านการทดสอบแบบแยกเวลาและระบบที่ไม่เคยฝึก แต่ยังไม่ยืนยันความแม่นยำกับระบบจริงในประเทศไทย"
    )
    metadata = {
        "target": LABEL,
        "target_unit": "kWh/day (sum of measured hourly mean power over the recorded production window)",
        "capacity_feature": True,
        "trained_capacity_kwp_range": trained_range,
        "holdout_sites": holdout_sites,
        "weather_source_train": "UNISOLAR measured campus weather and satellite GHI",
        "weather_source_inference": "Open-Meteo forecast weather",
        "daily_window_local": "05:00-20:00; training days require >=10 rows and coverage through 08:00-17:00",
        "provenance": {
            "dataset": "UNISOLAR — La Trobe University, Australia",
            "license": "CC BY-NC-SA 4.0 (education/non-commercial)",
            "source": "https://www.kaggle.com/datasets/cdaclab/unisolar",
        },
        "disclaimer": disclaimer,
        "trained_at": created,
        "library_versions": {
            "python": platform.python_version(),
            "scikit-learn": __import__("sklearn").__version__,
            "xgboost": __import__("xgboost").__version__,
            "pandas": pd.__version__,
            "joblib": joblib.__version__,
        },
        "split": {
            "train": {"rows": len(train), "dates": [str(train.date.min().date()), str(train.date.max().date())]},
            "validation": {"rows": len(validation), "dates": [str(validation.date.min().date()), str(validation.date.max().date())]},
            "test": {"rows": len(test), "dates": [str(test.date.min().date()), str(test.date.max().date())]},
        },
    }
    artifact = {
        "model": model,
        "model_name": selected,
        "model_version": version,
        "feature_names": FEATURES,
        "metadata": metadata,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, args.output / "daily_model.joblib")
    (args.output / "daily_feature_schema.json").write_text(
        json.dumps(FEATURES, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report = {
        "task": "daily_energy_kwh_capacity_feature",
        "selected_model": selected,
        "model_version": version,
        "validation_mae": {key: round(value, 3) for key, value in validation_mae.items()},
        "validation_baseline_mae": round(float(mean_absolute_error(validation[LABEL], baseline(train, validation))), 3),
        "test": {key: value["test"] for key, value in results.items()},
        "results": results,
        "parameters": parameters,
        "features": FEATURES,
        "holdout_sites": holdout_sites,
        "metadata": metadata,
        "dataset_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    (args.output / "daily_evaluation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"selected {selected}; test={results[selected]['test']}; unseen={results[selected]['test_unseen_sites']}")
    print(f"saved {args.output / 'daily_model.joblib'}")


if __name__ == "__main__":
    main()

"""B2: train daily kWh regressors; validation selects, future dates test.

Never uses hourly predictions or capacity scaling. The stored sklearn Pipeline
loads directly with backend/app/ml/model_loader.py in a fresh Python process.
"""

import argparse
import hashlib
import platform
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from prepare_daily import FEATURES, PLANTS, PREPROCESSING_VERSION, sha256, write_json
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

LABEL = "energy_kwh"
DISCLAIMER = (
    "ผลเป็นการประมาณเชิงทดลองจากโรงไฟฟ้าอ้างอิงในอินเดียเพียง 34 วัน "
    "การประเมินใช้ข้อมูลอากาศที่วัดจริงแทนพยากรณ์ที่ออกล่วงหน้า "
    "ยังไม่ยืนยันความแม่นยำในประเทศไทยหรือระบบตามขนาด kWp ที่ผู้ใช้กรอก "
    "ผลรายชั่วโมงและรายวันมาจากคนละโมเดลจึงอาจรวมกันไม่พอดี"
)


def time_split(data: pd.DataFrame):
    dates = sorted(data.date.unique())
    if len(dates) < 10:
        raise ValueError(
            "At least 10 unique dates required for time-based 60/20/20 split"
        )
    n_train, n_val = int(len(dates) * 0.6), int(len(dates) * 0.2)
    return tuple(
        data[data.date.isin(part)].copy()
        for part in (
            dates[:n_train],
            dates[n_train : n_train + n_val],
            dates[n_train + n_val :],
        )
    )


def baseline(train: pd.DataFrame, frame: pd.DataFrame) -> np.ndarray:
    """Train-only per-plant mean; evaluation reference, never a production fallback."""
    return frame.plant_id.map(train.groupby("plant_id")[LABEL].mean()).to_numpy(
        dtype=float
    )


def candidate_grids(small: bool = False):
    count = 12 if small else 200
    return {
        "random_forest": (
            RandomForestRegressor,
            [
                {
                    "n_estimators": count,
                    "max_depth": depth,
                    "min_samples_leaf": leaf,
                    "n_jobs": 1,
                    "random_state": 42,
                }
                for depth in ([4] if small else [None, 4])
                for leaf in ([1] if small else [1, 3])
            ],
        ),
        "xgboost": (
            XGBRegressor,
            [
                {
                    "n_estimators": n,
                    "max_depth": depth,
                    "learning_rate": 0.05,
                    "objective": "reg:squarederror",
                    "n_jobs": 1,
                    "random_state": 42,
                }
                for n in ([12] if small else [100, 300])
                for depth in ([2] if small else [2, 3])
            ],
        ),
    }


def train_daily_model(
    data: pd.DataFrame,
    output: Path,
    small_grid: bool = False,
    dataset_sha256: str | None = None,
) -> dict:
    data = data.sort_values(["date", "plant_id"]).reset_index(drop=True)
    values = data[[*FEATURES, LABEL]].to_numpy(dtype=float)
    if (
        not np.isfinite(values).all()
        or data[LABEL].lt(0).any()
        or data.duplicated(["date", "plant_id"]).any()
    ):
        raise ValueError(
            "Training requires unique plant-days, finite features and nonnegative labels"
        )
    parsed_dates = pd.to_datetime(data.date, format="%Y-%m-%d", errors="raise")
    if not parsed_dates.dt.strftime("%Y-%m-%d").equals(data.date):
        raise ValueError("Dates must be ISO YYYY-MM-DD")
    if (
        not data.plant_id.isin(PLANTS).all()
        or data.radiation_mean_wm2.lt(0).any()
        or data.radiation_max_wm2.lt(0).any()
    ):
        raise ValueError("Unknown plant or negative radiation")
    train, val, test = time_split(data)
    if not set(val.plant_id).union(test.plant_id).issubset(set(train.plant_id)):
        raise ValueError("Each evaluation plant must exist in training")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    from evaluate_models import regression_metrics

    scores: dict[str, float] = {}
    models, parameters = {}, {}
    for name, (factory, grid) in candidate_grids(small_grid).items():
        best_score = float("inf")
        for params in grid:
            pipeline = Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("regressor", factory(**params)),
                ]
            )
            pipeline.fit(train[FEATURES], train[LABEL])
            score = float(
                mean_absolute_error(val[LABEL], pipeline.predict(val[FEATURES]))
            )
            if score < best_score:
                best_score, models[name], parameters[name] = score, pipeline, params
        scores[name] = best_score
    # Freeze the decision before touching test labels. Never refit on test.
    selected = min(scores, key=scores.__getitem__)
    val_baseline = float(mean_absolute_error(val[LABEL], baseline(train, val)))
    version = f"daily-{selected.replace('_', '-')}-v1"
    created = datetime.now(UTC).isoformat()
    metadata = {
        "target": LABEL,
        "target_unit": "kWh",
        "preprocessing_version": PREPROCESSING_VERSION,
        "dataset_sha256": dataset_sha256
        or hashlib.sha256(data.to_csv(index=False).encode()).hexdigest(),
        "label_definition": "Measured AC_POWER (A1 kW assumption) integrated over 96 complete 15-min slots",
        "timezone_train": "Asia/Kolkata",
        "inference_timezone": "local civil timezone of forecast location",
        "weather_source_train": "Kaggle observed sensors; perfect-weather proxy, not historical forecasts",
        "weather_source_inference": "Open-Meteo hourly shortwave_radiation (W/m2), temperature_2m (C)",
        "reference_plant_ids": sorted(int(p) for p in data.plant_id.unique()),
        "capacity_limitation": "Reference plant only; no known nameplate kWp, no scaling or household claims",
        "feature_availability": "Aggregate complete target-day WEATHER FORECAST issued before day start; never measured target-day power",
        "trained_at": created,
        "disclaimer": DISCLAIMER,
        "validation_beats_baseline": scores[selected] < val_baseline,
        "library_versions": {
            "python": platform.python_version(),
            "scikit-learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "pandas": pd.__version__,
            "joblib": joblib.__version__,
        },
        "split": {
            name: {"rows": len(frame), "dates": sorted(frame.date.unique().tolist())}
            for name, frame in (("train", train), ("validation", val), ("test", test))
        },
    }
    predictions = test[["date", "plant_id", LABEL, "radiation_mean_wm2"]].rename(
        columns={LABEL: "actual"}
    )
    predictions["baseline"] = baseline(train, test)
    results = {"baseline": regression_metrics(test[LABEL], predictions.baseline)}
    for name, model in models.items():
        predictions[name] = model.predict(test[FEATURES])
        results[name] = regression_metrics(test[LABEL], predictions[name])
        artifact = {
            "model": model,
            "model_name": name,
            "model_version": f"daily-{name.replace('_', '-')}-v1",
            "feature_names": FEATURES,
            "metadata": {**metadata, "parameters": parameters[name]},
        }
        joblib.dump(artifact, output / f"daily_{name}.joblib")
        if name == selected:
            joblib.dump(artifact, output / "daily_model.joblib")
    write_json(output / "daily_feature_schema.json", FEATURES)
    predictions.to_csv(output / "daily_test_predictions.csv", index=False)
    report = {
        "task": "daily_energy_kwh",
        "selected_model": selected,
        "model_version": version,
        "validation_mae": scores,
        "validation_baseline_mae": val_baseline,
        "test": results,
        "parameters": parameters,
        "metadata": metadata,
        "daily_artifact_sha256": sha256(output / "daily_model.joblib"),
    }
    write_json(output / "daily_evaluation_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    path = args.input / "daily_kaggle.csv" if args.input.is_dir() else args.input
    data = pd.read_csv(path)
    report = train_daily_model(data, args.output, dataset_sha256=sha256(path))
    report["dataset_sha256"] = sha256(path)
    write_json(args.output / "daily_evaluation_report.json", report)
    print(
        f"Selected {report['selected_model']}; test: {report['test'][report['selected_model']]}"
    )


if __name__ == "__main__":
    main()

"""Train the household solar investment model and benchmark six algorithms.

The generated scenario table is training evidence, not an inference fallback.
At runtime every annual-generation, saving and payback value comes directly
from the persisted model's ``predict()`` method.

Usage:
    python ml/scripts/train_investment.py \
      --locations backend/app/data/locations_th.json \
      --data-output data/processed/solar_investment_scenarios.csv \
      --output ml/artifacts
"""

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
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    ExtraTreesRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import Ridge
from sklearn.metrics import (
    accuracy_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)
from sklearn.multioutput import MultiOutputRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from app.ml.investment_model import InvestmentModel


FEATURES = [
    "latitude",
    "longitude",
    "capacity_kwp",
    "installation_cost_thb",
    "monthly_electricity_bill_thb",
    "electricity_rate_thb_per_kwh",
    "self_consumption_pct",
    "roof_shading_pct",
    "roof_orientation",
]
NUMERIC_FEATURES = FEATURES[:-1]
CATEGORICAL_FEATURES = ["roof_orientation"]
TARGETS = ["annual_generation_kwh", "annual_savings_thb", "payback_years"]
ORIENTATIONS = ["south", "east_west", "flat", "north"]
RANDOM_STATE = 42


def build_scenarios(locations: list[dict], scenarios_per_province: int = 120) -> pd.DataFrame:
    """Create reproducible, province-aware reference scenarios for model training.

    These labels deliberately live in the offline training pipeline.  They are
    never imported or executed by the production API.
    """
    rng = np.random.default_rng(RANDOM_STATE)
    rows: list[dict] = []
    orientation_factor = {"south": 1.0, "east_west": 0.94, "flat": 0.91, "north": 0.82}
    for location in locations:
        latitude = float(location["latitude"])
        longitude = float(location["longitude"])
        # Regional yield spans typical Thailand reference scenarios and gives
        # the learner a smooth geographic signal for unseen provinces.
        regional_yield = 1560 + (15.5 - latitude) * 12 - abs(longitude - 101.0) * 7
        for _ in range(scenarios_per_province):
            capacity = float(rng.uniform(1.0, 6.0))
            cost_per_kwp = float(rng.uniform(32_000, 58_000))
            installation_cost = capacity * cost_per_kwp + float(rng.uniform(5_000, 25_000))
            monthly_bill = float(rng.uniform(800, 12_000))
            tariff = float(rng.uniform(3.2, 6.5))
            self_consumption = float(rng.uniform(30, 95))
            shading = float(rng.uniform(0, 40))
            orientation = str(rng.choice(ORIENTATIONS, p=[0.3, 0.35, 0.25, 0.1]))

            annual_generation = (
                capacity
                * regional_yield
                * orientation_factor[orientation]
                * (1 - shading / 100)
                * float(rng.normal(1.0, 0.035))
            )
            annual_consumption = monthly_bill / tariff * 12
            usable_generation = min(
                annual_generation * self_consumption / 100,
                annual_consumption,
            )
            annual_savings = usable_generation * tariff * float(rng.normal(1.0, 0.025))
            payback_years = min(30.0, installation_cost / max(annual_savings, 1.0))
            rows.append(
                {
                    "province_code": str(location["province_code"]),
                    "province_name_th": str(location["province_name_th"]),
                    "latitude": latitude,
                    "longitude": longitude,
                    "capacity_kwp": capacity,
                    "installation_cost_thb": installation_cost,
                    "monthly_electricity_bill_thb": monthly_bill,
                    "electricity_rate_thb_per_kwh": tariff,
                    "self_consumption_pct": self_consumption,
                    "roof_shading_pct": shading,
                    "roof_orientation": orientation,
                    "annual_generation_kwh": annual_generation,
                    "annual_savings_thb": annual_savings,
                    "payback_years": payback_years,
                    "is_worthwhile": int(payback_years <= 12.0),
                }
            )
    return pd.DataFrame(rows)


def preprocessing() -> ColumnTransformer:
    return ColumnTransformer(
        [
            ("numeric", StandardScaler(), NUMERIC_FEATURES),
            ("orientation", OneHotEncoder(handle_unknown="error", sparse_output=False), CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def candidate_regressors() -> dict[str, object]:
    return {
        "ridge": MultiOutputRegressor(Ridge(alpha=1.0)),
        "random_forest": RandomForestRegressor(
            n_estimators=320, max_depth=18, min_samples_leaf=2,
            random_state=RANDOM_STATE, n_jobs=-1,
        ),
        "extra_trees": ExtraTreesRegressor(
            n_estimators=320, max_depth=None, min_samples_leaf=2,
            random_state=RANDOM_STATE, n_jobs=-1,
        ),
        "gradient_boosting": MultiOutputRegressor(
            GradientBoostingRegressor(
                n_estimators=280, max_depth=3, learning_rate=0.05,
                loss="huber", random_state=RANDOM_STATE,
            )
        ),
        "hist_gradient_boosting": MultiOutputRegressor(
            HistGradientBoostingRegressor(
                max_iter=320, max_leaf_nodes=31, learning_rate=0.06,
                l2_regularization=1.0, random_state=RANDOM_STATE,
            )
        ),
        "xgboost": MultiOutputRegressor(
            XGBRegressor(
                n_estimators=420, max_depth=4, learning_rate=0.05,
                subsample=0.9, colsample_bytree=0.9,
                objective="reg:squarederror", random_state=RANDOM_STATE, n_jobs=-1,
            )
        ),
    }


def regression_metrics(actual: pd.DataFrame, predicted: np.ndarray) -> dict:
    result = {}
    for index, target in enumerate(TARGETS):
        truth = actual[target].to_numpy(dtype=float)
        estimate = predicted[:, index]
        result[target] = {
            "mae": round(float(mean_absolute_error(truth, estimate)), 3),
            "rmse": round(float(np.sqrt(mean_squared_error(truth, estimate))), 3),
            "r2": round(float(r2_score(truth, estimate)), 4),
        }
    return result


def normalized_mae(actual: pd.DataFrame, predicted: np.ndarray) -> float:
    scores = []
    for index, target in enumerate(TARGETS):
        scale = max(float(actual[target].mean()), 1e-9)
        scores.append(float(mean_absolute_error(actual[target], predicted[:, index])) / scale)
    return float(np.mean(scores))


def split_by_province(frame: pd.DataFrame):
    codes = sorted(frame.province_code.unique())
    test_codes = set(codes[::7])
    validation_codes = set(codes[3::7]) - test_codes
    train = frame[~frame.province_code.isin(test_codes | validation_codes)].copy()
    validation = frame[frame.province_code.isin(validation_codes)].copy()
    test = frame[frame.province_code.isin(test_codes)].copy()
    return train, validation, test, sorted(validation_codes), sorted(test_codes)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--locations", type=Path, required=True)
    parser.add_argument("--data-output", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scenarios-per-province", type=int, default=120)
    args = parser.parse_args()

    locations = json.loads(args.locations.read_text(encoding="utf-8"))
    frame = build_scenarios(locations, args.scenarios_per_province)
    args.data_output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.data_output, index=False)
    train, validation, test, validation_codes, test_codes = split_by_province(frame)

    fitted: dict[str, Pipeline] = {}
    validation_scores: dict[str, float] = {}
    validation_metrics: dict[str, dict] = {}
    for name, estimator in candidate_regressors().items():
        pipeline = Pipeline([("preprocess", preprocessing()), ("regressor", estimator)])
        pipeline.fit(train[FEATURES], train[TARGETS])
        predicted = pipeline.predict(validation[FEATURES])
        fitted[name] = pipeline
        validation_scores[name] = normalized_mae(validation[TARGETS], predicted)
        validation_metrics[name] = regression_metrics(validation[TARGETS], predicted)
        print(f"{name}: validation normalized MAE={validation_scores[name]:.4f}")

    selected = min(validation_scores, key=validation_scores.get)
    classifier = Pipeline(
        [
            ("preprocess", preprocessing()),
            (
                "classifier",
                HistGradientBoostingClassifier(
                    max_iter=250, max_leaf_nodes=31, learning_rate=0.07,
                    l2_regularization=1.0, random_state=RANDOM_STATE,
                ),
            ),
        ]
    )
    classifier.fit(train[FEATURES], train["is_worthwhile"])
    probability = classifier.predict_proba(test[FEATURES])[:, 1]
    classification = {
        "accuracy": round(float(accuracy_score(test.is_worthwhile, probability >= 0.5)), 4),
        "roc_auc": round(float(roc_auc_score(test.is_worthwhile, probability)), 4),
    }

    test_results = {
        name: regression_metrics(test[TARGETS], model.predict(test[FEATURES]))
        for name, model in fitted.items()
    }
    created = datetime.now(timezone.utc).isoformat()
    model = InvestmentModel(fitted[selected], classifier)
    metadata = {
        "target_names": TARGETS,
        "target_units": ["kWh/year", "THB/year", "years"],
        "trained_capacity_kwp_range": [1.0, 6.0],
        "supported_orientations": ORIENTATIONS,
        "input_ranges": {
            "installation_cost_thb": [37000, 373000],
            "monthly_electricity_bill_thb": [800, 12000],
            "electricity_rate_thb_per_kwh": [3.2, 6.5],
            "self_consumption_pct": [30, 95],
            "roof_shading_pct": [0, 40],
        },
        "worthwhile_definition": "classifier training label: reference payback <= 12 years",
        "training_data": (
            "Reproducible Thailand province scenario dataset generated offline. "
            "It is not measured household financial history."
        ),
        "disclaimer": (
            "ผลความคุ้มทุนเป็นค่าประมาณจากโมเดลที่ฝึกด้วยสถานการณ์อ้างอิง ไม่ใช่ใบเสนอราคา "
            "หรือคำรับประกันผลตอบแทน ควรยืนยันกับค่าไฟจริง ใบเสนอราคาผู้ติดตั้ง และสภาพหลังคา"
        ),
        "trained_at": created,
        "library_versions": {
            "python": platform.python_version(),
            "scikit-learn": __import__("sklearn").__version__,
            "xgboost": __import__("xgboost").__version__,
            "pandas": pd.__version__,
            "joblib": joblib.__version__,
        },
    }
    artifact = {
        "model": model,
        "model_name": selected,
        "model_version": f"investment-{selected}-v1",
        "feature_names": FEATURES,
        "metadata": metadata,
    }
    args.output.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, args.output / "solar_investment_model.joblib")
    report = {
        "task": "residential_solar_investment",
        "selected_model": selected,
        "model_version": artifact["model_version"],
        "selection_metric": "mean normalized MAE across three targets on unseen validation provinces",
        "validation_province_codes": validation_codes,
        "test_province_codes": test_codes,
        "rows": {"train": len(train), "validation": len(validation), "test": len(test)},
        "validation_scores": {key: round(value, 5) for key, value in validation_scores.items()},
        "validation": validation_metrics,
        "test": test_results,
        "viability_classifier": classification,
        "features": FEATURES,
        "metadata": metadata,
    }
    (args.output / "investment_evaluation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"selected": selected, "classifier": classification}, indent=2))


if __name__ == "__main__":
    main()

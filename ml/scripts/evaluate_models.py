"""B3: reproducible hourly/daily holdout evidence, raw predictions and plots.

Re-evaluates A's saved hourly artifact and trains RF/XGB comparison candidates
without overwriting A's artifact or report. Candidate selection uses validation.
"""

import argparse
import itertools
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
from prepare_daily import sha256, write_json
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def regression_metrics(actual, predicted) -> dict:
    actual, predicted = (
        np.asarray(actual, dtype=float),
        np.asarray(predicted, dtype=float),
    )
    if (
        not len(actual)
        or not np.isfinite(actual).all()
        or not np.isfinite(predicted).all()
    ):
        raise ValueError("Metrics require nonempty finite values")
    mae = float(mean_absolute_error(actual, predicted))
    return {
        "rows": len(actual),
        "mae": mae,
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted))
        if len(actual) > 1 and np.var(actual) > 0
        else None,
        "nmae_mean": mae / float(actual.mean()) if actual.mean() > 0 else None,
    }


def segment_metrics(
    frame: pd.DataFrame, model: str, low_radiation_threshold: float
) -> dict:
    hour = pd.to_datetime(frame.timestamp_ist).dt.hour
    masks = {
        "morning": hour.between(6, 9),
        "midday": hour.between(10, 14),
        "evening": hour.between(15, 18),
        "night": ~hour.between(6, 18),
        "low_radiation_daylight_proxy": hour.between(6, 18)
        & frame.shortwave_radiation_wm2.le(low_radiation_threshold),
    }
    result = {}
    for name, mask in masks.items():
        group = frame[mask]
        result[name] = (
            regression_metrics(group.actual, group[model])
            if len(group)
            else {"rows": 0}
        )
        if len(group):
            result[name]["max_prediction"] = float(group[model].max())
            result[name]["min_prediction"] = float(group[model].min())
    return result


def plot_predictions(
    frame: pd.DataFrame, models: list[str], task: str, unit: str, path: Path
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), constrained_layout=True)
    for model in models:
        axes[0].scatter(frame.actual, frame[model], s=18, alpha=0.65, label=model)
    low, high = float(frame.actual.min()), float(frame.actual.max())
    axes[0].plot([low, high], [low, high], "k--", linewidth=1)
    axes[0].set(
        xlabel=f"Measured ({unit})",
        ylabel=f"Predicted ({unit})",
        title=f"{task}: untouched holdout",
    )
    axes[0].legend(fontsize=8)
    summary = [regression_metrics(frame.actual, frame[m])["mae"] for m in models]
    axes[1].bar(models, summary, color=["#64748b", "#14b8a6", "#f59e0b"][: len(models)])
    axes[1].set(ylabel=f"MAE ({unit})", title="Same task / same test rows")
    axes[1].tick_params(axis="x", labelrotation=15)
    fig.savefig(path, dpi=170)
    plt.close(fig)


def evaluate_hourly(
    processed: Path, artifacts: Path, output: Path
) -> tuple[dict, pd.DataFrame]:
    data = pd.read_csv(processed / "hourly_kaggle.csv")
    data["date"] = pd.to_datetime(data.timestamp_ist).dt.strftime("%Y-%m-%d")
    data = (
        data[data.frac_inverters_reporting.ge(1.0)]
        .sort_values("timestamp_ist", kind="stable")
        .reset_index(drop=True)
    )
    # Preserve A's original 60/20/20 day policy; B's complete-day filter differs.
    from train_daily import time_split

    train, val, test = time_split(data)
    artifact = joblib.load(artifacts / "hourly_model.joblib")
    features = artifact["feature_names"]
    hour_means = train.groupby(
        pd.to_datetime(train.timestamp_ist).dt.hour
    ).ac_sum_kw.mean()
    predictions = test[["timestamp_ist", "plant_id", "shortwave_radiation_wm2"]].copy()
    predictions["actual"] = test.ac_sum_kw
    predictions["baseline"] = pd.to_datetime(test.timestamp_ist).dt.hour.map(hour_means)
    val_scores, parameters = {}, {}
    grids = {
        "random_forest": (
            RandomForestRegressor,
            [
                {
                    "n_estimators": 300,
                    "max_depth": d,
                    "min_samples_leaf": leaf,
                    "random_state": 42,
                    "n_jobs": 1,
                }
                for d, leaf in itertools.product((None, 12), (1, 3))
            ],
        ),
        "xgboost": (
            XGBRegressor,
            [
                {
                    "n_estimators": n,
                    "max_depth": d,
                    "learning_rate": lr,
                    "random_state": 42,
                    "n_jobs": 1,
                    "verbosity": 0,
                }
                for n, d, lr in itertools.product((300, 600), (4, 6), (0.05, 0.1))
            ],
        ),
    }
    for name, (factory, grid) in grids.items():
        best, best_score = None, float("inf")
        for params in grid:
            model = factory(**params).fit(train[features], train.ac_sum_kw)
            score = float(
                mean_absolute_error(val.ac_sum_kw, model.predict(val[features]))
            )
            if score < best_score:
                best, best_score, parameters[name] = model, score, params
        val_scores[name] = best_score
        assert best is not None
        predictions[name] = best.predict(test[features])
    predictions["saved_hourly_artifact"] = artifact["model"].predict(test[features])
    radiation_threshold = float(
        train.loc[
            pd.to_datetime(train.timestamp_ist).dt.hour.between(6, 18),
            "shortwave_radiation_wm2",
        ].quantile(0.25)
    )
    names = ["baseline", "random_forest", "xgboost", "saved_hourly_artifact"]
    report = {
        "unit": "kW",
        "feature_names": features,
        "validation_mae": val_scores,
        "parameters": parameters,
        "test": {
            m: regression_metrics(predictions.actual, predictions[m]) for m in names
        },
        "segments": {
            m: segment_metrics(predictions, m, radiation_threshold) for m in names
        },
        "low_radiation_threshold_wm2_train_q25": radiation_threshold,
        "cloud_caveat": "Low radiation proxy only; cloud observations are absent and solar angle confounds this proxy",
        "split": {
            n: {"rows": len(f), "start": str(f.date.min()), "end": str(f.date.max())}
            for n, f in (("train", train), ("validation", val), ("test", test))
        },
        "per_plant": {
            str(int(p)): {m: regression_metrics(f.actual, f[m]) for m in names}
            for p, f in predictions.groupby("plant_id")
        },
        "artifact": {
            "model_version": artifact["model_version"],
            "sha256": sha256(artifacts / "hourly_model.joblib"),
        },
        "negative_predictions": {m: int(predictions[m].lt(0).sum()) for m in names},
        "limitation": "Original A hourly resampling may contain fewer than 4 measured slots/hour; not independent cross-plant validation",
    }
    predictions.to_csv(output / "hourly_test_predictions.csv", index=False)
    plot_predictions(
        predictions,
        names[:3],
        "Hourly power",
        "kW",
        output / "hourly_actual_vs_predicted.png",
    )
    return report, predictions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/processed"))
    parser.add_argument("--artifacts", type=Path, default=Path("ml/artifacts"))
    parser.add_argument("--output", type=Path, default=Path("docs/figures"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    hourly, _ = evaluate_hourly(args.input, args.artifacts, args.output)
    daily = pd.read_csv(args.artifacts / "daily_test_predictions.csv")
    daily_report_path = args.artifacts / "daily_evaluation_report.json"
    import json

    daily_report = json.loads(daily_report_path.read_text(encoding="utf-8"))
    daily_report["per_plant"] = {
        str(int(p)): {
            m: regression_metrics(f.actual, f[m])
            for m in ("baseline", "random_forest", "xgboost")
        }
        for p, f in daily.groupby("plant_id")
    }
    plot_predictions(
        daily,
        ["baseline", "random_forest", "xgboost"],
        "Daily energy",
        "kWh",
        args.output / "daily_actual_vs_predicted.png",
    )
    report = {
        "hourly": hourly,
        "daily": daily_report,
        "caveat": "Sensor-weather holdouts are not historical issued-forecast backtests; tasks use different eligible days",
    }
    write_json(args.artifacts / "b_evaluation_report.json", report)
    print(
        f"B3 evidence -> {args.artifacts / 'b_evaluation_report.json'} and {args.output}"
    )


if __name__ == "__main__":
    main()

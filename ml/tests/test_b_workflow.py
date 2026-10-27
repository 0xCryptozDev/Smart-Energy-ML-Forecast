"""Run all B CLI entrypoints using real bundled data and isolated output."""

import json
import shutil
import sys
from pathlib import Path

import evaluate_models
import joblib
import numpy as np
import pandas as pd
import prepare_daily
import train_daily
import validate_thai_weather

ROOT = Path(__file__).resolve().parents[2]


def test_b1_to_b4_real_data_workflow(tmp_path, monkeypatch):
    processed, artifacts, figures = (
        tmp_path / name for name in ("processed", "artifacts", "figures")
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "prepare_daily",
            "--input",
            str(ROOT / "data/raw"),
            "--output",
            str(processed),
        ],
    )
    prepare_daily.main()
    data = pd.read_csv(processed / "daily_kaggle.csv")
    assert len(data) == 35
    quality = json.loads(
        (processed / "daily_quality_report.json").read_text(encoding="utf-8")
    )
    assert quality["rejected_days"] == 33
    monkeypatch.setattr(
        sys,
        "argv",
        ["train_daily", "--input", str(processed), "--output", str(artifacts)],
    )
    train_daily.main()
    bundle = joblib.load(artifacts / "daily_model.joblib")
    _, _, test = train_daily.time_split(data)
    predictions = pd.read_csv(artifacts / "daily_test_predictions.csv")
    np.testing.assert_allclose(
        bundle["model"].predict(test[bundle["feature_names"]]),
        predictions[bundle["model_name"]],
    )
    shutil.copyfile(
        ROOT / "data/processed/hourly_kaggle.csv", processed / "hourly_kaggle.csv"
    )
    shutil.copyfile(
        ROOT / "ml/artifacts/hourly_model.joblib", artifacts / "hourly_model.joblib"
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "evaluate_models",
            "--input",
            str(processed),
            "--artifacts",
            str(artifacts),
            "--output",
            str(figures),
        ],
    )
    evaluate_models.main()
    report = json.loads(
        (artifacts / "b_evaluation_report.json").read_text(encoding="utf-8")
    )
    assert (
        report["hourly"]["split"]["train"]["end"]
        < report["hourly"]["split"]["validation"]["start"]
    )
    assert report["daily"]["metadata"]["split"]["test"]["rows"] == 9
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "validate_thai_weather",
            "--raw",
            str(ROOT / "data/raw"),
            "--processed",
            str(processed),
            "--output",
            str(figures),
        ],
    )
    validate_thai_weather.main()
    weather = json.loads(
        (processed / "thai_weather_validation.json").read_text(encoding="utf-8")
    )
    assert len(weather["nasa"]) == 4
    assert weather["dede"]["rows"] == 7416
    assert all(v["complete_days"] == 731 for v in weather["nasa"].values())
    assert all(
        (figures / f).stat().st_size > 1000
        for f in (
            "daily_actual_vs_predicted.png",
            "hourly_actual_vs_predicted.png",
            "thai_weather_domain.png",
        )
    )

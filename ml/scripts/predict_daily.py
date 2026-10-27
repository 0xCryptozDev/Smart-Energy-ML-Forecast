"""B2 smoke test: real Open-Meteo forecasts -> shared features -> daily predict().

Uses complete FUTURE local days only. Output is experimental reference-plant
energy, with the exact features, artifact hash and retrieval time for audit.
"""

import argparse
import json
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from prepare_daily import FEATURES, PLANTS, build_daily_features, sha256, write_json


def predict_from_weather(
    payload: dict, artifact: dict, plant_id: int, retrieved_at: datetime
) -> dict:
    units = payload["hourly_units"]
    if (
        units.get("shortwave_radiation") != "W/m²"
        or units.get("temperature_2m") != "°C"
    ):
        raise ValueError("Open-Meteo units must be W/m² and °C")
    if retrieved_at.tzinfo is None:
        raise ValueError("Weather retrieval time must be timezone aware")
    hourly = payload["hourly"]
    index = pd.DatetimeIndex(pd.to_datetime(hourly["time"])).tz_localize(
        payload["timezone"]
    )
    frame = pd.DataFrame(
        {
            "shortwave_radiation_wm2": hourly["shortwave_radiation"],
            "temperature_2m_c": hourly["temperature_2m"],
        },
        index=index,
    )
    issued = pd.Timestamp(retrieved_at).tz_convert(payload["timezone"])
    frame = frame[frame.index.normalize() > issued.normalize()]
    features = build_daily_features(frame, plant_id)
    if artifact.get("feature_names") != FEATURES:
        raise ValueError(
            "Daily artifact feature schema does not match preprocessing version"
        )
    predictions = np.asarray(artifact["model"].predict(features), dtype=float)
    if (
        predictions.shape != (len(features),)
        or not np.isfinite(predictions).all()
        or (predictions < 0).any()
    ):
        raise ValueError(
            "Invalid daily ML predictions; refusing to replace them with formula/clipping"
        )
    return {
        "weather_source": "Open-Meteo",
        "weather_retrieved_at": retrieved_at.isoformat(),
        "issuance_caveat": "Retrieval timestamp, not the upstream numerical weather model run timestamp",
        "timezone": payload["timezone"],
        "reference_plant_id": plant_id,
        "model_name": artifact["model_name"],
        "model_version": artifact["model_version"],
        "daily": [
            {"date": date, "predicted_energy_kwh": float(value)}
            for date, value in zip(features.index, predictions)
        ],
        "input_feature_snapshot": features.reset_index().to_dict("records"),
        "disclaimer": artifact["metadata"]["disclaimer"],
    }


def fetch_weather(lat: float, lon: float, days: int) -> dict:
    if not -90 <= lat <= 90 or not -180 <= lon <= 180 or not 1 <= days <= 7:
        raise ValueError("Invalid coordinates or horizon (1-7 future days)")
    query = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "hourly": "shortwave_radiation,temperature_2m",
            "timezone": "Asia/Bangkok",
            "forecast_days": days + 1,
        }
    )
    with urllib.request.urlopen(
        f"https://api.open-meteo.com/v1/forecast?{query}", timeout=30
    ) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--artifact", type=Path, default=Path("ml/artifacts/daily_model.joblib")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("ml/artifacts/daily_openmeteo_smoke.json")
    )
    parser.add_argument("--plant-id", type=int, choices=PLANTS, default=4135001)
    parser.add_argument("--lat", type=float, default=13.7563)
    parser.add_argument("--lon", type=float, default=100.5018)
    parser.add_argument("--days", type=int, default=3)
    args = parser.parse_args()
    # Trusted repository artifact only; missing/corrupt model raises before API IO.
    artifact = joblib.load(args.artifact)
    weather = fetch_weather(args.lat, args.lon, args.days)
    retrieved = datetime.now(UTC)
    result = predict_from_weather(weather, artifact, args.plant_id, retrieved)
    result["artifact_sha256"] = sha256(args.artifact)
    result["weather_snapshot"] = weather
    write_json(args.output, result)
    print(
        f"Daily predict() completed for {len(result['daily'])} future days -> {args.output}"
    )


if __name__ == "__main__":
    main()
